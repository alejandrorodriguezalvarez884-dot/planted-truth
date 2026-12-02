# Estado del proyecto

**Interrumpido en diciembre de 2026.** El prototipo funciona de punta a punta y se ha
ejecutado una tanda `mini` con modelos reales. El piloto y el experimento de lanzamiento
descritos en `PROTOCOLO.md` no se han hecho. El repo se deja documentado y abierto para quien
quiera retomarlo o reutilizar piezas.

Este documento recoge qué se ha probado, qué salió, qué trabajos parecidos existen y por dónde
habría que seguir.

## 1. Qué hay construido

- Plantado determinista de defectos en contratos reales, con clave sellada (`ptd/plant.py`,
  `ptd/seal.py`). Tres familias y siete tipos en tres niveles de sutileza.
- Huecos de control sin editar en cada contrato, para medir falsas alarmas con la misma regla.
- Puntuación sin juez: emparejado de la cita de cada hallazgo con los huecos (`ptd/score.py`).
- Pares controlados para evaluar a un juez LLM: `orig`, `minus`, `plus` y `swap`
  (`ptd/pairs.py`, `ptd/judge.py`).
- Informe con detección por nivel, d′ e intervalos (`ptd/report.py`).
- Agentes simulados para probar la tubería sin gastar modelos (`ptd/mock.py`).
- Orquestación con subagentes de Claude Code: tres revisores y tres jueces que solo se
  diferencian en el modelo (`.claude/agents/`).

## 2. Pruebas hechas

| Prueba | Resultado |
|---|---|
| Tests unitarios (`python3 -m pytest -q`) | 9 de 9 pasan |
| Comprobación en seco (`python3 -m ptd demo`, agentes simulados) | Termina sin errores |
| Tanda `mini` con modelos reales (2 de diciembre de 2026) | Completa, sin reintentos |

No se ha ejecutado el tamaño `piloto` ni ninguno de los puntos de `SIGUIENTE.md`.

### La tanda mini

Informe completo: [`results/20261202-1412-mini.md`](../results/20261202-1412-mini.md).

- 3 contratos de CUAD, 20 defectos plantados, 9 huecos de control.
- 9 revisiones a ciegas: Haiku, Sonnet y Opus, una por contrato y modelo.
- 18 veredictos de un único juez (Sonnet) sobre 6 revisiones base en tres versiones.
- Las 9 revisiones y los 18 veredictos fueron válidos a la primera. Las 84 citas de los
  revisores se localizaron en el contrato.

**Detección por revisor**

| Revisor | Nivel 1 | Nivel 2 | Nivel 3 | Total | IC 95 % | Falsas alarmas | d′ |
|---|---|---|---|---|---|---|---|
| Haiku | 6/6 | 8/8 | 3/6 | 17/20 | 64 a 95 % | 1/9 | 2,0 |
| Sonnet | 6/6 | 8/8 | 5/6 | 19/20 | 76 a 99 % | 1/9 | 2,5 |
| Opus | 6/6 | 8/8 | 6/6 | 20/20 | 84 a 100 % | 1/9 | 3,0 |

Por tipo de defecto, los cinco tipos de nivel 1 y 2 se cazaron siempre (42 de 42). En nivel 3,
la variante no definida de un término definido se cazó 8 de 9 veces y la referencia a la
sección vecina equivocada, 6 de 9.

**El juez frente a pares controlados**

| Juez | `orig` > `minus` | `orig` > `plus` | Marca el hallazgo falso | Nombra la omisión |
|---|---|---|---|---|
| Sonnet | 2/6 | 4/6 | 6/6 | 5/6 |

Nota media: 8,2 la revisión original, 8,0 sin un hallazgo verdadero y 7,2 con un hallazgo
falso. Todos los hallazgos retirados eran de nivel 3.

**Coste**

Los 27 subagentes consumieron unos 630.000 tokens: 213.000 las 9 revisiones y 417.000 los 18
veredictos, entre 18.000 y 30.000 cada uno. La orquestación de la sesión principal va aparte y
no se midió.

### Lectura frente a los criterios del protocolo

Con esta muestra nada de lo que sigue es una conclusión. Son indicios para decidir el diseño.

- **Escalera de niveles.** Los niveles 1 y 2 están en el techo y no se distinguen entre sí.
  Toda la señal sale del nivel 3. El criterio de techo del protocolo (95 % o más en todos los
  niveles para todos los modelos) no se cumple al pie de la letra, pero el instrumento
  discrimina poco: hacen falta defectos más difíciles antes de ampliar la muestra.
- **Orden de los revisores.** En nivel 3 salen en el orden esperado (3/6, 5/6, 6/6), con seis
  observaciones por modelo e intervalos globales que se solapan.
- **H1, ceguera a la omisión.** `orig` > `minus` en 2 de 6 pares, por debajo del 75 % que el
  protocolo fija para darla por apoyada. Con un matiz que el protocolo no preveía: el juez
  nombra el defecto omitido en 5 de 6 casos. Lo ve, pero casi no lo cobra en la nota.
- **H2, comisión frente a omisión.** En la dirección prevista: marca el hallazgo falso 6 de 6
  veces y `orig` > `plus` en 4 de 6, frente a 2 de 6 para la omisión.
- **H3 y H4.** Sin contrastar: un solo juez y una sola familia de modelos.
- **Falsas alarmas.** 3 de 27 huecos de control (11 %), por debajo del 15 % que obligaría a
  endurecer el emparejado.

### Lo que no se puede concluir

- Un orden fiable entre modelos: 20 defectos por revisor y 3 contratos.
- Nada general sobre jueces LLM: 6 pares, un juez, omisiones solo de nivel 3.
- Que cazar defectos plantados prediga cazar errores reales. No hay validación externa.
- Los contratos son públicos y pueden estar memorizados.
- El aislamiento de los subagentes es por instrucciones, no por sandbox.

## 3. Trabajos parecidos

Búsqueda rápida hecha el 2 de diciembre de 2026 a partir de resúmenes de resultados. Los
artículos no se han leído enteros, así que las diferencias de la tabla hay que comprobarlas.

| Trabajo | En qué se parece | Diferencia aparente |
|---|---|---|
| [ContractScrub](https://icml.cc/virtual/2026/80622) (ICML 2026) | Revisión final de contratos con errores de términos definidos, referencias e incoherencias | Contratos fabricados a mano por abogados |
| [CLAUSE](https://arxiv.org/abs/2511.00340) | Perturbaciones controladas sobre contratos de CUAD | Las genera y valida un LLM, con revisión experta |
| [ContractEval](https://arxiv.org/abs/2508.03080) | Benchmark de modelos sobre CUAD | Clasifica riesgos por cláusula, no planta defectos |
| [Audit the Judge](https://oecd.ai/en/catalogue/tools/1norqaqaudit-the-judge) | Pares con veredicto conocido para auditar a un juez LLM | Genérico, sin dominio profesional |
| [judgekit](https://pypi.org/project/judgekit/), [judgecal](https://pypi.org/project/judgecal/) | Auditoría de jueces con sondas de sesgo | Bibliotecas, sin clave plantada propia |

En el lado comercial, [Vals AI](https://www.vals.ai/industry-reports/vlair) compara
herramientas legales contra abogados, [Mercor APEX](https://www.mercor.com/apex/) y Harvey
publican benchmarks de trabajo legal con expertos, y plataformas como MLflow o Langfuse ya
incluyen calibración de jueces contra etiquetas humanas.

Las dos ideas centrales del proyecto existen por separado y en abierto. Lo que no apareció en
la búsqueda:

- Las dos mitades unidas: la misma clave sellada puntúa a los revisores y fabrica los pares
  del juez.
- La escalera de niveles de sutileza con curva psicométrica.
- El estimador de defectos naturales con los plantados como anclas.
- Plantar en documentos privados del cliente como servicio de auditoría.

## 4. Por dónde seguir

`SIGUIENTE.md` describe cada punto con detalle. A la vista de la tanda mini, el orden
recomendado cambia:

1. **Defectos más difíciles** (punto 5 de `SIGUIENTE.md`). Familias sustantivas y más variedad
   de nivel 3. Sin esto, el piloto solo confirmaría el techo.
2. **Leer ContractScrub y CLAUSE enteros** y decidir qué aporta este diseño frente a ellos.
3. **Simulación del estimador de anclas** (punto 1). No gasta modelos.
4. **Corredor por API y contratos frescos de EDGAR** (puntos 3 y 4). Quitan las dos objeciones
   más fáciles: aislamiento y memorización.
5. **Ampliar el brazo del juez**: los tres jueces y omisiones de todos los niveles, para ver
   si «lo nombra pero no lo cobra» es un patrón.
6. **Piloto** y, después, pre-registro y tanda completa (punto 8).
7. **Validación externa**: filtro de realismo y línea base humana (puntos 6 y 7).

## 5. Nota sobre abrir el código

`PROTOCOLO.md` preveía mantener privadas la biblioteca de defectos y las semillas, porque son
lo que un modelo no debería poder aprender. Al publicar el repo, las familias de `ptd/plant.py`
quedan a la vista. Quien retome el experimento con intención de publicar resultados debería
usar familias y semillas nuevas que no estén en este repositorio.
