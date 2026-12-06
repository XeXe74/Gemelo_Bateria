"""Adaptación del gemelo a un cambio de rutina (OBJ-05, DEC-32).

Se parte del año principal (semilla 0) y, desde el lunes 01/02/2027 (inicio del segundo cuatrimestre), el usuario
empieza a compartir datos con el portátil en todas las clases: las clases de los miércoles y los viernes pasan de
2,5 a 8 %/h, con la temperatura de las clases con datos. El calendario no cambia, así que el gemelo solo puede
notarlo en lo que gasta el móvil.

Se mide cuántos días tarda el modelo de uso (MOD-001) en acercarse al nuevo consumo, cuándo saltaría la vigilancia
de su rango (cobertura del intervalo del 90 % por debajo del 80 % en 7 días, DEC-23) y cuántos incidentes provoca
el cambio con cada estrategia.

Uso (desde la carpeta Gemelo_Bateria): .venv/Scripts/python -m evaluacion.cambio_rutina
Guarda data/evaluacion/cambio_rutina.md y data/evaluacion/cambio_rutina_diario.csv.
"""
from __future__ import annotations

import copy
from datetime import date, datetime

import numpy as np
import pandas as pd

from gemelo.politica import GemeloPorLotes
from gemelo.uso import CONSUMO_INICIAL
from sim.generar_uso import TEMP_ACTIVIDAD, DatosUso, leer_uso, ruta_uso
from sim.simulador import politica_fija, simular

from .comun import SEMILLA_UNIDAD, Oraculo
from .doce_meses import CARPETA, tabla

FECHA_CAMBIO = date(2027, 2, 1)
CONSUMO_NUEVO = 8.0  # %/h en clase compartiendo datos con el portátil (antes 2,5)
TOLERANCIA = 0.20  # el modelo se considera adaptado cuando su consumo de clase está a menos del 20 % del nuevo
COBERTURA_MINIMA = 0.80  # umbral de la vigilancia del rango de MOD-001 (DEC-23)


def datos_con_cambio(datos: DatosUso) -> DatosUso:
    d = copy.deepcopy(datos)
    uso = d.uso
    sel = (uso["actividad"] == "clase") & (uso["momento"] >= pd.Timestamp(FECHA_CAMBIO))
    factor = CONSUMO_NUEVO / datos.cfg["consumos"]["clase"]["media"]
    uso.loc[sel, "gasto_pct"] *= factor
    uso.loc[sel, "temperatura_c"] += TEMP_ACTIVIDAD["clase_datos"] - TEMP_ACTIVIDAD["clase"]
    return d


class GemeloVigilado(GemeloPorLotes):
    """El gemelo de la simulación por lotes, que además anota cada día lo que ha aprendido del consumo en clase."""

    def __init__(self):
        super().__init__(90)
        self.diario: list[dict] = []

    def observar(self, t: datetime, m: dict) -> None:
        super().observar(t, m)
        if t.hour == 12 and t.minute == 0:
            cob = self.uso.cobertura()
            self.diario.append({"fecha": t.date(), "clase_estimada": float(np.exp(self.uso.mu["clase"])),
                                "cobertura": cob[0] if cob else None})


def main() -> None:
    original = leer_uso(ruta_uso(0))
    cambiado = datos_con_cambio(original)
    resultados = {}
    for nombre, datos, pol in (("Gemelo sin cambio de rutina", original, GemeloVigilado()),
                               ("Gemelo", cambiado, GemeloVigilado()),
                               ("Siempre 100 %", cambiado, politica_fija(100)),
                               ("Oráculo", cambiado, Oraculo())):
        obs = pol.observar if isinstance(pol, GemeloPorLotes) else None
        resultados[nombre] = (simular(datos, pol, seed_unidad=SEMILLA_UNIDAD, observador=obs), pol)

    r, gem = resultados["Gemelo"]
    pasos = r["pasos"]
    en_clase = (pasos["actividad"] == "clase") & ~pasos["enchufado"]
    despues = pasos["momento"] >= pd.Timestamp(FECHA_CAMBIO)
    real_antes = pasos.loc[en_clase & ~despues, "consumo_pct_h"].mean()
    real_despues = pasos.loc[en_clase & despues, "consumo_pct_h"].mean()

    diario = pd.DataFrame(gem.diario)
    diario["clase_real"] = np.where(diario["fecha"] >= FECHA_CAMBIO, real_despues, real_antes)
    tras = diario[diario["fecha"] >= FECHA_CAMBIO].reset_index(drop=True)
    cerca = tras.index[(tras["clase_estimada"] - real_despues).abs() <= TOLERANCIA * real_despues]
    dias_adaptado = int((tras["fecha"][cerca[0]] - FECHA_CAMBIO).days) if len(cerca) else None
    baja = tras.index[tras["cobertura"].fillna(1) < COBERTURA_MINIMA]
    dias_alarma = int((tras["fecha"][baja[0]] - FECHA_CAMBIO).days) if len(baja) else None
    sin = pd.DataFrame(resultados["Gemelo sin cambio de rutina"][1].diario)
    diario = diario.merge(sin[["fecha", "clase_estimada", "cobertura"]].rename(
        columns={"clase_estimada": "clase_estimada_sin_cambio", "cobertura": "cobertura_sin_cambio"}), on="fecha")
    diario.to_csv(CARPETA / "cambio_rutina_diario.csv", index=False, encoding="utf-8")

    # Error de la previsión del consumo de los miércoles y viernes con clase, antes y después del cambio
    prev = pd.DataFrame(gem.registro)[["dia", "consumo"]].rename(columns={"dia": "fecha"})
    dias = r["dias"].merge(prev, on="fecha")
    clase = dias["dia_semana"].isin([2, 4]) & dias["eventos"].str.contains("Clase")
    dias["error"] = (dias["consumo"] - dias["consumo_dia"]).abs()
    ventanas = {"Antes del cambio": dias["fecha"] < FECHA_CAMBIO,
                "4 primeras semanas": (dias["fecha"] >= FECHA_CAMBIO) & (dias["fecha"] < date(2027, 3, 1)),
                "Resto del año": dias["fecha"] >= date(2027, 3, 1)}
    filas_err = [{"Periodo": k, "Días con clase": int((clase & v).sum()),
                  "Error medio del consumo previsto (puntos)": f"{dias.loc[clase & v, 'error'].mean():.1f}",
                  "Sesgo (previsto - real)": f"{(dias.loc[clase & v, 'consumo'] - dias.loc[clase & v, 'consumo_dia']).mean():+.1f}"}
                 for k, v in ventanas.items()]

    filas = []
    for nombre, (res, _) in resultados.items():
        d = res["dias"]
        tras_d = d["fecha"] >= FECHA_CAMBIO
        filas.append({"Estrategia": nombre, "Incidentes antes del cambio": int(d.loc[~tras_d, "incidente"].sum()),
                      "Incidentes después": int(d.loc[tras_d, "incidente"].sum()),
                      "En miércoles o viernes después": int(d.loc[tras_d & d["dia_semana"].isin([2, 4]), "incidente"].sum()),
                      "Salud final (%)": f"{d['soh_real'].iloc[-1]:.2f}"})

    texto = "\n".join([
        f"# Adaptación a un cambio de rutina (año s0, cambio el {FECHA_CAMBIO:%d/%m/%Y})", "",
        f"Consumo real en clase (sin cargar): {real_antes:.2f} %/h antes y {real_despues:.2f} %/h después. "
        f"Estimación de MOD-001 el día del cambio: {tras['clase_estimada'].iloc[0]:.2f} %/h "
        f"(valor previo del modelo: {CONSUMO_INICIAL['clase']:.1f} %/h); al final del año: "
        f"{tras['clase_estimada'].iloc[-1]:.2f} %/h.", "",
        f"- Días hasta que la estimación queda a menos del {TOLERANCIA:.0%} del nuevo consumo: "
        f"{dias_adaptado if dias_adaptado is not None else 'no lo consigue en el año'}.",
        f"- Días hasta que la vigilancia del rango (cobertura < {COBERTURA_MINIMA:.0%} en 7 días) avisaría: "
        f"{dias_alarma if dias_alarma is not None else 'no avisa'}.", "",
        "## Incidentes", "", tabla(pd.DataFrame(filas)), "",
        "## Error de la previsión en los días con clase (miércoles y viernes)", "", tabla(pd.DataFrame(filas_err)), ""])
    (CARPETA / "cambio_rutina.md").write_text(texto, encoding="utf-8", newline="\n")
    print(texto)


if __name__ == "__main__":
    main()
