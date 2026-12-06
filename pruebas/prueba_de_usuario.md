# Prueba de usuario con los escenarios del CONOPS

Validación de los servicios con su usuario: el propietario del móvil recorre en el panel los siete escenarios del
concepto de operación (GDB-CONOPS, apartado 5) y anota si el gemelo hace lo que se espera y si le resulta útil.
Cubre además los requisitos que se verifican por demostración.

**Preparación**

- Entorno de desarrollo en marcha (`.\herramientas\gemelo.ps1 estado -Entorno desarrollo`) y panel en
  http://127.0.0.1:1880/gemelo/. Las contraseñas de los tres usuarios están en el `.env` (`PANEL_CLAVE_*`).
- La velocidad y la pausa solo las ve el administrador. Para mirar algo con calma, pausa la simulación o baja la
  velocidad a «1 hora por minuto».
- En cada escenario, anota **Resultado** (sale bien o no, y qué ha pasado) y **Utilidad** (de 1 a 5, y un
  comentario si quieres). Basta con escribirlo en el chat siguiendo los números.

| Fecha | Hora de inicio | Hora de fin | Navegador |
|---|---|---|---|
| | | | |

---

## 1. Roles y acceso (REQ-0290, REQ-0410)

1. Entra como **lector**. Comprueba que ves el estado, la decisión y la salud, pero que no puedes añadir eventos,
   cambiar el riesgo ni responder preguntas.
2. Sal y entra como **operador**. Comprueba que ya puedes añadir eventos, cambiar el riesgo y responder, pero que
   no ves la administración (el engranaje) ni la velocidad.
3. Sal y entra como **administrador**. Comprueba que ves además el engranaje, la pausa y la velocidad.
4. Estrecha la ventana del navegador hasta el ancho de una tableta y de un móvil (o pulsa F12 y el icono del
   móvil). Comprueba que la página se reorganiza y que no se pierde ninguna función.

- Resultado:
- Utilidad:

## 2. ESC-06 · Demostración (REQ-0090)

Como administrador, pon «1 día cada 30 s» y observa dos o tres días seguidos.

1. El nivel, el estado del cargador y el límite aplicado cambian en la tarjeta «Batería ahora», en la escena 3D y
   en la gráfica a medida que pasa el tiempo.
2. Por la noche, el móvil se enchufa, la batería sube hasta el límite y se para ahí.

- Resultado:
- Utilidad:

## 3. ESC-01 · Noche de un día normal (REQ-0400)

Pausa justo después de una decisión nocturna (de madrugada, con el cable conectado).

1. La tarjeta «Decisión de esta noche» indica el límite elegido, para qué día es, la hora de corte y el consumo
   previsto.
2. La explicación dice en qué se basa: los eventos del día siguiente, el consumo previsto y el riesgo de cada
   límite (las barras de colores).
3. Reanuda y comprueba que la carga se corta en ese límite.

- Resultado:
- Utilidad: ¿entiendes por qué ha elegido ese límite?

## 4. ESC-02 · Víspera de un día exigente (REQ-0110, REQ-0140)

Pausa una tarde, a partir de las 18:00.

1. La tarjeta pasa a llamarse «Previsión para esta noche» y adelanta el límite y la hora de corte de esta noche.
2. Como operador o administrador, pulsa «+ Añadir» en «Mañana en el calendario» y añade una **Salida nocturna**
   o un **Día fuera** largo para mañana.
3. Comprueba que el evento aparece en el calendario y que la previsión de esta noche sube a un límite más alto.

- Límite previsto antes y después del evento:
- Resultado:
- Utilidad:

## 5. ESC-03 · Imprevisto

1. Con la simulación en marcha, observa un día con un imprevisto (se nota porque el nivel baja más deprisa de lo
   habitual por la tarde o la noche sin que haya nada en el calendario).
2. Comprueba si, aun así, el día termina sin bajar del 5 % fuera de casa gracias al margen del límite (en la
   gráfica o en el histórico). Si baja, anótalo: es uno de los incidentes que cuenta la evaluación.
3. Piensa si en la vida real apuntarías los planes en el calendario para que el gemelo los tenga en cuenta.

- Resultado:
- Utilidad:

## 6. ESC-04 · Decisión dudosa (REQ-0120)

Deja la simulación a «1 día cada 30 s» hasta que aparezca la tarjeta «El gemelo te pregunta» (suele pasar unas
dos veces al mes simulado). Entonces pausa.

1. La pregunta se entiende y ofrece «Sí» y «No».
2. Responde y comprueba que la previsión de esta noche cambia según la respuesta.
3. Comprueba que no aparece una segunda pregunta el mismo día.

- Pregunta que apareció y respuesta:
- Resultado:
- Utilidad:

## 7. Riesgo aceptado (REQ-0150)

1. Cambia el riesgo de 90 a 30 días y deja pasar dos o tres noches: los límites deberían bajar.
2. Cámbialo a 365 días: los límites deberían subir. Vuelve a dejarlo en 90 días.

- Resultado:
- Utilidad: ¿se entiende qué significa el riesgo?

## 8. ESC-05 · Seguimiento de la salud (REQ-0100)

1. En «Salud de la batería», comprueba la salud estimada con su intervalo, la fecha prevista para llegar al 80 %
   con el gemelo y cargando siempre al 100 %, y la vida ganada.
2. Pulsa «Ver histórico» y prueba «7 días», «30 días» y «Todo». Comprueba el nivel con el límite de cada noche, la
   salud y la lista de decisiones con su explicación.

- Resultado:
- Utilidad:

## 9. ESC-07 · Fallo de un servicio (REQ-0210)

Como administrador, abre la administración (el engranaje).

1. En PowerShell, desde la carpeta del proyecto, para el conector:
   `docker compose -p gdb-desarrollo -f docker-compose.yml -f docker-compose.desarrollo.yml stop conector`
2. Comprueba que en «Servicios» el conector aparece caído, que la pastilla del activo deja de decir «Activo
   conectado» y que el registro del sistema anota la parada.
3. Vuelve a arrancarlo con el mismo comando cambiando `stop` por `start` y comprueba que todo vuelve a verde.

- Resultado:
- Utilidad:

---

## Valoración final

- ¿Usarías el gemelo con tu móvil real? ¿Por qué?
- Lo que más te ha servido:
- Lo que cambiarías:
