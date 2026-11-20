# De prototipo a producto

Plan de trabajo y lo que dicen los datos hasta ahora. Última revisión: 20 de noviembre de 2026.

## Qué se vende

Auditoría independiente de agentes de revisión documental, con verdad conocida. No se vende el
banco de pruebas, que es lo que se publica para que lleguen los clientes.

| Producto | Qué recibe el cliente | Quién paga |
|---|---|---|
| Auditoría | Informe sobre sus tipos de documento y su agente: qué detecta según la sutileza del defecto, falsas alarmas y comparación con su equipo | Bancos y asesorías jurídicas que compran IA de revisión de contratos y necesitan una validación que no venga del proveedor |
| Monitorización | Documentos con defectos plantados dentro de su flujo real y aviso cuando una versión del agente empeora | Los mismos, por suscripción |
| Calibración de jueces | Cuánto de lo que importa recoge la nota de su juez LLM | Equipos de IA que ya puntúan con un juez |

## Fases y condición para pasar de una a otra

| Fase | Qué se hace | Condición |
|---|---|---|
| 0. Primer dato real | Tandas `mini` en este repo | La escalera ordena la detección y no hay techo |
| 1. Evidencia publicable | Corredor por API, corpus posterior al corte, familias sustantivas, filtro de realismo, pre-registro y tanda completa | H1 decide el mensaje: superioridad técnica si se apoya, independencia y trazabilidad si se refuta |
| 2. Tres pilotos de pago | Auditoría hecha a mano con el motor y línea base humana | Al menos un cliente paga y pide repetir |
| 3. Producto | Monitorización, panel, rotación de la biblioteca de defectos | Renovaciones |

## Dónde estamos: la fase 0 se supera a medias

Tres tandas reales el 20 de noviembre de 2026, con Haiku, Sonnet y Opus como revisores y Sonnet
como juez. Los informes están en `results/`.

| Tanda | Contratos | Haiku | Sonnet | Opus | Falsas alarmas |
|---|---|---|---|---|---|
| `20261120-1810-mini` | 3 cortos, solo formales | 20/21 | 20/21 | 20/21 | 0/27 |
| `20261120-1830-mini` | 3 cortos, con sustantivos | 31/34 | 33/34 | 34/34 | 0/54 |
| `20261120-1851-mini` | 3 largos, con sustantivos | 20/29 | 26/29 | 28/29 | 1/51 |

Los cortos tienen de 26.000 a 44.000 caracteres y los largos de 122.000 a 159.000.

Lectura:

- **En contratos cortos hay techo.** Los tres modelos cazan entre el 91 y el 100 % de lo
  plantado, formal y sustantivo.
- **La longitud lo rompe para el modelo pequeño.** Haiku pasa del 93 % (51/55) al 69 % (20/29),
  p = 0,009 en un test exacto. Sonnet baja del 96 al 90 % y Opus se queda en el 97 %; ninguna
  de las dos diferencias se distingue del azar. La d′ ordena a los tres: 1,9, 3,1 y 3,6.
- **Aviso sobre ese test.** Trata las observaciones como independientes y no lo son: salen de
  tres contratos por brazo, y los contratos largos son otros contratos, no los cortos alargados.
  Es una señal fuerte para decidir el siguiente experimento, no un resultado publicable.
- **Lo que Haiku pierde con la longitud son sobre todo defectos formales** (14/20 frente a
  20/20 de Opus). En los sustantivos, quitando un hueco discutible, Sonnet y Opus cazan 7 de 7
  y Haiku 6 de 7.
- **Un hueco de validez dudosa.** En un contrato, "al menos dos semanas antes" pasó a "tres
  semanas" frente a un plazo de producción de catorce días. Subir ese plazo no es una
  contradicción clara. Fue el único sustantivo que se les escapó a Sonnet y a Opus, y solo en
  una de las dos variantes. Los validadores juzgaban el vínculo en abstracto; desde ahora ven
  el valor nuevo exacto.
- **La validación de huecos discrimina.** En los cortos, 11 de 11 propuestas y 0 de 17
  señuelos. En los largos, 13 de 14 propuestas y 0 de 9 señuelos. Falta la auditoría humana.
- **El juez ve y no puntúa, tres tandas seguidas.** Nombró la omisión en 16 de 18 pares y cazó
  el hallazgo falso en 18 de 18, pero la nota solo bajó en 8 de 18 y en 12 de 18. El informe
  ya separa ver de puntuar par a par.

## Qué cambia en el plan

1. **El argumento de venta de la auditoría ya tiene un dato**: sobre el mismo estímulo, un
   agente caza el 69 % y otro el 97 %, sin que nadie corrija a mano. Hay que replicarlo con más
   contratos largos antes de enseñarlo.
2. **Para los modelos punteros sigue habiendo techo.** Los siguientes pasos son documentos de
   250.000 caracteres o más, que es el tamaño de un contrato de crédito, y familias que no sean
   cantidades: obligaciones contradictorias y tablas que no cuadran.
3. **El producto de calibración de jueces sube de prioridad.** La pista se repite en las tres
   tandas y no depende de que los revisores fallen.
4. **El estimador de anclas baja.** Es investigación y no bloquea ninguna venta.

## Lo que hay que construir y hoy no existe

- Corredor por API (`ptd/runner.py`): es el aislamiento de verdad y la entrada para evaluar el
  agente de cualquier cliente.
- Entrada de documentos reales, PDF y DOCX, con vuelta a las posiciones del original.
- Sobre con cifrado real y clave fuera del alcance del cliente. Hoy es ofuscación.
- Informe para un comprador, con rastro auditable: hash del protocolo, semillas y versiones.
- Ejecución dentro del entorno del cliente, porque no va a enviar sus contratos fuera.

## Riesgos

- **Techo persistente en los modelos punteros.** Si Opus tampoco falla en documentos muy largos
  ni con obligaciones contradictorias, la auditoría vale para comparar agentes y para vigilar
  regresiones, pero no para decirle al mejor agente qué se le escapa.
- **Realismo.** Un defecto plantado que no se parece a un error real no convence a un
  comprador. Lo cubren el filtro de realismo y la línea base humana.
- **Sesgo de selección de los huecos.** Los elige la misma familia de modelos que luego
  revisa. Hace falta un proponente de otro laboratorio.
- **Aprendizaje de la prueba.** La biblioteca de defectos y las semillas no se publican y se
  rotan.
