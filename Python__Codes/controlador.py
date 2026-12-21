#!/usr/bin/env python3
"""
Prueba con el tablero: reproduce un día real con un corte de luz
y apaga circuitos si la batería no alcanza.

python3 controlador.py --paso 1
python3 controlador.py --paso 1 --sin-sistema
python3 controlador.py --paso 1 --oficina --nombre oficina
"""
import argparse
import csv
import json
import os
import time
from datetime import timedelta

import numpy as np
import pandas as pd

import shelly
from clustering import Modelo
from config import (CARGADOR_KW, CIRCUITOS, HORAS_CARGA, LIMITE_RED_KW, SOC_MIN,
                    SOC_OFICINA)

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
HOLGURA = 1.3  # 30 % de sobra para volver a prender

# se apagan en este orden
APAGABLES = [c["canal"] for c in reversed(CIRCUITOS) if not c["critico"]]
NO_ESENCIALES = [c["canal"] for c in reversed(CIRCUITOS) if not c.get("esencial", False)]
POT_TOTAL = sum(c["foco_w"] for c in CIRCUITOS)


def cargar_dia(dia, hora, dur, antes):
    """Consumo y sol del día, cada 15 min."""
    t = pd.read_csv(os.path.join(CARPETA, "vrm_15min.csv"), index_col=0, parse_dates=True)
    t = t.asfreq("15min").interpolate(limit=4)
    consumo = t["consumo_esencial_w"].clip(lower=0) / 4000
    inicio = pd.Timestamp(dia) + timedelta(hours=hora)
    fin = inicio + timedelta(hours=dur)
    ventana = pd.date_range(inicio - timedelta(hours=antes), fin + timedelta(hours=1),
                            freq="15min", inclusive="left")
    # promedio de los 7 días anteriores
    tipico = sum(consumo.reindex(ventana - timedelta(days=d)).to_numpy() for d in range(1, 8)) / 7
    return pd.DataFrame({
        "consumo": consumo.reindex(ventana).to_numpy(),
        "solar": (t["pv_w"].clip(lower=0) / 4000).reindex(ventana).to_numpy(),
        "tipico": tipico,
        "irr_pron": t["irradiancia_pronostico_vrm"].reindex(ventana).fillna(0).to_numpy(),
    }, index=ventana).fillna(0), inicio, fin


def reserva_del_modelo(modelo, d, inicio, fin, dur):
    """Pregunta al modelo cuánta batería guardar."""
    info = modelo.extra
    c = d[(d.index >= inicio) & (d.index < fin)]
    solar_esp = float((info["P_PICO_KW"] * info["PR"] * c["irr_pron"] / 1000 / 4).sum())
    x = {"hora": inicio.hour, "duracion_h": dur, "fin_de_semana": int(inicio.weekday() >= 5),
         "solar_esperada_kwh": solar_esp, "consumo_tipico_kwh": float(c["tipico"].sum())}
    r = float(modelo.predecir(np.array([[x[v] for v in modelo.variables]]))[0])
    r = min(info["E_BAT_KWH"], max(0.0, r + info["margen_kwh"]))
    return r, min(100.0, SOC_MIN + 100 * r / info["E_BAT_KWH"]), x


def fraccion(prendidos):
    """Parte de la casa que sigue prendida."""
    return sum(c["foco_w"] for c in CIRCUITOS if c["canal"] in prendidos) / POT_TOTAL


def carga_kw(consumo_kw):
    """Potencia que queda para cargar la batería."""
    return min(CARGADOR_KW, max(0.0, LIMITE_RED_KW - consumo_kw))


def guardar_estado(estado):
    """Guarda el estado para la página web."""
    tmp = os.path.join(CARPETA, "estado.tmp")
    with open(tmp, "w") as f:
        json.dump(estado, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(CARPETA, "estado.json"))


def main():
    ap = argparse.ArgumentParser(description="Demostración con los focos")
    ap.add_argument("--dia", default="2026-10-05")
    ap.add_argument("--corte", type=int, default=19, help="hora de inicio del corte")
    ap.add_argument("--duracion", type=int, default=4, help="horas de corte")
    ap.add_argument("--paso", type=float, default=2.0, help="segundos por cada 15 minutos")
    ap.add_argument("--sin-sistema", action="store_true")
    ap.add_argument("--soc-sin", type=float, default=35.0)
    ap.add_argument("--oficina", action="store_true", help="batería cargada de la red, sin paneles")
    ap.add_argument("--nombre", default="demo", help="nombre de la prueba para los archivos")
    a = ap.parse_args()

    lugar = "oficina" if a.oficina else "casa"
    modo = "sin_sistema" if a.sin_sistema else "con_sistema"
    modelo = Modelo.cargar(os.path.join(CARPETA, "modelo.json"))
    e_bat = modelo.extra["E_BAT_KWH"]
    d, inicio, fin = cargar_dia(a.dia, a.corte, a.duracion, HORAS_CARGA if a.oficina else 2)
    if a.oficina:  # sin paneles
        d["solar"] = 0.0
        d["irr_pron"] = 0.0
    reserva, soc_obj, entradas = reserva_del_modelo(modelo, d, inicio, fin, a.duracion)
    objetivo = soc_obj / 100 * e_bat  # kWh que debe tener

    if a.oficina:
        soc_ini = SOC_OFICINA
    else:
        soc_ini = a.soc_sin if a.sin_sistema else soc_obj

    print(f"Prueba '{a.nombre}' ({lugar}, {modo.replace('_', ' ')})")
    print(f"Día {a.dia}, corte de {inicio:%H:%M} a {fin:%H:%M} ({a.duracion} h)")
    print(f"Sol esperado en el corte: {entradas['solar_esperada_kwh']:.2f} kWh   "
          f"Consumo típico: {entradas['consumo_tipico_kwh']:.2f} kWh")
    print(f"El modelo pide {reserva:.2f} kWh de reserva: batería al {soc_obj:.0f} %")
    if a.oficina:
        print(f"La batería empieza en {soc_ini:.0f} % y se carga de la red antes del corte")
    else:
        print(f"La batería llega al corte con {soc_ini:.0f} %")
    print(f"\n{'Hora':<7}{'Estado':<10}{'SOC %':>6}{'Focos W':>9}   Circuitos prendidos")

    todos = [c["canal"] for c in CIRCUITOS]
    for c in todos:
        shelly.poner(c, True)
    prendidos = set(todos)
    energia = soc_ini / 100 * e_bat  # kWh en la batería
    minimo = SOC_MIN / 100 * e_bat  # kWh que no se usan
    filas, apagados_min = [], {c: 0 for c in todos}
    historial = {"hora": [], "soc": [], "focos_w": [], "corte": []}
    base = {"nombre": a.nombre, "lugar": lugar, "modo": modo, "dia": a.dia,
            "corte_inicio": f"{inicio:%H:%M}", "corte_fin": f"{fin:%H:%M}",
            "duracion_h": a.duracion, "reserva_kwh": round(reserva, 2),
            "soc_objetivo": round(soc_obj), "soc_inicial": round(soc_ini),
            "sol_esperado_kwh": round(entradas["solar_esperada_kwh"], 2),
            "consumo_tipico_kwh": round(entradas["consumo_tipico_kwh"], 2),
            "soc_min": SOC_MIN}

    for hora, f in d.iterrows():
        en_corte = inicio <= hora < fin
        antes = hora < inicio
        mensaje = ""

        if en_corte:
            # lo que falta del corte
            resto = d[(d.index >= hora) & (d.index < fin)]
            sol_esp = modelo.extra["P_PICO_KW"] * modelo.extra["PR"] * resto["irr_pron"] / 1000 / 4

            def hace_falta(grupo):
                return float(np.clip(np.cumsum(resto["tipico"] * fraccion(grupo) - sol_esp), 0, None).max())

            disponible = energia - minimo
            for canal in APAGABLES:  # apaga si no alcanza
                if canal in prendidos and disponible < hace_falta(prendidos):
                    shelly.poner(canal, False)
                    prendidos.discard(canal)
            for canal in reversed(APAGABLES):  # prende si sobra
                if canal in prendidos:
                    continue
                if disponible > HOLGURA * hace_falta(prendidos | {canal}):
                    shelly.poner(canal, True)
                    prendidos.add(canal)
                else:
                    break
            apagados = [c["nombre"] for c in CIRCUITOS if c["canal"] not in prendidos]
            mensaje = ("Corte: la batería alcanza para todo" if not apagados else
                       "Corte: se apagó " + ", ".join(apagados) + " para que la batería alcance")

        elif antes and a.oficina:
            # oficina: ver si alcanza a cargar
            futuro = d[(d.index >= hora) & (d.index < inicio)]
            if not a.sin_sistema:
                def cargaria(grupo):
                    return sum(carga_kw(4 * c * fraccion(grupo)) for c in futuro["consumo"]) / 4
                falta = objetivo - energia
                for canal in NO_ESENCIALES:  # apaga si no llega
                    if canal in prendidos and cargaria(prendidos) < falta:
                        shelly.poner(canal, False)
                        prendidos.discard(canal)
                for canal in reversed(NO_ESENCIALES):  # prende si ya llega
                    if canal not in prendidos and cargaria(prendidos | {canal}) >= falta:
                        shelly.poner(canal, True)
                        prendidos.add(canal)
            apagados = [c["nombre"] for c in CIRCUITOS if c["canal"] not in prendidos]
            mensaje = ("Cargando la batería con la red" + (
                       "; se apagó " + ", ".join(apagados) + " para cargar más rápido" if apagados else ""))

        else:
            if len(prendidos) < len(todos):  # volvió la luz
                for c in todos:
                    shelly.poner(c, True)
                prendidos = set(todos)
            mensaje = "Antes del corte, con la red" if antes else "Volvió la luz: todo prendido"

        medidas = [shelly.leer(c) for c in todos]  # lo que mide el Shelly
        focos_w = sum(m["potencia_w"] for m in medidas)
        if en_corte:
            energia += f["solar"] - f["consumo"] * focos_w / POT_TOTAL
            for c in todos:
                if c not in prendidos:
                    apagados_min[c] += 15
        elif antes and a.oficina:
            energia += carga_kw(4 * f["consumo"] * focos_w / POT_TOTAL) / 4
        energia = min(e_bat, max(0.0, energia))
        soc = 100 * energia / e_bat

        estado = "CORTE" if en_corte else ("cargando" if antes and a.oficina else "con red")
        nombres = ", ".join(c["nombre"] for c in CIRCUITOS if c["canal"] in prendidos)
        print(f"{hora:%H:%M}  {estado:<10}{soc:>6.1f}{focos_w:>9.1f}   {nombres}")
        filas.append([hora.strftime("%Y-%m-%d %H:%M"), int(en_corte), round(soc, 1), round(focos_w, 1)]
                     + [int(c in prendidos) for c in todos])

        for k, v in zip(historial, [f"{hora:%H:%M}", round(soc, 1), round(focos_w, 1), int(en_corte)]):
            historial[k].append(v)
        guardar_estado(dict(base, activo=True, hora=f"{hora:%H:%M}", estado=estado,
                            soc=round(soc, 1), mensaje=mensaje, historial=historial,
                            circuitos=[{"nombre": c["nombre"], "canal": c["canal"],
                                        "critico": c["critico"], "esencial": c.get("esencial", False),
                                        "prendido": c["canal"] in prendidos,
                                        "w": round(m["potencia_w"], 1), "v": round(m["voltaje_v"], 1)}
                                       for c, m in zip(CIRCUITOS, medidas)]))
        time.sleep(a.paso)

    for c in todos:
        shelly.poner(c, True)
    ruta = os.path.join(CARPETA, f"{a.nombre}_{modo}.csv")
    with open(ruta, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hora", "corte", "soc", "focos_w"] + [f"canal_{c}" for c in todos])
        w.writerows(filas)

    soc_corte = [r[2] for r in filas if r[1] == 1]
    soc_llega = filas[[r[1] for r in filas].index(1) - 1][2]
    resumen = dict(base, soc_al_empezar_corte=soc_llega, soc_final=soc_corte[-1],
                   apagados_min={c["nombre"]: apagados_min[c["canal"]] for c in CIRCUITOS})
    with open(os.path.join(CARPETA, f"resumen_{a.nombre}_{modo}.json"), "w") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)
    guardar_estado(dict(base, activo=False, hora=filas[-1][0][-5:], estado="terminado",
                        soc=soc_corte[-1], mensaje="Prueba terminada", historial=historial,
                        circuitos=[]))

    print(f"\nResumen ({lugar}, {modo.replace('_', ' ')}):")
    print(f"  Batería al empezar el corte: {soc_llega} %")
    for c in CIRCUITOS:
        m = apagados_min[c["canal"]]
        print(f"  {c['nombre']:<16}{'siempre prendido' if m == 0 else f'apagado {m} min'}")
    print(f"  Batería al final del corte: {soc_corte[-1]} %")
    print(f"Guardado en {ruta}")


if __name__ == "__main__":
    main()
