"""Modelos de uso (MOD-001) y de degradación (MOD-002)."""
import pickle
from datetime import date, datetime

import numpy as np

from gemelo.degradacion import Leyes, ModeloDegradacion
from gemelo.uso import ModeloUso, wilson


def test_prevision_reproducible_y_coherente():
    m = ModeloUso()
    eventos = [{"inicio": datetime(2026, 11, 21, 22), "fin": datetime(2026, 11, 22, 5), "actividad": "noche_fuera"}]
    args = (date(2026, 11, 21), eventos, 30.0, datetime(2026, 11, 21, 1, 0))
    a, b = m.prevision(*args, n=1000, semilla=3), m.prevision(*args, n=1000, semilla=3)
    assert a == b
    p = [a["probabilidad"][L]["p"] for L in (80, 85, 90, 95, 100)]
    assert p[0] >= p[-1]  # cargar más nunca aumenta el riesgo
    for x in a["probabilidad"].values():
        assert x["inferior"] <= x["p"] <= x["superior"]


def test_respuesta_del_usuario_cambia_la_prevision():
    m = ModeloUso()
    args = (date(2026, 11, 21), [], 40.0, datetime(2026, 11, 21, 1, 0))
    sin = m.prevision(*args, n=2000, imprevisto=False)["consumo"]["media"]
    con = m.prevision(*args, n=2000, imprevisto=True)["consumo"]["media"]
    assert con > sin


def test_hora_y_nivel_al_enchufar():
    enchufe, nivel = ModeloUso().estimar_enchufe(datetime(2026, 11, 20, 18, 0), 60.0)
    assert enchufe.date() == date(2026, 11, 21) and enchufe.hour in (0, 1)
    assert 5.0 <= nivel < 60.0


def test_el_modelo_de_uso_se_puede_guardar():
    m = ModeloUso()
    m.registrar(datetime(2026, 11, 20, 9), 90, 0, 0)
    assert pickle.loads(pickle.dumps(m)).despertar is not None


def test_wilson():
    p, inf, sup = wilson(0, 4000)
    assert p == 0 and inf == 0 and 0 < sup < 0.001


def test_leyes_vectorizadas_iguales_a_las_escalares():
    leyes = Leyes.cargar()
    t, n = np.array([5.0, 20.0, 33.0]), np.array([10.0, 55.0, 97.0])
    escalar = [leyes.v_calendario(a, b) for a, b in zip(t, n)]
    assert np.allclose(leyes.v_calendario_vec(t, n), escalar, rtol=1e-12)


def test_estimacion_de_la_salud_y_coste():
    m = ModeloDegradacion(umbral=80, euros_por_punto=5.45)
    e = m.estimacion()
    assert e["inferior"] <= 86 <= e["superior"]
    for i in range(200):  # dos días cargando hasta el 100 % y gastando de día
        nivel = 100 - (i % 96) * 0.8
        m.registrar(nivel, 25.0, int(i % 96 < 30), int(i % 96 < 30), 100)
    coste = m.coste_limites()
    assert coste[80]["puntos"] < coste[100]["puntos"]
    assert abs(coste[100]["euros"] - coste[100]["puntos"] * 5.45) < 1e-12
    d = m.dias_hasta_80()
    assert d["inferior"] <= d["mediana"] <= d["superior"]
