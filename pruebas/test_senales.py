"""Formato de las señales V/Q/K y marcas temporales (GDB-IDS-ACT, apartado 4.3)."""
from datetime import datetime, timezone

from gemelo import senales as S


def test_senal_ida_y_vuelta():
    carga = S.senal(S.LEVEL, 57.5, ts="2026-11-20T00:15:00.000Z")
    b = S.leer_senal(carga)
    assert b == {"t": "PHONE1.BAT1.level", "v": 57.5, "q": 0, "k": 0, "ts": "2026-11-20T00:15:00.000Z"}


def test_mensajes_que_no_son_senales():
    assert S.leer_senal(b"no es json") is None
    assert S.leer_senal('{"type": "otro", "body": {}}') is None
    assert S.leer_senal('{"type": "tag", "body": {"t": "x", "v": 1}}') is None


def test_tema_de_la_senal():
    assert S.tema(S.FEEDBACK) == "gemelo/CHARGER1/limit/command/feedback"
    assert S.tema(S.SOH_ESTIMATE) == "gemelo/GD/PHONE1/BAT1/soh_estimate"


def test_rango_con_margen_del_10_por_ciento():
    assert S.k_rango(105, 0, 100) == S.K_OK
    assert S.k_rango(111, 0, 100) == S.K_RANGO_SUP
    assert S.k_rango(-11, 0, 100) == S.K_RANGO_INF


def test_marca_temporal_utc_con_milisegundos():
    t = datetime(2026, 7, 1, 12, 0, 0, 250000, tzinfo=timezone.utc)
    assert S.iso(t) == "2026-07-01T12:00:00.250Z"
    assert S.leer_iso(S.iso(t)) == t
