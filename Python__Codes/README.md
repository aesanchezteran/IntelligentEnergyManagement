# Intelligent Energy Management

Proyecto integrador de Ingeniería en Electrónica y Automatización, USFQ.
Autor: Joaquín Alcívar. Tutor: Alberto Sánchez, Ph.D.

Sistema que decide cuánta batería guardar antes de un corte de luz programado y que, durante el corte, apaga circuitos por prioridad con un Shelly Pro 4PM. El modelo es un Takagi-Sugeno entrenado por clustering con predefuzzificación óptima (Passino y Yurkovich, sección 5.5.1) y usa el pronóstico de Open-Meteo. Todo corre en una Raspberry Pi 4.

También tiene un modo ahorro para casas sin batería ni paneles, que solo necesita la Raspberry y el Shelly.

## Archivos

| Archivo | Para qué sirve |
| --- | --- |
| `config.py` | Datos de la instalación: IP del Shelly, circuitos y prioridades, sector de cortes |
| `recortar_vrm.py` | Deja solo las columnas útiles del archivo que se exporta del VRM |
| `preparar_datos.py` | Pasa los datos a 15 min, simula los cortes y calcula la reserva de cada uno |
| `clustering.py` | Fuzzy c-means y mínimos cuadrados ponderados (el modelo) |
| `validar_clustering.py` | Compara mi implementación con el ejemplo del libro |
| `entrenar.py` | Escoge el número de reglas, calcula el margen y guarda `datos/modelo.json` |
| `clima.py` | Baja el pronóstico de Open-Meteo |
| `historico.py` | Baja el histórico de Open-Meteo para entrenar con ese pronóstico |
| `decidir.py` | Dice a qué % llevar la batería antes del próximo corte |
| `controlador.py` | Demostración con el tablero: reproduce un día y apaga circuitos si la batería no alcanza. Con `--oficina`, carga la batería de la red antes del corte |
| `ahorro.py` | Modo ahorro para casas sin batería ni paneles: límite de potencia y horario |
| `web.py`, `web/index.html` | Página para ver las pruebas en vivo desde el celular o la laptop |
| `shelly.py` | Leer y prender/apagar los canales del Shelly por su API local |
| `shelly_simulado.py` | Un Shelly falso para probar sin el tablero |
| `graficas.py`, `graficar_demo.py`, `graficar_ahorro.py` | Figuras |

## Instalación en la Raspberry Pi

```
sudo apt install -y python3-numpy python3-pandas python3-matplotlib
git clone https://github.com/aesanchezteran/IntelligentEnergyManagement.git
cd IntelligentEnergyManagement/Python__Codes
mkdir datos
```

La carpeta `datos/` no está en el repositorio porque tiene los datos de la instalación. Ahí van `vrm_15min.csv`, `cortes.csv` y el modelo que genera `entrenar.py`.

## Orden de uso

```
python3 recortar_vrm.py datosTodo.xlsx   # una vez, con el archivo del VRM
python3 preparar_datos.py
python3 entrenar.py
python3 clima.py --guardar
python3 decidir.py
```

Demostración en el tablero (cambiar `SHELLY_IP` en `config.py`):

```
python3 controlador.py --nombre noche
python3 controlador.py --nombre noche --sin-sistema
python3 graficar_demo.py --nombre noche
```

Modo oficina (batería que se carga de la red, sin paneles):

```
python3 controlador.py --oficina --duracion 6 --nombre oficina
python3 controlador.py --oficina --duracion 6 --nombre oficina --sin-sistema
python3 graficar_demo.py --nombre oficina
```

Modo ahorro:

```
python3 ahorro.py --limite 200 --minutos 10
python3 ahorro.py --desde 22:00 --hasta 06:00 --minutos 10
python3 graficar_ahorro.py --limite 200
```

Página web (abrir `http://IP_DE_LA_RASPBERRY:8000` en la misma red):

```
python3 web.py
```

Para probar sin tablero: `python3 shelly_simulado.py` en otra terminal y `SHELLY_IP = "127.0.0.1:8080"`.

## Circuitos de la demostración

| Canal | Circuito | Tipo |
| --- | --- | --- |
| 0 | Refrigeradora | Crítico, nunca se apaga |
| 2 | Iluminación | Esencial |
| 3 | Cargas grandes | Se apaga primero |

## Prueba del modo ahorro

Prueba en el tablero el 21 de diciembre de 2026, con tres focos que representan los circuitos y un límite de 200 W:

| | Todo prendido | Modo ahorro |
| --- | --- | --- |
| Potencia | 271 W | 165.5 W |
| Energía en la prueba | 8.83 Wh | 5.40 Wh |

El sistema apagó las cargas grandes y dejó prendidas la refrigeradora y la iluminación. Se usó 38.9 % menos energía.

También se probó el horario de ahorro: las cargas grandes se apagaron al empezar el horario y se volvieron a prender al terminar.
