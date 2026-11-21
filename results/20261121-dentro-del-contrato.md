# Dentro del contrato: entero frente a recortado

6 contratos. Cada defecto es el mismo y está en el mismo sitio en las dos versiones; la recortada acaba en un encabezado poco después. 3 pasadas del entero y 3 del recortado por modelo.

| Contrato | Entero | Recortado | Plantados | Sustantivos | Referencias que quedan colgando |
|---|---|---|---|---|---|
| `azulsa-2017-03-03-ex-10-3-ma` | 226.823 | 105.909 | 5 | 1 | 0 |
| `bontonstores-2018-04-20-ex-9` | 161.627 | 70.556 | 6 | 2 | 3 |
| `grantierraenergy-2012-05-07-` | 224.928 | 90.888 | 4 | 1 | 0 |
| `mrsfieldsoriginalcookies-199` | 226.648 | 71.902 | 6 | 2 | 0 |
| `upjohninc-2020-01-21-ex-2-6-` | 225.088 | 89.756 | 7 | 2 | 13 |
| `verizonabs-2020-01-23-ex-10-` | 289.621 | 155.482 | 6 | 2 | 5 |

## Defectos plantados

| Modelo | Entero | Recortado | Diferencia | IC 95 % por contrato |
|---|---|---|---|---|
| haiku | 86 % (88/102) | 88 % (90/102) | +2 puntos | de +0 a +6 |
| sonnet | 89 % (91/102) | 91 % (93/102) | +2 puntos | de -8 a +14 |
| opus | 93 % (95/102) | 97 % (99/102) | +4 puntos | de +0 a +10 |
| los tres | 90 % (274/306) | 92 % (282/306) | +3 puntos | de -2 a +9 |

## Solo sustantivos

| Modelo | Entero | Recortado | Diferencia | IC 95 % por contrato |
|---|---|---|---|---|
| haiku | 67 % (20/30) | 73 % (22/30) | +7 puntos | de +0 a +20 |
| sonnet | 87 % (26/30) | 83 % (25/30) | -3 puntos | de -18 a +19 |
| opus | 90 % (27/30) | 90 % (27/30) | +0 puntos | de +0 a +0 |
| los tres | 81 % (73/90) | 82 % (74/90) | +1 puntos | de -6 a +10 |

## Solo formales

| Modelo | Entero | Recortado | Diferencia | IC 95 % por contrato |
|---|---|---|---|---|
| haiku | 94 % (68/72) | 94 % (68/72) | +0 puntos | de -8 a +8 |
| sonnet | 90 % (65/72) | 94 % (68/72) | +4 puntos | de -5 a +15 |
| opus | 94 % (68/72) | 100 % (72/72) | +6 puntos | de +0 a +14 |
| los tres | 93 % (201/216) | 96 % (208/216) | +3 puntos | de -3 a +12 |

## Controles sin editar (falsas alarmas)

| Modelo | Entero | Recortado | Diferencia |
|---|---|---|---|
| haiku | 0 % (0/51) | 0 % (0/51) | +0 puntos |
| sonnet | 0 % (0/51) | 0 % (0/51) | +0 puntos |
| opus | 0 % (0/51) | 0 % (0/51) | +0 puntos |
| los tres | 0 % (0/153) | 0 % (0/153) | +0 puntos |

## Defecto a defecto

Cada celda es un defecto plantado visto por un modelo, con todas sus pasadas.

| Modelo | Celdas | Mejor en el recortado | Igual | Mejor en el entero | Siempre en el recortado y nunca en el entero | Al revés |
|---|---|---|---|---|---|---|
| haiku | 34 | 3 | 29 | 2 | 0 | 0 |
| sonnet | 34 | 3 | 26 | 5 | 1 | 0 |
| opus | 34 | 2 | 32 | 0 | 1 | 0 |

## Por contrato, defectos plantados

| Contrato | haiku entero | haiku recortado | sonnet entero | sonnet recortado | opus entero | opus recortado |
|---|---|---|---|---|---|---|
| `azulsa-2017-03-03-ex-10-3-ma` | 12/15 | 12/15 | 13/15 | 11/15 | 12/15 | 12/15 |
| `bontonstores-2018-04-20-ex-9` | 14/18 | 14/18 | 17/18 | 16/18 | 17/18 | 18/18 |
| `grantierraenergy-2012-05-07-` | 11/12 | 11/12 | 8/12 | 12/12 | 12/12 | 12/12 |
| `mrsfieldsoriginalcookies-199` | 16/18 | 18/18 | 15/18 | 18/18 | 15/18 | 18/18 |
| `upjohninc-2020-01-21-ex-2-6-` | 18/21 | 18/21 | 20/21 | 19/21 | 21/21 | 21/21 |
| `verizonabs-2020-01-23-ex-10-` | 17/18 | 17/18 | 18/18 | 17/18 | 18/18 | 18/18 |

## Hasta dónde llegan las citas en el contrato entero

Fracción del texto en la que cae la última cita de cada revisión. Es una pista y no una medida de lectura: quien no cita nada del final puede haberlo leído sin encontrar nada.

| Modelo | Revisiones | Alcance mediano | No pasan del 60 % del texto | Su última cita queda antes del último defecto plantado |
|---|---|---|---|---|
| haiku | 18 | 54 % | 10 | 0 |
| sonnet | 18 | 57 % | 10 | 2 |
| opus | 18 | 88 % | 6 | 0 |

Contratos con alguna revisión que no pasa del 60 %: `bontonstores-2018-04-20-` (2 de 9), `grantierraenergy-2012-05` (6 de 9), `mrsfieldsoriginalcookies` (1 de 9), `upjohninc-2020-01-21-ex-` (8 de 9), `verizonabs-2020-01-23-ex` (9 de 9).

## Cuánto escriben

| Modelo | Hallazgos por revisión, entero | Recortado | Fuera de los huecos, entero | Recortado |
|---|---|---|---|---|
| haiku | 8.6 | 7.7 | 3.6 | 2.5 |
| sonnet | 8.3 | 8.2 | 3.1 | 2.7 |
| opus | 10.4 | 9.4 | 5.1 | 3.8 |

