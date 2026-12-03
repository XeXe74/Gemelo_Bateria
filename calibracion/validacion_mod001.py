"""Validación de MOD-001 (modelo de uso) con datos reales del iPhone 15 que no se usaron para calibrar (REQ-0360).

Datos (carpeta data/validacion/):
    - consumo_diario.csv: consumo de cada día natural según Ajustes → Batería («Uso diario»). Los días del 19 al
      25/11/2026 sirvieron para calibrar los consumos iniciales del modelo (CONSUMO_INICIAL); los del 26/11 al
      2/12/2026 son los de validación, capturados el 03/12/2026 (capturas/).
    - actividades.csv: qué hizo el usuario cada hora de esos 7 días, reconstruido con lo que contó y con la curva
      de nivel de las capturas (horas de dormir: nivel casi plano; despierto de madrugada: el nivel sigue bajando).
      Tras el primer cálculo, el usuario revisó las horas y se corrigieron las que estaban mal reconstruidas
      (03/12/2026). Solo se cambian hechos, nunca para mejorar el resultado: con las correcciones, el error medio
      pasó de 15,6 a 16,7 puntos. El hueco del lunes 30/11 entre el coche y la clase (14:10 a 15:00) se asigna a
      «clase», porque ya está en la universidad.

Método, fijado antes de calcular:
    - Se usan los 7 días completos, del jueves 26/11 al miércoles 2/12; no se quita ningún día aunque salga mal.
    - El modelo es el de partida, con los consumos calibrados con la semana del 19 al 25/11, sin aprender nada de
      los días de validación.
    - Para cada día se simula el consumo del día natural (0:00 a 24:00) con las actividades reales, 4000 veces,
      con la misma incertidumbre que usa MOD-001 en su previsión (consumo de cada actividad, variación de un día a
      otro, de un intervalo a otro e imprevistos). La previsión es la media y se da también el intervalo del 90 %.
    - Se cuentan las 24 horas, también las de carga, porque el «Uso diario» del iPhone incluye lo que se gasta
      enchufado: en todos los días supera a lo que baja el nivel (el 2/12, unos 65 puntos de bajada frente a 106).
    - Criterio: error absoluto medio inferior a 15 puntos (REQ-0360). Como referencia sencilla se compara con
      prever cada día el consumo medio de la semana de calibración.
    - Desde la siguiente versión del modelo, el criterio es al menos el 80 % de los días dentro del intervalo del
      90 % y un sesgo medio inferior a 5 puntos (DEC-22). El script ya calcula los dos datos.

Es una validación condicionada: usa las actividades y las horas de dormir reales, por lo que comprueba los
consumos del modelo, no su previsión de a qué hora se levanta o se acuesta el usuario.

Uso (desde la carpeta Gemelo_Bateria): .venv/Scripts/python -m calibracion.validacion_mod001
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from gemelo.uso import IMPREVISTO_EXTRA, IMPREVISTO_H, PASO_H, SIGMA_DIA, SIGMA_PASO, ModeloUso

from .wmg_calendario import RAIZ

CARPETA = RAIZ / "data" / "validacion"
UMBRAL_MAE = 15.0  # puntos (REQ-0360)
N = 4000


def horas(texto: str) -> float:
    h, m = texto.split(":")
    return int(h) + int(m) / 60


def actividades_dia(tabla: pd.DataFrame) -> np.ndarray:
    """Actividad de cada intervalo de 15 minutos del día. Comprueba que los tramos cubren las 24 horas sin huecos."""
    pasos = int(24 / PASO_H)
    act = np.full(pasos, None, dtype=object)
    centros = (np.arange(pasos) + 0.5) * PASO_H
    for fila in tabla.itertuples():
        dentro = (centros >= horas(fila.inicio)) & (centros < horas(fila.fin))
        if any(a is not None for a in act[dentro]):
            raise ValueError(f"Tramos solapados el {fila.fecha}")
        act[dentro] = fila.actividad
    if any(a is None for a in act):
        raise ValueError(f"Faltan horas el {tabla['fecha'].iloc[0]}")
    return act


def simular_dia(modelo: ModeloUso, act: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Consumo del día natural en N simulaciones, con la incertidumbre de la previsión de MOD-001."""
    tasa = {a: np.exp(rng.normal(modelo.mu[a], np.sqrt(modelo.var[a] + SIGMA_DIA ** 2), N)) for a in set(act)}
    p_imp = rng.beta(modelo.imp_a, modelo.imp_b, N)
    hay = rng.random(N) < p_imp
    extra = IMPREVISTO_EXTRA * np.exp(rng.normal(0, 0.4, N))
    ini_imp = rng.uniform(16, 22, N)
    total = np.zeros(N)
    for s, a in enumerate(act):
        hs = s * PASO_H
        r = tasa[a]
        if a == "casa":
            en_imp = hay & (hs >= ini_imp) & (hs < ini_imp + IMPREVISTO_H)
            r = np.where(en_imp, r + extra / IMPREVISTO_H, r)
        total += r * PASO_H * np.exp(rng.normal(-SIGMA_PASO ** 2 / 2, SIGMA_PASO, N))
    return total


def main() -> None:
    consumo = pd.read_csv(CARPETA / "consumo_diario.csv", parse_dates=["fecha"])
    actividades = pd.read_csv(CARPETA / "actividades.csv", parse_dates=["fecha"])
    referencia = consumo.loc[consumo["uso"] == "calibracion", "consumo_pct"].mean()
    validacion = consumo[consumo["uso"] == "validacion"]
    modelo = ModeloUso()
    rng = np.random.default_rng(0)
    dias = "LMXJVSD"
    filas = []
    for fila in validacion.itertuples():
        dia: date = fila.fecha.date()
        act = actividades_dia(actividades[actividades["fecha"].dt.date == dia])
        sim = simular_dia(modelo, act, rng)
        prev, inf, sup = sim.mean(), np.percentile(sim, 5), np.percentile(sim, 95)
        filas.append({"dia": f"{dias[dia.weekday()]} {dia:%d/%m}", "real": fila.consumo_pct, "prevision": prev,
                      "inferior": inf, "superior": sup, "error": prev - fila.consumo_pct,
                      "dentro": inf <= fila.consumo_pct <= sup, "error_referencia": referencia - fila.consumo_pct})
    r = pd.DataFrame(filas)
    print(f"Validación de MOD-001 con {len(r)} días reales (consumo del día natural, %)\n")
    print("Día       Real  Previsión  Intervalo 90 %   Error  Referencia")
    for f in r.itertuples():
        print(f"{f.dia}  {f.real:5.0f}  {f.prevision:9.1f}  {f.inferior:5.1f} a {f.superior:5.1f}    {f.error:+6.1f}"
              f"  {f.error_referencia:+6.1f}")
    mae, sesgo = r["error"].abs().mean(), r["error"].mean()
    mae_ref = r["error_referencia"].abs().mean()
    print(f"\nError absoluto medio: {mae:.1f} puntos (criterio < {UMBRAL_MAE:.0f}): "
          f"{'CUMPLE' if mae < UMBRAL_MAE else 'NO CUMPLE'}")
    print(f"Sesgo medio (previsión - real): {sesgo:+.1f} puntos")
    print(f"Error máximo: {r['error'].abs().max():.1f} puntos ({r.loc[r['error'].abs().idxmax(), 'dia']})")
    print(f"Días dentro del intervalo del 90 %: {int(r['dentro'].sum())} de {len(r)}")
    print(f"Referencia (media de la semana de calibración, {referencia:.1f} %): error absoluto medio {mae_ref:.1f} puntos")


if __name__ == "__main__":
    main()
