# TerraAvo Scout · Prototipo

Prototipo de aula de **TerraAvo Scout**, un robot terrestre autónomo que patrulla fincas de aguacate, mide en puntos concretos y señala dónde conviene revisar primero. Proyecto de **Proyectos II** (MUIT · ETSIIT · Universidad de Granada, curso 2026-27), entregable E4.

> *Inspección inteligente, decisiones precisas.*

El prototipo reproduce la misión del robot real con el kit de coche inteligente: sigue una cinta negra, se para ante obstáculos, se detiene en cada estación marcada con un chip RFID, mide el suelo y el ambiente, hace una foto y muestra el resultado en un panel con avisos **Normal / Revisar**.

Es una **validación funcional en aula**: no sustituye a un prototipo validado en exterior (orugas en ladera, EC real, LiDAR, 4G y autonomía en campo quedan fuera).

## Cómo funciona

```
 Arduino UNO  ──USB serie (115200)──►  Raspberry Pi 3  ──WiFi · HTTP POST──►  Portátil
 TerraAvo.ino  ◄── órdenes S X K ───   terraavo_pi.py                         dashboard_pc.py
 motores, línea,                       foto, Normal/Revisar,                  panel web en
 obstáculos, RFID,                     registro.csv, LEDs                     localhost:5000
 suelo, DHT11, DPV
```

1. El **Arduino** sigue la línea con 3 sensores, para si el HC-SR04 ve algo a 30 cm o menos y lee los chips RFID del suelo.
2. En cada chip se para, mide humedad de suelo, temperatura y humedad del aire, calcula el DPV y avisa a la Pi.
3. La **Raspberry Pi** hace la foto, responde con `K` para que el coche siga, decide Normal o Revisar, guarda la lectura en `registro.csv` y la envía al portátil. Si no hay red, la guarda en una cola local y la reenvía al volver la conexión, sin pérdidas ni duplicados.
4. El **portátil** guarda las lecturas y las fotos y las muestra en un panel que se actualiza cada 2 s.

Más detalle en [docs/arquitectura.md](docs/arquitectura.md) y [docs/protocolo-serie.md](docs/protocolo-serie.md).

## Estructura

```
TerraAvo-Prototipo/
├── firmware/TerraAvo/TerraAvo.ino   sketch del Arduino UNO
├── raspberry/terraavo_pi.py          script de la Raspberry Pi
├── raspberry/requirements.txt
├── server/dashboard_pc.py            panel en el portátil (solo biblioteca estándar)
├── scripts/dpv.py                    calcula el DPV a mano para comprobar el del Arduino
├── scripts/simular_lecturas.py       envía lecturas de prueba al panel, sin hardware
├── tests/                            pruebas automáticas: reglas, panel y corte de red
└── docs/                             arquitectura, hardware, protocolo, requisitos y pruebas
```

## Puesta en marcha

### 1. Arduino

1. En el Arduino IDE, instala las bibliotecas **MFRC522** (GithubCommunity), **DHT sensor library** (Adafruit) y **Adafruit Unified Sensor**.
2. Abre `firmware/TerraAvo/TerraAvo.ino` y súbelo al Arduino UNO. **Cierra antes el script de la Pi**, porque si tiene el puerto abierto la subida falla.
3. Comprueba en el Monitor Serie (115200 baudios) que aparecen `EVT,RFID_VERSION,...,OK` y `EVT,READY`.
4. Con las ruedas en el aire, prueba `F`, `B`, `I` y `D`, y con `T` revisa los sensores. Los ajustes están en la sección `AJUSTES` del sketch.

### 2. Raspberry Pi

```bash
sudo apt install python3-serial python3-gpiozero
python3 raspberry/terraavo_pi.py                                   # detecta el puerto solo
python3 raspberry/terraavo_pi.py --server http://IP_DEL_PORTATIL:5000/api/lectura --leds
```

Teclado (letra + Enter): `s` empezar, `x` parar, `t` modo prueba, `f b i d` mover a mano, `q` salir. Los datos se guardan en `~/terraavo/registro.csv`, las fotos en `~/terraavo/fotos/` y lo pendiente de enviar en `~/terraavo/cola_envio.db`.

### 3. Portátil

```bash
python3 server/dashboard_pc.py          # abre http://localhost:5000
```

Al arrancar muestra la orden exacta que hay que lanzar en la Pi con la IP del portátil. Para probar el panel sin el coche:

```bash
python3 scripts/simular_lecturas.py --server http://localhost:5000/api/lectura
```

### Pruebas automáticas

```bash
pip install -r raspberry/requirements.txt
python3 -m unittest discover -s tests -v
```

## Documentación

- [Arquitectura](docs/arquitectura.md)
- [Hardware y conexiones](docs/hardware.md)
- [Protocolo serie Arduino ↔ Pi](docs/protocolo-serie.md)
- [Requisitos R1-R6 y estado](docs/requisitos.md)
- [Protocolo de pruebas](docs/pruebas.md)

## Equipo

Ayman Karroud Abdeselam · Nadir Mohamed Tanjaba · Rubén Orihuela Romero · Sofía Adoración Morea Martín · Silvia Arechúa Batalla

Profesorado: Juan José Ramos Muñoz, Manuel Marcelino Titos Luzón, Carlos Navarro Moral.

## Licencia

[MIT](LICENSE)
