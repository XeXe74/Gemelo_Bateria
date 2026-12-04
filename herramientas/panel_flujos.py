"""Genera los flujos del panel de Node-RED (servicios/nodered/flujos/flows.json).

Uso (desde la carpeta Gemelo_Bateria):
    .venv/Scripts/python herramientas/panel_flujos.py

El panel es la aplicación web de servicios/nodered/app (DEC-24). Node-RED la sirve, la une con el bus del gemelo
(pestaña «Aplicación», en herramientas/panel_aplicacion.py) y publica su propio estado y su latido (pestaña
«Panel del gemelo»). El primer panel, hecho con Node-RED Dashboard en /dashboard, se retiró el 04/12/2026 al
cubrir la aplicación todas sus funciones (DEC-28). Si se edita el flujo desde el editor de Node-RED, volver a
ejecutar este script descarta esos cambios.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "servicios" / "nodered" / "flujos"
Z = "flujo-panel"

nodos = []


def nodo(**n):
    nodos.append(n)
    return n["id"]


# --- Conexión con el bus del gemelo ---------------------------------------------------------
nodo(id=Z, type="tab", label="Panel del gemelo", disabled=False,
     info="Estado y latido del panel (PAN). Se genera con herramientas/panel_flujos.py.")
# Conexión cifrada con TLS: se comprueba que el certificado del bus está firmado por la autoridad propia del
# proyecto (volumen «certificados») y corresponde al nombre «mosquitto» (DEC-18).
nodo(id="tls-bus", type="tls-config", name="Autoridad de certificación del gemelo", cert="", key="",
     ca="/certificados/ca.crt", certname="", keyname="", caname="", servername="mosquitto", verifyservercert=True,
     alpnprotocol="")
nodo(id="bus-gemelo", type="mqtt-broker", name="Bus del gemelo", broker="mosquitto", port="8883", clientid="panel",
     autoConnect=True, usetls=True, tls="tls-bus", protocolVersion="5", keepalive="30", cleansession=False, autoUnsubscribe=True,
     birthTopic="gemelo/sistema/estado/panel", birthQos="1", birthRetain="true",
     birthPayload='{"estado":"activo"}', birthMsg={},
     closeTopic="gemelo/sistema/estado/panel", closeQos="1", closeRetain="true",
     closePayload='{"estado":"detenido"}', closeMsg={},
     willTopic="gemelo/sistema/estado/panel", willQos="1", willRetain="true",
     willPayload='{"estado":"caido"}', willMsg={}, userProps="", sessionExpiry="86400")

# --- Latido del propio panel (DD-14) ------------------------------------------------------------
nodo(id="i-latido", type="inject", z=Z, name="cada 10 s", props=[{"p": "payload"}], repeat="10", crontab="",
     once=True, onceDelay="1", topic="", payload="", payloadType="date", x=180, y=60, wires=[["f-latido-panel"]])
nodo(id="f-latido-panel", type="function", z=Z, name="Latido del panel",
     func='msg.payload = JSON.stringify({instante_real: new Date().toISOString()});\nreturn msg;', outputs=1,
     timeout=0, noerr=0, initialize="", finalize="", libs=[], x=400, y=60, wires=[["out-latido"]])
nodo(id="out-latido", type="mqtt out", z=Z, name="gemelo/sistema/latido/panel", topic="gemelo/sistema/latido/panel",
     qos="1", retain="false", respTopic="", contentType="", userProps="", correl="", expiry="", broker="bus-gemelo",
     x=650, y=60, wires=[])

# Pestaña «Aplicación»: une la aplicación web del panel con el bus (DEC-24)
from panel_aplicacion import nodos_aplicacion  # noqa: E402

nodos += nodos_aplicacion()

SALIDA.mkdir(parents=True, exist_ok=True)
# Saltos de línea LF también en Windows, como el resto del repositorio
(SALIDA / "flows.json").write_text(json.dumps(nodos, ensure_ascii=False, indent=4) + "\n", encoding="utf-8",
                                   newline="\n")
# Credenciales del bus: solo los nombres de las variables de entorno, que Node-RED sustituye al cargar.
(SALIDA.parent / "flows_cred.json").write_text(json.dumps(
    {"bus-gemelo": {"user": "${BUS_USUARIO}", "password": "${BUS_CLAVE}"}}, indent=4) + "\n", encoding="utf-8",
    newline="\n")
print(f"Generados {len(nodos)} nodos en {SALIDA / 'flows.json'}")
