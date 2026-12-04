"""Servicio de notificaciones (GDB-DIS, componente NOT; REQ-0230; DEC-25).

Recibe en gemelo/notificaciones/entrada los avisos de cualquier componente y:
    1. comprueba cada aviso y lo clasifica en información, aviso o alarma. Si el nivel no es válido, se trata como
       aviso y se anota en el registro, para que no se pierda;
    2. decide a qué rol va dirigido: el operador (el usuario) solo recibe lo que le afecta, como la pregunta del día
       o el aviso de sustitución de la batería; el administrador recibe todos los avisos, también los del
       operador, para su vista de supervisión;
    3. no repite el mismo aviso: si un componente envía otra vez el mismo mensaje (sin contar las cifras) en menos
       de 24 h simuladas, no se vuelve a publicar, y cuando pasa ese plazo se publica indicando cuántas veces se
       repitió. Las preguntas al usuario nunca se agrupan;
    4. marca cada aviso con el instante simulado, que es el que ve el usuario en el panel.
Los avisos se publican en gemelo/notificaciones/operador y gemelo/notificaciones/administrador, donde los recoge el
panel, y el histórico los guarda. La respuesta del usuario a una pregunta no pasa por aquí: el panel la publica en
gemelo/notificaciones/respuesta y la recibe directamente el servicio de decisión, que es quien preguntó.
"""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import timedelta
from pathlib import Path

from gemelo import senales as S
from gemelo.bus import T_NOTIFICACION, Servicio

T_OPERADOR = "gemelo/notificaciones/operador"
T_ADMINISTRADOR = "gemelo/notificaciones/administrador"
T_RELOJ = "gemelo/sistema/activo/latido"
NIVELES = ("informacion", "aviso", "alarma")
DESTINOS = ("operador", "administrador")
VENTANA = timedelta(hours=24)  # plazo en el que no se repite un mismo aviso (tiempo simulado)
CIFRAS = re.compile(r"\d+(?:[.,]\d+)?")


class Notificaciones:
    def __init__(self):
        self.s = Servicio("notificaciones", [T_NOTIFICACION, T_RELOJ])
        self.s.al_recibir(T_NOTIFICACION, self.entrada)
        self.s.al_recibir(T_RELOJ, self.reloj)
        self.lock = threading.Lock()
        self.instante_simulado: str | None = None
        self.ruta_estado = Path(os.environ.get("ESTADO", "/datos/notificaciones.json"))
        # Por cada aviso ya publicado: cuándo se publicó (simulado) y cuántas veces se ha repetido desde entonces
        self.vistos: dict[str, dict] = self._leer_estado()
        self.contador = 0

    def _leer_estado(self) -> dict:
        try:
            return json.loads(self.ruta_estado.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _guardar_estado(self) -> None:
        self.ruta_estado.parent.mkdir(parents=True, exist_ok=True)
        self.ruta_estado.write_text(json.dumps(self.vistos, ensure_ascii=False), encoding="utf-8")

    def reloj(self, _tema: str, carga: bytes) -> None:
        try:
            m = json.loads(carga)
        except ValueError:
            return
        if isinstance(m, dict) and isinstance(m.get("instante_simulado"), str):
            self.instante_simulado = m["instante_simulado"]

    def entrada(self, _tema: str, carga: bytes) -> None:
        try:
            m = json.loads(carga)
        except ValueError:
            self.s.registro("aviso", f"Aviso descartado: no es JSON ({carga[:120]!r})")
            return
        mensaje = m.get("mensaje") if isinstance(m, dict) else None
        if not isinstance(mensaje, str) or not mensaje.strip():
            self.s.registro("aviso", f"Aviso descartado: sin mensaje ({str(m)[:120]})")
            return
        origen = str(m.get("origen") or "desconocido")
        nivel = m.get("nivel")
        if nivel not in NIVELES:
            self.s.registro("aviso", f"Aviso de {origen} con un nivel no válido ({nivel!r}): se clasifica como aviso")
            nivel = "aviso"
        # Sin un destino válido, el aviso va solo al administrador
        destino = m.get("destino") if m.get("destino") in DESTINOS else "administrador"
        datos = m.get("datos") if isinstance(m.get("datos"), dict) else {}
        pregunta = datos.get("tipo") == "pregunta"

        with self.lock:
            ahora = self.instante_simulado or S.ahora_utc()
            repeticiones = 0
            if not pregunta:
                clave = "|".join((origen, nivel, destino, CIFRAS.sub("#", mensaje)))
                visto = self.vistos.get(clave)
                if visto and abs(S.leer_iso(ahora) - S.leer_iso(visto["instante"])) < VENTANA:
                    visto["repeticiones"] += 1
                    self._guardar_estado()
                    return
                repeticiones = visto["repeticiones"] if visto else 0
                self.vistos[clave] = {"instante": ahora, "repeticiones": 0}
                # Se olvidan los avisos de hace más de una semana, para que el fichero no crezca
                limite = S.leer_iso(ahora) - timedelta(days=7)
                self.vistos = {k: v for k, v in self.vistos.items() if S.leer_iso(v["instante"]) >= limite}
                self._guardar_estado()
            self.contador += 1
            aviso = {
                "id": f"NOT-{S.leer_iso(ahora):%Y%m%d%H%M%S}-{self.contador:04d}",
                "instante": ahora, "instante_real": m.get("instante") or S.ahora_utc(), "origen": origen,
                "nivel": nivel, "destino": destino, "mensaje": mensaje.strip(), "datos": datos,
                "repeticiones": repeticiones,
            }
        texto = json.dumps(aviso, ensure_ascii=False)
        if destino == "operador":
            self.s.publicar(T_OPERADOR, texto)
        self.s.publicar(T_ADMINISTRADOR, texto)

    def ejecutar(self) -> None:
        self.s.ejecutar()


if __name__ == "__main__":
    Notificaciones().ejecutar()
