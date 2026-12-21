#!/usr/bin/env python3
"""
Gráfica de la prueba del modo ahorro.

python3 graficar_ahorro.py --nombre ahorro --limite 200
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import CIRCUITOS

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")
ap = argparse.ArgumentParser()
ap.add_argument("--nombre", default="ahorro")
ap.add_argument("--limite", type=float, help="dibuja la línea del límite")
a = ap.parse_args()

d = pd.read_csv(os.path.join(CARPETA, f"{a.nombre}.csv"), parse_dates=["hora"])
t = (d["hora"] - d["hora"].iloc[0]).dt.total_seconds() / 60
todo = sum(c["foco_w"] for c in CIRCUITOS)
fig, (e1, e2) = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True, gridspec_kw={"height_ratios": [1.6, 1]})
e1.axhline(todo, color="0.6", ls=":", lw=1.5, label="Todo prendido")
if a.limite:
    e1.axhline(a.limite, color="tab:red", ls="--", lw=1.2, label="Límite")
e1.step(t, d["total_w"], where="post", color="tab:orange", lw=2, label="Con el sistema")
e1.set_ylim(0, todo * 1.2)
e1.set_ylabel("Potencia (W)")
e1.legend(frameon=False, loc="lower right")
e1.grid(alpha=0.3)
for i, c in enumerate(CIRCUITOS):
    y = len(CIRCUITOS) - 1 - i
    on = d[f"canal_{c['canal']}"] == 1
    e2.scatter(t[on], [y] * int(on.sum()), marker="s", s=18, color="tab:green")
    e2.scatter(t[~on], [y] * int((~on).sum()), marker="s", s=18, color="0.75")
e2.set_yticks(range(len(CIRCUITOS)))
e2.set_yticklabels([c["nombre"] for c in reversed(CIRCUITOS)])
e2.set_ylim(-0.6, len(CIRCUITOS) - 0.4)
e2.set_xlabel("Minutos de prueba")
e2.grid(alpha=0.3)
fig.tight_layout()
fig.savefig(os.path.join(CARPETA, f"{a.nombre}.png"), dpi=160)
print("Figura guardada en", os.path.join(CARPETA, f"{a.nombre}.png"))
