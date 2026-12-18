# Arquitectura

El prototipo reparte el trabajo en tres programas, uno por equipo:

| Equipo | Programa | Lenguaje | Qué hace |
|---|---|---|---|
| Arduino UNO + sensor shield | `firmware/TerraAvo/TerraAvo.ino` | C++ (Arduino) | Motores, seguimiento de línea, obstáculos, RFID, humedad de suelo, DHT11 y cálculo del DPV |
| Raspberry Pi 3 | `raspberry/terraavo_pi.py` | Python 3 | Foto con la Pi Camera, regla Normal/Revisar, registro CSV, LEDs y envío al portátil |
| Portátil | `server/dashboard_pc.py` | Python 3 (biblioteca estándar) | Servidor HTTP que guarda lecturas y fotos y sirve el panel web |

```
┌──────────────────┐   USB serie 115200    ┌──────────────────┐   WiFi · HTTP POST   ┌──────────────────┐
│   Arduino UNO    │ ── EVT / DATA ──────► │  Raspberry Pi 3  │ ── JSON + foto ────► │     Portátil     │
│   TerraAvo.ino   │ ◄── S, X, T, K… ───── │  terraavo_pi.py  │                      │ dashboard_pc.py  │
└──────────────────┘                       └──────────────────┘                      └──────────────────┘
  L298N + 4 motores                          Pi Camera V2 (CSI)                        navegador →
  3 line trackers, HC-SR04                   LED verde GPIO17                          http://localhost:5000
  RC522, humedad de suelo, DHT11             LED rojo GPIO27
```

## Arduino: máquina de estados

En cada vuelta de `loop()` el Arduino atiende primero las órdenes del puerto serie y después actúa según su estado:

| Estado | Qué hace | Pasa a… |
|---|---|---|
| `WAIT_START` (espera) | Motores parados | `RUN` al recibir `S` |
| `RUN` (en marcha) | Sigue la línea y lee chips RFID | `AVOID` si hay algo a 30 cm o menos (dos lecturas seguidas); `WAIT_START` con `X` o si pierde la línea 2,5 s; `DONE` tras la última estación o el chip de salida |
| `AVOID` (obstáculo) | Parado | `RUN` cuando lleva 0,8 s despejado |
| `DONE` (fin) | Parado | `RUN` al recibir `S` |

El modo prueba (`T`) se activa y desactiva desde cualquier estado: para los motores e imprime todos los sensores cada 0,3 s.

### Seguimiento de línea

| Sensores sobre la cinta | Acción |
|---|---|
| Solo el central | Recto a `BASE_SPEED` |
| Izquierdo (no derecho) | Gira a la izquierda (`TURN_SLOW` / `TURN_FAST`) |
| Derecho (no izquierdo) | Gira a la derecha |
| Izquierdo y derecho | Recto (cruce o cinta ancha) |
| Ninguno | Gira hacia el último lado visto a `SEARCH_SPEED`; a los 2,5 s se para y envía `EVT,LOST` |

### Estación

1. Para los motores, envía `EVT,STATION,<n>,<uid>` y espera 0,6 s a que el coche se asiente.
2. Mide la humedad de suelo (media de 8 lecturas) y el DHT11 (hasta 3 intentos), calcula el DPV y envía `DATA,...`.
3. Espera la `K` de la Pi (máximo 4 s).
4. Se queda parado 3 s más (`STATION_PAUSE_MS`).
5. Si era la última estación (`N_STATIONS`), termina; si no, avanza 0,3 s para salir del chip y sigue la línea.

## Raspberry Pi

`terraavo_pi.py` lee el puerto serie y el teclado en un bucle:

- `EVT,STATION`: hace la foto con `rpicam-still` (o `libcamera-still`) y envía `K`. Si la foto falla, envía `K` igualmente para que la misión no se quede bloqueada.
- `DATA`: aplica la regla Normal/Revisar, enciende el LED que toque, da a la lectura un `id_lectura` único, añade una fila a `~/terraavo/registro.csv` y, con `--server`, la mete en la cola de envío.
- `EVT,START` / `EVT,STOP`: apaga los LEDs.
- Una tecla del teclado: la reenvía al Arduino. Al salir con `q` o Ctrl+C envía `X` por seguridad.

### Cola de envío (R5)

```
on_data ──► registro.csv
        └─► cola_envio.db (SQLite) ──hilo de envío──► POST /api/lectura ──► portátil
                 ▲                         │
                 └── sigue pendiente ◄─────┘ sin red: reintenta cada 5 s
```

- Cada lectura se guarda en `~/terraavo/cola_envio.db` **antes** de intentar enviarla, y solo se borra cuando el portátil responde.
- El envío va en un hilo aparte, con un tiempo máximo de 5 s por intento, así que un corte de red no frena la lectura del puerto serie ni la foto de la siguiente estación.
- Sin conexión, el hilo reintenta cada 5 s y envía lo pendiente en orden en cuanto vuelve la red. La foto se lee del disco en el momento de enviarla.
- La cola está en disco: si se cierra el script o se reinicia la Pi, lo pendiente se envía al volver a lanzarlo con `--server`.
- Si el portátil rechaza una lectura para siempre (respuesta 4xx), se descarta de la cola para no bloquear las demás; sigue en `registro.csv`.
- **Sin duplicados:** si el portátil guarda una lectura pero su respuesta se pierde, la Pi la reenvía; el portátil reconoce el `id_lectura` y no la guarda dos veces.

### Regla Normal / Revisar

| Condición | Estado | Motivo |
|---|---|---|
| Humedad de suelo < 25 % | Revisar | suelo seco |
| Humedad de suelo > 85 % | Revisar | suelo encharcado |
| DPV > 2,0 kPa | Revisar | DPV alto |
| DPV sin dato | No cambia el estado | sin dato del DHT11 |
| Ninguna de las anteriores | Normal | valores en rango |

Los umbrales están al principio de `terraavo_pi.py`. Son valores de ejemplo para la demo, no umbrales agronómicos validados.

### DPV

`DPV = es · (1 − HR/100)`, con `es = 0,6108 · exp(17,27·T / (T + 237,3))` en kPa y T en °C. Lo calcula el Arduino; `scripts/dpv.py` sirve para comprobarlo a mano.

## Portátil

`dashboard_pc.py` es un servidor HTTP sin dependencias externas:

| Ruta | Método | Qué hace |
|---|---|---|
| `/` | GET | Panel web |
| `/api/lectura` | POST | Recibe una lectura JSON (máximo 12 MB); guarda la foto en `datos_dashboard/fotos/` y la lectura en `datos_dashboard/lecturas.json`. Si el `id_lectura` ya existe, responde que está todo bien pero no la guarda otra vez |
| `/api/lecturas` | GET | Devuelve todas las lecturas |
| `/fotos/<nombre>.jpg` | GET | Sirve una foto |
| `/api/borrar` | POST | Borra lecturas y fotos (botón «Borrar datos») |

El panel pide `/api/lecturas` cada 2 s y muestra el número de lecturas Normal y Revisar, la última lectura de cada estación con su foto y el historial completo.
