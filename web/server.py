"""Servidor web mínimo (solo librería estándar) para consultar el rating de una empresa.

    python -m web.server --db data/rating.db --port 8000
    # abrir http://localhost:8000
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from rating.repositorio import SqliteRepositorio, abrir_db

INDEX = Path(__file__).resolve().parent / "index.html"


class Handler(BaseHTTPRequestHandler):
    db_path = "data/rating.db"

    def _enviar(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo: int, datos) -> None:
        self._enviar(codigo, json.dumps(datos, ensure_ascii=False).encode("utf-8"),
                     "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 (nombre exigido por http.server)
        url = urlparse(self.path)
        params = parse_qs(url.query)

        if url.path == "/":
            self._enviar(200, INDEX.read_bytes(), "text/html; charset=utf-8")
            return

        if url.path in ("/api/empresas", "/api/rating"):
            conn = abrir_db(self.db_path)  # una conexión por petición (sqlite3 no es thread-safe)
            try:
                repo = SqliteRepositorio(conn)
                if url.path == "/api/empresas":
                    self._json(200, repo.buscar_empresas(params.get("q", [""])[0]))
                else:
                    datos = repo.historial_por_nit(params.get("nit", [""])[0].strip())
                    if datos is None:
                        self._json(404, {"error": "NIT no encontrado"})
                    else:
                        self._json(200, datos)
            finally:
                conn.close()
            return

        self._json(404, {"error": "ruta no encontrada"})


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/rating.db")
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args(argv)
    Handler.db_path = args.db
    print(f"Sirviendo en http://localhost:{args.port}")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
