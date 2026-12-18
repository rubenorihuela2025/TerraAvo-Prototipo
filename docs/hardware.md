# Hardware y conexiones

## Lista de componentes

| Función | Componente | Notas |
|---|---|---|
| Control de bajo nivel | Arduino UNO R3 + sensor shield | Motores, sensores y parada ante obstáculos |
| Procesado, datos y red | Raspberry Pi 3 | Cámara, registro, LEDs y WiFi |
| Tracción | Chasis con 4 motores DC + driver L298N | Dos motores por canal del L298N |
| Obstáculos | HC-SR04 | Parada a 30 cm |
| Ruta | 3 módulos line tracker | Cinta aislante negra sobre suelo claro |
| Identificación | Lector RFID RC522 + 3 tags | Una estación por tag |
| Suelo | Sensor de humedad de suelo (salida analógica) | Calibrar con tierra seca y húmeda |
| Clima | Módulo DHT11 | T y HR para el DPV |
| Visión | Pi Camera V2 (CSI) | Conectada a la Raspberry Pi |
| Indicadores | LED verde y LED rojo con resistencia | En la Raspberry Pi |
| Alimentación | 6 pilas AA para los motores; USB de la Pi para el Arduino; power bank USB para la Pi | |

## Pines del Arduino (sensor shield)

Asignación tal como está en el sketch y cableada en el prototipo. En el sensor shield, cada señal va a la fila **S**.

| Señal | Pin | Componente |
|---|---|---|
| ENA (PWM) | 9 | L298N |
| IN1 | 8 | L298N |
| IN2 | 7 | L298N |
| IN3 | 6 | L298N |
| IN4 | 5 | L298N |
| ENB (PWM) | 3 | L298N |
| Echo | 2 | HC-SR04 |
| Trig | 4 | HC-SR04 |
| SDA (SS) | 10 | RC522 |
| MOSI / MISO / SCK | 11 / 12 / 13 | RC522 (SPI) |
| RST | A2 | RC522 |
| Salida AO | A0 | Sensor de humedad de suelo |
| Señal | A5 | DHT11 |
| Izquierdo | A1 | Line tracker |
| Central | A4 | Line tracker |
| Derecho | A3 | Line tracker |

El RC522 funciona a 3,3 V: aliméntalo desde el pin 3,3 V, no desde 5 V.

## Driver L298N

| Borne | Conexión |
|---|---|
| **VMS** | Positivo (rojo) de las 6 pilas AA |
| **GND** | Negativo (negro) de las pilas **y** un cable a un pin G del sensor shield (masa común) |
| **5V** | Vacío |
| **MOTOR A** | Los dos motores del lado **derecho** |
| **MOTOR B** | Los dos motores del lado **izquierdo** |

Jumpers: **5V-EN puesto** (el regulador del L298N alimenta su lógica), **CSA, CSB y U1-U4** como vienen de fábrica. Los jumpers de ENA y ENB se quitan, porque esos pines van al Arduino.

En cada borne de motor, los dos motores de un mismo lado tienen que empujar en el mismo sentido. Se comprueba con las órdenes `1` y `2`: con cada una, las dos ruedas de ese lado deben girar hacia delante.

Ajustes de motores en el sketch para este cableado:

```cpp
const bool INVERT_A = false;
const bool INVERT_B = false;
const bool SWAP_SIDES = true;   // el canal A es el lado derecho
```

## Raspberry Pi

| Elemento | Conexión |
|---|---|
| Arduino | USB (aparece como `/dev/ttyACM0` o `/dev/ttyUSB0`) |
| Pi Camera V2 | Conector CSI |
| LED verde (Normal) | GPIO17 (pin físico 11), con resistencia, a GND |
| LED rojo (Revisar) | GPIO27 (pin físico 13), con resistencia, a GND |

## Problemas encontrados durante el montaje

| Síntoma | Causa | Solución |
|---|---|---|
| Los motores pitan y no giran | Pilas conectadas al borne 5V del L298N | Mover el positivo de las pilas a VMS |
| Señales de control erráticas | Falta la masa común | Unir el GND del L298N con un GND del shield |
| La subida del sketch falla | El script de la Pi tiene el puerto ocupado | Cerrar `terraavo_pi.py` antes de subir |
| En cada lado, una rueda gira al revés | Un motor de cada lado con los cables invertidos | Intercambiar sus dos cables en el borne |
| Se queda atascado en las curvas | PWM demasiado bajo para arrastrar las ruedas de lado | Subir `TURN_FAST` y dejar `TURN_SLOW` en 0 o negativo |
