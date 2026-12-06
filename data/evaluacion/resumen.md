# Evaluación de 12 meses (06/12/2026)

Diez años de uso (semillas 0-9), la misma batería (semilla de la unidad 1234) y riesgo de 1 incidente cada 90 días. La llegada al 80 % se extrapola repitiendo el año con la batería real del simulador.

## Resultados por estrategia

| Estrategia | Incidentes/año | Salud final (%) | Pérdida (puntos/año) | Llega al 80 % (mediana) | Meses ganados (media, mín.-máx.) | €/año ahorrados |
|---|---|---|---|---|---|---|
| Siempre 100 % | 5.7 | 81.21 | 4.79 | 18/02/2028 | 0.0 (0.0-0.0) | 0.00 |
| Siempre 80 % | 9.6 | 83.72 | 2.28 | 22/07/2029 | 17.1 (16.4-17.7) | 13.69 |
| Carga optimizada de iOS | 5.7 | 81.17 | 4.83 | 14/02/2028 | -0.1 (-0.1--0.1) | -0.20 |
| Gemelo | 6.2 | 82.91 | 3.09 | 29/10/2028 | 8.5 (7.0-10.5) | 9.27 |
| Oráculo | 2.9 | 83.68 | 2.32 | 11/07/2029 | 16.5 (15.8-17.3) | 13.48 |

## Requisitos

- REQ-0380: el gemelo añade de media 0.5 incidentes al año respecto a siempre 100 % (máximo permitido 4.1; por año: 2, -1, 0, 1, 0, 0, 0, 1, 0, 2). CUMPLE.
- REQ-0390: el gemelo retrasa la llegada al 80 % en 10 de 10 años. CUMPLE.
- Fracción del margen del oráculo que consigue el gemelo: 51%.
- Decisiones dudosas del gemelo (se aplica el límite seguro): 19 al año. Noches en las que ni el 100 % evita el incidente (oráculo): 2.9 al año.

## Imprevistos (10 años)

Días con algún imprevisto: 155 al año.

| Estrategia | Incidentes en días con imprevisto | Incidentes en total | Porcentaje |
|---|---|---|---|
| Siempre 100 % | 33 | 57 | 58% |
| Siempre 80 % | 49 | 96 | 51% |
| Carga optimizada de iOS | 33 | 57 | 58% |
| Gemelo | 42 | 62 | 68% |
| Oráculo | 17 | 29 | 59% |

## Sensibilidad al riesgo aceptado

| Riesgo aceptado | Incidentes/año | Más que siempre 100 % | Noches al 80 % | Noches al 100 % | Meses ganados |
|---|---|---|---|---|---|
| 1 cada 30 días | 6.6 | 0.9 | 313 | 46 | 12.1 |
| 1 cada 90 días | 6.2 | 0.5 | 206 | 79 | 8.5 |
| 1 cada 365 días | 5.9 | 0.2 | 117 | 164 | 4.2 |

## Sensibilidad a la degradación por ciclado

| Ciclado de la batería real | Siempre 100 %: llega al 80 % | Gemelo: llega al 80 % | Meses ganados | Retrasa en todos los años |
|---|---|---|---|---|
| x0.7 | 03/08/2028 | 06/07/2029 | 11.2 | sí |
| x1.0 | 18/02/2028 | 29/10/2028 | 8.5 | sí |
| x1.3 | 16/11/2027 | 13/06/2028 | 6.9 | sí |

## REQ-0170: llegada al 80 % estimada por el modelo de degradación al final del año

Error relativo medio 8%; la llegada real cae dentro del intervalo del 90 % en 8 de 20 proyecciones.

| Año | Proyección | MOD-002 (días) | Real (días) | Error |
|---|---|---|---|---|
| s0 | con la estrategia del gemelo | 324 (301-352) | 391 | -17% |
| s0 | siempre al 100 % | 223 (207-242) | 241 | -7% |
| s1 | con la estrategia del gemelo | 374 (344-407) | 421 | -11% |
| s1 | siempre al 100 % | 224 (206-243) | 249 | -10% |
| s2 | con la estrategia del gemelo | 334 (310-358) | 344 | -3% |
| s2 | siempre al 100 % | 202 (188-217) | 223 | -10% |
| s3 | con la estrategia del gemelo | 330 (307-357) | 355 | -7% |
| s3 | siempre al 100 % | 205 (190-221) | 229 | -10% |
| s4 | con la estrategia del gemelo | 303 (281-326) | 321 | -5% |
| s4 | siempre al 100 % | 203 (188-219) | 213 | -5% |
| s5 | con la estrategia del gemelo | 312 (291-335) | 341 | -8% |
| s5 | siempre al 100 % | 202 (189-217) | 223 | -10% |
| s6 | con la estrategia del gemelo | 269 (251-293) | 315 | -15% |
| s6 | siempre al 100 % | 192 (179-209) | 212 | -9% |
| s7 | con la estrategia del gemelo | 382 (356-412) | 379 | +1% |
| s7 | siempre al 100 % | 218 (203-235) | 237 | -8% |
| s8 | con la estrategia del gemelo | 332 (311-362) | 353 | -6% |
| s8 | siempre al 100 % | 210 (197-229) | 226 | -7% |
| s9 | con la estrategia del gemelo | 279 (261-301) | 306 | -9% |
| s9 | siempre al 100 % | 191 (178-206) | 210 | -9% |

Tiempo de simulación por año: gemelo 61 s de media (máximo 73 s); total 57 min de cálculo.
