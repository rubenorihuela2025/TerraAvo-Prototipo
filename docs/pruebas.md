# Protocolo de pruebas

Plantilla para los ensayos de validación funcional del E4. Rellenad los resultados al hacer cada prueba.

## Antes de empezar

- [ ] `EVT,RFID_VERSION,...,OK` al arrancar.
- [ ] `F`, `B`, `I` y `D` con las ruedas en el aire: avanza, retrocede y gira a cada lado.
- [ ] Modo prueba (`T`): `L`, `C` y `R` valen 1 sobre la cinta y 0 fuera; `DIST` baja al acercar la mano; `TEST,UID` al acercar un chip; `T` y `RH` con valores (no `nan`).
- [ ] Pilas cargadas y masa común conectada.

## R1 · Movilidad y ruta

Circuito cerrado de cinta negra con 4 chips RFID. Lanzar la misión con `s` y repetir 3 veces.

| Intento | Estaciones completadas | Colisiones | Salidas de la línea | Observaciones |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |

## R2 · Obstáculos

Poner una caja delante del coche en marcha y medir a qué distancia se para.

| Intento | Distancia de parada (cm) | ¿Contacto? | ¿Sigue al retirarla? |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |

## R3 · Identificación

Comprobar en `registro.csv` y en el panel que cada fila lleva la estación y el UID correctos.

| Estación | UID esperado | UID registrado | ¿Coincide? |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |

## R4 · Medidas

Calibración del sensor de suelo con el modo prueba (`SOIL_RAW`):

| Condición | SOIL_RAW medido |
|---|---|
| Sonda al aire / tierra seca | |
| Tierra muy húmeda | |

Cinco lecturas por condición:

| Condición | 1 | 2 | 3 | 4 | 5 | Media |
|---|---|---|---|---|---|---|
| Cajón seco (%) | | | | | | |
| Cajón húmedo (%) | | | | | | |

DPV verificado a mano (`python3 scripts/dpv.py T HR`):

| T (°C) | HR (%) | DPV del Arduino (kPa) | DPV a mano (kPa) | Diferencia |
|---|---|---|---|---|
| | | | | |

## R5 · Comunicación y control

1. Lanzar el panel y la Pi con `--server`.
2. Cortar el WiFi del portátil durante una estación y restaurarlo.
3. Comparar las filas de `registro.csv` con las del panel.

| Lecturas en CSV | Lecturas en panel | Perdidas | Duplicadas |
|---|---|---|---|
| | | | |

Parada de emergencia: con el coche en marcha, enviar `x`. Tiempo hasta parar: ____

## R6 · Anomalías

| Estación | ¿Foto? | ¿Hora? | Estado esperado | Estado obtenido |
|---|---|---|---|---|
| Cajón seco | | | Revisar | |
| Cajón húmedo | | | Normal | |
