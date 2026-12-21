#!/usr/bin/env python3
"""
Modo ahorro: casa sin batería ni paneles.
Apaga circuitos si se pasa del límite de watts o en el horario de ahorro.

python3 ahorro.py --limite 200 --minutos 10
python3 ahorro.py --desde 22:00 --hasta 06:00 --minutos 10
"""
import argparse
import csv
import json
import os
import time
from datetime import datetime

import shelly
from config import CIRCUITOS

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
# se apagan en este orden
APAGABLES = [c["canal"] for c in reversed(CIRCUITOS) if not c["critico"]]
NO_ESENCIALES = [c["canal"] for c in CIRCUITOS if not c["critico"] and not c.get("esencial", False)]
NOMBRE = {c["canal"]: c["nombre"] for c in CIRCUITOS}
POT_NOMINAL = {c["canal"]: c["foco_w"] for c in CIRCUITOS}


ESTADO = os.path.join(CARPETA, "ahorro_estado.json")


def guardar_estado(e):
    """Guarda el estado para la página web."""
    tmp = ESTADO + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False)
    os.replace(tmp, ESTADO)


def en_horario(ahora, desde, hasta):
    """Dice si ya es hora de ahorrar."""
    if not desde or not hasta:
        return False
    h = ahora.strftime("%H:%M")
    return desde <= h < hasta if desde <= hasta else (h >= desde or h < hasta)


def main():
    ap = argparse.ArgumentParser(description="Modo ahorro sin batería ni paneles")
    ap.add_argument("--limite", type=float, help="potencia máxima de la casa en W")
    ap.add_argument("--desde", help="inicio del horario de ahorro, HH:MM")
    ap.add_argument("--hasta", help="fin del horario de ahorro, HH:MM")
    ap.add_argument("--minutos", type=float, default=10, help="cuánto dura la prueba")
    ap.add_argument("--cada", type=float, default=10, help="segundos entre lecturas")
    ap.add_argument("--nombre", default="ahorro")
    a = ap.parse_args()
    if a.limite is None and not (a.desde and a.hasta):
        raise SystemExit("Pon al menos --limite o --desde y --hasta")

    os.makedirs(CARPETA, exist_ok=True)
    todos = [c["canal"] for c in CIRCUITOS]
    for c in todos:
        shelly.poner(c, True)
    prendidos = set(todos)
    por_horario = set()  # apagados por horario
    energia_wh = {c: 0.0 for c in todos}  # lo que gastó
    ahorrado_wh = {c: 0.0 for c in todos}  # lo que se ahorró
    apagado_s = {c: 0.0 for c in todos}
    ultima = {c: POT_NOMINAL[c] for c in todos}  # última medida prendido
    filas = []
    historial = {"hora": [], "total_w": []}
    fin = time.time() + 60 * a.minutos

    def estado_web(activo, total, medidas, ahora):
        con = sum(energia_wh.values())
        sin = con + sum(ahorrado_wh.values())
        guardar_estado({
            "activo": activo, "nombre": a.nombre, "hora": ahora.strftime("%H:%M:%S"),
            "limite_w": a.limite, "desde": a.desde, "hasta": a.hasta,
            "en_horario": en_horario(ahora, a.desde, a.hasta),
            "total_w": round(total, 1), "sin_sistema_w": round(sum(ultima.values()), 1),
            "energia_con_wh": round(con, 2), "energia_sin_wh": round(sin, 2),
            "ahorro_pct": round(100 * (1 - con / sin), 1) if sin else 0,
            "circuitos": [{"nombre": NOMBRE[c], "prendido": c in prendidos,
                           "w": round(medidas[c]["potencia_w"], 1) if c in prendidos else 0,
                           "critico": c not in APAGABLES, "esencial": c not in NO_ESENCIALES,
                           "apagado_min": round(apagado_s[c] / 60, 1)} for c in todos],
            "historial": historial})

    # primero mido con todo prendido
    time.sleep(2)
    inicial = sum(shelly.leer(c)["potencia_w"] for c in todos)
    historial["hora"].append(datetime.now().strftime("%H:%M:%S"))
    historial["total_w"].append(round(inicial, 1))
    print(f"Con todo prendido: {inicial:.1f} W")
    print(f"Modo ahorro. Límite: {a.limite or '-'} W. Horario: {a.desde or '-'} a {a.hasta or '-'}")
    print(f"{'Hora':<10}{'Total W':>9}   Circuitos prendidos")
    while time.time() < fin:
        ahora = datetime.now()
        medidas = {c: shelly.leer(c) for c in todos}
        for c in todos:
            if medidas[c]["encendido"] and medidas[c]["potencia_w"] > 1:
                ultima[c] = medidas[c]["potencia_w"]
        total = sum(m["potencia_w"] for m in medidas.values())

        # horario de ahorro
        horario = en_horario(ahora, a.desde, a.hasta)
        for c in NO_ESENCIALES:
            if horario and c in prendidos:
                shelly.poner(c, False)
                prendidos.discard(c)
                por_horario.add(c)
                total -= medidas[c]["potencia_w"]
            elif not horario and c in por_horario:
                # terminó el horario, se prende
                por_horario.discard(c)
                if not a.limite or total + ultima[c] < 0.9 * a.limite:
                    shelly.poner(c, True)
                    prendidos.add(c)
                    total += ultima[c]

        # límite de potencia
        if a.limite:
            for c in APAGABLES:
                if total > a.limite and c in prendidos:
                    shelly.poner(c, False)
                    prendidos.discard(c)
                    total -= medidas[c]["potencia_w"]
            for c in reversed(APAGABLES):
                if c in prendidos or (horario and c in NO_ESENCIALES):
                    continue
                if total + ultima[c] < 0.9 * a.limite:
                    shelly.poner(c, True)
                    prendidos.add(c)
                    total += ultima[c]
                else:
                    break

        for c in todos:
            if c in prendidos:
                energia_wh[c] += medidas[c]["potencia_w"] * a.cada / 3600
            else:
                apagado_s[c] += a.cada
                ahorrado_wh[c] += ultima[c] * a.cada / 3600
        historial["hora"].append(ahora.strftime("%H:%M:%S"))
        historial["total_w"].append(round(total, 1))
        estado_web(True, total, medidas, ahora)
        nombres = ", ".join(NOMBRE[c] for c in todos if c in prendidos)
        print(f"{ahora:%H:%M:%S}  {total:>8.1f}   {nombres}")
        filas.append([ahora.strftime("%Y-%m-%d %H:%M:%S"), round(total, 1)]
                     + [int(c in prendidos) for c in todos]
                     + [round(medidas[c]["potencia_w"], 1) for c in todos])
        time.sleep(a.cada)

    if filas:
        estado_web(False, filas[-1][1], medidas, datetime.now())
    for c in todos:
        shelly.poner(c, True)
    with open(os.path.join(CARPETA, f"{a.nombre}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["hora", "total_w"] + [f"canal_{c}" for c in todos] + [f"w_{c}" for c in todos])
        w.writerows(filas)

    horas = len(filas) * a.cada / 3600
    sin_sistema = sum(energia_wh.values()) + sum(ahorrado_wh.values())
    con_sistema = sum(energia_wh.values())
    resumen = {"nombre": a.nombre, "limite_w": a.limite, "desde": a.desde, "hasta": a.hasta,
               "duracion_min": round(horas * 60, 1),
               "energia_con_sistema_wh": round(con_sistema, 2),
               "energia_sin_sistema_wh": round(sin_sistema, 2),
               "ahorro_pct": round(100 * (1 - con_sistema / sin_sistema), 1) if sin_sistema else 0,
               "por_circuito": {NOMBRE[c]: {"consumo_wh": round(energia_wh[c], 2),
                                            "apagado_min": round(apagado_s[c] / 60, 1)} for c in todos}}
    with open(os.path.join(CARPETA, f"{a.nombre}_resumen.json"), "w") as f:
        json.dump(resumen, f, indent=2, ensure_ascii=False)

    print(f"\nResumen ({resumen['duracion_min']} min):")
    for c in sorted(todos, key=lambda c: -energia_wh[c]):
        print(f"  {NOMBRE[c]:<16}{energia_wh[c]:>8.2f} Wh   apagado {apagado_s[c] / 60:.1f} min")
    print(f"  Con el sistema: {con_sistema:.2f} Wh. Todo prendido habría sido {sin_sistema:.2f} Wh "
          f"({resumen['ahorro_pct']} % menos).")
    print(f"Guardado en datos/{a.nombre}.csv")


if __name__ == "__main__":
    main()
