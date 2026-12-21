#!/usr/bin/env python3
"""
Dice a qué % llevar la batería antes del próximo corte.

python3 decidir.py
python3 decidir.py --corte "2026-10-19 20:00" --duracion 2
"""
import argparse
import json
import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from clustering import Modelo
from config import HORAS_ANTES, SECTOR, SOC_MIN

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]


def proximo_corte(ahora):
    """Busca el próximo corte del sector."""
    cortes = pd.read_csv(os.path.join(CARPETA, "cortes.csv"))
    cortes = cortes[cortes["sector"] == SECTOR]
    candidatos = []
    for _, c in cortes.iterrows():
        h0, h1 = int(c["inicio"][:2]), int(c["fin"][:2])
        dur = (h1 - h0) % 24 or 24
        for d in range(8):
            dia = (ahora + timedelta(days=d)).date()
            if DIAS[dia.weekday()] in c["dias"].split():
                inicio = datetime.combine(dia, datetime.min.time()) + timedelta(hours=h0)
                if inicio > ahora:
                    candidatos.append((inicio, dur))
    if not candidatos:
        raise SystemExit(f"No hay cortes para '{SECTOR}' en los próximos 7 días. Usa --corte.")
    return min(candidatos)


def solar_esperada(inicio, dur, P, PR):
    """Energía solar esperada durante el corte (kWh)."""
    ruta = os.path.join(CARPETA, "ultimo_pronostico.json")
    if not os.path.exists(ruta):
        return 0.0, "sin pronóstico guardado, se asume 0 (lo más seguro)"
    h = json.load(open(ruta))["hourly"]
    g = pd.Series(h["shortwave_radiation"], index=pd.to_datetime(h["time"])).fillna(0)
    # cada valor es el promedio de la hora anterior
    horas = [inicio + timedelta(hours=k + 1) for k in range(dur)]
    if horas[-1] > g.index.max():
        return 0.0, "el corte está fuera del pronóstico, se asume 0 (lo más seguro)"
    return float(P * PR * g.reindex(horas).fillna(0).sum() / 1000), "pronóstico de Open-Meteo"


def consumo_tipico(inicio, dur):
    """Promedio de los últimos 7 días a esa hora."""
    t = pd.read_csv(os.path.join(CARPETA, "vrm_15min.csv"), index_col=0, parse_dates=True)
    c = t["consumo_esencial_w"].clip(lower=0) / 4000
    ultimo = c.index.max().normalize()
    vals = []
    for d in range(1, 8):
        a = ultimo - timedelta(days=d) + timedelta(hours=inicio.hour)
        vals.append(c[a: a + timedelta(hours=dur) - timedelta(minutes=15)].sum())
    return float(np.mean(vals))


def main():
    ap = argparse.ArgumentParser(description="Decide la reserva para el próximo corte")
    ap.add_argument("--corte", help="inicio del corte, por ejemplo '2026-10-19 20:00'")
    ap.add_argument("--duracion", type=int, default=2, help="horas de corte")
    a = ap.parse_args()

    modelo = Modelo.cargar(os.path.join(CARPETA, "modelo.json"))
    info = modelo.extra
    ahora = datetime.now().replace(second=0, microsecond=0)
    if a.corte:
        inicio, dur = datetime.strptime(a.corte, "%Y-%m-%d %H:%M"), a.duracion
    else:
        inicio, dur = proximo_corte(ahora)

    solar, fuente = solar_esperada(inicio, dur, info["P_PICO_KW"], info["PR"])
    consumo = consumo_tipico(inicio, dur)
    x = {"hora": inicio.hour, "duracion_h": dur, "fin_de_semana": int(inicio.weekday() >= 5),
         "solar_esperada_kwh": solar, "consumo_tipico_kwh": consumo}
    reserva = float(modelo.predecir(np.array([[x[v] for v in modelo.variables]]))[0])
    # sumo el margen
    reserva = min(info["E_BAT_KWH"], max(0.0, reserva + info["margen_kwh"]))
    # paso de kWh a %
    soc = min(100.0, SOC_MIN + 100 * reserva / info["E_BAT_KWH"])
    preparar = inicio - timedelta(hours=HORAS_ANTES)

    decision = {"calculado": ahora.isoformat(), "sector": SECTOR,
                "corte_inicio": inicio.isoformat(), "duracion_h": dur,
                "entradas": {k: round(v, 3) if isinstance(v, float) else v for k, v in x.items()},
                "fuente_clima": fuente, "reserva_kwh": round(reserva, 2),
                "soc_objetivo": round(soc), "preparar_desde": preparar.isoformat()}
    with open(os.path.join(CARPETA, "decision.json"), "w") as f:
        json.dump(decision, f, indent=2, ensure_ascii=False)

    fin = inicio + timedelta(hours=dur)
    print(f"Próximo corte en {SECTOR}: {DIAS[inicio.weekday()]} {inicio:%d/%m %H:%M} a {fin:%H:%M} ({dur} h)")
    print(f"  Sol esperado durante el corte: {solar:.2f} kWh  ({fuente})")
    print(f"  Consumo típico en esa ventana: {consumo:.2f} kWh")
    print(f"  Reserva que pide el modelo:    {reserva:.2f} kWh (con margen de seguridad)")
    print(f"\nAVISO: llevar la batería al {soc:.0f} % desde las {preparar:%H:%M} del {preparar:%d/%m}.")
    print("El circuito crítico se mantiene prendido durante todo el corte.")


if __name__ == "__main__":
    main()
