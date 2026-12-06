"""Modelo de decisión MOD-003: regla, duda, respuesta y explicación (REQ-0060, REQ-0120, REQ-0130, REQ-0400 y
REQ-0420; DEC-15, DEC-16 y DEC-34)."""
from gemelo.decision import decidir, hora_corte
from datetime import datetime


def prob(*valores):
    """(p, inferior, superior) de cada límite, de 80 a 100."""
    return {L: {"p": p, "inferior": i, "superior": s} for L, (p, i, s) in zip((80, 85, 90, 95, 100), valores)}


CLARA = prob((0.002, 0.001, 0.004), (0.001, 0.0, 0.002), (0, 0, 0.001), (0, 0, 0.001), (0, 0, 0.001))


def test_sin_duda_se_elige_el_limite_mas_bajo():
    d = decidir(CLARA, riesgo_dias=90)
    assert (d.limite_aplicado, d.dudosa) == (80, False)


def test_ninguno_cumple_se_carga_al_maximo():
    p = prob(*[(0.2, 0.15, 0.25)] * 5)
    assert decidir(p, riesgo_dias=90).limite_aplicado == 100


def test_duda_de_10_puntos_pregunta_y_aplica_el_seguro():
    p = prob((0.02, 0.009, 0.03), (0.012, 0.008, 0.016), (0.006, 0.004, 0.009), (0.003, 0.002, 0.005), (0, 0, 0.001))
    d = decidir(p, riesgo_dias=90)
    assert d.dudosa and d.candidatos == [80, 85, 90]
    assert d.limite_aplicado == d.seguro == 90


def test_duda_de_5_puntos_no_pregunta():
    p = prob((0.012, 0.009, 0.016), (0.006, 0.004, 0.009), (0, 0, 0.001), (0, 0, 0.001), (0, 0, 0.001))
    d = decidir(p, riesgo_dias=90)
    assert not d.dudosa and d.limite_aplicado == 85


def test_con_respuesta_se_aplica_la_regla():
    p = prob((0.009, 0.005, 0.012), (0.006, 0.004, 0.009), (0, 0, 0.001), (0, 0, 0.001), (0, 0, 0.001))
    d = decidir(p, riesgo_dias=90, respuesta="no")
    assert not d.dudosa and d.limite_aplicado == 80


def test_limites_del_cargador_de_la_maqueta():
    p = {L: CLARA[L] for L in (90, 100)}  # un cargador que solo admitiera dos límites
    assert decidir(p).limite_aplicado == 90


def test_explicacion_con_ahorro():
    costes = {L: {"puntos": L / 10000, "euros": L / 10000 * 5.45} for L in (80, 85, 90, 95, 100)}
    texto = decidir(CLARA, costes).explicacion()
    assert "basta con el 80 %, el límite más bajo" in texto and "ahorra" in texto


def test_hora_de_corte():
    enchufe = datetime(2026, 11, 20, 1, 0)
    assert hora_corte(80, 80, enchufe) == enchufe
    assert hora_corte(40, 80, enchufe) > enchufe


def test_explicacion_cuando_se_aplica_el_limite_seguro():
    p = prob((0.0015, 0.0008, 0.0029), (0.0003, 0.0001, 0.0011), (0, 0, 0.0007), (0, 0, 0.0007), (0, 0, 0.0007))
    d = decidir(p, riesgo_dias=365)
    assert (d.limite_aplicado, d.regla, d.dudosa) == (85, 80, False)
    assert "Con el 80 % la estimación también queda por debajo (0,15 %)" in d.explicacion()


def test_explicacion_con_los_eventos_y_un_consumo_mayor_que_el_100():
    eventos = [{"nombre": "Clase", "inicio": datetime(2026, 11, 20, 10), "fin": datetime(2026, 11, 20, 14)},
               {"nombre": "Gimnasio", "inicio": datetime(2026, 11, 20, 17), "fin": datetime(2026, 11, 20, 19)}]
    texto = decidir(CLARA, consumo={"media": 117, "inferior": 90, "superior": 150}, eventos=eventos).explicacion()
    assert texto.startswith("Mañana en el calendario: Clase de 10:00 a 14:00 y Gimnasio de 17:00 a 19:00.")
    assert "pasa del 100 % porque cuenta con las cargas" in texto
    assert "Mañana no hay nada en el calendario" in decidir(CLARA, eventos=[]).explicacion()


def test_explicacion_dice_por_que_no_basta_el_limite_anterior():
    p = prob((0.02, 0.015, 0.025), (0.005, 0.003, 0.008), (0, 0, 0.001), (0, 0, 0.001), (0, 0, 0.001))
    d = decidir(p, riesgo_dias=90)
    assert d.limite_aplicado == 85 and "Con el 80 % sería del 2,00 %, demasiado alta" in d.explicacion()


def test_sin_margen_cuando_ni_el_100_cumple_el_riesgo():
    alta = decidir(prob(*[(0.2, 0.15, 0.25)] * 5), riesgo_dias=90)
    assert alta.sin_margen and "conviene llevar el cargador" in alta.explicacion()
    assert not decidir(CLARA, riesgo_dias=90).sin_margen
