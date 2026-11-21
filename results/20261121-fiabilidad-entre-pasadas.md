# Fiabilidad entre pasadas

8 variantes, hasta 3 pasadas de cada una con el mismo revisor y el mismo tope. Una celda es un defecto plantado visto por un modelo.

## Defectos plantados

| Modelo | Celdas | Siempre cazado | Nunca cazado | A veces | Detección media | Pasada a pasada |
|---|---|---|---|---|---|---|
| haiku | 38 | 25 | 5 | 8 | 75 % (86/114) | 32/38, 28/38, 26/38 |
| sonnet | 38 | 28 | 2 | 8 | 86 % (98/114) | 32/38, 32/38, 34/38 |
| opus | 38 | 29 | 5 | 4 | 80 % (91/114) | 31/38, 30/38, 30/38 |

## Solo sustantivos

| Modelo | Celdas | Siempre cazado | Nunca cazado | A veces | Detección media | Pasada a pasada |
|---|---|---|---|---|---|---|
| haiku | 11 | 3 | 4 | 4 | 48 % (16/33) | 7/11, 5/11, 4/11 |
| sonnet | 11 | 7 | 0 | 4 | 82 % (27/33) | 8/11, 9/11, 10/11 |
| opus | 11 | 7 | 3 | 1 | 67 % (22/33) | 8/11, 7/11, 7/11 |

## Solo formales

| Modelo | Celdas | Siempre cazado | Nunca cazado | A veces | Detección media | Pasada a pasada |
|---|---|---|---|---|---|---|
| haiku | 27 | 22 | 1 | 4 | 86 % (70/81) | 25/27, 23/27, 22/27 |
| sonnet | 27 | 21 | 2 | 4 | 88 % (71/81) | 24/27, 23/27, 24/27 |
| opus | 27 | 22 | 2 | 3 | 85 % (69/81) | 23/27, 23/27, 23/27 |

## Controles sin editar

| Modelo | Celdas | Siempre cazado | Nunca cazado | A veces | Detección media | Pasada a pasada |
|---|---|---|---|---|---|---|
| haiku | 23 | 0 | 22 | 1 | 1 % (1/69) | 0/23, 1/23, 0/23 |
| sonnet | 23 | 0 | 22 | 1 | 3 % (2/69) | 1/23, 0/23, 1/23 |
| opus | 23 | 1 | 22 | 0 | 4 % (3/69) | 1/23, 1/23, 1/23 |

## Mismo modelo frente a modelo distinto

Acuerdo celda a celda sobre los defectos plantados: cuántas veces dos lecturas del mismo defecto dan el mismo resultado.

| Comparación | Acuerdo |
|---|---|
| haiku con haiku, dos pasadas distintas | 86 % (98/114) |
| sonnet con sonnet, dos pasadas distintas | 86 % (98/114) |
| opus con opus, dos pasadas distintas | 93 % (106/114) |
| haiku con sonnet, misma pasada | 84 % (96/114) |
| haiku con opus, misma pasada | 87 % (99/114) |
| sonnet con opus, misma pasada | 89 % (101/114) |

De 38 defectos plantados, 24 los cazan los tres modelos en todas las pasadas, 30 los caza cada modelo al menos una vez y 0 no los caza ninguno en ninguna pasada.

| Modelo | Una pasada, de media | Alguna de las pasadas |
|---|---|---|
| haiku | 28.7/38 | 33/38 |
| sonnet | 32.7/38 | 36/38 |
| opus | 30.3/38 | 33/38 |

## Lo que hay que leer al juntar pasadas

Hallazgos por variante. "Otros" son los que no señalan ningún defecto plantado: pueden ser defectos reales del contrato original o falsos, aquí no se distingue.

| Modelo | Una pasada: hallazgos | Una pasada: otros | Unión: hallazgos distintos | Unión: otros |
|---|---|---|---|---|
| haiku | 9.8 | 6.1 | 15.1 | 10.5 |
| sonnet | 10.9 | 6.6 | 13.9 | 9.1 |
| opus | 11.5 | 7.5 | 15.2 | 10.6 |

## Por contrato, defectos plantados: cazados en cada pasada

| Contrato | haiku | sonnet | opus |
|---|---|---|---|
| `azulsa-2017-03-03-ex-10-3-ma` | 4/7, 4/7, 4/7 | 4/7, 5/7, 7/7 | 4/7, 4/7, 4/7 |
| `cardlytics-2018-01-12-ex-10-` | 5/6, 3/6, 4/6 | 5/6, 5/6, 4/6 | 5/6, 5/6, 5/6 |
| `loyaltypoint-2004-11-16-ex-1` | 4/4, 3/4, 3/4 | 4/4, 3/4, 4/4 | 4/4, 3/4, 3/4 |
| `macrogenics-2013-08-02-ex-10` | 5/6, 5/6, 4/6 | 6/6, 6/6, 6/6 | 6/6, 6/6, 6/6 |
| `mrsfieldsoriginalcookies-199` | 4/4, 3/4, 3/4 | 4/4, 3/4, 3/4 | 3/4, 3/4, 2/4 |
| `pfhospitalitygroup-2015-09-2` | 5/6, 5/6, 4/6 | 4/6, 5/6, 5/6 | 4/6, 4/6, 5/6 |
| `phasebio-2020-03-30-ex-10-21` | 5/5, 5/5, 4/5 | 5/5, 5/5, 5/5 | 5/5, 5/5, 5/5 |

