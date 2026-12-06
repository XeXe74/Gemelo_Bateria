"""Lógica de los servicios con un bus falso: conector, servicio de modelos con su API y servicio de decisión."""
import json
import threading
import urllib.error
import urllib.request
from datetime import timedelta
from http.server import ThreadingHTTPServer

import pytest

from conftest import cargar_servicio
from gemelo import senales as S


# --- Conector: calidad del dato y lista blanca ------------------------------------------------
@pytest.fixture
def conector(entorno, monkeypatch):
    return cargar_servicio("conector", monkeypatch).Conector()


def medida(sec, nivel=50.0, enchufado=0, salud=86, ts="2026-11-20T10:00:00.000Z"):
    return {"secuencia": sec, "instante": ts, "nivel": nivel, "temperatura": 25.0, "salud": salud,
            "enchufado": enchufado, "modo_dormir": 0}


def ultimos_k(c):
    return {n: c.ultimos[n]["k"] for n in (S.LEVEL, S.SOH, S.TEMPERATURE)}


def test_conector_valida_las_medidas(conector):
    conector.medidas(medida(1))
    assert ultimos_k(conector) == {S.LEVEL: 0, S.SOH: 0, S.TEMPERATURE: 0}
    conector.medidas(medida(2, nivel=140.0))
    assert conector.ultimos[S.LEVEL]["k"] == S.K_RANGO_SUP
    conector.medidas(medida(3, nivel=60.0))  # sube 10 puntos sin cargador: incoherente
    assert conector.ultimos[S.LEVEL]["k"] == S.K_INCOMPATIBLE
    conector.medidas(medida(4, nivel=59.0, salud=90))  # la salud no puede subir sin cambiar la batería
    assert conector.ultimos[S.SOH]["k"] == S.K_INCOMPATIBLE


def test_conector_solo_reenvia_limites_admitidos(conector):
    conector.orden("", S.senal(S.COMMAND, 87, ts="2026-11-20T00:30:00.000Z").encode())
    assert conector.a.temas("activo/CHARGER1/orden") == []
    assert conector.g.avisos[-1]["nivel"] == "alarma"
    conector.orden("", S.senal(S.COMMAND, 85, ts="2026-11-20T00:30:00.000Z").encode())
    assert conector.a.temas("activo/CHARGER1/orden")[-1]["limite"] == 85


def test_conector_entrega_el_calendario_del_dia_siguiente(conector):
    """REQ-0050: los eventos visibles llegan al gemelo tal como los publica el activo, con inicio, fin y actividad."""
    eventos = [{"id": "EVT-20261123-01", "inicio": "2026-11-23T13:20:00.000Z", "fin": "2026-11-23T14:00:00.000Z",
                "titulo": "Coche a clase", "actividad": "carplay"},
               {"id": "EVT-20261123-02", "inicio": "2026-11-23T14:00:00.000Z", "fin": "2026-11-23T18:00:00.000Z",
                "titulo": "Clase", "actividad": "clase_datos"}]
    conector.calendario({"fecha": "2026-11-23", "version": 1, "instante": "2026-11-22T06:00:00.000Z", "eventos": eventos})
    cuerpo = conector.g.temas(S.tema(S.EVENTS_TOMORROW))[-1]["body"]
    assert cuerpo["v"] == eventos and cuerpo["k"] == S.K_OK


# --- Servicio de modelos -------------------------------------------------------------------------
@pytest.fixture
def modelos(entorno, monkeypatch):
    monkeypatch.setenv("MODELOS_CLAVE", "clave-de-prueba")
    srv = cargar_servicio("modelos", monkeypatch)
    m = srv.Modelos()
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), srv.crear_manejador(m))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    m.url = f"http://127.0.0.1:{servidor.server_address[1]}/api/v1"
    m.srv = srv
    yield m
    servidor.shutdown()


def llamar(m, metodo, ruta, cuerpo=None, clave="clave-de-prueba"):
    pet = urllib.request.Request(m.url + ruta, method=metodo,
                                 data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                 headers={"Authorization": f"Bearer {clave}"})
    try:
        with urllib.request.urlopen(pet) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def enviar_dia(m, inicio, nivel_ini=100.0):
    """Un día de medidas: duerme enchufado hasta las 9:00 y gasta 3 puntos por hora el resto del día."""
    t, nivel = inicio, nivel_ini
    for i in range(96):
        dormir = int(t.hour < 9)
        nivel = nivel if dormir else max(5.0, nivel - 0.75)
        ts = S.iso(t.replace(tzinfo=m.srv.ZONA))
        for n, v in ((S.LEVEL, nivel), (S.TEMPERATURE, 25.0), (S.PLUGGED, dormir), (S.SLEEP, dormir), (S.SOH, 86)):
            m.recibir("", S.senal(n, v, ts=ts).encode())
        t += timedelta(minutes=15)
    return t


def test_api_envoltura_y_seguridad(modelos):
    codigo, r = llamar(modelos, "GET", "/modelos", clave="otra")
    assert codigo == 401 and r["estado"] == "error"
    codigo, r = llamar(modelos, "GET", "/modelos")
    assert codigo == 200 and set(r) == {"estado", "mensaje", "datos", "errores"}
    assert [x["id"] for x in r["datos"]] == ["MOD-001", "MOD-002"]
    codigo, r = llamar(modelos, "GET", "/modelos/MOD-002")
    assert {"version", "entradas", "salidas", "parametros", "rango_validado"} <= set(r["datos"])
    assert llamar(modelos, "GET", "/modelos/MOD-009")[0] == 404
    assert llamar(modelos, "POST", "/modelos/MOD-001/prevision", {"nivel": 50})[0] == 400


def test_modelos_aprenden_y_publican_la_salud(modelos):
    from datetime import datetime
    t = enviar_dia(modelos, datetime(2026, 11, 20, 0, 0))
    enviar_dia(modelos, t, 100.0)
    estimaciones = modelos.s.temas(S.tema(S.SOH_ESTIMATE))
    assert len(estimaciones) == 2
    v = estimaciones[-1]["body"]["v"]
    assert v["inferior"] <= v["salud"] <= v["superior"] and "llegada_umbral" in v
    codigo, r = llamar(modelos, "GET", "/modelos/MOD-002/coste")
    assert codigo == 200 and r["datos"]["80"]["puntos"] < r["datos"]["100"]["puntos"]
    codigo, r = llamar(modelos, "POST", "/modelos/MOD-001/prevision",
                       {"instante": "2026-11-21T17:00:00.000Z", "nivel": 60})
    assert codigo == 200 and set(r["datos"]["probabilidad"]) == {"80", "85", "90", "95", "100"}
    assert r["datos"]["fecha"] == "2026-11-22"


def test_salud_que_sube_sin_sustitucion_avisa_al_administrador(modelos):
    from datetime import datetime
    modelos.salud_sube(95, datetime(2026, 11, 20, 12))
    assert modelos.s.avisos[-1]["destino"] == "administrador" and modelos.discrepancia == 95


def test_estado_guardado_y_recuperado(modelos, monkeypatch):
    from datetime import datetime
    enviar_dia(modelos, datetime(2026, 11, 20, 0, 0))
    modelos.guardar_estado()
    otro = modelos.srv.Modelos()
    assert otro.ultimo_ts == modelos.ultimo_ts and len(otro.degradacion.perfil) == 96


def test_senales_sin_inicializar_no_reinician_los_modelos(modelos):
    """Al arrancar, el conector publica las señales sin valor (K = 10) con la hora real, que en una simulación
    acelerada es anterior al tiempo simulado. No deben tomarse como una vuelta a empezar del activo."""
    from datetime import datetime
    enviar_dia(modelos, datetime(2027, 10, 20, 0, 0))
    ultimo, dias = modelos.ultimo_ts, modelos.uso.dias_aprendidos
    ts = S.iso(datetime(2026, 12, 6, 17, 52, tzinfo=modelos.srv.ZONA))
    for n in (S.LEVEL, S.TEMPERATURE, S.PLUGGED, S.SLEEP, S.SOH):
        modelos.recibir("", S.senal(n, None, S.Q_OK, S.K_NO_INICIALIZADO, ts=ts).encode())
    assert modelos.ultimo_ts == ultimo and modelos.uso.dias_aprendidos == dias
    assert not any("reiniciados" in mensaje for _, mensaje in modelos.s.registros)


def test_vigilancia_de_los_rangos_del_modelo_de_degradacion(modelos):
    """Temperatura fuera del rango nominal: aviso en el registro; fuera del validado: una alarma al día (DEC-23)."""
    from datetime import datetime
    t = datetime(2026, 11, 20, 15)
    modelos.vigilar_temperatura(37.0, 50.0, t)
    assert modelos.s.registros[-1][0] == "aviso" and not modelos.s.avisos
    modelos.vigilar_temperatura(37.0, 95.0, t)
    modelos.vigilar_temperatura(47.0, 50.0, t + timedelta(hours=1))
    alarmas = [a for a in modelos.s.avisos if a["nivel"] == "alarma"]
    assert len(alarmas) == 1 and alarmas[0]["destino"] == "administrador"


def test_salud_fuera_del_intervalo_pide_revalidar(modelos):
    modelos.ultima_estimacion = {"inferior": 85.6, "superior": 86.4}
    for _ in range(modelos.srv.DIAS_FUERA_INTERVALO - 1):
        modelos.vigilar_salud(83)
    assert not modelos.s.avisos
    modelos.vigilar_salud(83)
    assert modelos.s.avisos[-1]["modelo"] == "MOD-002" and modelos.aviso_mod002
    modelos.vigilar_salud(86)
    assert modelos.fuera_intervalo == 0 and not modelos.aviso_mod002


def test_aviso_de_sustitucion_60_dias_antes(modelos, monkeypatch):
    """REQ-0180: con la llegada al 80 % a menos de 60 días, el operador recibe una vez el aviso de la tarea MNT-01."""
    from datetime import datetime
    t = datetime(2027, 9, 1, 12)
    llegada = {"salud": 81.0, "inferior": 80.6, "superior": 81.4,
               "llegada_umbral": {"limite": "observado", "fecha": "2027-10-31", "dias": {"mediana": 75}}}
    monkeypatch.setattr(modelos, "estimacion", lambda _t: llegada)
    modelos.observar_salud(81, t, "2027-09-01T10:00:00.000Z")
    assert not [a for a in modelos.s.avisos if a.get("tarea") == "MNT-01"]
    llegada["llegada_umbral"]["dias"]["mediana"] = 59
    for dia in (2, 3):
        modelos.observar_salud(81, t.replace(day=dia), f"2027-09-0{dia}T10:00:00.000Z")
    mnt = [a for a in modelos.s.avisos if a.get("tarea") == "MNT-01"]
    assert len(mnt) == 1 and mnt[0]["destino"] == "operador"


# --- Servicio de decisión -----------------------------------------------------------------------------
@pytest.fixture
def decision(entorno, monkeypatch):
    return cargar_servicio("decision", monkeypatch)


def prob(p80):
    return {str(L): {"p": p, "inferior": p * 0.7, "superior": p * 1.4}
            for L, p in zip((80, 85, 90, 95, 100), (p80, p80 / 2, p80 / 4, 0.0, 0.0))}


def test_decision_nocturna_con_los_modelos(decision, monkeypatch):
    def api(metodo, ruta, cuerpo=None):
        if ruta.endswith("prevision"):
            return {"probabilidad": prob(0.001), "consumo": {"media": 60, "inferior": 40, "superior": 90},
                    "version": "MOD-001", "enchufe": cuerpo["enchufe"] or "2026-11-21T00:15:00.000Z",
                    "nivel_al_enchufar": cuerpo["nivel"], "eventos": []}
        return None
    monkeypatch.setattr(decision, "consultar", api)
    d = decision.Decisor()
    for i, (dormir, ts) in enumerate(((0, "2026-11-20T23:00:00.000Z"), (1, "2026-11-20T23:15:00.000Z"))):
        for n, v in ((S.LEVEL, 40.0), (S.PLUGGED, 1), (S.SLEEP, dormir)):
            d.recibir("", S.senal(n, v, ts=ts).encode())
    ordenes = d.s.temas(S.tema(S.COMMAND))
    assert [o["body"]["v"] for o in ordenes] == [80]
    rec = d.s.temas(S.tema(S.RECOMMENDATION))[-1]["body"]["v"]
    assert rec["tipo"] == "decision" and rec["limite"] == 80 and set(rec["probabilidades"]) == {"80", "85", "90", "95", "100"}


def test_decision_publica_probabilidad_y_coste_de_cada_limite(decision, monkeypatch):
    """REQ-0080: la recomendación lleva la probabilidad de incidente y el coste en puntos y en euros de los cinco límites."""
    costes = {str(L): {"puntos": 0.01 * (L - 70), "euros": 0.0545 * (L - 70)} for L in (80, 85, 90, 95, 100)}

    def api(metodo, ruta, cuerpo=None):
        if ruta.endswith("prevision"):
            return {"probabilidad": prob(0.001), "consumo": {"media": 60, "inferior": 40, "superior": 90},
                    "version": "MOD-001", "enchufe": cuerpo["enchufe"] or "2026-11-21T00:15:00.000Z",
                    "nivel_al_enchufar": cuerpo["nivel"], "eventos": []}
        return costes if ruta.endswith("coste") else None
    monkeypatch.setattr(decision, "consultar", api)
    d = decision.Decisor()
    for dormir, ts in ((0, "2026-11-20T23:00:00.000Z"), (1, "2026-11-20T23:15:00.000Z")):
        for n, v in ((S.LEVEL, 40.0), (S.PLUGGED, 1), (S.SLEEP, dormir)):
            d.recibir("", S.senal(n, v, ts=ts).encode())
    rec = d.s.temas(S.tema(S.RECOMMENDATION))[-1]["body"]["v"]
    assert set(rec["probabilidades"]) == set(rec["costes"]) == {"80", "85", "90", "95", "100"}
    assert all({"puntos", "euros"} <= set(c) for c in rec["costes"].values())



def test_aviso_de_riesgo_alto_una_vez_al_dia_y_eventos_en_la_explicacion(decision, monkeypatch):
    """REQ-0420 (DEC-34): si ni con el 100 % se cumple el riesgo, se avisa al usuario una sola vez aunque la
    previsión se repita. REQ-0400: la explicación nombra los eventos del calendario con su título."""
    alta = {str(L): {"p": 0.09, "inferior": 0.07, "superior": 0.11} for L in (80, 85, 90, 95, 100)}

    def api(metodo, ruta, cuerpo=None):
        if ruta.endswith("prevision"):
            return {"probabilidad": alta, "consumo": {"media": 104, "inferior": 77, "superior": 136},
                    "version": "MOD-001", "enchufe": "2026-11-21T00:15:00.000Z", "nivel_al_enchufar": 40.0,
                    "eventos": [{"inicio": "2026-11-21T20:00:00.000Z", "fin": "2026-11-22T02:00:00.000Z",
                                 "actividad": "noche_fuera"}]}
        return None
    monkeypatch.setattr(decision, "consultar", api)
    d = decision.Decisor()
    evento = {"id": "EVT-1", "titulo": "Fiesta de cumpleaños", "actividad": "noche_fuera",
              "inicio": "2026-11-21T20:00:00.000Z", "fin": "2026-11-22T02:00:00.000Z"}
    d.recibir("", S.senal(S.EVENTS_TOMORROW, [evento], ts="2026-11-20T17:30:00.000Z").encode())
    for n, v in ((S.LEVEL, 60.0), (S.PLUGGED, 0), (S.SLEEP, 0)):
        d.recibir("", S.senal(n, v, ts="2026-11-20T17:30:00.000Z").encode())
    # El calendario cambia y la previsión se repite
    d.recibir("", S.senal(S.EVENTS_TOMORROW, [evento], ts="2026-11-20T17:45:00.000Z").encode())
    recs = d.s.temas(S.tema(S.RECOMMENDATION))
    assert len(recs) == 2 and recs[-1]["body"]["v"]["limite"] == 100
    assert "Fiesta de cumpleaños de 21:00 a 03:00" in recs[-1]["body"]["v"]["explicacion"]
    avisos = [a for a in d.s.avisos if "ni cargando" in a["mensaje"]]
    assert len(avisos) == 1 and avisos[0]["nivel"] == "aviso" and avisos[0]["destino"] == "operador"

def test_sin_servicio_de_modelos_se_aplica_el_limite_por_defecto(decision, monkeypatch):
    def caida(*a, **k):
        raise decision.ErrorModelos("sin respuesta")
    monkeypatch.setattr(decision, "consultar", caida)
    d = decision.Decisor()
    for dormir, ts in ((0, "2026-11-20T23:00:00.000Z"), (1, "2026-11-20T23:15:00.000Z")):
        for n, v in ((S.LEVEL, 40.0), (S.PLUGGED, 1), (S.SLEEP, dormir)):
            d.recibir("", S.senal(n, v, ts=ts).encode())
    assert [o["body"]["v"] for o in d.s.temas(S.tema(S.COMMAND))] == [100]
    assert d.s.avisos[-1]["nivel"] == "alarma"


def test_pregunta_y_respuesta(decision, monkeypatch):
    llamadas = []

    def api(metodo, ruta, cuerpo=None):
        if ruta.endswith("prevision"):
            llamadas.append(cuerpo)
            # Sin respuesta, la decisión duda entre el 80 y el 90 %; con «no», el 80 % cumple con margen.
            p = prob(0.004) if cuerpo["imprevisto"] is False else {
                "80": {"p": 0.012, "inferior": 0.009, "superior": 0.016},
                "85": {"p": 0.010, "inferior": 0.007, "superior": 0.013},
                "90": {"p": 0.005, "inferior": 0.003, "superior": 0.008},
                "95": {"p": 0.0, "inferior": 0.0, "superior": 0.001}, "100": {"p": 0.0, "inferior": 0.0, "superior": 0.001}}
            return {"probabilidad": p, "consumo": {"media": 60, "inferior": 40, "superior": 90}, "version": "MOD-001",
                    "enchufe": "2026-11-21T00:15:00.000Z", "nivel_al_enchufar": 50.0, "eventos": []}
        return None
    monkeypatch.setattr(decision, "consultar", api)
    d = decision.Decisor()
    for n, v in ((S.LEVEL, 70.0), (S.PLUGGED, 0), (S.SLEEP, 0)):
        d.recibir("", S.senal(n, v, ts="2026-11-20T18:00:00.000Z").encode())
    pregunta = d.s.avisos[-1]
    assert pregunta["tipo"] == "pregunta" and pregunta["id"] == "PRE-20261121"
    d.respuesta("", json.dumps({"id": "PRE-20261121", "respuesta": "no"}).encode())
    assert llamadas[-1]["imprevisto"] is False
    rec = d.s.temas(S.tema(S.RECOMMENDATION))[-1]["body"]["v"]
    assert rec["pregunta"]["estado"] == "respondida" and rec["limite"] == 80 and not rec["dudosa"]


# --- Servicio de notificaciones (REQ-0230, DEC-25) -------------------------------------------------------------

@pytest.fixture
def notificaciones(entorno, monkeypatch):
    return cargar_servicio("notificaciones", monkeypatch).Notificaciones()


def _aviso(nivel, mensaje, destino="operador", origen="prueba", **datos):
    return json.dumps({"instante": "2026-12-01T10:00:00.000Z", "origen": origen, "nivel": nivel,
                       "destino": destino, "mensaje": mensaje, "datos": datos}).encode()


def _reloj(srv, instante):
    srv.reloj("gemelo/sistema/activo/latido", json.dumps({"instante_simulado": instante}).encode())


def test_notificaciones_clasifica_y_reparte_por_rol(notificaciones):
    _reloj(notificaciones, "2026-12-01T10:00:00.000Z")
    for nivel in ("informacion", "aviso", "alarma"):
        notificaciones.entrada("", _aviso(nivel, f"Prueba de {nivel}"))
    notificaciones.entrada("", _aviso("alarma", "Servicio caído", destino="administrador"))
    operador = notificaciones.s.temas("gemelo/notificaciones/operador")
    administrador = notificaciones.s.temas("gemelo/notificaciones/administrador")
    assert [a["nivel"] for a in operador] == ["informacion", "aviso", "alarma"]
    # El administrador lo recibe todo; el operador, solo lo suyo
    assert len(administrador) == 4 and administrador[-1]["mensaje"] == "Servicio caído"
    assert operador[0]["instante"] == "2026-12-01T10:00:00.000Z"


def test_notificaciones_descarta_o_corrige_avisos_mal_formados(notificaciones):
    notificaciones.entrada("", b"no es json")
    notificaciones.entrada("", _aviso("aviso", "  "))
    notificaciones.entrada("", _aviso("urgente", "Nivel inventado", destino="nadie"))
    publicados = notificaciones.s.temas("gemelo/notificaciones/")
    assert len(publicados) == 1
    assert publicados[0]["nivel"] == "aviso" and publicados[0]["destino"] == "administrador"
    assert len(notificaciones.s.registros) == 3


def test_notificaciones_no_repite_el_mismo_aviso(notificaciones):
    _reloj(notificaciones, "2026-12-01T10:00:00.000Z")
    notificaciones.entrada("", _aviso("alarma", "Batería a 41.2 °C", destino="administrador"))
    _reloj(notificaciones, "2026-12-01T18:00:00.000Z")
    notificaciones.entrada("", _aviso("alarma", "Batería a 42.0 °C", destino="administrador"))
    notificaciones.entrada("", _aviso("alarma", "Batería a 43.5 °C", destino="administrador"))
    assert len(notificaciones.s.temas("gemelo/notificaciones/administrador")) == 1
    # Pasadas 24 h simuladas se vuelve a avisar, indicando cuántas veces se repitió
    _reloj(notificaciones, "2026-12-02T11:00:00.000Z")
    notificaciones.entrada("", _aviso("alarma", "Batería a 40.1 °C", destino="administrador"))
    avisos = notificaciones.s.temas("gemelo/notificaciones/administrador")
    assert len(avisos) == 2 and avisos[-1]["repeticiones"] == 2


def test_notificaciones_no_agrupa_las_preguntas(notificaciones):
    for _ in range(2):
        notificaciones.entrada("", _aviso("informacion", "¿Mañana vas a salir?", tipo="pregunta", id="PRE-20261202"))
    assert len(notificaciones.s.temas("gemelo/notificaciones/operador")) == 2


# --- Parada ordenada (DEC-27) ----------------------------------------------------------------------------------

class _ClienteFalso:
    def __init__(self):
        self.publicados = []

    def publish(self, tema, carga, qos=0, retain=False):
        self.publicados.append((tema, carga))


class _Mensaje:
    def __init__(self, tema, carga):
        self.topic, self.payload = tema, carga


def _servicio_real(monkeypatch):
    import gemelo.bus as bus
    monkeypatch.setattr(bus, "conectar", lambda *a, **k: _ClienteFalso())
    return bus, bus.Servicio("prueba")


def test_parada_reciente_detiene_el_servicio(entorno, monkeypatch):
    bus, s = _servicio_real(monkeypatch)
    s._al_recibir(None, None, _Mensaje(bus.T_PARADA, json.dumps({"instante": bus.ahora_utc()}).encode()))
    assert s.fin.is_set()


def test_parada_antigua_se_ignora(entorno, monkeypatch):
    bus, s = _servicio_real(monkeypatch)
    s._al_recibir(None, None, _Mensaje(bus.T_PARADA, json.dumps({"instante": "2026-01-01T00:00:00.000Z"}).encode()))
    assert not s.fin.is_set()
    assert any(b"ignorada" in c.encode() if isinstance(c, str) else b"ignorada" in c
               for _t, c in s.cliente.publicados)
