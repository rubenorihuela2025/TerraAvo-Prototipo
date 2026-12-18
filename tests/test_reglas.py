"""Pruebas de la regla Normal/Revisar de la Pi y del calculo del DPV."""
import math
import os
import sys
import unittest

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "raspberry"))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))

import terraavo_pi as pi  # noqa: E402  (necesita pyserial instalado)
from dpv import dpv_kpa  # noqa: E402

NAN = float("nan")


class TestEvaluate(unittest.TestCase):
    def test_en_rango(self):
        self.assertEqual(pi.evaluate(50, 1.0), ("Normal", "valores en rango"))

    def test_suelo_seco(self):
        self.assertEqual(pi.evaluate(20, 1.0), ("Revisar", "suelo seco"))

    def test_suelo_encharcado(self):
        self.assertEqual(pi.evaluate(90, 1.0), ("Revisar", "suelo encharcado"))

    def test_dpv_alto(self):
        self.assertEqual(pi.evaluate(50, 2.5), ("Revisar", "DPV alto"))

    def test_limites_no_avisan(self):
        self.assertEqual(pi.evaluate(25, 2.0)[0], "Normal")
        self.assertEqual(pi.evaluate(85, 2.0)[0], "Normal")

    def test_sin_dht11_no_cambia_estado(self):
        self.assertEqual(pi.evaluate(50, NAN), ("Normal", "sin dato del DHT11"))

    def test_sin_dht11_y_suelo_seco(self):
        self.assertEqual(pi.evaluate(10, NAN), ("Revisar", "suelo seco; sin dato del DHT11"))

    def test_varios_motivos(self):
        self.assertEqual(pi.evaluate(10, 3.0), ("Revisar", "suelo seco; DPV alto"))


class TestToFloat(unittest.TestCase):
    def test_numero(self):
        self.assertEqual(pi.to_float("24.5"), 24.5)

    def test_nan_del_arduino(self):
        self.assertTrue(math.isnan(pi.to_float("nan")))

    def test_texto_raro(self):
        self.assertTrue(math.isnan(pi.to_float("abc")))


class TestDpv(unittest.TestCase):
    def test_aire_saturado(self):
        self.assertAlmostEqual(dpv_kpa(20, 100), 0.0, places=6)

    def test_valor_conocido(self):
        # es(25 C) = 3.168 kPa aprox.; al 50 % de HR, DPV = 1.584 kPa aprox.
        self.assertAlmostEqual(dpv_kpa(25, 50), 1.584, places=2)


if __name__ == "__main__":
    unittest.main()
