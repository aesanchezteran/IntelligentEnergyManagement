#!/usr/bin/env python3
"""
Arma la tabla para entrenar: simula cortes en días reales
y calcula cuánta batería hacía falta en cada uno.

python3 preparar_datos.py
python3 preparar_datos.py --clima datos/historico_clima.csv
"""
import argparse
import os

import numpy as np
import pandas as pd

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")

# datos de la instalación
P_PICO_KW = 3.51  # 6 paneles de 585 W
PR = 0.69  # pérdidas de los paneles
E_BAT_KWH = 5.3  # capacidad de la batería
DURACIONES = [2, 4, 6, 8]  # horas de corte
DIAS_HISTORIA = 7  # días para el consumo típico


def calibrar(t):
    """Calcula el PR y la capacidad de la batería."""
    h = t.resample("1h").mean()
    sol = h[h["irradiancia_vrm"] > 50]
    pr = sol["pv_w"].sum() / (P_PICO_KW * sol["irradiancia_vrm"].sum())
    # energía de la batería contra cambio de SOC
    e = t["bateria_w"].resample("3h").sum() / 4000
    s = t["soc"].resample("3h").first()
    ds = s.shift(-1) - s
    ok = ds.abs() > 15
    cap = e[ok] / (ds[ok] / 100)
    print(f"Calibración con los datos: PR = {pr:.2f}, batería = {cap.median():.2f} kWh "
          f"(se usan PR = {PR}, batería = {E_BAT_KWH} kWh)")


def cargar_clima(ruta, indice):
    """Radiación de Open-Meteo cada 15 min."""
    c = pd.read_csv(ruta, parse_dates=["hora"]).set_index("hora")
    # cada valor es el promedio de la hora anterior
    g = c["shortwave_radiation"].shift(-1)
    return g.resample("15min").ffill().reindex(indice).ffill(limit=3)


def armar_tabla(t, radiacion):
    c = (t["consumo_esencial_w"].clip(lower=0) / 4000).to_numpy()  # W a kWh en 15 min
    pv = (t["pv_w"].clip(lower=0) / 4000).to_numpy()
    pv_esperada = (P_PICO_KW * PR * radiacion.fillna(0) / 1000 / 4).to_numpy()
    horas = t.index
    inicio_dia = {d: i for i, d in enumerate(horas) if d.hour == 0 and d.minute == 0}
    filas = []
    dias = sorted(inicio_dia)
    for k, dia in enumerate(dias):
        if k < DIAS_HISTORIA:
            continue
        i0 = inicio_dia[dia]
        for hora in range(24):
            for dur in DURACIONES:
                a, b = i0 + 4 * hora, i0 + 4 * (hora + dur)
                if b > len(t):
                    continue
                # promedio de los 7 días anteriores
                previos = [c[a - 96 * j: b - 96 * j].sum() for j in range(1, DIAS_HISTORIA + 1)]
                # reserva: lo máximo que faltó durante el corte
                deficit = np.cumsum(c[a:b] - pv[a:b])
                filas.append({
                    "inicio_corte": horas[a],
                    "hora": hora,
                    "duracion_h": dur,
                    "fin_de_semana": int(dia.dayofweek >= 5),
                    "solar_esperada_kwh": round(pv_esperada[a:b].sum(), 3),
                    "consumo_tipico_kwh": round(float(np.mean(previos)), 3),
                    "solar_real_kwh": round(pv[a:b].sum(), 3),
                    "consumo_real_kwh": round(c[a:b].sum(), 3),
                    "reserva_kwh": round(max(0.0, deficit.max()), 3),
                })
    return pd.DataFrame(filas)


def main():
    ap = argparse.ArgumentParser(description="Tabla de entrenamiento del clustering")
    ap.add_argument("--clima", default="vrm",
                    help="'vrm' (pronóstico de VRM) o la ruta del CSV de Open-Meteo")
    args = ap.parse_args()
    t = pd.read_csv(os.path.join(CARPETA, "vrm_15min.csv"), index_col=0, parse_dates=True)
    t = t.asfreq("15min").interpolate(limit=4)
    calibrar(t)
    if args.clima == "vrm":
        radiacion = t["irradiancia_pronostico_vrm"]
        print("Clima: pronóstico de radiación de VRM")
    else:
        radiacion = cargar_clima(args.clima, t.index)
        print("Clima: Open-Meteo,", args.clima)
    tabla = armar_tabla(t, radiacion)
    salida = os.path.join(CARPETA, "tabla_entrenamiento.csv")
    tabla.to_csv(salida, index=False)
    print(f"{len(tabla)} cortes de prueba guardados en {salida}")
    print(tabla.describe().round(2).T[["mean", "min", "max"]])


if __name__ == "__main__":
    main()
