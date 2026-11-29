"""Descarga los datos de calibración del modelo de degradación (MOD-002) que no se guardan en el repositorio.

Ensayos de almacenamiento de WMG (AK y Widanage, 2024), registro de Zenodo 14577286: un ZIP de 10,3 GB del
que solo hacen falta los 39 ficheros de resultados analizados (calAnal_<nivel>Per_<temp>degC.mat, unos 1000 MB).
El script lee el índice del ZIP con peticiones de rango HTTP y baja solo esos ficheros. Usan la compresión
Deflate64, que Python no admite, por lo que se extraen con 7-Zip (C:\\Program Files\\7-Zip\\7z.exe), que además
comprueba el CRC de cada uno.

Los ficheros se guardan en descargas_por_revisar/wmg/ y no se abren: hay que analizarlos con el antivirus y
después moverlos a data/ensayos/wmg/. El resto de datos de calibración sí está en el repositorio: el artículo de
Preger et al. (2020) en referencias/, del que calibracion/sandia_figura_s1e.py extrae la figura S1e.

Uso (desde la carpeta Gemelo_Bateria): .venv/Scripts/python herramientas/descargar_datos.py
"""
from __future__ import annotations

import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://zenodo.org/api/records/14577286/files/Calendar%20ageing%20dataset.zip/content"
PATRON = re.compile(r"Analysed MAT files/calAnal_\d+Per_\d+degC\.mat$")
DESTINO = RAIZ / "descargas_por_revisar" / "wmg"
SIETE_ZIP = Path(r"C:\Program Files\7-Zip\7z.exe")


def rango(ini: int, fin: int) -> bytes:
    req = urllib.request.Request(URL, headers={"Range": f"bytes={ini}-{fin}", "User-Agent": "descarga-datos"})
    with urllib.request.urlopen(req, timeout=300) as r:
        if r.status != 206:
            raise RuntimeError(f"El servidor no admite descargas parciales (HTTP {r.status})")
        return r.read()


def indice() -> list[dict]:
    """Entradas del directorio central del ZIP (con las extensiones ZIP64)."""
    req = urllib.request.Request(URL, headers={"Range": "bytes=0-0", "User-Agent": "descarga-datos"})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers["Content-Range"].split("/")[1])
    cola = rango(max(0, total - 70000), total - 1)
    i = cola.rfind(b"PK\x05\x06")
    _, cd_tam, cd_off = struct.unpack("<HII", cola[i + 10:i + 20])
    j = cola.rfind(b"PK\x06\x06")
    if j >= 0:
        _, cd_tam, cd_off = struct.unpack("<QQQ", cola[j + 32:j + 56])
    cd = rango(cd_off, cd_off + cd_tam - 1)
    entradas, k = [], 0
    while cd[k:k + 4] == b"PK\x01\x02":
        comp, descomp = struct.unpack("<II", cd[k + 20:k + 28])
        ln, le, lc = struct.unpack("<HHH", cd[k + 28:k + 34])
        (off,) = struct.unpack("<I", cd[k + 42:k + 46])
        nombre = cd[k + 46:k + 46 + ln].decode("utf-8", "replace")
        extra, e = cd[k + 46 + ln:k + 46 + ln + le], 0
        while e + 4 <= len(extra):
            hid, hl = struct.unpack("<HH", extra[e:e + 4])
            if hid == 1:
                vals, p = [], e + 4
                for v in (descomp, comp, off):
                    if v == 0xFFFFFFFF:
                        vals.append(struct.unpack("<Q", extra[p:p + 8])[0])
                        p += 8
                    else:
                        vals.append(v)
                descomp, comp, off = vals
            e += 4 + hl
        entradas.append({"nombre": nombre, "comprimido": comp, "tamano": descomp, "offset": off})
        k += 46 + ln + le + lc
    return entradas


def extraer(entrada: dict, destino: Path) -> None:
    """Baja la parte del fichero, la envuelve en un ZIP de un solo fichero y la extrae con 7-Zip."""
    cab = rango(entrada["offset"], entrada["offset"] + 29)
    ln, le = struct.unpack("<HH", cab[26:30])
    local = rango(entrada["offset"], entrada["offset"] + 30 + ln + le + entrada["comprimido"] - 1)
    version, flags, metodo, hora, fecha, crc, comp, descomp = struct.unpack("<HHHHHIII", local[4:26])
    central = (b"PK\x01\x02" + struct.pack("<HHHHHHIIIHHHHHII", 20, version, flags, metodo, hora, fecha, crc, comp,
                                            descomp, ln, 0, 0, 0, 0, 0, 0) + local[30:30 + ln])
    fin = b"PK\x05\x06" + struct.pack("<HHHHIIH", 0, 0, 1, 1, len(central), len(local), 0)
    with tempfile.TemporaryDirectory() as tmp:
        mini = Path(tmp) / "uno.zip"
        mini.write_bytes(local + central + fin)
        r = subprocess.run([str(SIETE_ZIP), "e", str(mini), f"-o{tmp}", "-y"], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"7-Zip no pudo extraer {entrada['nombre']}: {r.stdout}{r.stderr}")
        extraido = Path(tmp) / Path(entrada["nombre"]).name
        if extraido.stat().st_size != entrada["tamano"]:
            raise RuntimeError(f"Tamaño incorrecto en {entrada['nombre']}")
        shutil.move(str(extraido), str(destino))


def main() -> None:
    if not SIETE_ZIP.exists():
        sys.exit(f"Hace falta 7-Zip en {SIETE_ZIP}")
    DESTINO.mkdir(parents=True, exist_ok=True)
    elegidas = [e for e in indice() if PATRON.search(e["nombre"])]
    print(f"{len(elegidas)} ficheros, {sum(e['comprimido'] for e in elegidas) / 1e6:.0f} MB")
    for e in elegidas:
        destino = DESTINO / Path(e["nombre"]).name
        if destino.exists() and destino.stat().st_size == e["tamano"]:
            continue
        extraer(e, destino)
        print("descargado", destino.name)
    print(f"Listo. Analiza {DESTINO} con el antivirus y después mueve los ficheros a data/ensayos/wmg/.")


if __name__ == "__main__":
    main()
