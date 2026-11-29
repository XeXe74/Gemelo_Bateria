"""Prueba del gemelo completo (MOD-001 + MOD-002 + MOD-003) en la simulación por lotes de un año.

Uso (desde la carpeta Gemelo_Bateria): .venv/Scripts/python -m calibracion.prueba_mod003 [semilla] [riesgo_dias]
"""
from __future__ import annotations

import sys
import time

from gemelo.decision import LIMITES
from gemelo.politica import GemeloPorLotes
from sim.generar_uso import leer_uso, ruta_uso
from sim.simulador import politica_fija, simular


def main() -> None:
    semilla = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    riesgo = int(sys.argv[2]) if len(sys.argv) > 2 else 90
    datos = leer_uso(ruta_uso(semilla))
    gemelo = GemeloPorLotes(riesgo)
    t0 = time.perf_counter()
    r = simular(datos, gemelo, observador=gemelo.observar)
    dur = time.perf_counter() - t0
    reg = gemelo.registro
    base = simular(datos, politica_fija(100))["dias"]
    print(f"Año s{semilla}, riesgo 1/{riesgo}: gemelo {int(r['dias']['incidente'].sum())} incidentes, salud "
          f"{r['dias']['soh_real'].iloc[-1]:.2f} % · siempre 100 %: {int(base['incidente'].sum())} incidentes, salud "
          f"{base['soh_real'].iloc[-1]:.2f} % ({dur:.0f} s)")
    print("  límites: " + ", ".join(f"{L} %: {sum(x['limite'] == L for x in reg)}" for L in LIMITES)
          + f" · decisiones dudosas: {sum(x['dudosa'] for x in reg)}")


if __name__ == "__main__":
    main()
