"""Activo simulado: corte del cargador en el límite (REQ-0020) y calendario visible sin imprevistos (REQ-0050)."""
import pytest

from gemelo.decision import LIMITES
from sim.generar_uso import leer_uso, ruta_uso
from sim.simulador import politica_fija, simular


@pytest.fixture(scope="module")
def datos():
    return leer_uso(ruta_uso(0)).recortar(14)


@pytest.mark.parametrize("limite", LIMITES)
def test_el_cargador_corta_en_el_limite(datos, limite):
    """En cada carga nocturna que empieza por debajo del límite, el nivel al terminar queda a menos de 1 punto."""
    pasos = simular(datos, politica_fija(limite))["pasos"]
    noche = pasos["motivo_carga"] == "noche"
    tramo = (noche != noche.shift(fill_value=False)).cumsum()
    finales = []
    for _, t in pasos[noche].groupby(tramo[noche]):
        if t["nivel"].iloc[0] < limite - 1:
            finales.append(t["nivel"].iloc[-1])
    assert len(finales) >= 10
    assert all(abs(n - limite) <= 1 for n in finales), finales


def test_el_calendario_del_gemelo_no_incluye_imprevistos(datos):
    """El calendario que publica el activo de cada día es el visible: sin ninguno de los imprevistos del fichero."""
    from sim.activo import Activo
    act = Activo(datos)
    imprevistos = {(i.inicio, i.fin) for i in datos.imprevistos.itertuples()}
    assert imprevistos  # el periodo de prueba tiene imprevistos
    for fecha in datos.resumen["fecha"]:
        publicados = {(e["inicio"], e["fin"], e["titulo"]) for e in act.calendario_de(fecha)}
        visibles = datos.calendario[datos.calendario["fecha"] == fecha]
        assert publicados == {(v.inicio.to_pydatetime(), v.fin.to_pydatetime(), v.titulo) for v in visibles.itertuples()}
        assert not {(i, f) for i, f, _ in publicados} & {(i.to_pydatetime(), f.to_pydatetime()) for i, f in imprevistos}
