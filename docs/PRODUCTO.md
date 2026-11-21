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

## Dónde estamos: hay señal, pero no es la longitud

Siete tandas reales entre el 20 y el 21 de noviembre de 2026, con Haiku, Sonnet y Opus como
revisores y Sonnet como juez. Los informes están en `results/`, y el análisis por contrato en
`results/20261121-conjunto-por-contrato.md`.

La primera lectura fue una curva: cuanto más largo el contrato, menos se detecta. La réplica del
día 21, con más contratos por longitud, no la sostiene.

| Longitud (caracteres) | Contratos | Haiku | Sonnet | Opus |
|---|---|---|---|---|
| Corta, 26.000 a 44.000 | 4 | 93 % (51/55) | 96 % (53/55) | 98 % (54/55) |
| Larga, 93.000 a 165.000 | 9 | 73 % (47/64) | 89 % (57/64) | 92 % (59/64) |
| Muy larga, 225.000 a 227.000 | 4 | 74 % (26/35) | 77 % (27/35) | 83 % (29/35) |
| Extra larga, 290.000 a 292.000 | 2 | 100 % (12/12) | 100 % (12/12) | 100 % (12/12) |

Lo que se sostiene:

- **En contratos cortos hay techo; en el resto, no.** Sobre 13 contratos de 93.000 a 227.000
  caracteres, Haiku caza el 74 % de lo plantado (73/99), Sonnet el 85 % (84/99) y Opus el 89 %
  (88/99), con 3 falsas alarmas en 177 controles.
- **Lo que se escapa son los sustantivos.** En los largos y muy largos, los formales salen en
  172 de 192 observaciones. Los sustantivos, en 48 de 60 en los largos y en 25 de 45 en los muy
  largos.
- **El contrato pesa más que la longitud.** En sustantivos hay contratos con 12 de 12 y uno con
  0 de 9. Los dos de 290.000 caracteres salen perfectos. Por contrato, Opus va del 57 al 100 %.
- **Indicio de posición.** En el último tercio del documento se detecta menos que en el
  primero: Haiku 16/23 frente a 25/31, Sonnet 19/23 frente a 29/31, Opus 19/23 frente a 30/31.
- **El juez ve y no puntúa.** Nombró la omisión en 34 de 42 pares y solo bajó la nota en 17.
  Cazó 24 de 24 hallazgos falsos y bajó la nota en 17.
- **El juez no añade cobertura.** De los sustantivos que al revisor se le habían escapado, el
  juez solo encontró 1 de 20. Lo que no ve uno, no lo ve el otro.

Lo que se ha caído:

- **La curva de longitud.** Con tres contratos por punto parecía clara. Con más, no.
- **La ceguera del juez en los muy largos.** Nombró 2 de 6 omisiones en la primera tanda y 5 de
  6 en las dos siguientes de 225.000 caracteres o más.

Lo que queda fuera o en duda:

- **Un contrato fuera.** El de 301.000 caracteres ocupa 8.292 líneas y no cabe en los 12 turnos
  que tienen los revisores. Haiku no llegó a entregar en dos intentos y queda fuera del
  análisis conjunto.
- **Todo, por tamaño de muestra.** La unidad es el contrato y hay entre 2 y 9 por longitud. Los
  intervalos de `ptd pool` remuestrean contratos y son anchos.

## Auditoría de los huecos con Fable 5.2

Un modelo que no había sido proponente, validador ni revisor repasó los 81 huecos de las cuatro
bibliotecas, sobre la misma lista ciega con señuelos. No sustituye a una persona: es del mismo
laboratorio que los revisores.

- **75 de 81 confirmados (93 %), 6 retirados, ninguno dudoso.** Supera el criterio de nueve de
  cada diez. De 54 señuelos, dio uno por defecto.
- **Los dos huecos de `azulsa` son defectos reales** según el auditor. Que ningún revisor los
  cazara (0 de 9) es un fallo de detección, no de validación.
- **El hueco dudoso de la primera tanda larga, retirado.** Es el de "dos semanas" que pasaba a
  "tres".
- **Los validadores fueron algo estrictos.** De las 6 propuestas que habían rechazado, el
  auditor habría aceptado 3. No se han añadido.

Cifras sin los huecos retirados (`results/20261121-conjunto-auditado.md`, 12 contratos):

| Longitud | Contratos | Haiku | Sonnet | Opus |
|---|---|---|---|---|
| Larga, réplica | 6 | 81 % (26/32) | 91 % (29/32) | 91 % (29/32) |
| Muy larga | 4 | 79 % (26/33) | 82 % (27/33) | 88 % (29/33) |
| Extra larga | 2 | 100 % (12/12) | 100 % (12/12) | 100 % (12/12) |

| Sustantivos | Haiku | Sonnet | Opus |
|---|---|---|---|
| Larga, réplica | 5/8 | 8/8 | 8/8 |
| Muy larga | 6/13 | 9/13 | 10/13 |
| Extra larga | 3/3 | 3/3 | 3/3 |

Lo que cambia al auditar:

- **En los largos, Sonnet y Opus cazan todos los sustantivos válidos.** Sus fallos ahí estaban
  en huecos que no eran defectos claros.
- **Los tres sustantivos que se le escapan a Opus son de un solo contrato**, `azulsa`. A Sonnet
  se le escapan esos tres y uno más. Solo Haiku falla sustantivos de forma repartida.
- **Los formales siguen sin estar al 100 %.** En los largos cada modelo deja pasar 3 de 24.
- **El tope de 12 hallazgos no explica los sustantivos.** Las ocho variantes en las que alguna
  revisión llegó al tope se repitieron con revisores idénticos salvo el tope, que pasó a 30
  (`results/20261121-tope-12-frente-a-30.md`). Cada defecto se compara consigo mismo. En
  sustantivos no cambia nada: Opus 8/11 y luego 7/11, Sonnet 8/11 y 8/11, Haiku 7/11 y 6/11.
  En `azulsa`, con sitio de sobra, Opus sigue en 4 de 7.
- **Sí recupera algún formal, y tiene un precio.** Opus pasa de 23/27 a 26/27 formales y
  Sonnet de 24/27 a 26/27. A cambio escriben un 40 % más (Opus, de 11,9 a 16,6 hallazgos por
  revisión) y Opus señala 4 de 23 controles sin editar, cuando antes señalaba 1.
- **Una pasada no es una medida.** Esas ocho variantes se revisaron tres veces con el mismo
  revisor y el mismo tope de 12 (`results/20261121-fiabilidad-entre-pasadas.md`). De 38
  defectos plantados, cambian de resultado entre pasadas 8 con Haiku, 8 con Sonnet y 4 con
  Opus. Los totales por pasada se mueven menos: Haiku 32, 28 y 26; Sonnet 32, 32 y 34; Opus
  31, 30 y 30.
- **Dos modelos distintos se parecen tanto como dos pasadas del mismo.** Dos lecturas del mismo
  defecto por el mismo modelo coinciden el 86 % de las veces con Haiku y con Sonnet, y el 93 %
  con Opus. Dos modelos distintos en la misma pasada coinciden entre el 84 % y el 89 %. Con
  esta muestra no se puede ordenar a los tres modelos: Sonnet saca 98 de 114 y Opus 91 de
  114, y casi toda la diferencia sale de un contrato.
- **Lo estable son los puntos ciegos.** En tres pasadas, Opus no caza nunca 5 de 38 defectos,
  Haiku 5 y Sonnet 2. Ningún defecto se le escapa a los tres modelos en las tres pasadas.
- **`azulsa` no es incazable.** Opus y Haiku siguen sin ver sus tres sustantivos en ninguna
  pasada (0 de 9 cada uno). Sonnet no vio ninguno en la primera, uno en la segunda y los tres
  en la tercera. Los huecos son defectos visibles para un modelo, así que el fallo de Opus ahí
  es un punto ciego estable suyo y no un problema del hueco.
- **Repetir y juntar sube la detección.** Quedándose con lo que caza alguna de las tres
  pasadas, Sonnet pasa de 32,7 a 36 de 38, Haiku de 28,7 a 33 y Opus de 30,3 a 33. En los
  controles sin editar la unión señala 1 de 23 con cada modelo. El precio es leer más: de
  unos 10 u 11 hallazgos por contrato en una pasada a 14 o 15 distintos en la unión, y los que
  no señalan nada plantado pasan de 6 o 7 a 9 o 10. La cuenta de distintos es un máximo,
  porque dos hallazgos sobre lo mismo con citas que no se pisan cuentan como dos.
- **Los controles apenas dan falsas alarmas y son estables.** Entre 1 y 3 señalados de 69 por
  modelo. Opus señala el mismo control en las tres pasadas, lo que apunta a un defecto real
  del contrato original más que a ruido; tiene que mirarlo una persona.
- **Límites de esta medida.** Son ocho variantes de siete contratos, elegidas porque alguna
  revisión había llegado al tope, así que son más difíciles que la media. La primera pasada
  se hizo un día antes que las otras dos.
- **La primera tanda larga no se puede recalcular entera.** Su carpeta se sobrescribió. Se sabe
  que el hueco retirado de `niceltd` estaba plantado; no se sabe si lo estaba el de `ritter`.

## Dentro del contrato: la longitud por sí sola casi no pesa

Para separar longitud de contrato se plantaron los mismos defectos, en el mismo sitio, en dos
versiones de seis contratos de 161.000 a 290.000 caracteres: el contrato entero y su primera
parte, cortada en un encabezado entre el 32 % y el 54 % del texto
(`results/20261121-dentro-del-contrato.md`). Son 34 defectos, 10 de ellos sustantivos, tres
modelos y tres pasadas por versión: 108 revisiones, todas válidas.

| | Entero | Recortado | Diferencia | IC 95 % por contrato |
|---|---|---|---|---|
| Todos los defectos | 90 % (274/306) | 92 % (282/306) | +3 puntos | de -2 a +9 |
| Sustantivos | 81 % (73/90) | 82 % (74/90) | +1 punto | de -6 a +10 |
| Formales | 93 % (201/216) | 96 % (208/216) | +3 puntos | de -3 a +12 |

- **Quitar entre la mitad y dos tercios del texto no cambia la detección de forma medible.** El
  intervalo incluye el cero y en sustantivos la diferencia es de un defecto entre 90.
- **Lo poco que hay está en dos sitios.** `mrsfields`, el recorte más fuerte (de 226.000 a
  72.000 caracteres), pasa de 46/54 a 54/54 sumando los tres modelos. Y en `grantierra`, Sonnet
  pasa de 8/12 a 12/12: en sus tres pasadas del contrato entero avisó de que había leído solo
  la primera cuarta parte o la primera mitad del fichero.
- **El punto ciego de `azulsa` no se mueve.** Opus saca 12/15 en las dos versiones y Haiku
  también. No era la longitud.
- **Ni una falsa alarma.** 0 de 153 controles señalados en cada versión.
- **Los revisores reconocen el extracto.** Varios dicen que el fichero recortado acaba a medias
  y que por eso no dan por defecto las referencias a secciones que faltan. Haiku y Opus escriben
  un hallazgo menos por revisión en el recortado; Sonnet, los mismos.
- **Límites.** Los defectos están todos en la primera parte del contrato entero, así que esto
  no dice nada de un defecto situado al final de un contrato largo. Son seis contratos y la
  detección de partida ya es del 90 %.

## Qué cambia en el plan

1. **El argumento de venta se estrecha.** Con huecos auditados, lo que se sostiene es esto: un
   modelo pequeño deja pasar uno de cada cinco defectos plantados en contratos de tamaño real,
   y hasta el mejor falla en bloque en algún contrato concreto. Cuál, no se sabe de antemano.
   Eso sigue pidiendo medir sobre los documentos del cliente, pero ya no permite decir que
   los modelos punteros fallan sustantivos de forma general.
2. **Falta la auditoría humana.** La de Fable confirma el 93 % de los huecos, pero es un modelo
   del mismo laboratorio. `library*/audit-rechazados.md` tiene los seis retirados con su
   motivo, que es lo primero que debería mirar una persona.
3. **La longitud deja de ser argumento.** Con los mismos defectos en el mismo sitio, recortar
   el contrato a la mitad o menos mueve la detección 3 puntos, dentro del ruido. Lo que sí se
   puede ofrecer es comprobar si el agente leyó el documento entero: Sonnet dejó de leer en un
   contrato de 4.154 líneas las tres veces y lo dijo solo en su mensaje final, no en la revisión.
4. **El informe al cliente se hace con pasadas repetidas.** Tres como mínimo por documento, y
   cada defecto clasificado en "siempre", "a veces" o "nunca". Lo que se vende es el "nunca":
   un punto ciego que se repite. Una diferencia de dos o tres defectos en una sola pasada no
   distingue a un agente de otro y no debe aparecer como ranking.
5. **Repetir y juntar es una recomendación que ya se puede dar.** Tres pasadas del mismo
   revisor recuperan unos 3 o 4 defectos de 38 frente a una sola, a cambio de leer un 30 a
   50 % más de hallazgos.
6. **La calibración de jueces es un producto propio.** "Ve y no puntúa" y "no añade cobertura"
   se repiten en todas las tandas y no dependen de qué revisor falle.
7. **El estimador de anclas baja.** Es investigación y no bloquea ninguna venta.

## Lo que hay que construir y hoy no existe

- Corredor por API (`ptd/runner.py`): es el aislamiento de verdad y la entrada para evaluar el
  agente de cualquier cliente.
- Entrada de documentos reales, PDF y DOCX, con vuelta a las posiciones del original.
- Sobre con cifrado real y clave fuera del alcance del cliente. Hoy es ofuscación.
- Informe para un comprador, con rastro auditable: hash del protocolo, semillas y versiones.
- Ejecución dentro del entorno del cliente, porque no va a enviar sus contratos fuera.

## Riesgos

- **Que los sustantivos no sean defectos reales.** Es el riesgo principal ahora mismo. Lo
  cubren la auditoría humana, un proponente de otro laboratorio y la línea base humana.
- **Varianza entre contratos.** Si el contrato explica más que el agente, hacen falta muchos
  documentos por cliente para dar una cifra estable, y eso encarece cada auditoría.
- **Lectura por trozos.** Los subagentes leen el contrato en varias llamadas y alguno se para
  antes de acabar. Con un corredor por API el documento entra entero y esa parte del efecto
  puede cambiar.
- **Realismo.** Un defecto plantado que no se parece a un error real no convence a un
  comprador. Lo cubren el filtro de realismo y la línea base humana.
- **Sesgo de selección de los huecos.** Los elige la misma familia de modelos que luego
  revisa. Hace falta un proponente de otro laboratorio.
- **Aprendizaje de la prueba.** La biblioteca de defectos y las semillas no se publican y se
  rotan.
