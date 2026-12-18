#!/usr/bin/env python3
"""
Calcula el DPV (deficit de presion de vapor) a mano, con la misma formula
que usa el Arduino, para verificar sus lecturas (requisito R4).

  python3 scripts/dpv.py 24.5 48      # T en grados C, HR en %
"""
import argparse
import math


def dpv_kpa(t_c, rh_pct):
    """DPV = es * (1 - HR/100), es = 0.6108 * exp(17.27 T / (T + 237.3)), en kPa."""
    es = 0.6108 * math.exp(17.27 * t_c / (t_c + 237.3))
    return es * (1.0 - rh_pct / 100.0)


def main():
    ap = argparse.ArgumentParser(description="Calcula el DPV en kPa")
    ap.add_argument("temperatura", type=float, help="temperatura en grados C")
    ap.add_argument("humedad", type=float, help="humedad relativa en %%")
    a = ap.parse_args()
    es = 0.6108 * math.exp(17.27 * a.temperatura / (a.temperatura + 237.3))
    print(f"es  = {es:.3f} kPa")
    print(f"DPV = {dpv_kpa(a.temperatura, a.humedad):.2f} kPa")


if __name__ == "__main__":
    main()
