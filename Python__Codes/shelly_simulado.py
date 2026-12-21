#!/usr/bin/env python3
"""
Shelly falso para probar sin el tablero.
En config.py poner SHELLY_IP = "127.0.0.1:8080"

python3 shelly_simulado.py
"""
import json
import random
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from config import CIRCUITOS

PUERTO = 8080
inicio = time.time()
canales = {c["canal"]: {"output": True, "foco_w": c["foco_w"], "energia_wh": 0.0,
                        "ultimo": time.time()} for c in CIRCUITOS}


def estado(i):
    c = canales[i]
    ahora = time.time()
    voltaje = round(random.gauss(121.0, 0.8), 1)
    potencia = round(c["foco_w"] * random.uniform(0.97, 1.02), 1) if c["output"] else 0.0
    c["energia_wh"] += potencia * (ahora - c["ultimo"]) / 3600  # suma la energía
    c["ultimo"] = ahora
    return {"id": i, "source": "simulado", "output": c["output"], "apower": potencia,
            "voltage": voltaje, "freq": 60.0, "current": round(potencia / voltaje, 3),
            "pf": 1.0 if potencia > 0 else 0.0,
            "aenergy": {"total": round(c["energia_wh"], 3)},
            "temperature": {"tC": 38.0}}


class Manejador(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/rpc/Switch.GetStatus":
                r = estado(int(q.get("id", 0)))
            elif url.path == "/rpc/Switch.Set":
                i = int(q.get("id", 0))
                estado(i)  # actualiza la energía
                antes = canales[i]["output"]
                canales[i]["output"] = q.get("on", "true").lower() == "true"
                r = {"was_on": antes}
            elif url.path == "/rpc/Shelly.GetStatus":
                r = {f"switch:{i}": estado(i) for i in canales}
            elif url.path == "/rpc/Shelly.GetDeviceInfo":
                r = {"name": "Shelly simulado", "model": "SPSW-104PE16EU", "gen": 2,
                     "app": "Pro4PM", "uptime": int(time.time() - inicio)}
            else:
                self.send_error(404, "No existe en el simulado")
                return
        except (KeyError, ValueError):
            self.send_error(400, "Canal no válido (usa id=0 a 3)")
            return
        cuerpo = json.dumps(r).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *args):
        pass  # no imprimir cada petición


if __name__ == "__main__":
    print(f"Shelly simulado escuchando en http://127.0.0.1:{PUERTO}  (Ctrl+C para salir)")
    for c in CIRCUITOS:
        print(f"  canal {c['canal']}: {c['nombre']:<15} foco de {c['foco_w']} W")
    HTTPServer(("0.0.0.0", PUERTO), Manejador).serve_forever()
