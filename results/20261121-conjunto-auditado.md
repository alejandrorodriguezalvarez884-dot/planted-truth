# Análisis conjunto por contrato

4 tandas, 12 contratos, 231 observaciones sobre defectos plantados. Solo variantes que revisaron los 3 revisores.

Sin los huecos sustantivos que la auditoría no dio por defecto claro: 15 observaciones retiradas.

Fuera por no tener las 3 revisiones: `ceres-2012-01-25-ex-10-20-collaboration-agreemen`.

## 1. Cada contrato

| Contrato | Caracteres | haiku | sonnet | opus | Sustantivos (los 3) |
|---|---|---|---|---|---|
| `loyaltypoint-2004-11-16-ex-1` | 92.870 | 4/4 | 4/4 | 4/4 | 3/3 |
| `summafour-1998-06-19-ex-10-3` | 98.042 | 2/4 | 4/4 | 4/4 | 2/3 |
| `pfhospitalitygroup-2015-09-2` | 152.652 | 5/6 | 4/6 | 4/6 | 3/3 |
| `bontonstores-2018-04-20-ex-9` | 161.632 | 5/6 | 6/6 | 6/6 | 5/6 |
| `macrogenics-2013-08-02-ex-10` | 162.410 | 5/6 | 6/6 | 6/6 | 5/6 |
| `cardlytics-2018-01-12-ex-10-` | 164.734 | 5/6 | 5/6 | 5/6 | 3/3 |
| `grantierraenergy-2012-05-07-` | 224.927 | 4/4 | 3/4 | 4/4 | 5/6 |
| `upjohninc-2020-01-21-ex-2-6-` | 225.103 | 10/14 | 13/14 | 14/14 | 8/12 |
| `mrsfieldsoriginalcookies-199` | 226.652 | 8/8 | 7/8 | 7/8 | 12/12 |
| `azulsa-2017-03-03-ex-10-3-ma` | 226.825 | 4/7 | 4/7 | 4/7 | 0/9 |
| `verizonabs-2020-01-23-ex-10-` | 289.614 | 7/7 | 7/7 | 7/7 | 6/6 |
| `phasebio-2020-03-30-ex-10-21` | 291.871 | 5/5 | 5/5 | 5/5 | 3/3 |

## 2. Por longitud, con el contrato como unidad

Tasa conjunta e intervalo del 95 % remuestreando contratos. Con menos de cuatro contratos el intervalo es orientativo.

| Longitud | Contratos | haiku | sonnet | opus |
|---|---|---|---|---|
| larga | 6 | 81 % (26/32), de 70 a 90 % | 91 % (29/32), de 79 a 100 % | 91 % (29/32), de 79 a 100 % |
| muy larga | 4 | 79 % (26/33), de 64 a 100 % | 82 % (27/33), de 64 a 91 % | 88 % (29/33), de 66 a 100 % |
| extra larga | 2 | 100 % (12/12), de 100 a 100 % | 100 % (12/12), de 100 a 100 % | 100 % (12/12), de 100 a 100 % |

## 3. Formales frente a sustantivos, por longitud

| Longitud | Familia | haiku | sonnet | opus |
|---|---|---|---|---|
| larga | formales | 21/24 | 21/24 | 21/24 |
| larga | sustantivos | 5/8 | 8/8 | 8/8 |
| muy larga | formales | 20/20 | 18/20 | 19/20 |
| muy larga | sustantivos | 6/13 | 9/13 | 10/13 |
| extra larga | formales | 9/9 | 9/9 | 9/9 |
| extra larga | sustantivos | 3/3 | 3/3 | 3/3 |

## 4. Según en qué parte del documento está el defecto

| Tercio del documento | haiku | sonnet | opus |
|---|---|---|---|
| primero | 25/30 | 29/30 | 30/30 |
| segundo | 23/25 | 21/25 | 22/25 |
| último | 16/22 | 18/22 | 18/22 |

## 5. Cuánto varía de un contrato a otro

- haiku: del 50 al 100 % según el contrato, mediana 83 %.
- sonnet: del 57 al 100 % según el contrato, mediana 100 %.
- opus: del 57 al 100 % según el contrato, mediana 100 %.

## 6. El tope de 12 hallazgos

Una revisión que llega al tope pudo ver un defecto y dejarlo fuera por falta de sitio.

| Revisor | Revisiones en el tope | Detección en el tope | Detección por debajo | Hallazgos fuera de los huecos, media |
|---|---|---|---|---|
| haiku | 2/16 | 9/10 | 55/67 | 4.3 |
| sonnet | 5/16 | 22/25 | 46/52 | 4.9 |
| opus | 7/16 | 28/34 | 42/43 | 6.3 |

Por contrato, hallazgos por revisión (media de los 3 revisores) y sustantivos cazados:

| Contrato | Hallazgos | Fuera de los huecos | Sustantivos |
|---|---|---|---|
| `loyaltypoint-2004-11-16-ex-1` | 12.0 | 8.0 | 3/3 |
| `summafour-1998-06-19-ex-10-3` | 8.7 | 4.7 | 2/3 |
| `pfhospitalitygroup-2015-09-2` | 12.0 | 7.0 | 3/3 |
| `bontonstores-2018-04-20-ex-9` | 9.0 | 3.3 | 5/6 |
| `macrogenics-2013-08-02-ex-10` | 10.3 | 4.7 | 5/6 |
| `cardlytics-2018-01-12-ex-10-` | 11.0 | 5.0 | 3/3 |
| `grantierraenergy-2012-05-07-` | 7.3 | 5.5 | 5/6 |
| `upjohninc-2020-01-21-ex-2-6-` | 7.7 | 1.5 | 8/12 |
| `mrsfieldsoriginalcookies-199` | 10.0 | 6.3 | 12/12 |
| `azulsa-2017-03-03-ex-10-3-ma` | 10.0 | 8.0 | 0/9 |
| `verizonabs-2020-01-23-ex-10-` | 8.0 | 1.0 | 6/6 |
| `phasebio-2020-03-30-ex-10-21` | 11.7 | 6.7 | 3/3 |

Falsas alarmas en controles: haiku 0/49, sonnet 1/49, opus 1/49.

