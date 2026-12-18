# Protocolo de pruebas

Plantilla para los ensayos de validación funcional del prototipo. Rellenad los resultados al hacer cada prueba.

## Antes de empezar

- [ ] `EVT,RFID_VERSION,...,OK` al arrancar.
- [ ] `F`, `B`, `I` y `D` con las ruedas en el aire: avanza, retrocede y gira a cada lado.
- [ ] Modo prueba (`T`): `L`, `C` y `R` valen 1 sobre la cinta y 0 fuera; `DIST` baja al acercar la mano; `TEST,UID` al acercar un chip; `T` y `RH` con valores (no `nan`).
- [ ] Pilas cargadas y masa común conectada.

## R1 · Movilidad y ruta

Circuito de cinta negra con 2 chips RFID (estaciones) y, si se quiere, un tercero de salida. Lanzar la misión con `s` y repetir 3 veces.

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

1. Borrar los datos del panel y lanzar la Pi con `--server`.
2. Cortar el WiFi del portátil (o cerrar `dashboard_pc.py`) antes de una estación. La Pi debe mostrar `[red] sin conexion con el portatil` y la misión debe seguir.
3. Hacer las dos estaciones sin red.
4. Restaurar el WiFi (o volver a lanzar el panel). En menos de 5 s la Pi muestra `conexion recuperada` y envía lo pendiente.
5. Comparar la columna `id_lectura` de `registro.csv` con las lecturas del panel: deben coincidir una a una.

Variante: cerrar el script de la Pi con lecturas pendientes y volver a lanzarlo; debe avisar de las pendientes y enviarlas.

| Lecturas en CSV | Lecturas en panel | Perdidas | Duplicadas |
|---|---|---|---|
| | | | |

Parada de emergencia: con el coche en marcha, enviar `x`. Tiempo hasta parar: ____

## R6 · Anomalías

| Estación | ¿Foto? | ¿Hora? | Estado esperado | Estado obtenido |
|---|---|---|---|---|
| Cajón seco | | | Revisar | |
| Cajón húmedo | | | Normal | |
