"""Pestaña «Aplicación» de los flujos del panel (la usa herramientas/panel_flujos.py).

Une la aplicación web del panel (servicios/nodered/app) con el bus del gemelo: reenvía por un WebSocket los
mensajes del bus y publica en el bus las órdenes de la aplicación, después de comprobarlas.
"""

HACIA = r'''// Reenvía a la aplicación los mensajes del bus del gemelo y guarda el último de cada tema, los últimos
// registros, los avisos del operador y del administrador (DEC-25) y las últimas 48 h del nivel, para la foto que
// recibe cada aplicación al conectarse.
const tema = msg.topic;
if (tema.startsWith("gemelo/bruto/")) return null;
let datos = msg.payload;
if (Buffer.isBuffer(datos)) datos = datos.toString();
if (typeof datos === "string") {
    try { datos = JSON.parse(datos); } catch (e) { return null; }
}
const foto = flow.get("foto", "disco") || {temas: {}, registro: [], avisos: [], historial: [], enchufado: 0, limite: null};
foto.supervision = foto.supervision || [];
if (tema === "gemelo/sistema/registro") {
    foto.registro.unshift(datos);
    foto.registro = foto.registro.slice(0, 60);
} else if (tema === "gemelo/notificaciones/operador") {
    foto.avisos.unshift(datos);
    foto.avisos = foto.avisos.slice(0, 20);
} else if (tema === "gemelo/notificaciones/administrador") {
    foto.supervision.unshift(datos);
    foto.supervision = foto.supervision.slice(0, 40);
} else if (tema === "gemelo/notificaciones/entrada") {
    // Los avisos sin repartir no se muestran: el servicio de notificaciones decide a quién van
} else if (!tema.startsWith("gemelo/sistema/latido/")) {
    foto.temas[tema] = datos;
}
const b = datos && datos.body;
if (b && tema === "gemelo/PHONE1/status/plugged") foto.enchufado = b.v === 1 ? 1 : 0;
if (b && tema === "gemelo/CHARGER1/limit/command/feedback") foto.limite = b.v;
if (b && tema === "gemelo/PHONE1/BAT1/level" && b.v !== null) {
    const h = foto.historial;
    // Si la simulación vuelve atrás en el tiempo, el histórico empieza de nuevo.
    if (h.length && Date.parse(b.ts) < Date.parse(h[h.length - 1][0])) h.length = 0;
    h.push([b.ts, b.v, foto.enchufado, foto.limite]);
    const corte = Date.parse(b.ts) - 48 * 3600e3;
    while (h.length && Date.parse(h[0][0]) < corte) h.shift();
}
flow.set("foto", foto, "disco");
return {payload: JSON.stringify({tipo: "msg", tema: tema, datos: datos})};
'''

DESDE = r'''// Órdenes de la aplicación. Cada una se comprueba y se publica en el tema que le corresponde, el mismo
// que usaba el panel anterior (lista de escritura del usuario «panel» en el bus).
let m;
try { m = JSON.parse(msg.payload); } catch (e) { return null; }
const sesion = msg._session;
const foto = flow.get("foto", "disco") || {temas: {}, registro: [], avisos: [], historial: []};
const reloj = foto.temas["gemelo/sistema/activo/latido"] || {};
const instante = reloj.instante_simulado || new Date().toISOString();
const senal = (t, v) => JSON.stringify({type: "tag", body: {t: t, v: v, q: 0, k: 0, ts: instante}});
const n = (context.get("n") || 0) + 1;
context.set("n", n);
const sufijo = String(n).padStart(4, "0");
const nota = (texto) => ({payload: JSON.stringify({tipo: "nota", texto: texto}), _session: sesion});

switch (m.tipo) {
    case "hola":
        return [{payload: JSON.stringify(Object.assign({tipo: "foto"}, foto)), _session: sesion}, null];
    case "riesgo":
        if (![30, 90, 365].includes(m.valor)) return null;
        // Retenida para que el servicio de decisión la recupere al reiniciarse.
        return [null, {topic: "gemelo/GD/USER1/risk", payload: senal("GD.USER1.risk", m.valor), retain: true}];
    case "respuesta":
        if (!m.id || !["si", "no"].includes(m.valor)) return null;
        return [null, {topic: "gemelo/notificaciones/respuesta", retain: false,
                       payload: JSON.stringify({id: m.id, respuesta: m.valor, instante: new Date().toISOString()})}];
    case "simulacion": {
        const control = {id: "SIM-APP-" + sufijo};
        if (m.campo === "velocidad" && [1, 60, 360, 1440, 2880].includes(m.valor)) control.velocidad = m.valor;
        else if (m.campo === "pausa" && typeof m.valor === "boolean") control.pausa = m.valor;
        else return null;
        return [null, {topic: "gemelo/sistema/simulacion", payload: JSON.stringify(control), retain: false}];
    }
    case "evento": {
        // Evento del día siguiente en hora peninsular (GDB-IDS-CAL, tabla 6). Las horas antes de las 7:00
        // son de la madrugada posterior.
        const cal = foto.temas["gemelo/USER1/CAL1/events/tomorrow"];
        const actividades = ["social", "cena", "cine", "noche_fuera", "salida_corta", "dia_fuera", "gimnasio",
                             "clase", "clase_datos", "carplay"];
        const titulo = String(m.titulo || "").trim().slice(0, 60);
        if (!cal || !cal.body) return [nota("Todavía no hay calendario."), null];
        if (!titulo || !actividades.includes(m.actividad) || !/^\d{2}:\d{2}$/.test(m.inicio || "") ||
            !(m.duracion > 0 && m.duracion <= 24)) return [nota("Revisa los datos del evento."), null];
        const madrid = (d) => new Date(d.toLocaleString("en-US", {timeZone: "Europe/Madrid"}));
        const t = madrid(new Date(cal.body.ts));
        const dia = new Date(Date.UTC(t.getFullYear(), t.getMonth(), t.getDate() + (t.getHours() < 7 ? 0 : 1)));
        const [h, mi] = m.inicio.split(":").map(Number);
        let inicio = new Date(Date.UTC(dia.getUTCFullYear(), dia.getUTCMonth(), dia.getUTCDate() + (h < 7 ? 1 : 0), h, mi));
        const desfase = madrid(inicio).getTime() - new Date(inicio.toLocaleString("en-US", {timeZone: "UTC"})).getTime();
        inicio = new Date(inicio.getTime() - desfase);
        const fin = new Date(inicio.getTime() + m.duracion * 3600 * 1000);
        const v = {id: "EVT-APP-" + sufijo, inicio: inicio.toISOString(), fin: fin.toISOString(), titulo: titulo,
                   actividad: m.actividad};
        return [nota("Evento «" + titulo + "» enviado al calendario."),
                {topic: "gemelo/USER1/CAL1/event/command", payload: senal("USER1.CAL1.event.command", v), retain: false}];
    }
    default:
        return null;
}
'''


def nodos_aplicacion() -> list[dict]:
    """Nodos de la pestaña «Aplicación»."""
    return [
        {"id": "app-pestana", "type": "tab", "label": "Aplicación", "disabled": False,
         "info": "Une la aplicación web del panel (servicios/nodered/app) con el bus del gemelo mediante un WebSocket."},
        {"id": "app-ws", "type": "websocket-listener", "path": "/ws/gemelo", "wholemsg": "false"},
        {"id": "app-in-bus", "type": "mqtt in", "z": "app-pestana", "name": "gemelo/#", "topic": "gemelo/#", "qos": "1",
         "datatype": "auto-detect", "broker": "bus-gemelo", "nl": False, "rap": True, "rh": 0, "inputs": 0,
         "x": 120, "y": 80, "wires": [["app-f-hacia"]]},
        {"id": "app-f-hacia", "type": "function", "z": "app-pestana", "name": "Hacia la aplicación", "func": HACIA,
         "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 340, "y": 80, "wires": [["app-ws-out"]]},
        {"id": "app-ws-out", "type": "websocket out", "z": "app-pestana", "name": "Aplicación", "server": "app-ws",
         "client": "", "x": 600, "y": 80, "wires": []},
        {"id": "app-ws-in", "type": "websocket in", "z": "app-pestana", "name": "Aplicación", "server": "app-ws",
         "client": "", "x": 120, "y": 180, "wires": [["app-f-desde"]]},
        {"id": "app-f-desde", "type": "function", "z": "app-pestana", "name": "Desde la aplicación", "func": DESDE,
         "outputs": 2, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
         "x": 340, "y": 180, "wires": [["app-ws-out"], ["app-out-bus"]]},
        {"id": "app-out-bus", "type": "mqtt out", "z": "app-pestana", "name": "Órdenes de la aplicación", "topic": "",
         "qos": "1", "retain": "", "respTopic": "", "contentType": "", "userProps": "", "correl": "", "expiry": "",
         "broker": "bus-gemelo", "x": 620, "y": 200, "wires": []},
    ]
