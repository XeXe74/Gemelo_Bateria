# Adaptación a un cambio de rutina (año s0, cambio el 01/02/2027)

Consumo real en clase (sin cargar): 2.78 %/h antes y 8.47 %/h después. Estimación de MOD-001 el día del cambio: 2.67 %/h (valor previo del modelo: 2.5 %/h); al final del año: 9.00 %/h.

- Días hasta que la estimación queda a menos del 20% del nuevo consumo: 59.
- Días hasta que la vigilancia del rango (cobertura < 80% en 7 días) avisaría: 8.

## Incidentes

| Estrategia | Incidentes antes del cambio | Incidentes después | En miércoles o viernes después | Salud final (%) |
|---|---|---|---|---|
| Gemelo sin cambio de rutina | 1 | 4 | 1 | 83.07 |
| Gemelo | 1 | 4 | 1 | 83.07 |
| Siempre 100 % | 0 | 3 | 1 | 81.18 |
| Oráculo | 0 | 3 | 1 | 83.62 |

## Error de la previsión en los días con clase (miércoles y viernes)

| Periodo | Días con clase | Error medio del consumo previsto (puntos) | Sesgo (previsto - real) |
|---|---|---|---|
| Antes del cambio | 22 | 15.7 | -0.6 |
| 4 primeras semanas | 8 | 24.1 | -19.6 |
| Resto del año | 74 | 14.9 | -3.3 |
