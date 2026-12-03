"""Utilidades comunes de las pruebas automáticas (se ejecutan con «python -m pytest» desde Gemelo_Bateria).

Los servicios se cargan con un bus falso, que guarda lo que publican en lugar de enviarlo, para poder probar su
lógica sin Mosquitto.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))


class BusFalso:
    """Sustituye a gemelo.bus.Servicio y a gemelo.bus.conectar."""

    def __init__(self, nombre="falso", suscripciones=None, *args, **kwargs):
        self.nombre = nombre
        self.publicados: list[tuple[str, object]] = []
        self.registros: list[tuple[str, str]] = []
        self.avisos: list[dict] = []
        self.al_conectar = None
        self.on_message = None
        self.cliente = self

    # Servicio
    def al_recibir(self, filtro, funcion):
        pass

    def publicar(self, tema, carga, retener=False):
        self.publicados.append((tema, json.loads(carga)))

    def registro(self, gravedad, mensaje):
        self.registros.append((gravedad, mensaje))

    def notificar(self, nivel, mensaje, destino="operador", **datos):
        self.avisos.append({"nivel": nivel, "mensaje": mensaje, "destino": destino, **datos})

    # Cliente MQTT
    def publish(self, tema, carga, qos=0, retain=False):
        self.publicados.append((tema, json.loads(carga)))

    def is_connected(self):
        return True

    def temas(self, prefijo: str) -> list:
        return [c for t, c in self.publicados if t.startswith(prefijo)]


def cargar_servicio(nombre: str, monkeypatch):
    """Carga servicios/<nombre>/servicio.py con el bus falso."""
    import gemelo.bus as bus
    monkeypatch.setattr(bus, "Servicio", BusFalso)
    monkeypatch.setattr(bus, "conectar", lambda *a, **k: BusFalso("activo"))
    spec = importlib.util.spec_from_file_location(f"servicio_{nombre}", RAIZ / "servicios" / nombre / "servicio.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def entorno(monkeypatch, tmp_path):
    monkeypatch.setenv("ESTADO", str(tmp_path / "estado"))
    monkeypatch.setenv("BUS_USUARIO", "prueba")
    monkeypatch.setenv("BUS_CLAVE", "prueba")
    monkeypatch.setenv("ACTIVO_USUARIO", "prueba")
    monkeypatch.setenv("ACTIVO_CLAVE", "prueba")
    return tmp_path
