# Evaluación de 12 meses (06/12/2026)

Diez años de uso (semillas 0-9), la misma batería (semilla de la unidad 1234) y riesgo de 1 incidente cada 90 días. La llegada al 80 % se extrapola repitiendo el año con la batería real del simulador.

## Resultados por estrategia

| Estrategia | Incidentes/año | Salud final (%) | Pérdida (puntos/año) | Llega al 80 % (mediana) | Meses ganados (media, mín.-máx.) | €/año ahorrados |
|---|---|---|---|---|---|---|
| Siempre 100 % | 5.7 | 81.21 | 4.79 | 18/02/2028 | 0.0 (0.0-0.0) | 0.00 |
| Siempre 80 % | 9.6 | 83.72 | 2.28 | 22/07/2029 | 17.1 (16.4-17.7) | 13.69 |
| Carga optimizada de iOS | 5.7 | 81.17 | 4.83 | 14/02/2028 | -0.1 (-0.1--0.1) | -0.20 |
| Gemelo | 6.5 | 82.91 | 3.09 | 30/10/2028 | 8.5 (7.1-10.4) | 9.27 |
| Oráculo | 2.9 | 83.68 | 2.32 | 11/07/2029 | 16.5 (15.8-17.3) | 13.48 |

## Requisitos

- REQ-0380: el gemelo añade de media 0.8 incidentes al año respecto a siempre 100 % (máximo permitido 4.1; por año: 2, -1, 0, 1, 1, 0, 1, 1, 1, 2). CUMPLE.
- REQ-0390: el gemelo retrasa la llegada al 80 % en 10 de 10 años. CUMPLE.
- Fracción del margen del oráculo que consigue el gemelo: 51%.
- Decisiones dudosas del gemelo (se aplica el límite seguro): 18 al año. Noches en las que ni el 100 % evita el incidente (oráculo): 2.9 al año.

## Imprevistos (10 años)

Días con algún imprevisto: 155 al año.

| Estrategia | Incidentes en días con imprevisto | Incidentes en total | Porcentaje |
|---|---|---|---|
| Siempre 100 % | 33 | 57 | 58% |
| Siempre 80 % | 49 | 96 | 51% |
| Carga optimizada de iOS | 33 | 57 | 58% |
| Gemelo | 45 | 65 | 69% |
| Oráculo | 17 | 29 | 59% |

## Sensibilidad al riesgo aceptado

| Riesgo aceptado | Incidentes/año | Más que siempre 100 % | Noches al 80 % | Noches al 100 % | Meses ganados |
|---|---|---|---|---|---|
| 1 cada 30 días | 6.6 | 0.9 | 312 | 47 | 12.1 |
| 1 cada 90 días | 6.5 | 0.8 | 206 | 79 | 8.5 |
| 1 cada 365 días | 5.9 | 0.2 | 119 | 164 | 4.3 |

## Sensibilidad a la degradación por ciclado

| Ciclado de la batería real | Siempre 100 %: llega al 80 % | Gemelo: llega al 80 % | Meses ganados | Retrasa en todos los años |
|---|---|---|---|---|
| x0.7 | 03/08/2028 | 01/07/2029 | 11.1 | sí |
| x1.0 | 18/02/2028 | 30/10/2028 | 8.5 | sí |
| x1.3 | 16/11/2027 | 09/06/2028 | 6.9 | sí |

## REQ-0170: llegada al 80 % estimada por el modelo de degradación al final del año

Error relativo medio 8%; la llegada real cae dentro del intervalo del 90 % en 9 de 20 proyecciones.

| Año | Proyección | MOD-002 (días) | Real (días) | Error |
|---|---|---|---|---|
| s0 | con la estrategia del gemelo | 326 (304-354) | 391 | -17% |
| s0 | siempre al 100 % | 225 (210-244) | 241 | -7% |
| s1 | con la estrategia del gemelo | 364 (340-391) | 418 | -13% |
| s1 | siempre al 100 % | 222 (207-238) | 249 | -11% |
| s2 | con la estrategia del gemelo | 327 (304-351) | 340 | -4% |
| s2 | siempre al 100 % | 202 (188-217) | 222 | -9% |
| s3 | con la estrategia del gemelo | 330 (307-357) | 352 | -6% |
| s3 | siempre al 100 % | 202 (188-219) | 228 | -12% |
| s4 | con la estrategia del gemelo | 300 (278-323) | 322 | -7% |
| s4 | siempre al 100 % | 204 (189-220) | 213 | -4% |
| s5 | con la estrategia del gemelo | 316 (292-339) | 347 | -9% |
| s5 | siempre al 100 % | 207 (192-222) | 225 | -8% |
| s6 | con la estrategia del gemelo | 273 (252-294) | 323 | -16% |
| s6 | siempre al 100 % | 196 (182-211) | 215 | -9% |
| s7 | con la estrategia del gemelo | 374 (348-406) | 377 | -1% |
| s7 | siempre al 100 % | 221 (206-240) | 236 | -6% |
| s8 | con la estrategia del gemelo | 331 (307-358) | 351 | -6% |
| s8 | siempre al 100 % | 210 (195-227) | 225 | -7% |
| s9 | con la estrategia del gemelo | 283 (263-305) | 307 | -8% |
| s9 | siempre al 100 % | 191 (178-206) | 210 | -9% |

Tiempo de simulación por año: gemelo 59 s de media (máximo 69 s); total 55 min de cálculo.
