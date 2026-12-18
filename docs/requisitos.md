# Requisitos R1-R6 y estado del prototipo

Requisitos de la solución (E2) que debe demostrar el prototipo, y qué parte cubre el código actual. Los umbrales son iniciales y están por validar en los ensayos ([pruebas.md](pruebas.md)).

| Req. | Qué valida | Criterio de aceptación | Estado en el código |
|---|---|---|---|
| R1 | Movilidad y ruta | Recorrido de 2 estaciones sin colisión en circuito controlado (el equipo lo redujo de las 4 iniciales) | Implementado: seguimiento de línea y `N_STATIONS = 2`; el tercer chip, opcional, marca la salida |
| R2 | Obstáculos | Parada antes del contacto (umbral inicial 0,30 m) | Implementado: `STOP_CM = 30`, con dos lecturas seguidas; sigue tras 0,8 s despejado |
| R3 | Identificación | Cada medida asociada a una estación por RFID, no por GPS | Implementado: cada chip nuevo es una estación; su número y UID viajan con la medida y la foto |
| R4 | Medidas | 5 lecturas por condición de humedad; DPV verificado a mano | Medida de suelo, DHT11 y DPV implementados. **Pendiente:** calibrar `SOIL_RAW_DRY` y `SOIL_RAW_WET` con los cajones seco y húmedo; `scripts/dpv.py` sirve para la verificación a mano |
| R5 | Comunicación y control | 0 pérdidas y sin duplicados tras cortar y restaurar el WiFi; parada de emergencia sin depender de la Pi | Envío implementado: cada lectura entra en una cola local en la Pi y solo sale de ella cuando el portátil la confirma; sin red, se reintenta cada 5 s sin frenar la misión, y la cola sobrevive a un reinicio. Cada lectura lleva un `id_lectura` único y el portátil ignora las repetidas. Cubierto por `tests/test_cola.py`. Parada: la de obstáculos la decide el Arduino solo, sin esperar a la Pi, para reaccionar en el momento; la orden `X` es el control remoto del operador y llega a través de la Pi (decisión de diseño) |
| R6 | Anomalías | Foto y hora asociadas a su estación; clasificación básica normal/revisar | Implementado con reglas sobre suelo y DPV. La foto se guarda, pero no se clasifica la imagen |

## Sensor sin dato

Si el DHT11 no responde, el Arduino envía `nan`. La Pi lo anota como «sin dato del DHT11», sin cambiar el estado, y el panel lo muestra como «-», nunca como 0.

## Fuera del alcance del aula

Orugas en ladera, EC real en movimiento, LiDAR y 4G en finca, autonomía y sellado en campo.
