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

## Dónde estamos: la fase 0 se supera con documentos largos

Cuatro tandas reales el 20 de noviembre de 2026, con Haiku, Sonnet y Opus como revisores y
Sonnet como juez. Los informes están en `results/`. Cada tanda usa tres contratos.

| Tanda | Contratos (caracteres) | Haiku | Sonnet | Opus | Falsas alarmas |
|---|---|---|---|---|---|
| `20261120-1810-mini` | 26.000 a 44.000, solo formales | 20/21 | 20/21 | 20/21 | 0/27 |
| `20261120-1830-mini` | 26.000 a 44.000 | 31/34 | 33/34 | 34/34 | 0/54 |
| `20261120-1851-mini` | 122.000 a 159.000 | 20/29 | 26/29 | 28/29 | 1/51 |
| `20261120-1902-mini` | 225.000 a 227.000 | 22/28 | 23/28 | 25/28 | 0/54 |

Lo mismo como curva, juntando las dos tandas cortas:

| Longitud | Haiku | Sonnet | Opus | Sustantivos, los tres juntos |
|---|---|---|---|---|
| Corta | 93 % | 96 % | 98 % | 17/18 |
| Larga | 69 % | 90 % | 97 % | 22/27 |
| Muy larga | 79 % | 82 % | 89 % | 25/36 |

Y el juez Sonnet sobre los pares controlados:

| Longitud | Nombra la omisión | Baja la nota por la omisión | Caza el hallazgo falso | Baja la nota por el falso |
|---|---|---|---|---|
| Corta | 11/12 | 5/12 | 12/12 | 8/12 |
| Larga | 5/6 | 3/6 | 6/6 | 4/6 |
| Muy larga | 2/6 | 1/6 | 6/6 | 5/6 |

Lectura:

- **En contratos cortos hay techo y con la longitud desaparece.** A 225.000 caracteres ningún
  modelo pasa del 90 %. Opus, que no fallaba, pierde 3 de 28.
- **Lo que se pierde en los muy largos son los sustantivos.** Los formales de nivel 1 y 2 siguen
  al 100 % (33/33). En el nivel 4 Haiku caza 6 de 12, Sonnet 9 y Opus 10. Es justo la familia
  que no deja rastro local, y la única que un programa sin IA no puede comprobar.
- **Aparece la ceguera a la omisión de H1.** En los muy largos el juez solo nombra la omisión
  en 2 de 6 pares y como segundo revisor caza 1 de 7 sustantivos que la revisión no había
  visto, pero sigue cazando 6 de 6 hallazgos falsos. Verificar le sigue saliendo; generar, no.
- **Leer a medias también cuenta.** En los muy largos, dos de las seis revisiones de Sonnet
  avisan de que leyeron 1.073 y 2.333 de las 4.154 líneas. No se han repetido: es conducta del
  agente con las mismas instrucciones, y los defectos plantados la delatan.
- **Qué no sostienen estos datos.** Son tres contratos por punto y contratos distintos en cada
  longitud, así que longitud y tipo de contrato van mezclados. Haiku sale mejor en los muy
  largos que en los largos, lo que da la medida del ruido. Con seis pares por punto, lo del
  juez es una pista. Nada de esto es publicable sin replicar.
- **Un hueco de validez dudosa en la tanda larga.** "Al menos dos semanas antes" pasó a "tres
  semanas" frente a un plazo de producción de catorce días. Subir ese plazo no es una
  contradicción clara. Desde la tanda muy larga los validadores ven el valor nuevo exacto.
- **La validación de huecos discrimina.** Aceptaron 11 de 11, 13 de 14 y 18 de 19 propuestas, y
  0 de 35 señuelos entre las tres bibliotecas. Falta la auditoría humana.

## Qué cambia en el plan

1. **La auditoría ya tiene argumento de venta, pendiente de replicar**: sobre documentos del
   tamaño de un contrato de crédito, hasta el mejor modelo deja pasar uno de cada seis defectos
   sustantivos, y un juez LLM no se entera de la omisión. Las dos cosas se miden sin corregir
   nada a mano.
2. **Replicar antes de enseñarlo.** Más contratos por longitud y el mismo contrato en varias
   longitudes (`docs/SIGUIENTE.md`, punto 0). Después, corredor por API y pre-registro.
3. **La calibración de jueces es un producto propio.** El patrón "caza lo falso, no ve lo que
   falta" es el que deja pasar una revisión incompleta con buena nota.
4. **El estimador de anclas baja.** Es investigación y no bloquea ninguna venta.

## Lo que hay que construir y hoy no existe

- Corredor por API (`ptd/runner.py`): es el aislamiento de verdad y la entrada para evaluar el
  agente de cualquier cliente.
- Entrada de documentos reales, PDF y DOCX, con vuelta a las posiciones del original.
- Sobre con cifrado real y clave fuera del alcance del cliente. Hoy es ofuscación.
- Informe para un comprador, con rastro auditable: hash del protocolo, semillas y versiones.
- Ejecución dentro del entorno del cliente, porque no va a enviar sus contratos fuera.

## Riesgos

- **Que la curva no se replique.** Cada punto sale de tres contratos. Si con más contratos Opus
  vuelve al techo en los muy largos, la auditoría vale para comparar agentes y vigilar
  regresiones, pero no para decirle al mejor agente qué se le escapa.
- **Lectura por trozos.** Los subagentes leen el contrato en varias llamadas y alguno se para
  antes de acabar. Con un corredor por API el documento entra entero y esa parte del efecto
  puede cambiar.
- **Realismo.** Un defecto plantado que no se parece a un error real no convence a un
  comprador. Lo cubren el filtro de realismo y la línea base humana.
- **Sesgo de selección de los huecos.** Los elige la misma familia de modelos que luego
  revisa. Hace falta un proponente de otro laboratorio.
- **Aprendizaje de la prueba.** La biblioteca de defectos y las semillas no se publican y se
  rotan.
