#!/usr/bin/env python3
"""
Gráfica de la prueba con y sin el sistema.

python3 graficar_demo.py --nombre demo
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import CIRCUITOS, SOC_MIN

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
ap = argparse.ArgumentParser()
ap.add_argument("--nombre", default="demo")
NOMBRE = ap.parse_args().nombre
MODOS = [("con_sistema", "Con el sistema"), ("sin_sistema", "Sin el sistema")]

fig, ejes = plt.subplots(3, 2, figsize=(11, 7), sharex="col",
                         gridspec_kw={"height_ratios": [2, 1.3, 1.5]})
for col, (modo, titulo) in enumerate(MODOS):
    d = pd.read_csv(os.path.join(CARPETA, f"{NOMBRE}_{modo}.csv"), parse_dates=["hora"])
    x = range(len(d))
    corte = d.index[d["corte"] == 1]
    for eje in ejes[:, col]:
        eje.axvspan(corte[0], corte[-1] + 1, color="0.9")
        eje.grid(alpha=0.3)
    ejes[0, col].plot(x, d["soc"], color="tab:blue", lw=2)
    ejes[0, col].axhline(SOC_MIN, color="tab:red", ls="--", lw=1)
    ejes[0, col].set_ylim(0, 100)
    ejes[0, col].set_title(titulo)
    ejes[1, col].step(x, d["focos_w"], where="post", color="tab:orange", lw=2)
    ejes[1, col].set_ylim(0, 1.15 * sum(c["foco_w"] for c in CIRCUITOS))
    for i, c in enumerate(CIRCUITOS):
        y = len(CIRCUITOS) - 1 - i  # posición del circuito
        on = d[f"canal_{c['canal']}"] == 1
        ejes[2, col].scatter([i for i in x if on[i]], [y] * int(on.sum()), marker="s", s=28, color="tab:green")
        ejes[2, col].scatter([i for i in x if not on[i]], [y] * int((~on).sum()), marker="s", s=28, color="0.75")
    ejes[2, col].set_yticks(range(len(CIRCUITOS)))
    ejes[2, col].set_yticklabels([c["nombre"] for c in reversed(CIRCUITOS)] if col == 0 else [])
    ejes[2, col].set_ylim(-0.6, len(CIRCUITOS) - 0.4)
    marcas = list(x)[::4]
    ejes[2, col].set_xticks(marcas)
    ejes[2, col].set_xticklabels([d["hora"][i].strftime("%H:%M") for i in marcas])
ejes[0, 0].set_ylabel("Batería (%)")
ejes[1, 0].set_ylabel("Focos (W)")
ejes[2, 0].set_xlabel("Hora")
ejes[2, 1].set_xlabel("Hora")
fig.tight_layout()
fig.savefig(os.path.join(CARPETA, f"{NOMBRE}.png"), dpi=160)
print("Figura guardada en", os.path.join(CARPETA, f"{NOMBRE}.png"))
