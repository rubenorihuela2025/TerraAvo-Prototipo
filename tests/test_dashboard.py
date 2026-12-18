"""Pruebas del servidor del panel: recibe, guarda y devuelve lecturas."""
import base64
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))

import dashboard_pc as dash  # noqa: E402


class TestDashboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        dash.DATA = self.tmp
        dash.PHOTOS = os.path.join(self.tmp, "fotos")
        dash.DB = os.path.join(self.tmp, "lecturas.json")
        dash.lecturas.clear()
        dash.load()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), dash.Handler)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        shutil.rmtree(self.tmp)

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(req, timeout=5).status
        except urllib.error.HTTPError as e:
            return e.code

    def get_json(self, path):
        return json.loads(urllib.request.urlopen(self.url + path, timeout=5).read())

    def test_guarda_lectura_con_foto(self):
        foto = base64.b64encode(b"\xff\xd8 foto de prueba").decode()
        lectura = {"estacion": 1, "estado": "Normal", "motivo": "valores en rango",
                   "humedad_suelo_pct": 50, "foto": "/home/pi/x.jpg", "foto_b64": foto}
        self.assertEqual(self.post("/api/lectura", json.dumps(lectura).encode()), 200)
        L = self.get_json("/api/lecturas")
        self.assertEqual(len(L), 1)
        self.assertEqual(L[0]["id"], 1)
        self.assertNotIn("foto", L[0])          # la ruta de la Pi no se guarda
        self.assertTrue(L[0]["foto_url"].startswith("/fotos/"))
        self.assertTrue(os.path.exists(os.path.join(dash.PHOTOS, os.path.basename(L[0]["foto_url"]))))

    def test_nan_se_guarda_como_null(self):
        # json.dumps de Python escribe NaN, como hace la Pi cuando falta el DHT11
        lectura = {"estacion": 2, "estado": "Normal", "temp_c": float("nan"), "dpv_kpa": float("nan")}
        self.assertEqual(self.post("/api/lectura", json.dumps(lectura).encode()), 200)
        L = self.get_json("/api/lecturas")
        self.assertIsNone(L[0]["temp_c"])
        self.assertIsNone(L[0]["dpv_kpa"])

    def test_rechaza_json_invalido(self):
        self.assertEqual(self.post("/api/lectura", b"esto no es json"), 400)
        self.assertEqual(self.post("/api/lectura", b"[1, 2]"), 400)
        self.assertEqual(self.get_json("/api/lecturas"), [])

    def test_borrar(self):
        self.post("/api/lectura", json.dumps({"estacion": 1}).encode())
        self.assertEqual(self.post("/api/borrar", b""), 200)
        self.assertEqual(self.get_json("/api/lecturas"), [])

    def test_ids_consecutivos_y_persistencia(self):
        for n in (1, 2, 3):
            self.post("/api/lectura", json.dumps({"estacion": n}).encode())
        with open(dash.DB, encoding="utf-8") as f:
            guardadas = json.load(f)
        self.assertEqual([x["id"] for x in guardadas], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
