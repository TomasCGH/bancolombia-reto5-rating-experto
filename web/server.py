"""Servidor web mínimo (solo librería estándar): API JSON + página de consulta.

    python -m web.server --db data/rating.db --port 8000

Rutas:
    GET /                      página HTML simple
    GET /api/empresas?q=       búsqueda por NIT o nombre (con su rating vigente)
    GET /api/rating?nit=       historial de calificaciones de una empresa
    GET /api/calificaciones    última calificación por empresa (filtros y paginación)
    GET /api/resumen           cifras para el panorama (distribución, sectores, metodologías)

CORS: el navegador bloquea que una página en otro origen (por ejemplo Angular en
localhost:4200) llame a esta API, salvo que el servidor lo autorice. Los orígenes
permitidos se configuran con la variable de entorno CORS_ORIGINS (separados por coma).
"""
from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rating.repositorio import ORDEN_RATING, SqliteRepositorio, abrir_db

INDEX = Path(__file__).resolve().parent / "index.html"
ORIGENES_POR_DEFECTO = "http://localhost:4200,http://127.0.0.1:4200"


def _entero(valor: str, defecto: int, minimo: int, maximo: int) -> int:
    try:
        return max(minimo, min(maximo, int(valor)))
    except (TypeError, ValueError):
        return defecto


class Handler(BaseHTTPRequestHandler):
    db_path = "data/rating.db"
    origenes_permitidos = ORIGENES_POR_DEFECTO.split(",")

    # --- utilidades de respuesta ---------------------------------------------------
    def _cabeceras_cors(self) -> None:
        origen = self.headers.get("Origin")
        if origen and origen in self.origenes_permitidos:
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

        rutas = ("/api/empresas", "/api/rating", "/api/calificaciones", "/api/resumen")
        if url.path not in rutas:
            self._json(404, {"error": "ruta no encontrada"})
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

            else:  # /api/resumen
                self._json(200, repo.resumen())
        finally:
            conn.close()


def crear_servidor(db_path: str, puerto: int = 8000, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    """Crea el servidor con su propia configuración (útil también para las pruebas)."""
    origenes = os.environ.get("CORS_ORIGINS", ORIGENES_POR_DEFECTO).split(",")
    clase = type(
        "HandlerConfigurado",
        (Handler,),
        {"db_path": db_path, "origenes_permitidos": [o.strip() for o in origenes if o.strip()]},
    )
    return ThreadingHTTPServer((host, puerto), clase)


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/rating.db")
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args(argv)
    print(f"Sirviendo en http://localhost:{args.port}")
    crear_servidor(args.db, args.port).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
