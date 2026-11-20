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

## Dónde estamos: la fase 0 no se ha superado

Dos tandas reales el 20 de noviembre de 2026, con Haiku, Sonnet y Opus como revisores y Sonnet
como juez. Los informes están en `results/`.

| Tanda | Contratos | Plantados cazados | Falsas alarmas | Qué añade |
|---|---|---|---|---|
| `20261120-1810-mini` | 3 | 20/21 cada revisor | 0/9 cada uno | Solo defectos formales |
| `20261120-1830-mini` | 3, dos variantes | Haiku 31/34, Sonnet 33/34, Opus 34/34 | 0/18 cada uno | Sustantivos: 17/18 cazados |

Lectura:

- **Hay techo.** Los tres modelos cazan casi todo en contratos de 26.000 a 44.000 caracteres,
  incluidas las cantidades que contradicen a un pasaje situado a más de 4.000 caracteres (en
  dos de los tres huecos, a más de 10.000). El criterio de parada del protocolo es un 95 % o
  más en todos los niveles: Sonnet y Opus lo cumplen y Haiku se queda en el 91 %.
- **El orden de los modelos es el esperado y no significa nada todavía.** Los intervalos se
  solapan casi enteros.
- **La muestra de sustantivos es mínima.** Son tres huecos distintos, cada uno en dos variantes.
  La biblioteca tiene 11 huecos validados en 4 contratos, pero solo se pudo plantar uno por
  contrato. En el que se revisó a mano, la causa es que varios huecos comparten ancla.
- **La validación de huecos discrimina.** Los dos validadores aceptaron 11 de 11 propuestas y 0
  de 17 señuelos. Falta la auditoría humana.
- **El juez ve y no puntúa.** Nombró la omisión en 11 de 12 pares y cazó el hallazgo falso en
  12 de 12, pero la nota solo bajó en 5 de 12 y en 8 de 12. Es una pista con 12 pares y un juez.

## Qué cambia en el plan

1. **Antes de nada, romper el techo** con contratos largos (`docs/SIGUIENTE.md`, punto 0). Sin
   un estímulo en el que los agentes fallen de forma medible, el producto de auditoría no
   tiene nada que enseñar.
2. **El producto de calibración de jueces sube de prioridad.** Es la única medida que ya
   muerde con el material actual, y no depende de que los revisores fallen.
3. **El estimador de anclas baja.** Es investigación y no bloquea ninguna venta.

## Lo que hay que construir y hoy no existe

- Corredor por API (`ptd/runner.py`): es el aislamiento de verdad y la entrada para evaluar el
  agente de cualquier cliente.
- Entrada de documentos reales, PDF y DOCX, con vuelta a las posiciones del original.
- Sobre con cifrado real y clave fuera del alcance del cliente. Hoy es ofuscación.
- Informe para un comprador, con rastro auditable: hash del protocolo, semillas y versiones.
- Ejecución dentro del entorno del cliente, porque no va a enviar sus contratos fuera.

## Riesgos

- **Techo persistente.** Si tampoco hay fallos en documentos largos ni con obligaciones
  contradictorias, la tesis "tu agente no ve" cae para esta tarea y queda la de independencia.
- **Realismo.** Un defecto plantado que no se parece a un error real no convence a un
  comprador. Lo cubren el filtro de realismo y la línea base humana.
- **Sesgo de selección de los huecos.** Los elige la misma familia de modelos que luego
  revisa. Hace falta un proponente de otro laboratorio.
- **Aprendizaje de la prueba.** La biblioteca de defectos y las semillas no se publican y se
  rotan.
