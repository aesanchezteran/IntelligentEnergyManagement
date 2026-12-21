#!/usr/bin/env python3
"""
Página para ver las pruebas en vivo.
Se abre en http://IP_DE_LA_RASPBERRY:8000

python3 web.py
"""
import argparse
import glob
import json
import os
import socket
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(BASE, "datos")


def pruebas():
    """Lista de pruebas terminadas."""
    lista = {}
    for ruta in sorted(glob.glob(os.path.join(DATOS, "resumen_*.json"))):
        r = json.load(open(ruta, encoding="utf-8"))
        p = lista.setdefault(r["nombre"], {"nombre": r["nombre"], "figura": None})
        p[r["modo"]] = r
        if os.path.exists(os.path.join(DATOS, f"{r['nombre']}.png")):
            p["figura"] = f"/datos/{r['nombre']}.png"
    return list(lista.values())


class Pagina(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.path = "/web/index.html"
        if self.path.startswith("/api/pruebas"):
            cuerpo = json.dumps(pruebas(), ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
            return
        if not (self.path.startswith("/web/") or self.path.startswith("/datos/")):
            self.send_error(404)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # siempre datos nuevos
        super().end_headers()

    def log_message(self, *args):  # no imprimir cada petición
        pass


def mi_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 80))
        return s.getsockname()[0]
    except OSError:
        return "IP_DE_LA_RASPBERRY"
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="Página del sistema")
    ap.add_argument("--puerto", type=int, default=8000)
    a = ap.parse_args()
    servidor = ThreadingHTTPServer(("0.0.0.0", a.puerto), partial(Pagina, directory=BASE))
    print(f"Página lista. Ábrela en el celular o la laptop (mismo router):")
    print(f"  http://{mi_ip()}:{a.puerto}")
    print("Ctrl+C para cerrar")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nPágina cerrada")


if __name__ == "__main__":
    main()
