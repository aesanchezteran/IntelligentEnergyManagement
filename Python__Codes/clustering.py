"""
El modelo difuso: fuzzy c-means y mínimos cuadrados ponderados.
Libro: Passino y Yurkovich, sección 5.5.1
"""
import json

import numpy as np

EPS = 1e-12  # para no dividir para cero


def membresias(X, V, m=2.0):
    """Cuánto se parece cada dato a cada centro."""
    d2 = ((X[:, None, :] - V[None, :, :]) ** 2).sum(axis=2) + EPS
    inv = d2 ** (-1.0 / (m - 1.0))
    return inv / inv.sum(axis=1, keepdims=True)


def fcm(X, R, m=2.0, eps=1e-3, max_iter=300, semilla=0):
    """Fuzzy c-means: busca los centros."""
    # cada centro es una regla
    rng = np.random.default_rng(semilla)
    V = X[rng.choice(len(X), R, replace=False)].copy()
    for it in range(1, max_iter + 1):
        Um = membresias(X, V, m) ** m
        V_nuevo = (Um.T @ X) / Um.sum(axis=0)[:, None]
        if np.all(np.linalg.norm(V_nuevo - V, axis=1) < eps):
            return V_nuevo, it
        V = V_nuevo
    return V, max_iter


def consecuentes(X, Y, U):
    """Mínimos cuadrados: una fórmula por regla."""
    Xh = np.hstack([np.ones((len(X), 1)), X])
    A = []
    for j in range(U.shape[1]):
        # los datos más parecidos pesan más
        w = U[:, j] ** 2
        izq = Xh.T @ (Xh * w[:, None])
        der = Xh.T @ (Y * w)
        A.append(np.linalg.lstsq(izq, der, rcond=None)[0])
    return np.array(A)


def predecir(X, V, A, m=2.0):
    """Mezcla la respuesta de todas las reglas."""
    X = np.atleast_2d(X)
    U = membresias(X, V, m)
    g = A[:, 0] + X @ A[:, 1:].T  # respuesta de cada regla
    # promedio ponderado
    return (g * U).sum(axis=1)


class Modelo:
    """Modelo Takagi-Sugeno."""

    def __init__(self, variables, R=6, m=2.0):
        self.variables, self.R, self.m = list(variables), R, m

    def normalizar(self, X):
        return (X - self.xmin) / (self.xmax - self.xmin)

    def entrenar(self, X, Y, semilla=0):
        self.xmin, self.xmax = X.min(axis=0), X.max(axis=0)
        self.xmax = np.where(self.xmax > self.xmin, self.xmax, self.xmin + 1)
        # todo entre 0 y 1
        Xn = self.normalizar(X)
        self.V, self.iteraciones = fcm(Xn, self.R, self.m, semilla=semilla)
        self.A = consecuentes(Xn, Y, membresias(Xn, self.V, self.m))
        return self

    def predecir(self, X):
        Xn = np.clip(self.normalizar(np.atleast_2d(X)), 0, 1)
        return predecir(Xn, self.V, self.A, self.m)

    def guardar(self, ruta, extra=None):
        datos = {"variables": self.variables, "R": self.R, "m": self.m,
                 "xmin": self.xmin.tolist(), "xmax": self.xmax.tolist(),
                 "centros": self.V.tolist(), "consecuentes": self.A.tolist()}
        datos.update(extra or {})
        with open(ruta, "w") as f:
            json.dump(datos, f, indent=2)

    @classmethod
    def cargar(cls, ruta):
        with open(ruta) as f:
            d = json.load(f)
        mod = cls(d["variables"], d["R"], d["m"])
        mod.xmin, mod.xmax = np.array(d["xmin"]), np.array(d["xmax"])
        mod.V, mod.A = np.array(d["centros"]), np.array(d["consecuentes"])
        mod.extra = d
        return mod
