# Protocolo serie Arduino ↔ Raspberry Pi

- Conexión: cable USB-A a USB-B, **115200 baudios**.
- Arduino → Pi: una línea de texto por mensaje, campos separados por comas.
- Pi → Arduino: una sola letra por orden. El Arduino la pasa a mayúsculas, así que acepta minúsculas y mayúsculas. Los saltos de línea se ignoran.
- Al abrir el puerto, el Arduino se reinicia. La Pi espera 2,5 s y vacía el búfer de entrada antes de empezar.

## Órdenes (Pi → Arduino)

| Letra | Qué hace | Cuándo se acepta |
|---|---|---|
| `S` | Empieza la misión | En espera o al terminar |
| `X` | Para en seco y vuelve a espera | Siempre |
| `T` | Activa o desactiva el modo prueba (motores parados, imprime sensores) | Siempre |
| `F` `B` `I` `D` | Prueba de motores 0,8 s: adelante, atrás, izquierda, derecha | Fuera de la misión |
| `1` `2` | Prueba de un solo canal del L298N (A o B), sin `INVERT` ni `SWAP_SIDES` | Fuera de la misión |
| `K` | La Pi confirma que ha hecho la foto | Durante la espera de la estación |

## Mensajes (Arduino → Pi)

| Mensaje | Significado |
|---|---|
| `EVT,RFID_VERSION,0x<v>,OK` o `...,ERROR_CABLEADO` | Versión del lector RC522 al arrancar (`0x00` o `0xFF` = no responde) |
| `EVT,READY` | Arranque terminado |
| `EVT,HELP,...` | Lista de órdenes |
| `EVT,START` | Misión iniciada |
| `EVT,STOP` | Parada por `X` |
| `EVT,OBSTACLE,<cm>` | Obstáculo detectado |
| `EVT,CLEAR` | Obstáculo retirado, sigue |
| `EVT,LOST` | Línea perdida más de 2,5 s; vuelve a espera |
| `EVT,STATION,<n>,<uid>` | Llegada a la estación `n` (chip `uid` en hexadecimal) |
| `DATA,<n>,<humedad%>,<humedad_raw>,<T>,<HR>,<DPV>` | Medidas de la estación `n`; T con 1 decimal, HR sin decimales, DPV con 2. Sin dato del DHT11, los campos valen `nan` |
| `EVT,LEAVE,<n>` | Sale de la estación `n` |
| `EVT,EXIT,<uid>` | Chip de salida leído |
| `EVT,DONE` | Misión terminada |
| `EVT,TEST_ON` / `EVT,TEST_OFF` | Modo prueba activado o desactivado |
| `TEST,L=..,C=..,R=..,DIST=..,SOIL_RAW=..,SOIL=..,T=..,RH=..` | Lectura de sensores en modo prueba (cada 0,3 s) |
| `TEST,UID,<uid>` | Chip leído en modo prueba |

## Secuencia en una estación

```
Arduino                                  Raspberry Pi
   │ para los motores                        │
   │── EVT,STATION,1,04A1B2C3 ─────────────► │ hace la foto
   │ espera 0,6 s, mide                      │
   │── DATA,1,42,728,24.5,48,1.60 ─────────► │ (en el búfer)
   │ espera la K (máx. 4 s)                  │
   │ ◄──────────────────────────────────── K │ foto hecha
   │ pausa 3 s                               │ lee DATA: decide, guarda, envía
   │── EVT,LEAVE,1 ────────────────────────► │
   │ sigue la línea                          │
```

Ejemplo de valores en el diagrama: ilustrativos, no medidos.
