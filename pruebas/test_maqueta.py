"""Lectura de la maqueta digital por los servicios (GDB-MAQ)."""
import json

from gemelo import maqueta
from gemelo.decision import VERSION as V3
from gemelo.degradacion import Leyes
from gemelo.uso import VERSION as V1


def test_datos_del_activo():
    c = maqueta.cargar()
    assert c.salud_inicial == 86
    assert c.limites == (80, 85, 90, 95, 100)
    assert c.limite_por_defecto == 100
    assert c.aviso_previo_dias == 60
    assert round(c.euros_por_punto, 2) == 5.45


def test_versiones_de_los_modelos_coinciden_con_el_codigo():
    c = maqueta.cargar()
    assert c.versiones_modelos == {"MOD-001": V1, "MOD-002": Leyes.cargar().version, "MOD-003": V3}


def test_sustitucion_registrada(tmp_path):
    datos = json.loads(maqueta.RUTA.read_text(encoding="utf-8"))
    datos["configuracion"]["historial"].append({"fecha": "2027-05-02", "elemento": "BAT1", "tipo": "sustitucion",
                                                "evento": "Sustitución de la batería", "salud_pct": 100})
    ruta = tmp_path / "maqueta.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    s = maqueta.cargar(ruta).sustituciones
    assert len(s) == 1 and s[0].fecha == "2027-05-02" and s[0].salud_pct == 100
