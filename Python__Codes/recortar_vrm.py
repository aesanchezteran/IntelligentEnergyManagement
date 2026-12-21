#!/usr/bin/env python3
"""
Deja solo las columnas que uso del archivo de VRM, cada 15 min.

python3 recortar_vrm.py datosTodo.xlsx
"""
import os
import sys

import pandas as pd

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")

# columnas de VRM y el nombre que les puse
COLUMNAS = {
    ("System overview [0]", "PV - DC-coupled"): "pv_w",
    ("VE.Bus System [276]", "Output power 1"): "consumo_esencial_w",
    ("System overview [0]", "AC Consumption L1"): "consumo_l1_w",
    ("System overview [0]", "AC Consumption L2"): "consumo_l2_w",
    ("System overview [0]", "Grid L1"): "red_l1_w",
    ("System overview [0]", "Grid L2"): "red_l2_w",
    ("System overview [0]", "Battery Power"): "bateria_w",
    ("System overview [0]", "Battery SOC"): "soc",
    ("Gateway [0]", "Active SOC Limit"): "soc_min",
    ("Gateway [0]", "Solar Irradiance"): "irradiancia_vrm",
    ("Gateway [0]", "Solar Irradiance Forecast"): "irradiancia_pronostico_vrm",
    ("Gateway [0]", "Total solar forecasted yield for today"): "pronostico_solar_dia_wh",
    ("Gateway [0]", "Total (day-ahead) forecasted consumption - LIVE"): "pronostico_consumo_dia_wh",
}
# estas vienen cada hora
HORARIAS = ["irradiancia_vrm", "irradiancia_pronostico_vrm",
            "pronostico_solar_dia_wh", "pronostico_consumo_dia_wh"]


def leer_export(ruta):
    """Lee el archivo de VRM."""
    if ruta.lower().endswith(".csv"):
        crudo = pd.read_csv(ruta, header=None, low_memory=False)
    else:
        crudo = pd.read_excel(ruta, header=None)
    # busca donde empiezan los datos
    fila = crudo.index[crudo.iloc[:, 0].astype(str).str.strip() == "timestamp"][0]
    equipos = crudo.iloc[fila].tolist()
    nombres = crudo.iloc[fila + 1].tolist()
    datos = crudo.iloc[fila + 3:].reset_index(drop=True)
    datos.columns = range(datos.shape[1])
    salida = pd.DataFrame({"hora": pd.to_datetime(datos[0])})
    for (equipo, nombre), corto in COLUMNAS.items():
        idx = [i for i, (e, n) in enumerate(zip(equipos, nombres)) if e == equipo and n == nombre]
        salida[corto] = pd.to_numeric(datos[idx[0]], errors="coerce") if idx else float("nan")
    # revisa si se fue la luz
    alarma = [i for i, n in enumerate(nombres) if n == "Grid alarm"]
    entrada = [i for i, (e, n) in enumerate(zip(equipos, nombres))
               if n == "Active input" and str(e).startswith("VE.Bus")]
    sin_red = pd.Series(False, index=datos.index)
    if alarma:
        sin_red |= datos[alarma[0]].astype(str).eq("Grid lost")
    if entrada:
        sin_red |= datos[entrada[0]].astype(str).eq("Disconnected")
    salida["sin_red"] = sin_red.astype(int)
    return salida.set_index("hora").sort_index()


def a_15min(d):
    t = d.drop(columns=HORARIAS).resample("15min").mean()
    t["sin_red"] = d["sin_red"].resample("15min").max()  # 1 si hubo corte
    for c in HORARIAS:  # repite el valor de la hora
        t[c] = d[c].dropna().resample("15min").mean().reindex(t.index).ffill(limit=7)
    return t.round(2)


def cortes(d):
    s = d["sin_red"]
    cambio = s.diff().fillna(0)
    inicios, fines = s.index[cambio == 1], s.index[cambio == -1]
    filas = []
    for i in inicios:
        f = fines[fines > i]
        fin = f[0] if len(f) else s.index[-1]
        filas.append({"inicio": i, "fin": fin, "minutos": round((fin - i).total_seconds() / 60, 1)})
    return pd.DataFrame(filas)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Uso: python3 recortar_vrm.py datosTodo.xlsx")
    os.makedirs(CARPETA, exist_ok=True)
    print("Leyendo", sys.argv[1], "(puede tardar unos minutos)...")
    d = leer_export(sys.argv[1])
    t = a_15min(d)
    t.to_csv(os.path.join(CARPETA, "vrm_15min.csv"))
    c = cortes(d)
    c.to_csv(os.path.join(CARPETA, "vrm_cortes_reales.csv"), index=False)
    print(f"{len(t)} filas de 15 min, desde {t.index.min()} hasta {t.index.max()}")
    print(f"{len(c)} cortes reales encontrados")


if __name__ == "__main__":
    main()
