#!/usr/bin/env python3
"""
Baja el clima de días pasados para entrenar.

python3 historico.py --desde 2026-07-01 --hasta 2026-10-14
"""
import argparse
import csv
import json
import os
import urllib.parse
import urllib.request

from clima import LATITUD, LONGITUD, ZONA, P_PICO_KW, PR, CARPETA

URLS = {"real": "https://archive-api.open-meteo.com/v1/archive",
        "pronostico": "https://historical-forecast-api.open-meteo.com/v1/forecast"}
VARIABLES = ["temperature_2m", "cloud_cover", "precipitation", "shortwave_radiation"]
SALIDA = os.path.join(CARPETA, "historico_clima.csv")


def descargar(desde, hasta, tipo, timeout=60):
    params = {"latitude": LATITUD, "longitude": LONGITUD, "start_date": desde,
              "end_date": hasta, "hourly": ",".join(VARIABLES), "timezone": ZONA}
    url = URLS[tipo] + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def guardar(data):
    h = data["hourly"]
    os.makedirs(CARPETA, exist_ok=True)
    with open(SALIDA, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hora"] + VARIABLES + ["pv_kwh"])
        for i, t in enumerate(h["time"]):
            g = h["shortwave_radiation"][i] or 0.0
            w.writerow([t] + [h[v][i] for v in VARIABLES] + [round(P_PICO_KW * g / 1000.0 * PR, 3)])
    return len(h["time"])


def main():
    ap = argparse.ArgumentParser(description="Clima pasado de Open-Meteo (Cumbayá)")
    ap.add_argument("--desde", required=True, help="AAAA-MM-DD")
    ap.add_argument("--hasta", required=True, help="AAAA-MM-DD")
    ap.add_argument("--tipo", choices=URLS, default="pronostico")
    args = ap.parse_args()
    n = guardar(descargar(args.desde, args.hasta, args.tipo))
    print(f"{n} horas ({args.tipo}) guardadas en {SALIDA}")


if __name__ == "__main__":
    main()
