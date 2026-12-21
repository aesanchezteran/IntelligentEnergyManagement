#!/usr/bin/env python3
"""
Lee y controla el Shelly Pro 4PM.

python3 shelly.py
python3 shelly.py --apagar 3
python3 shelly.py --prender 3
python3 shelly.py --registrar 60
"""
import argparse
import csv
import json
import os
import time
import urllib.request
from datetime import datetime

from config import CIRCUITOS, SHELLY_IP

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
CSV_SHELLY = os.path.join(CARPETA, "shelly.csv")


def rpc(metodo, timeout=5, **params):
    q = "&".join(f"{k}={str(v).lower() if isinstance(v, bool) else v}" for k, v in params.items())
    url = f"http://{SHELLY_IP}/rpc/{metodo}" + (f"?{q}" if q else "")
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def leer(canal):
    s = rpc("Switch.GetStatus", id=canal)
    return {"canal": canal, "encendido": int(s["output"]), "potencia_w": s["apower"],
            "voltaje_v": s["voltage"], "corriente_a": s["current"], "fp": s.get("pf", 0),
            "energia_wh": s["aenergy"]["total"]}


def poner(canal, encendido):
    critico = next(c["critico"] for c in CIRCUITOS if c["canal"] == canal)
    if critico and not encendido:
        print(f"El canal {canal} es crítico, no se apaga.")
        return
    rpc("Switch.Set", id=canal, on=encendido)


def mostrar():
    print(f"Shelly en {SHELLY_IP}")
    print(f"{'Canal':<6}{'Circuito':<16}{'Estado':<8}{'W':>8}{'V':>8}{'A':>8}{'Wh':>10}")
    for c in CIRCUITOS:
        d = leer(c["canal"])
        print(f"{c['canal']:<6}{c['nombre']:<16}{'ON' if d['encendido'] else 'OFF':<8}"
              f"{d['potencia_w']:>8.1f}{d['voltaje_v']:>8.1f}{d['corriente_a']:>8.3f}{d['energia_wh']:>10.2f}")


def registrar(cada):
    os.makedirs(CARPETA, exist_ok=True)
    nuevo = not os.path.exists(CSV_SHELLY)
    print(f"Guardando en {CSV_SHELLY} cada {cada} s (Ctrl+C para parar)")
    with open(CSV_SHELLY, "a", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["hora", "canal", "encendido", "potencia_w", "voltaje_v",
                        "corriente_a", "fp", "energia_wh"])
        while True:
            hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for c in CIRCUITOS:
                try:
                    d = leer(c["canal"])
                    w.writerow([hora] + [d[k] for k in ("canal", "encendido", "potencia_w", "voltaje_v",
                                                        "corriente_a", "fp", "energia_wh")])
                except OSError as e:
                    print(hora, "no responde el Shelly:", e)
            f.flush()
            time.sleep(cada)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Leer y controlar el Shelly Pro 4PM")
    ap.add_argument("--prender", type=int, metavar="CANAL")
    ap.add_argument("--apagar", type=int, metavar="CANAL")
    ap.add_argument("--registrar", type=int, metavar="SEGUNDOS")
    a = ap.parse_args()
    if a.prender is not None:
        poner(a.prender, True)
    if a.apagar is not None:
        poner(a.apagar, False)
    if a.registrar:
        registrar(a.registrar)
    else:
        mostrar()
