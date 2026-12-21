#!/usr/bin/env python3
"""
Entrena el modelo y lo guarda en datos/modelo.json

python3 entrenar.py
"""
import os

import numpy as np
import pandas as pd

from clustering import Modelo
from preparar_datos import CARPETA, E_BAT_KWH, PR, P_PICO_KW

ENTRADAS = ["hora", "duracion_h", "fin_de_semana", "solar_esperada_kwh", "consumo_tipico_kwh"]
SIN_CLIMA = ["hora", "duracion_h", "fin_de_semana", "consumo_tipico_kwh"]
SALIDA = "reserva_kwh"
REGLAS = range(2, 16)


def separar(tabla):
    # separo por fechas: 70 % entrenar, 15 % validar, 15 % probar
    dias = tabla["inicio_corte"].dt.normalize()
    unicos = np.sort(dias.unique())
    n = len(unicos)
    corte1, corte2 = unicos[int(0.70 * n)], unicos[int(0.85 * n)]
    return tabla[dias < corte1], tabla[(dias >= corte1) & (dias < corte2)], tabla[dias >= corte2]


SEGURIDAD = 0.95  # que alcance en el 95 % de los cortes


def errores(real, pred):
    e = pred - real
    return {"rmse_kwh": float(np.sqrt(np.mean(e ** 2))),
            "falto_%": float(100 * np.mean(e < -0.1)),  # faltó batería
            "de_mas_kwh": float(np.mean(np.clip(e, 0, None)))}  # sobró batería


def margen(real, pred):
    """Cuánto sumar para que alcance en el 95 % de los cortes."""
    return float(np.quantile(real - pred, SEGURIDAD))


def mejor_modelo(entr, val, variables):
    X, Y = entr[variables].to_numpy(float), entr[SALIDA].to_numpy(float)
    Xv, Yv = val[variables].to_numpy(float), val[SALIDA].to_numpy(float)
    resultados = []
    # pruebo de 2 a 15 reglas y escojo la mejor
    for R in REGLAS:
        mod = Modelo(variables, R=R).entrenar(X, Y)
        resultados.append((errores(Yv, mod.predecir(Xv))["rmse_kwh"], R, mod))
    return min(resultados, key=lambda r: r[0]), resultados


def main():
    tabla = pd.read_csv(os.path.join(CARPETA, "tabla_entrenamiento.csv"), parse_dates=["inicio_corte"])
    entr, val, prueba = separar(tabla)
    print(f"Cortes de prueba: {len(entr)} entrenamiento, {len(val)} validación, {len(prueba)} prueba")

    (rmse_v, R, modelo), barrido = mejor_modelo(entr, val, ENTRADAS)
    print("\nNúmero de reglas vs error en validación (kWh):")
    for e, r, _ in barrido:
        print(f"  R = {r:2d}   RMSE = {e:.3f}" + ("   <- el mejor" if r == R else ""))

    (_, R2, sin_clima), _ = mejor_modelo(entr, val, SIN_CLIMA)

    # comparo tres formas de decidir
    metodos = {
        "Guardar el consumo típico": lambda d: d["consumo_tipico_kwh"].to_numpy(float),
        f"Clustering sin clima (R = {R2})": lambda d: sin_clima.predecir(d[SIN_CLIMA].to_numpy(float)),
        f"Clustering con clima (R = {R})": lambda d: modelo.predecir(d[ENTRADAS].to_numpy(float)),
    }
    Yv, Yp = val[SALIDA].to_numpy(float), prueba[SALIDA].to_numpy(float)
    comparacion, margenes = {}, {}
    for nombre, f in metodos.items():
        margenes[nombre] = margen(Yv, f(val))
        pred = np.clip(f(prueba) + margenes[nombre], 0, E_BAT_KWH)
        comparacion[nombre] = errores(Yp, pred)
        comparacion[nombre]["margen_kwh"] = margenes[nombre]
    print("\nResultados en los días de prueba (el modelo nunca los vio):")
    print(f"  {'':34}{'margen':>8}{'RMSE':>8}{'faltó':>8}{'de más':>9}")
    for nombre, e in comparacion.items():
        print(f"  {nombre:34}{e['margen_kwh']:8.2f}{e['rmse_kwh']:8.3f}{e['falto_%']:7.1f}%{e['de_mas_kwh']:8.2f} kWh")

    modelo.guardar(os.path.join(CARPETA, "modelo.json"), extra={
        "salida": SALIDA, "margen_kwh": margenes[f"Clustering con clima (R = {R})"], "P_PICO_KW": P_PICO_KW, "PR": PR, "E_BAT_KWH": E_BAT_KWH,
        "entrenado_con": f"{entr['inicio_corte'].min():%Y-%m-%d} a {entr['inicio_corte'].max():%Y-%m-%d}",
        "prueba": comparacion})
    print(f"\nModelo guardado en {os.path.join(CARPETA, 'modelo.json')}")

    ejemplo = {"hora": 19, "duracion_h": 4, "fin_de_semana": 0,
               "solar_esperada_kwh": 0.0, "consumo_tipico_kwh": 2.0}
    r = float(modelo.predecir(np.array([[ejemplo[v] for v in ENTRADAS]]))[0])
    r = min(E_BAT_KWH, max(0.0, r + margenes[f"Clustering con clima (R = {R})"]))
    print(f"\nEjemplo: corte de 19:00 a 23:00, sin sol, consumo típico 2.0 kWh")
    print(f"  reserva con margen = {r:.2f} kWh = {100 * r / E_BAT_KWH:.0f} % de la batería (más el SOC mínimo)")


if __name__ == "__main__":
    main()
