# Versiones del gemelo

Registro de las versiones desplegadas del gemelo digital de la batería (plan de sostenimiento GDB-SOS, apartado 4).
Cada versión se identifica con una etiqueta de git (`v1.0`, `v1.1`…) y se instala completa, con todos sus
servicios, el histórico y el panel. El primer número cambia cuando cambian las interfaces o el formato de los datos
guardados, ya que entonces una copia de una versión anterior no se puede restaurar sin adaptarla.

Para volver a una versión: `git checkout <etiqueta>` y `.\herramientas\gemelo.ps1 restaurar -Copia <copia hecha con
esa versión>` (la carpeta de cada copia guarda en `version_git.txt` el código con el que se hizo).

## v1.0 · 06/12/2026

Primera versión completa, verificada en el informe de pruebas (GDB-VER 1.2).

- **Cambios.** Todo el sistema: activo simulado, conector, histórico, servicios de modelos, decisión y
  notificaciones, y panel con los tres roles. Decisiones DEC-01 a DEC-36.
- **Modelos** (`maqueta/maqueta.json`, maqueta 1.6): MOD-001 v1.2 (uso), MOD-002 v1.1 (degradación) y
  MOD-003 v1.2 (decisión).
- **Imágenes propias:** `gdb/simulador:0.1`, `gdb/conector:0.1`, `gdb/modelos:0.4`, `gdb/notificaciones:0.1`,
  `gdb/decision:0.2` y `gdb/panel:0.3`.
- **Terceros:** `eclipse-mosquitto:2.0.21`, `influxdb:2.7.11`, `telegraf:1.33.1`, `nodered/node-red:4.0.9`,
  `python:3.13.7-slim` (base de los servicios propios y de los certificados) y three.js r187 (en el panel).
  Bibliotecas de Python de los servicios: numpy 2.5.4, pandas 3.1.1, PyYAML 6.0.3, openpyxl 3.1.5,
  paho-mqtt 2.1.0 y tzdata 2025.2 (cada servicio instala solo las suyas, en `servicios/*/requirements.txt`).
- **Incidencias abiertas:** acciones H-01 a H-04 del informe de pruebas (GDB-SOS, apartado 6).
