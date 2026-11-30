"""Servidor web mínimo (solo librería estándar): API JSON + página de consulta.

    python -m web.server --db data/rating.db --port 8000

Rutas:
    GET /                      página HTML simple
    GET /api/empresas?q=       búsqueda por NIT o nombre (con su rating vigente)
    GET /api/rating?nit=       historial de calificaciones de una empresa
    GET /api/calificaciones    última calificación por empresa (filtros y paginación)
    GET /api/resumen           cifras para el panorama (distribución, sectores, metodologías)
    GET /api/metodologias      metodologías registradas: reglas, umbrales, pesos y empresas que las usan
    GET /api/simular           califica unas razones financieras hipotéticas (no guarda nada)
    GET /api/exportar.csv      última calificación por empresa en CSV (mismos filtros que /api/calificaciones)

CORS: el navegador bloquea que una página en otro origen (por ejemplo Angular en
localhost:4200) llame a esta API, salvo que el servidor lo autorice. Los orígenes
permitidos se configuran con la variable de entorno CORS_ORIGINS (separados por coma).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rating.ratios import Razones
from rating.registro import registro_por_defecto
from rating.repositorio import ORDEN_RATING, SqliteRepositorio, abrir_db

INDEX = Path(__file__).resolve().parent / "index.html"
ORIGENES_POR_DEFECTO = "http://localhost:4200,http://127.0.0.1:4200"


def compilar_origenes(texto: str) -> list:
    """Convierte `CORS_ORIGINS` (separado por comas) en una lista de textos exactos o patrones.

    Un patrón puede llevar `*`, que vale por **una sola etiqueta de dominio** (letras, números y guiones,
    sin puntos): `https://rating-*.vercel.app` acepta las vistas previas de Vercel de ese proyecto, pero no
    `https://rating-x.evil.example` ni `https://rating-x.vercel.app.evil.example`. Los patrones deben
    empezar por http:// o https://; un `*` suelto se ignora (permitir cualquier origen no es una opción).
    """
    resultado = []
    for crudo in texto.split(","):
        o = crudo.strip().rstrip("/")
        if not o:
            continue
        if "*" not in o:
            resultado.append(o)
        elif o.startswith(("http://", "https://")):
            partes = [re.escape(t) for t in o.split("*")]
            resultado.append(re.compile("^" + "[a-z0-9-]*".join(partes) + "$", re.IGNORECASE))
    return resultado


def origen_permitido(origen: str, permitidos: list) -> bool:
    return any(
        origen == p if isinstance(p, str) else p.match(origen) is not None for p in permitidos
    )


def _entero(valor: str, defecto: int, minimo: int, maximo: int) -> int:
    try:
        return max(minimo, min(maximo, int(valor)))
    except (TypeError, ValueError):
        return defecto


COLUMNAS_CSV = (
    "nit", "razon_social", "sector", "tamano", "ciudad", "anio_base", "metodologia",
    "version", "score", "rating", "ejecutado_por", "ejecutado_en", "input_hash",
)
RAZONES = (
    "liquidez", "endeudamiento", "roa", "margen_neto", "margen_ebitda",
    "cobertura_intereses", "crecimiento_ventas",
)


def _a_csv(filas: list) -> bytes:
    """CSV en UTF-8 con BOM (Excel y Power BI lo leen bien con tildes). Punto como decimal."""
    def seguro(valor):
        # Evita la "inyección de fórmulas": una celda de texto que empiece por = + - @ se ejecutaría en Excel.
        if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@"):
            return "'" + valor
        return valor

    salida = io.StringIO()
    escritor = csv.writer(salida, lineterminator="\r\n")
    escritor.writerow(COLUMNAS_CSV)
    for f in filas:
        escritor.writerow([seguro(f[c]) for c in COLUMNAS_CSV])
    return salida.getvalue().encode("utf-8-sig")


def _razones_desde(param) -> Razones:
    """Lee las razones de la URL. Falta o es inválida -> ValueError; crecimiento_ventas es opcional."""
    valores = {}
    for nombre in RAZONES:
        crudo = param(nombre)
        if crudo == "":
            if nombre == "crecimiento_ventas":
                valores[nombre] = None
                continue
            raise ValueError(f"falta el parámetro '{nombre}'")
        try:
            numero = float(crudo)
        except ValueError:
            raise ValueError(f"'{nombre}' debe ser un número") from None
        if not math.isfinite(numero):
            raise ValueError(f"'{nombre}' debe ser un número finito")
        valores[nombre] = numero
    return Razones(**valores)


def _describir(m, empresas: int) -> dict:
    return {
        "codigo": m.codigo,
        "version": m.version,
        "nombre": m.nombre,
        "descripcion": m.descripcion,
        "empresas": empresas,
        "reglas": [
            {"nombre": e.nombre, "malo": e.malo, "bueno": e.bueno, "maximo": e.maximo}
            for e in m.especificacion
        ],
    }


class Handler(BaseHTTPRequestHandler):
    db_path = "data/rating.db"
    origenes_permitidos = compilar_origenes(ORIGENES_POR_DEFECTO)

    # --- utilidades de respuesta ---------------------------------------------------
    def _cabeceras_cors(self) -> None:
        origen = self.headers.get("Origin")
        if origen and origen_permitido(origen, self.origenes_permitidos):
            self.send_header("Access-Control-Allow-Origin", origen)
            self.send_header("Vary", "Origin")

    def _enviar(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self._cabeceras_cors()
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo: int, datos) -> None:
        self._enviar(
            codigo,
            json.dumps(datos, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    # --- métodos HTTP ----------------------------------------------------------------
    def do_OPTIONS(self) -> None:  # noqa: N802 (nombre exigido por http.server)
        """Respuesta al 'preflight' que el navegador envía antes de una llamada entre orígenes."""
        self.send_response(204)
        self._cabeceras_cors()
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        p = parse_qs(url.query)

        def param(nombre: str, defecto: str = "") -> str:
            return p.get(nombre, [defecto])[0].strip()

        if url.path == "/":
            self._enviar(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            return

        rutas = (
            "/api/empresas", "/api/rating", "/api/calificaciones", "/api/resumen",
            "/api/metodologias", "/api/simular", "/api/exportar.csv",
        )
        if url.path not in rutas:
            self._json(404, {"error": "ruta no encontrada"})
            return

        registro = registro_por_defecto()

        if url.path == "/api/simular":
            # Sin base de datos: solo aplica la metodología a unas razones hipotéticas.
            try:
                razones = _razones_desde(param)
                codigo = param("codigo").upper()
                version = param("version")
                m = registro.obtener(codigo, int(version) if version else None)
            except KeyError:
                self._json(404, {"error": f"metodología desconocida: {param('codigo')}"})
                return
            except ValueError as e:
                self._json(400, {"error": str(e)})
                return
            r = m.calificar(razones)
            self._json(200, {
                "metodologia": {"codigo": m.codigo, "version": m.version},
                "score": r.score,
                "rating": r.rating,
                "reglas": [
                    {"nombre": x.nombre, "valor": x.valor, "puntos": x.puntos, "maximo": x.maximo}
                    for x in r.reglas
                ],
            })
            return

        if url.path == "/api/exportar.csv":
            rating = param("rating").upper()
            if rating and rating not in ORDEN_RATING:
                self._json(400, {"error": f"rating inválido; use uno de {ORDEN_RATING}"})
                return

        conn = abrir_db(self.db_path)  # una conexión por petición (sqlite3 no es thread-safe)
        try:
            repo = SqliteRepositorio(conn)

            if url.path == "/api/empresas":
                self._json(200, repo.buscar_empresas(param("q"), limite=_entero(param("limite"), 10, 1, 50)))

            elif url.path == "/api/rating":
                datos = repo.historial_por_nit(param("nit"))
                if datos is None:
                    self._json(404, {"error": "NIT no encontrado"})
                else:
                    self._json(200, datos)

            elif url.path == "/api/calificaciones":
                rating = param("rating").upper()
                if rating and rating not in ORDEN_RATING:
                    self._json(400, {"error": f"rating inválido; use uno de {ORDEN_RATING}"})
                    return
                self._json(
                    200,
                    repo.listar_calificaciones(
                        sector=param("sector").upper() or None,
                        rating=rating or None,
                        limite=_entero(param("limite"), 20, 1, 100),
                        desplazamiento=_entero(param("desplazamiento"), 0, 0, 1_000_000),
                        ascendente=param("orden") == "peor",
                    ),
                )

            elif url.path == "/api/metodologias":
                usadas = {
                    (x["metodologia"], x["version"]): x["empresas"]
                    for x in repo.resumen()["por_metodologia"]
                }
                self._json(200, [
                    _describir(m, usadas.get((m.codigo, m.version), 0)) for m in registro.todas()
                ])

            elif url.path == "/api/exportar.csv":
                filas = repo.exportar_calificaciones(
                    sector=param("sector").upper() or None,
                    rating=param("rating").upper() or None,
                    ascendente=param("orden") == "peor",
                )
                self.send_response(200)
                cuerpo = _a_csv(filas)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="calificaciones.csv"')
                self.send_header("Content-Length", str(len(cuerpo)))
                self._cabeceras_cors()
                self.end_headers()
                self.wfile.write(cuerpo)

            else:  # /api/resumen
                self._json(200, repo.resumen())
        finally:
            conn.close()


def crear_servidor(db_path: str, puerto: int = 8000, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    """Crea el servidor con su propia configuración (útil también para las pruebas)."""
    origenes = compilar_origenes(os.environ.get("CORS_ORIGINS", ORIGENES_POR_DEFECTO))
    clase = type("HandlerConfigurado", (Handler,), {"db_path": db_path, "origenes_permitidos": origenes})
    return ThreadingHTTPServer((host, puerto), clase)


def _puerto_del_entorno(valor, defecto: int = 8000) -> int:
    """Un PORT ausente, ilegible o fuera de 1-65535 se ignora y se usa el valor por defecto."""
    try:
        puerto = int(valor)
    except (TypeError, ValueError):
        return defecto
    return puerto if 1 <= puerto <= 65535 else defecto


def parsear_argumentos(argv=None, entorno=None) -> argparse.Namespace:
    """`--host` y `--port` tienen como valor por defecto las variables HOST y PORT (las que ponen los
    servicios de despliegue); sin ellas, el servidor solo escucha en este computador (127.0.0.1:8000)."""
    entorno = os.environ if entorno is None else entorno
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/rating.db")
    p.add_argument("--host", default=entorno.get("HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=_puerto_del_entorno(entorno.get("PORT")))
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parsear_argumentos(argv)
    visible = "localhost" if args.host in ("127.0.0.1", "0.0.0.0") else args.host
    print(f"Sirviendo en http://{visible}:{args.port} (escucha en {args.host})", flush=True)
    crear_servidor(args.db, args.port, args.host).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
