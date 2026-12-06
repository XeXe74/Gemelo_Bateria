# Prueba de usuario con los escenarios del CONOPS (PRU-10) · 06/12/2026

Recorrido de los apartados de `pruebas/prueba_de_usuario.md` en el entorno de desarrollo, con el panel en
http://127.0.0.1:1880/gemelo/ y el activo simulado (semilla de uso 0). Las comprobaciones de funcionamiento se hicieron
manejando el panel en Google Chrome sin ventana, controlado desde un script por su protocolo de depuración (clics
reales del ratón, lectura de lo que muestra la página y capturas). Las preguntas de utilidad las respondió el
propietario del móvil, que es el usuario del gemelo.

| Fecha | Hora de inicio | Hora de fin | Navegador | Periodo simulado recorrido |
|---|---|---|---|---|
| 06/12/2026 | 18:27 | 19:05 | Google Chrome (1600 × 1000, 820 × 1180 y 390 × 844) | 04/10/2027 – 24/10/2027 |

Capturas en `prueba_de_usuario_20261206/`.

## Resultados

| Apartado | Requisitos | Resultado | Utilidad |
|---|---|---|---|
| 1. Roles y acceso | REQ-0290, REQ-0410 | Sale bien. El lector ve el estado, la decisión y la salud, pero no el botón de añadir eventos, la administración, la pausa ni la velocidad, y los botones del riesgo no responden a su clic. Una orden de riesgo enviada a mano por el WebSocket con su sesión se rechaza («Tu usuario no tiene permiso para esta acción») y queda en el registro de auditoría («Orden «riesgo» rechazada para el rol lector»). El operador puede añadir eventos y responder; solo el administrador ve el engranaje, la pausa y la velocidad. En tableta (820 px) la escena pasa arriba y las columnas debajo; en móvil (390 px) queda una sola columna, con todas las funciones. En móvil la escena salía 8 px por cada lado y la página se desplazaba de lado (H-10, corregido y comprobado: 390 px de contenido en 390 px de pantalla). | — |
| 2. ESC-06 · Demostración | REQ-0090 | Sale bien. A «1 día cada 30 s», durante 2,5 días simulados el nivel, el cargador, el modo Dormir y el límite cambian a la vez en la tarjeta, en las etiquetas de la escena 3D y en la gráfica. Cada noche la carga se detiene en el límite: el 08/10 en el 100 %, el 10/10 y el 11/10 en el 80 %. | — |
| 3. ESC-01 · Noche de un día normal | REQ-0400 | Funciona: la tarjeta indica el límite (80 %), el día, la hora de corte (02:15), el consumo previsto (117 %), la explicación y la probabilidad de incidente de cada límite, y la carga se corta en el 80 %. El usuario no entiende por qué se elige ese límite con la explicación actual (H-11). Además, la tarjeta no muestra los eventos en los que se basa la decisión: los del calendario cambian al día siguiente a las 07:00 y el histórico tampoco los incluye (H-12). | Sin nota: no entiende la explicación, aunque no le confunde |
| 4. ESC-02 · Víspera de un día exigente | REQ-0110, REQ-0140 | Sale bien. El 11/10 a las 18:15 la tarjeta pasa a «Previsión para esta noche» con un 85 %. Al añadir como operador una salida nocturna de 21:00 a 03:00, el evento aparece en el calendario y la previsión sube al 100 % en menos de 2 s, con la explicación de que ningún límite cumple el riesgo (9,18 % con el 100 %). | 4 |
| 5. ESC-03 · Imprevisto | — | Sale bien. El 13/10 (café sin apuntar, de 22:00 a 23:00, a unos 11 %/h) el límite del 80 % deja un mínimo del 25 %, y el 22/10 (café sin apuntar por la tarde) el del 100 %, un mínimo del 10 %. La salida nocturna añadida en el apartado 4 terminó en el 0 % a las 03:00 fuera de casa, un incidente que la explicación preveía (9,18 %), pero sin ningún aviso al usuario (H-13). El usuario apuntaría los planes en el calendario. | 4 |
| 6. ESC-04 · Decisión dudosa | REQ-0120 | Sale bien. El 21/10 a las 18:00 aparece la pregunta «¿Mañana, 22/10, vas a hacer algo que no esté en el calendario, como salir por la tarde? El gemelo duda entre cargar hasta el 80 y el 100 %. Si no respondes, cargará hasta el 100 %.», con «Sí» y «No». Respondida «Sí» como operador, la previsión se recalcula al momento (consumo del 89 al 101 %, probabilidad con el 100 % del 2,62 al 8,53 %) y la explicación indica que tiene en cuenta la respuesta. No hay una segunda pregunta ese día. | 5 |
| 7. Riesgo aceptado | REQ-0150 | Sale bien. Con la previsión del 14/10: 90 días → 100 %, 30 días → 80 % y 365 días → 100 % (ya es el máximo). Se deja en 90 días. | 5 |
| 8. ESC-05 · Seguimiento de la salud | REQ-0100 | Sale bien. Salud del 83,3 % (intervalo 83,2 – 83,4 %), llegada al 80 % el 10/10/2028 con el gemelo y el 15/06/2028 cargando siempre al 100 %, +3,8 meses. El histórico muestra con «7 días», «30 días» y «Todo» (341 noches) el nivel con el límite, la salud y las decisiones con su explicación, y la del 22/10 con la pregunta y la respuesta. | 5 |
| 9. ESC-07 · Fallo de un servicio | REQ-0210 | Sale bien tras corregir H-09. Al parar el conector aparece «detenido» a los 5 s y la pastilla pasa a «Activo sin datos» a los 30 s; el registro anota la parada y el arranque, y al arrancarlo todo vuelve a «activo». En el primer intento, al arrancar el conector el servicio de modelos se reinició (H-09). | — |

## Hallazgos

| ID | Descripción | Estado |
|---|---|---|
| H-09 | Al arrancar, el conector publica las señales sin inicializar (K = 10) con la hora real. Con el tiempo simulado adelantado, el servicio de modelos lo tomaba como una vuelta a empezar del activo y reiniciaba los modelos, con lo que se perdía lo aprendido. | Corregido: la calidad de la medida se comprueba antes que la fecha (`servicios/modelos/servicio.py`), con una prueba nueva (`test_senales_sin_inicializar_no_reinician_los_modelos`). Repetido el apartado 9 sin reinicio. |
| H-10 | En móvil, la escena 3D salía 8 px por cada lado y la página se desplazaba de lado. | Corregido en `estilo.css` y comprobado. |
| H-11 | La explicación de la decisión no se entiende sin conocer el modelo. | Pendiente. |
| H-12 | La decisión mostrada no incluye los eventos en los que se basa (REQ-0400): el calendario del panel pasa al día siguiente a las 07:00 y el histórico no los guarda. | Pendiente. |
| H-13 | Cuando ni con el 100 % se cumple el riesgo aceptado, el gemelo no avisa al usuario. | Pendiente. |

También se observó que la probabilidad de incidente no siempre baja al subir el límite (14/10: 0,03 % con el 90 % y
0,00 % con el 95 %). No es un error: las 4000 simulaciones usan los mismos días para todos los límites, y con un límite
más bajo el usuario llega antes al nivel en el que carga en casa, por lo que alguna simulación con el 90 % sale peor que
con el 80 %. La diferencia es de una simulación entre 4000, dentro del intervalo de las dos estimaciones.

## Valoración final del usuario

Usaría el gemelo con su móvil real, porque le ayuda a conservar mucho mejor la batería a largo plazo y, además, le
recuerda lo que tiene que hacer al día siguiente.
