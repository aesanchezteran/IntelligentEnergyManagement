"""
Gráficas del paper.

python3 graficas.py
python3 graficas.py --idioma en
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from clustering import Modelo, membresias

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos")

# textos en español e inglés
TXT = {
    "es": {"t1": "Perfil promedio de un día (1 jul a 14 oct 2026)", "x1": "Hora del día", "y1": "Potencia promedio (kW)",
           "solar": "Producción solar", "total": "Consumo total", "esencial": "Consumo esencial (respaldado)",
           "t2": "Cuántas reglas usar", "x2": "Número de reglas (clusters)", "y2": "Error en validación, RMSE (kWh)",
           "mejor": "mejor: 14 reglas", "x3": "Regla", "y3": "Pertenencia $\\mu_j$",
           "noche": "Corte de noche, 19:00–23:00, sin sol", "manana": "Corte de mañana, 9:00–13:00, con sol",
           "t4": "Días de prueba: batería guardada sin necesidad", "y4": "Batería guardada de más (kWh)",
           "falto": "faltó en",
           "barras": ["Consumo típico\n(sin modelo)", "Clustering\nsin clima", "Clustering con\nclima (VRM)",
                      "Clustering con\nclima (Open-Meteo)"]},
    "en": {"t1": "Average daily profile (Jul 1 to Oct 14, 2026)", "x1": "Hour of the day", "y1": "Average power (kW)",
           "solar": "Solar production", "total": "Total consumption", "esencial": "Essential consumption (backed up)",
           "t2": "How many rules to use", "x2": "Number of rules (clusters)", "y2": "Validation error, RMSE (kWh)",
           "mejor": "best: 14 rules", "x3": "Rule", "y3": "Membership $\\mu_j$",
           "noche": "Night cut, 19:00–23:00, no sun", "manana": "Morning cut, 9:00–13:00, sunny",
           "t4": "Test days: battery stored without need", "y4": "Battery stored unnecessarily (kWh)",
           "falto": "short in",
           "barras": ["Typical consumption\n(no model)", "Clustering\nno weather", "Clustering with\nweather (VRM)",
                      "Clustering with\nweather (Open-Meteo)"]},
}

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e5e5e5"})


def grafica_perfil(t, T):
    # promedio de cada hora
    h = t.groupby(t.index.hour).mean()
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(h.index, h["pv_w"].clip(lower=0) / 1000, color="#e8642c", lw=2, label=T["solar"])
    ax.plot(h.index, (h["consumo_l1_w"] + h["consumo_l2_w"]) / 1000, color="#2a78d6", lw=2, label=T["total"])
    ax.plot(h.index, h["consumo_esencial_w"] / 1000, color="#1aa36f", lw=2, label=T["esencial"])
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 2))
    ax.set_ylim(0)
    ax.set_xlabel(T["x1"])
    ax.set_ylabel(T["y1"])
    ax.set_title(T["t1"], loc="left", fontsize=10)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig("perfil.png", dpi=170)


def grafica_reglas(xls, T):
    d = pd.read_excel(xls, sheet_name="Reglas", usecols="A:B")
    R, e = d.iloc[:, 0], d.iloc[:, 1]
    fig, ax = plt.subplots(figsize=(5.5, 3.5))
    ax.plot(R, e, "o-", color="#2a78d6", lw=2)
    ax.annotate(T["mejor"], (14, e.min()), xytext=(11.6, 0.62), color="#555")
    ax.set_xticks(R)
    ax.set_xlabel(T["x2"])
    ax.set_ylabel(T["y2"])
    ax.set_title(T["t2"], loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig("reglas.png", dpi=170)


def grafica_pertenencias(T):
    # dos cortes de ejemplo
    modelo = Modelo.cargar(os.path.join(CARPETA, "modelo.json"))
    cortes = [[19, 4, 0, 0.0, 2.0], [9, 4, 0, 6.0, 1.2]]
    U = [membresias(np.clip(modelo.normalizar(np.array([c])), 0, 1), modelo.V)[0] for c in cortes]
    fig, ax = plt.subplots(figsize=(6.4, 2.6), dpi=200)
    x = np.arange(1, len(U[0]) + 1)
    ax.bar(x - 0.2, U[0], 0.4, color="#14213D", label=T["noche"])
    ax.bar(x + 0.2, U[1], 0.4, color="#E8A33D", label=T["manana"])
    ax.set_xticks(x)
    ax.set_xlabel(T["x3"])
    ax.set_ylabel(T["y3"])
    ax.set_ylim(0, 0.75)
    ax.grid(axis="x")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig("pertenencias.png")


def grafica_comparacion(xls, T):
    d = pd.read_excel(xls, sheet_name="Comparacion", nrows=4)
    de_mas, falto = d["De mas (kWh)"], d["Falto (%)"]
    colores = ["#dcdcd7", "#a8c8ee", "#2f7bd8", "#1f4e8c"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    barras = ax.bar(T["barras"], de_mas, color=colores, width=0.62)
    for b, v, f in zip(barras, de_mas, falto):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.04, f"{v} kWh\n{T['falto']} {f} %", ha="center", fontsize=8)
    ax.set_ylim(0, 2.5)
    ax.set_ylabel(T["y4"], fontsize=9)
    ax.set_title(T["t4"], loc="left", fontsize=10)
    ax.grid(axis="x")
    fig.tight_layout()
    fig.savefig("comparacion.png", dpi=170)


def main():
    ap = argparse.ArgumentParser(description="Hace las graficas del paper")
    ap.add_argument("--idioma", default="es", choices=["es", "en"])
    a = ap.parse_args()
    T = TXT[a.idioma]

    t = pd.read_csv(os.path.join(CARPETA, "vrm_15min.csv"), index_col=0, parse_dates=True)
    xls = os.path.join(CARPETA, "datos_graficas.xlsx")

    grafica_perfil(t, T)
    grafica_reglas(xls, T)
    grafica_pertenencias(T)
    grafica_comparacion(xls, T)
    print("Listo: perfil.png, reglas.png, pertenencias.png y comparacion.png")


if __name__ == "__main__":
    main()
