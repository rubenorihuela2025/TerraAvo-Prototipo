"""Pruebas de R5: corte de red sin perdidas ni duplicados.

Se usa la cola real de la Pi (SendQueue) contra el servidor real del panel:
primero con el portatil caido, despues con el portatil de vuelta.
"""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import uuid
from http.server import ThreadingHTTPServer

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "raspberry"))
sys.path.insert(0, os.path.join(RAIZ, "server"))

import dashboard_pc as dash  # noqa: E402
import terraavo_pi as pi  # noqa: E402  (necesita pyserial instalado)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def lectura(n):
    return {"fecha_hora": "2026-12-19T10:00:00", "estacion": n, "uid": f"TAG{n}",
            "humedad_suelo_pct": 40, "estado": "Normal", "motivo": "valores en rango",
            "temp_c": float("nan"), "id_lectura": uuid.uuid4().hex}


class TestCorteDeRed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        dash.DATA = self.tmp
        dash.PHOTOS = os.path.join(self.tmp, "fotos")
        dash.DB = os.path.join(self.tmp, "lecturas.json")
        dash.lecturas.clear()
        dash.load()
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}/api/lectura"
        self.db = os.path.join(self.tmp, "cola.db")
        self.srv = None

    def tearDown(self):
        self.portatil_apagado()
        shutil.rmtree(self.tmp)

    def portatil_encendido(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", self.port), dash.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def portatil_apagado(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
            self.srv = None

    def test_sin_red_no_se_pierde_y_se_envia_al_volver(self):
        q = pi.SendQueue(self.url, self.db)
        for n in (1, 2, 3):
            q.put(lectura(n))
        self.assertEqual(q.flush(), 0)          # portatil apagado: nada sale
        self.assertEqual(q.pending(), 3)        # pero nada se pierde
        self.portatil_encendido()
        self.assertEqual(q.flush(), 3)
        self.assertEqual(q.pending(), 0)
        self.assertEqual([x["estacion"] for x in dash.lecturas], [1, 2, 3])  # en orden

    def test_la_cola_sobrevive_a_reiniciar_la_pi(self):
        q = pi.SendQueue(self.url, self.db)
        q.put(lectura(1))
        q.flush()
        q2 = pi.SendQueue(self.url, self.db)     # nuevo arranque del script
        self.assertEqual(q2.pending(), 1)
        self.portatil_encendido()
        self.assertEqual(q2.flush(), 1)
        self.assertEqual(len(dash.lecturas), 1)

    def test_reenvio_no_duplica(self):
        # La Pi envia, el portatil guarda, pero la respuesta se pierde y la Pi reenvia.
        self.portatil_encendido()
        r = lectura(1)
        self.assertEqual(pi.post_json(self.url, r), "ok")
        self.assertEqual(pi.post_json(self.url, r), "ok")
        self.assertEqual(len(dash.lecturas), 1)

    def test_misma_lectura_dos_veces_en_la_cola(self):
        q = pi.SendQueue(self.url, self.db)
        r = lectura(1)
        q.put(r)
        q.put(r)
        self.assertEqual(q.pending(), 1)

    def test_hilo_en_segundo_plano(self):
        q = pi.SendQueue(self.url, self.db)
        q.start()
        q.put(lectura(1))
        time.sleep(0.5)
        self.assertEqual(q.pending(), 1)        # sin portatil, sigue pendiente
        self.portatil_encendido()
        fin = time.time() + pi.RETRY_S + 5
        while q.pending() and time.time() < fin:
            time.sleep(0.2)
        q.close()
        self.assertEqual(q.pending(), 0)
        self.assertEqual(len(dash.lecturas), 1)

    def test_rechazo_permanente_no_bloquea_la_cola(self):
        self.portatil_encendido()
        q = pi.SendQueue("http://127.0.0.1:%d/no-existe" % self.port, self.db)
        q.put(lectura(1))
        self.assertEqual(q.flush(), 1)          # 404: se descarta, queda en el CSV
        self.assertEqual(q.pending(), 0)


class TestCsv(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.orig = (pi.PHOTO_DIR, pi.LOG_CSV)
        pi.PHOTO_DIR = os.path.join(self.tmp, "fotos")
        pi.LOG_CSV = os.path.join(self.tmp, "registro.csv")

    def tearDown(self):
        pi.PHOTO_DIR, pi.LOG_CSV = self.orig
        shutil.rmtree(self.tmp)

    def test_data_lleva_id_en_csv_y_en_cola(self):
        q = pi.SendQueue("http://127.0.0.1:1/api/lectura", os.path.join(self.tmp, "c.db"))
        scout = pi.Scout(ser=None, queue=q)
        scout.on_data(["DATA", "1", "20", "800", "24.0", "50", "1.49"])
        with open(pi.LOG_CSV) as f:
            filas = [line.strip().split(",") for line in f]
        self.assertEqual(filas[0], pi.CSV_HEADER)
        self.assertEqual(filas[1][8], "Revisar")
        rows = q._sql("SELECT payload FROM pendientes", fetch=True)
        self.assertEqual(json.loads(rows[0][0])["id_lectura"], filas[1][-1])

    def test_csv_antiguo_se_aparta(self):
        os.makedirs(self.tmp, exist_ok=True)
        with open(pi.LOG_CSV, "w") as f:
            f.write("fecha_hora,estacion\n")
        pi.Scout(ser=None)
        with open(pi.LOG_CSV) as f:
            self.assertEqual(f.readline().strip().split(","), pi.CSV_HEADER)
        self.assertEqual(len([x for x in os.listdir(self.tmp) if "antiguo" in x]), 1)


if __name__ == "__main__":
    unittest.main()
