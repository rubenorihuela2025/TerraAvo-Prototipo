#!/usr/bin/env python3
"""
Envia lecturas de prueba al panel del portatil, sin coche ni Raspberry Pi.
Sirve para ensayar el panel y la presentacion. Las lecturas son inventadas
y llevan el motivo marcado como simulado.

  python3 server/dashboard_pc.py                                   # en otra terminal
  python3 scripts/simular_lecturas.py --server http://localhost:5000/api/lectura
"""
import argparse
import json
import sys
import time
import urllib.request
import uuid
from datetime import datetime

# Las mismas reglas que la Pi. Se copian aqui para no depender de pyserial.
SOIL_MIN, SOIL_MAX, DPV_MAX = 25, 85, 2.0

EJEMPLOS = [  # (estacion, humedad %, T, HR, DPV)
    (1, 42, 22.0, 55.0, 1.19),
    (2, 18, 27.5, 40.0, 2.21),
    (3, 90, 19.0, 80.0, 0.44),
    (4, 55, 23.0, None, None),
]


def evaluar(soil, dpv):
    motivos = []
    if soil < SOIL_MIN:
        motivos.append("suelo seco")
    if soil > SOIL_MAX:
        motivos.append("suelo encharcado")
    if dpv is not None and dpv > DPV_MAX:
        motivos.append("DPV alto")
    if dpv is None:
        motivos.append("sin dato del DHT11")
    estado = "Revisar" if any(m != "sin dato del DHT11" for m in motivos) else "Normal"
    return estado, "; ".join(motivos) if motivos else "valores en rango"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="http://localhost:5000/api/lectura")
    ap.add_argument("--pausa", type=float, default=1.0, help="segundos entre lecturas")
    a = ap.parse_args()
    for n, soil, t, rh, dpv in EJEMPLOS:
        estado, motivo = evaluar(soil, dpv)
        lectura = {
            "fecha_hora": datetime.now().isoformat(timespec="seconds"),
            "estacion": n, "uid": f"SIM{n:02d}",
            "humedad_suelo_pct": soil, "suelo_raw": None,
            "temp_c": t, "hr_pct": rh, "dpv_kpa": dpv,
            "estado": estado, "motivo": motivo + " (simulado)",
            "id_lectura": uuid.uuid4().hex,
        }
        req = urllib.request.Request(a.server, data=json.dumps(lectura).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5).read()
            print(f"estacion {n}: {estado} ({motivo})")
        except Exception as e:
            sys.exit(f"No se pudo enviar a {a.server}: {e}")
        time.sleep(a.pausa)


if __name__ == "__main__":
    main()
