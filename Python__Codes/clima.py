#!/usr/bin/env python3
"""
Baja el pronóstico del clima de Open-Meteo.

python3 clima.py
python3 clima.py --guardar
"""
import argparse
import csv
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

# datos de la casa
LATITUD = -0.2000  # Cumbayá
LONGITUD = -78.4300
ZONA = "America/Guayaquil"
P_PICO_KW = 3.51  # 6 paneles de 585 W
PR = 0.69  # pérdidas de los paneles
UMBRAL_LLUVIA = 50  # % para contar como lluvia
UMBRAL_SOL = 200  # W/m2 para contar como sol

VARIABLES = ["temperature_2m", "cloud_cover", "precipitation_probability",
             "precipitation", "shortwave_radiation"]
URL = "https://api.open-meteo.com/v1/forecast"
CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
CACHE = os.path.join(CARPETA, "ultimo_pronostico.json")
CSV_SALIDA = os.path.join(CARPETA, "pronosticos.csv")
RESUMEN_JSON = os.path.join(CARPETA, "resumen_clima.json")


def descargar(dias=2, timeout=20):
    params = {"latitude": LATITUD, "longitude": LONGITUD,
              "hourly": ",".join(VARIABLES), "timezone": ZONA,
              "forecast_days": dias}
    url = URL + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def obtener():
    """Baja el pronóstico. Sin internet usa el último guardado."""
    os.makedirs(CARPETA, exist_ok=True)
    try:
        data = descargar()
        with open(CACHE, "w") as f:
            json.dump(data, f)
        return data, "en linea"
    except Exception as e:
        if os.path.exists(CACHE):
            with open(CACHE) as f:
                return json.load(f), "SIN CONEXION, uso el ultimo pronostico guardado"
        raise SystemExit(f"No pude descargar el pronostico y no hay copia guardada: {e}")


def ahora_local(data):
    """Hora de Ecuador."""
    desfase = timedelta(seconds=data.get("utc_offset_seconds", 0))
    return (datetime.now(timezone.utc) + desfase).replace(tzinfo=None)


def filas(data):
    h = data["hourly"]
    n = len(h["time"])
    salida = []
    for i in range(n):
        fila = {"hora": h["time"][i]}
        for v in VARIABLES:
            fila[v] = h.get(v, [None] * n)[i]
        g = fila["shortwave_radiation"] or 0.0
        # radiación a kWh
        fila["pv_kwh"] = round(P_PICO_KW * g / 1000.0 * PR, 3)
        salida.append(fila)
    return salida


def proximas(todas, ahora, horas):
    futuras = [f for f in todas if datetime.fromisoformat(f["hora"]) > ahora]
    return futuras[:horas]


def manana(todas, ahora):
    """Horas de sol de mañana."""
    dia = (ahora + timedelta(days=1)).date()
    return [f for f in todas
            if datetime.fromisoformat(f["hora"]).date() == dia
            and 6 <= datetime.fromisoformat(f["hora"]).hour <= 18]


def resumen(sel):
    def valores(v):
        return [f[v] for f in sel if f[v] is not None]

    def prom(v):
        x = valores(v)
        return round(sum(x) / len(x), 1) if x else None

    prob = valores("precipitation_probability")
    return {
        "desde": sel[0]["hora"] if sel else None,
        "hasta": sel[-1]["hora"] if sel else None,
        "horas": len(sel),
        "energia_solar_kwh": round(sum(f["pv_kwh"] for f in sel), 2),
        "horas_sol_util": sum(1 for f in sel if (f["shortwave_radiation"] or 0) >= UMBRAL_SOL),
        "nubosidad_prom": prom("cloud_cover"),
        "prob_lluvia_max": max(prob) if prob else None,
        "horas_lluvia": sum(1 for f in sel
                            if (f["precipitation_probability"] or 0) >= UMBRAL_LLUVIA
                            or (f["precipitation"] or 0) >= 0.1),
        "lluvia_total_mm": round(sum(valores("precipitation")), 1),
        "temp_prom": prom("temperature_2m"),
    }


def mostrar(sel, res, estado):
    print(f"\nPronostico Open-Meteo ({estado})  lat {LATITUD}, lon {LONGITUD}")
    print(f"Panel simulado: {P_PICO_KW} kWp, PR {PR}\n")
    print(f"{'Hora':<17}{'T(C)':>6}{'Nubes%':>8}{'Lluvia%':>9}{'mm':>6}{'Rad W/m2':>10}{'PV kWh':>8}  Sol")
    for f in sel:
        def x(v, fmt):
            return format(f[v], fmt) if f[v] is not None else "-"
        barra = "#" * int(round((f["shortwave_radiation"] or 0) / 100))
        print(f"{f['hora'].replace('T', ' '):<17}{x('temperature_2m', '.1f'):>6}"
              f"{x('cloud_cover', '.0f'):>8}{x('precipitation_probability', '.0f'):>9}"
              f"{x('precipitation', '.1f'):>6}{x('shortwave_radiation', '.0f'):>10}{f['pv_kwh']:>8.3f}  {barra}")
    print("\nResumen de la ventana")
    for k, v in res.items():
        print(f"  {k:<20} {v}")
    print("\nDatos: Open-Meteo.com (CC BY 4.0)")


def guardar(sel, consultado):
    nuevo = not os.path.exists(CSV_SALIDA)
    with open(CSV_SALIDA, "a", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["consultado", "hora"] + VARIABLES + ["pv_kwh"])
        for fila in sel:
            w.writerow([consultado, fila["hora"]] + [fila[v] for v in VARIABLES] + [fila["pv_kwh"]])


def main():
    ap = argparse.ArgumentParser(description="Pronostico de Open-Meteo para la tesis")
    ap.add_argument("--horas", type=int, default=12, help="ventana del resumen (h)")
    ap.add_argument("--guardar", action="store_true", help="guardar en datos/pronosticos.csv")
    ap.add_argument("--silencioso", action="store_true", help="imprimir solo una linea")
    ap.add_argument("--manana", action="store_true", help="mostrar las horas de sol de manana")
    args = ap.parse_args()

    data, estado = obtener()
    ahora = ahora_local(data)
    todas = filas(data)
    sel = manana(todas, ahora) if args.manana else proximas(todas, ahora, args.horas)
    res = resumen(sel)
    res["consultado"] = ahora.strftime("%Y-%m-%d %H:%M")
    res["estado"] = estado
    with open(RESUMEN_JSON, "w") as f:
        json.dump(res, f, indent=2)

    if args.guardar:
        guardar(proximas(todas, ahora, 24), res["consultado"])

    if args.silencioso:
        print(f"{res['consultado']} {estado}: {res['energia_solar_kwh']} kWh solares en "
              f"{res['horas']} h, nubes {res['nubosidad_prom']}%, lluvia max {res['prob_lluvia_max']}%")
    else:
        mostrar(sel, res, estado)


if __name__ == "__main__":
    main()
