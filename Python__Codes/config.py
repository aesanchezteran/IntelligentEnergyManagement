"""
Datos que se cambian según la casa.
"""

# Shelly
SHELLY_IP = "192.168.0.101"  # la IP del Shelly

# Circuitos (el último se apaga primero)
CIRCUITOS = [
    {"canal": 0, "nombre": "Refrigeradora", "foco_w": 105, "critico": True, "esencial": True},
    {"canal": 2, "nombre": "Iluminación", "foco_w": 61, "critico": False, "esencial": True},
    {"canal": 3, "nombre": "Cargas grandes", "foco_w": 105, "critico": False, "esencial": False},
]

# Cortes
SECTOR = "Nueva Cumbayá"  # sector de la casa
HORAS_ANTES = 6  # horas para preparar la batería
SOC_MIN = 20  # % que no se usa

# Oficina: la batería se carga de la red
SOC_OFICINA = 20  # % al empezar
HORAS_CARGA = 3  # horas de carga antes del corte
CARGADOR_KW = 1.0  # potencia del cargador
LIMITE_RED_KW = 1.25  # máximo que da la red
