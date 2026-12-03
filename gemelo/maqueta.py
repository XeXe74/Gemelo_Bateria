"""Lectura de la maqueta digital (GDB-MAQ, maqueta/maqueta.json) por los servicios y la simulación por lotes.

La maqueta es la fuente de los datos del activo que usan los modelos: la salud as-built de la batería, el umbral
y el coste de su sustitución, la antelación del aviso de mantenimiento, los límites que admite el cargador y su
límite por defecto. También recoge la versión de cada modelo y el historial de configuración, en el que se
registran las sustituciones de la batería. Así, un cambio en el activo se hace en un único sitio, la maqueta, y no
en el código.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

RUTA = Path(os.environ.get("MAQUETA", Path(__file__).resolve().parent.parent / "maqueta" / "maqueta.json"))


@dataclass(frozen=True)
class Sustitucion:
    fecha: str  # aaaa-mm-dd
    detalle: str
    salud_pct: int | None


@dataclass(frozen=True)
class Configuracion:
    version: str
    salud_inicial: int  # salud as-built de BAT1 (%)
    umbral_sustitucion: int  # salud por debajo de la que se sustituye BAT1 (%)
    coste_sustitucion: float  # €
    aviso_previo_dias: int  # antelación del aviso de la tarea MNT-01
    limites: tuple[int, ...]  # límites que admite CHARGER1
    limite_por_defecto: int
    versiones_modelos: dict[str, str]
    sustituciones: tuple[Sustitucion, ...]  # sustituciones de BAT1 registradas en el historial

    @property
    def euros_por_punto(self) -> float:
        return self.coste_sustitucion / (100 - self.umbral_sustitucion)


def _elemento(datos: dict, ident: str) -> dict:
    return next(e for e in datos["elementos"] if e["id"] == ident)


def cargar(ruta: Path | str = RUTA) -> Configuracion:
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    bat = _elemento(datos, "BAT1")["atributos"]
    cargador = _elemento(datos, "CHARGER1")["atributos"]
    mnt = next(t for t in _elemento(datos, "BAT1")["tareas_de_mantenimiento"] if t["id"] == "MNT-01")
    sustituciones = tuple(
        Sustitucion(h["fecha"], h.get("detalle", ""), h.get("salud_pct"))
        for h in datos["configuracion"]["historial"]
        if h.get("tipo") == "sustitucion" and "BAT1" in h["elemento"])
    return Configuracion(
        version=datos["version"],
        salud_inicial=int(bat["as_built"]["salud_pct"]),
        umbral_sustitucion=int(bat["umbral_de_sustitucion_pct"]),
        coste_sustitucion=float(bat["coste_de_sustitucion_eur"]),
        aviso_previo_dias=int(mnt["aviso_previo_dias"]),
        limites=tuple(sorted(int(x) for x in cargador["limites_admitidos_pct"])),
        limite_por_defecto=int(cargador["limite_por_defecto_pct"]),
        versiones_modelos={m["id"]: m["version"] for m in datos["modelos"]},
        sustituciones=sustituciones,
    )
