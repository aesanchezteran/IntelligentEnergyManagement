"""
Compara mi clustering con el ejemplo del libro (págs. 275-279).

python3 validar_clustering.py
"""
import numpy as np


def membresias(X, V, m):
    """Cuánto se parece cada dato a cada centro."""
    d2 = ((X[:, None, :] - V[None, :, :]) ** 2).sum(axis=2)  # distancias al cuadrado
    U = np.zeros_like(d2)
    for i in range(X.shape[0]):
        cero = d2[i] == 0.0
        if cero.any():  # el dato cae justo en un centro
            U[i, cero] = 1.0 / cero.sum()
            continue
        razon = (d2[i][:, None] / d2[i][None, :]) ** (1.0 / (m - 1.0))
        U[i] = 1.0 / razon.sum(axis=1)
    return U


def fcm(X, V0, m=2.0, eps=1e-3, max_iter=500):
    """Fuzzy c-means: busca los centros."""
    V = V0.copy()
    for it in range(1, max_iter + 1):
        U = membresias(X, V, m)
        Um = U ** m
        V_new = (Um.T @ X) / Um.sum(axis=0)[:, None]
        if np.all(np.linalg.norm(V_new - V, axis=1) < eps):
            return V_new, membresias(X, V_new, m), it
        V = V_new
    return V, membresias(X, V, m), max_iter


def consecuentes(X, Y, U):
    """Mínimos cuadrados: una fórmula por regla."""
    Xh = np.hstack([np.ones((X.shape[0], 1)), X])
    A = []
    for j in range(U.shape[1]):
        D2 = np.diag(U[:, j] ** 2)
        A.append(np.linalg.solve(Xh.T @ D2 @ Xh, Xh.T @ D2 @ Y))
    return np.array(A)


def f(x, V, A, m=2.0):
    """Salida del modelo."""
    x = np.atleast_2d(x)
    mu = membresias(x, V, m)
    g = A[:, 0] + x @ A[:, 1:].T
    return float((g * mu).sum() / mu.sum())


def fila(nombre, libro, python, tol):
    ok = np.allclose(np.atleast_1d(libro), np.atleast_1d(python), atol=tol)
    def fmt(v):
        if np.ndim(v) == 0:
            return str(int(v)) if float(v).is_integer() else f"{float(v):.4f}"
        return np.array2string(np.round(np.asarray(v, float), 4), separator=' ')
    print(f"  {nombre:<14}{fmt(libro):<28}{fmt(python):<28}{'OK' if ok else 'REVISAR'}")


if __name__ == "__main__":
    print("Validacion: clustering con predefuzzificacion optima")
    print("Passino y Yurkovich, Fuzzy Control, seccion 5.5.1 (pags. 275-279)\n")
    X = np.array([[0, 2], [2, 4], [3, 6]], float)
    Y = np.array([1, 5, 6], float)
    V0 = np.array([[1.89, 3.76], [2.47, 4.76]])  # centros iniciales del libro

    print("Caso 1: M = 3 datos, R = 2 reglas, m = 2, eps = 0.001")
    print(f"  {'':<14}{'Libro':<28}{'Python':<28}")
    V, U, it = fcm(X, V0)
    A = consecuentes(X, Y, U)
    fila("iteraciones", 14, it, 0)
    fila("centro v1", [0.0714, 2.0725], V[0], 1e-3)
    fila("centro v2", [2.5854, 5.1707], V[1], 1e-3)
    fila("a1", [3, 2.999, -1], A[0], 2e-3)
    fila("a2", [3, 3, -1], A[1], 2e-3)
    fila("f([1, 2])", 3.9999, f([1, 2], V, A), 2e-3)
    fila("f([2.5, 5])", 5.5, f([2.5, 5], V, A), 2e-3)

    print("\nCaso 2: se agrega el dato ([4, 5], 5.5), M = 4")
    print(f"  {'':<14}{'Libro':<28}{'Python':<28}")
    X4 = np.vstack([X, [4, 5]]); Y4 = np.append(Y, 5.5)
    V4, U4, it4 = fcm(X4, V0)
    A4 = consecuentes(X4, Y4, U4)
    fila("iteraciones", 13, it4, 0)
    fila("a1", [-1.458, 0.7307, 1.2307], A4[0], 1e-3)
    fila("a2", [2.999, 0.00004, 0.5], A4[1], 1e-3)
    fila("f([1, 2])", 1.8378, f([1, 2], V4, A4), 1e-3)
