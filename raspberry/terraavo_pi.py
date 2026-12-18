#!/usr/bin/env python3
"""
TerraAvo Scout - script de la Raspberry Pi.

Escucha al Arduino por USB (serie), y en cada estacion:
  1. hace una foto con la Pi Camera,
  2. avisa al Arduino con 'K' para que siga,
  3. recibe los datos de sensores, decide Normal / Revisar,
  4. guarda una fila en registro.csv y, con --server, la manda al portatil por HTTP.

Envio al portatil (R5): cada lectura se guarda primero en una cola local
(~/terraavo/cola_envio.db) y solo se borra de ella cuando el portatil confirma.
Si no hay red, se reintenta cada pocos segundos en segundo plano, sin frenar la
mision, y lo pendiente se envia tambien al volver a lanzar el script. Cada
lectura lleva un id_lectura unico, y el portatil ignora las repetidas: asi no
hay perdidas ni duplicados.

Uso:
  python3 terraavo_pi.py                      # detecta el puerto solo
  python3 terraavo_pi.py --port /dev/ttyACM0
  python3 terraavo_pi.py --server http://192.168.1.50:5000/api/lectura
  python3 terraavo_pi.py --leds               # LED verde (Normal) y rojo (Revisar) en la Pi

Teclado (escribe y pulsa Enter):  s = empezar   x = parar   t = modo prueba
                                  f b i d = mover a mano   q = salir
"""
import argparse
import base64
import csv
import glob
import json
import math
import os
import select
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime

import serial  # sudo apt install python3-serial

try:
    from gpiozero import LED  # viene con Raspberry Pi OS; solo hace falta con --leds
except ImportError:
    LED = None

# ---------------- Reglas Normal / Revisar (ajustables) ----------------
# Valores de ejemplo para la demo, no son umbrales agronomicos validados.
SOIL_MIN = 25      # % humedad de suelo por debajo: suelo seco
SOIL_MAX = 85      # % por encima: encharcado / riesgo de asfixia radicular
DPV_MAX = 2.0      # kPa por encima: estres hidrico
# ----------------------------------------------------------------------

LED_GREEN_PIN = 17   # GPIO17 = pin fisico 11
LED_RED_PIN = 27     # GPIO27 = pin fisico 13

DATA_DIR = os.path.expanduser("~/terraavo")
PHOTO_DIR = os.path.join(DATA_DIR, "fotos")
LOG_CSV = os.path.join(DATA_DIR, "registro.csv")
QUEUE_DB = os.path.join(DATA_DIR, "cola_envio.db")
CSV_HEADER = ["fecha_hora", "estacion", "uid", "humedad_suelo_pct", "suelo_raw",
              "temp_c", "hr_pct", "dpv_kpa", "estado", "motivo", "foto", "id_lectura"]
KEYS = {"s", "x", "t", "f", "b", "i", "d"}

SEND_TIMEOUT_S = 5   # espera maxima de cada envio al portatil
RETRY_S = 5          # cada cuanto se reintenta si no hay conexion


def to_float(text):
    try:
        return float(text)
    except ValueError:
        return float("nan")


def evaluate(soil_pct, dpv):
    """Devuelve (estado, motivo)."""
    reasons = []
    if soil_pct < SOIL_MIN:
        reasons.append("suelo seco")
    if soil_pct > SOIL_MAX:
        reasons.append("suelo encharcado")
    if not math.isnan(dpv) and dpv > DPV_MAX:
        reasons.append("DPV alto")
    if math.isnan(dpv):
        reasons.append("sin dato del DHT11")
    state = "Revisar" if any(r != "sin dato del DHT11" for r in reasons) else "Normal"
    return state, "; ".join(reasons) if reasons else "valores en rango"


def camera_command():
    for cmd in ("rpicam-still", "libcamera-still"):
        if shutil.which(cmd):
            return cmd
    return None


def take_photo(path):
    cmd = camera_command()
    if not cmd:
        print("  [camara] no hay rpicam-still ni libcamera-still instalado")
        return False
    try:
        r = subprocess.run([cmd, "-n", "-t", "1", "--width", "1280", "--height", "960", "-o", path],
                           capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        print("  [camara] tiempo agotado")
        return False
    if r.returncode != 0 or not os.path.exists(path):
        print("  [camara] error:", (r.stderr or "").strip()[-200:])
        return False
    return True


def find_port():
    ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    return ports[0] if ports else None


def post_json(url, payload):
    """Envia una lectura. Devuelve 'ok', 'rechazada' (el portatil no la acepta nunca)
    o 'error' (sin red o portatil apagado: hay que reintentar)."""
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=SEND_TIMEOUT_S).read()
        return "ok"
    except urllib.error.HTTPError as e:
        return "rechazada" if 400 <= e.code < 500 else "error"
    except Exception:
        return "error"


class SendQueue:
    """Cola local de envios al portatil, guardada en SQLite.

    put() guarda la lectura en disco; un hilo en segundo plano la envia y solo la
    borra cuando el portatil responde. Si no hay conexion, reintenta cada RETRY_S s.
    La cola sobrevive a un reinicio de la Pi: lo pendiente se envia al volver a lanzar.
    """

    def __init__(self, url, db_path=QUEUE_DB):
        self.url = url
        self.db_path = db_path
        self.offline = False
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = None
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self._sql("CREATE TABLE IF NOT EXISTS pendientes ("
                  "id TEXT PRIMARY KEY, creado TEXT, payload TEXT, foto TEXT)")

    def _sql(self, query, args=(), fetch=False):
        db = sqlite3.connect(self.db_path, timeout=10)
        try:
            with db:
                cur = db.execute(query, args)
                return cur.fetchall() if fetch else None
        finally:
            db.close()

    def put(self, payload, photo=""):
        """Guarda una lectura (con su id_lectura) para enviarla."""
        self._sql("INSERT OR IGNORE INTO pendientes VALUES (?, ?, ?, ?)",
                  (payload["id_lectura"], datetime.now().isoformat(timespec="seconds"),
                   json.dumps(payload), photo or ""))
        self._wake.set()

    def pending(self):
        return self._sql("SELECT COUNT(*) FROM pendientes", fetch=True)[0][0]

    def flush(self):
        """Envia las pendientes en orden; para en el primer fallo de red. Devuelve cuantas salieron."""
        sent = 0
        rows = self._sql("SELECT id, payload, foto FROM pendientes ORDER BY rowid", fetch=True)
        for rid, payload, photo in rows:
            data = json.loads(payload)
            if photo and os.path.exists(photo):
                with open(photo, "rb") as f:
                    data["foto_b64"] = base64.b64encode(f.read()).decode()
            result = post_json(self.url, data)
            if result == "error":
                if not self.offline:
                    self.offline = True
                    print(f"  [red] sin conexion con el portatil: {self.pending()} pendiente(s), "
                          f"reintento cada {RETRY_S} s")
                break
            if self.offline:
                self.offline = False
                print("  [red] conexion recuperada, enviando lo pendiente")
            self._sql("DELETE FROM pendientes WHERE id = ?", (rid,))
            sent += 1
            if result == "ok":
                print(f"  [red] enviada al portatil (estacion {data.get('estacion')})")
            else:
                print(f"  [red] el portatil rechazo la lectura {rid}; queda solo en registro.csv")
        return sent

    def _loop(self):
        while not self._stop.is_set():
            self._wake.clear()
            self.flush()
            self._wake.wait(RETRY_S if self.pending() else None)

    def start(self):
        n = self.pending()
        if n:
            print(f"  [red] {n} lectura(s) pendiente(s) de una sesion anterior: se enviaran ahora")
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def close(self, wait_s=SEND_TIMEOUT_S + 1):
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(wait_s)
        n = self.pending()
        if n:
            print(f"  [red] quedan {n} lectura(s) sin enviar; se enviaran la proxima vez que lances el script con --server")


class Leds:
    """LED verde = Normal, rojo = Revisar. Si no hay LEDs, no hace nada."""
    def __init__(self, enabled):
        self.green = self.red = None
        if enabled:
            if LED is None:
                print("[leds] falta gpiozero: sudo apt install python3-gpiozero")
            else:
                self.green, self.red = LED(LED_GREEN_PIN), LED(LED_RED_PIN)

    def show(self, state):
        if not self.green:
            return
        self.green.value = 1 if state == "Normal" else 0
        self.red.value = 1 if state == "Revisar" else 0

    def off(self):
        self.show(None)


class Scout:
    def __init__(self, ser, queue=None, leds=None):
        self.ser = ser
        self.queue = queue
        self.leds = leds or Leds(False)
        self.pending = None  # estacion actual: (n, uid, foto)
        os.makedirs(PHOTO_DIR, exist_ok=True)
        self._prepare_csv()

    def _prepare_csv(self):
        if os.path.exists(LOG_CSV):
            with open(LOG_CSV, newline="") as f:
                first = next(csv.reader(f), None)
            if first == CSV_HEADER:
                return
            # registro de una version anterior, con otras columnas: se aparta, no se mezcla
            old = LOG_CSV.replace(".csv", datetime.now().strftime("_antiguo_%Y%m%d_%H%M%S.csv"))
            os.rename(LOG_CSV, old)
            print(f"[csv] el registro anterior tenia otras columnas; se ha guardado como {old}")
        with open(LOG_CSV, "w", newline="") as f:
            csv.writer(f).writerow(CSV_HEADER)

    def send(self, char):
        self.ser.write(char.upper().encode())

    def handle_line(self, line):
        print("<-", line)
        p = line.split(",")
        if p[0] == "EVT" and len(p) >= 2 and p[1] in ("START", "STOP"):
            self.leds.off()
        if p[0] == "EVT" and len(p) >= 4 and p[1] == "STATION":
            self.on_station(int(p[2]), p[3])
        elif p[0] == "DATA" and len(p) >= 7:
            self.on_data(p)

    def on_station(self, n, uid):
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(PHOTO_DIR, f"{stamp}_estacion{n}.jpg")
        print(f"  Estacion {n} (chip {uid}): haciendo foto...")
        ok = take_photo(path)
        self.pending = (n, uid, path if ok else "")
        self.send("K")   # el Arduino espera esta K (maximo 4 s) para seguir; si la foto falla, sigue igual
        print("  foto OK, K enviada" if ok else "  foto FALLIDA, K enviada igualmente")

    def on_data(self, p):
        n = int(p[1])
        soil_pct, soil_raw = int(to_float(p[2])), int(to_float(p[3]))
        temp, rh, dpv = to_float(p[4]), to_float(p[5]), to_float(p[6])
        uid, photo = "", ""
        if self.pending and self.pending[0] == n:
            _, uid, photo = self.pending
        state, reason = evaluate(soil_pct, dpv)
        self.leds.show(state)
        reading_id = uuid.uuid4().hex   # identifica la lectura: el portatil descarta repeticiones
        row = [datetime.now().isoformat(timespec="seconds"), n, uid, soil_pct, soil_raw,
               temp, rh, dpv, state, reason, photo, reading_id]
        with open(LOG_CSV, "a", newline="") as f:
            csv.writer(f).writerow(row)
        print(f"  => Estacion {n}: {state} ({reason}) | suelo {soil_pct}% | T {temp} C | HR {rh}% | DPV {dpv} kPa")
        if self.queue:
            self.queue.put(dict(zip(CSV_HEADER, row)), photo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="puerto serie del Arduino (por defecto, se detecta)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--leds", action="store_true", help="usar LED verde/rojo en GPIO17/GPIO27")
    ap.add_argument("--server", help="URL del portatil donde enviar cada lectura (POST JSON)")
    a = ap.parse_args()

    port = a.port or find_port()
    if not port:
        sys.exit("No encuentro el Arduino. Comprueba el cable USB y mira 'ls /dev/ttyACM*'.")
    print(f"Abriendo {port} a {a.baud} baudios...")
    ser = serial.Serial(port, a.baud, timeout=0.2)
    time.sleep(2.5)            # el Arduino se reinicia al abrir el puerto
    ser.reset_input_buffer()

    queue = None
    if a.server:
        queue = SendQueue(a.server)
        queue.start()
    scout = Scout(ser, queue, Leds(a.leds))
    print("Listo. Teclado: s=empezar x=parar t=prueba f/b/i/d=mover q=salir (con Enter)")
    stdin_ok = sys.stdin.isatty()
    try:
        while True:
            raw = ser.readline()
            if raw:
                line = raw.decode(errors="replace").strip()
                if line:
                    scout.handle_line(line)
            if stdin_ok and select.select([sys.stdin], [], [], 0)[0]:
                cmd = sys.stdin.readline().strip().lower()
                if cmd == "q":
                    break
                if cmd in KEYS:
                    scout.send(cmd)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            scout.send("x")    # por seguridad, al salir se manda parada
        except Exception:
            pass
        scout.leds.off()
        ser.close()
        if queue:
            queue.close()
        print("Cerrado.")


if __name__ == "__main__":
    main()
