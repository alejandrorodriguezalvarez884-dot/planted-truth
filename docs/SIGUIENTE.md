# Lo que falta, por orden

Cada punto se puede pedir tal cual a una sesión de Claude Code: "Lee docs/SIGUIENTE.md y haz el
punto N".

## 0. Lo que dejó la réplica y qué toca ahora

La réplica del 21 de noviembre de 2026 (cifras en `docs/PRODUCTO.md` y en
`results/20261121-conjunto-por-contrato.md`) no sostiene la curva de longitud: dos contratos de
290.000 caracteres salen al 100 % y el contrato concreto pesa más que su tamaño. Sí se sostiene
que fuera de los contratos cortos no hay techo y que lo que se escapa son los sustantivos. Por
orden:

- **Auditoría humana de los huecos.** La de Fable 5.2 ya está hecha (`python3 -m ptd gaps jobs
  audit` y `gaps audited`): 75 de 81 confirmados, incluidos los dos de `azulsa` que nadie cazó.
  Falta la de una persona. Empezar por `library*/audit-rechazados.md`, los seis que el auditor
  retiró, y por `azulsa`.
- **Entender `azulsa`.** El tope de 12 hallazgos no lo explica: con tope 30 y sitio de sobra,
  Opus sigue sin cazar sus sustantivos (`results/20261121-tope-12-frente-a-30.md`). Tampoco
  es que sean incazables: en tres pasadas, Opus y Haiku sacan 0 de 9 y Sonnet 4 de 9, con los
  tres cazados en la tercera (`results/20261121-fiabilidad-entre-pasadas.md`). Alguien que no
  vaya a revisar ni a orquestar tiene que leer esos huecos y decir qué tienen para que Opus
  no los vea nunca.
- **Pasadas repetidas como parte del instrumento.** El ruido ya está medido en ocho variantes:
  entre 4 y 8 de 38 defectos cambian de resultado con el mismo modelo, y dos modelos distintos
  coinciden tanto como dos pasadas del mismo. A partir de aquí cada tanda lleva tres pasadas
  (`recap --max-findings 12 --tag r2` y `r3`, después `python3 -m ptd reliability`). Falta que
  `plant` las prepare de una vez y que el informe dé "siempre, a veces, nunca" por defecto.
- **Qué son los hallazgos de más al juntar pasadas.** La unión de tres pasadas caza unos 3 o 4
  defectos más de 38 que una sola y pide leer 14 o 15 hallazgos por contrato en vez de 10 u
  11. De los que no señalan nada plantado no se sabe cuántos son defectos reales del original
  y cuántos falsos: hace falta una persona o un juez ya calibrado sobre una muestra.
- **El control que Opus señala siempre.** Uno de los 23 pasajes sin editar lo señala Opus en
  las tres pasadas. Si es un defecto real del contrato original, ese pasaje no vale como
  control.
- **Mismo contrato, distinta longitud: hecho.** Seis contratos, enteros y recortados al 32-54 %,
  con los mismos defectos en el mismo sitio (`python3 -m ptd dentro plant` y `dentro report`,
  `results/20261121-dentro-del-contrato.md`): 90 % frente a 92 %, intervalo de -2 a +9 puntos.
  La longitud por sí sola casi no pesa.
- **Falta la posición.** En ese experimento todos los defectos caen en la primera parte del
  contrato entero. Queda plantar el mismo defecto formal al principio y al final de un mismo
  contrato largo (los `wd` son locales y se pueden plantar en cualquier sitio) y ver si el
  final se lee peor.
- **Que la revisión diga hasta dónde leyó.** Sonnet leyó 1.073 de 4.154 líneas de `grantierra`
  en dos pasadas y unas 2.070 en la tercera, y solo lo dijo en el mensaje de cierre. El JSON
  de salida debería llevar un campo con la última línea leída; cambia el instrumento, así que
  va con número de versión.
- **Más turnos para los revisores, en una versión nueva del instrumento.** Con `maxTurns: 12`
  no cabe un contrato de más de unas 5.000 líneas. Cambiarlo altera el instrumento, así que va
  con número de versión y sin mezclar tandas de antes y de después.
- **Juntar tandas siempre con `python3 -m ptd pool work-...`** y guardar cada tanda en su
  carpeta (`--work work-nombre`): las cuatro primeras se sobrescribieron y de ellas solo queda
  el informe agregado.

Cómo traer contratos cuando el entorno no deja bajar CUAD: el conector de Hugging Face lee
`hf://datasets/theatticusproject/cuad/CUAD_v1/full_contract_txt/...` por trozos de 70.000 bytes,
y `tools/prep_cuad.py --txt` los prepara. Antes de gastar un subagente, comprobar que el fichero
ensamblado tiene los bytes esperados y ningún tramo repetido: un trozo mal colocado ya costó dos
proponentes.

Criterio para seguir con cantidades repetidas: que la auditoría dé por buenos al menos nueve de
cada diez huecos. La de Fable da 75 de 81. Si la humana baja de ahí, se rehace la validación
antes de plantar nada más.

## 1. Validar por simulación el estimador de anclas

Es la pieza estadística más arriesgada de la propuesta y todavía no está probada.

Objetivo: estimar cuántos defectos naturales (no plantados) existen en un corpus, y por tanto la
cobertura real de cada revisor, usando los plantados como anclas.

Modelo de trabajo: el revisor `r` detecta el defecto `i` con probabilidad
`sigmoide(a_r - b_i)`. La dificultad `b_i` es compartida por todos los revisores, y eso es lo
que rompe la captura-recaptura ingenua: los defectos que ve uno son los fáciles, que también ven
los demás.

Estimadores que hay que implementar en `ptd/anchors.py` (numpy y scipy permitidos solo aquí):

- Lincoln-Petersen o modelo de independencia, como referencia que se espera sesgada.
- Cota inferior de Chao.
- Rasch con dificultad normal, ajustado solo sobre los naturales observados (verosimilitud
  truncada en "al menos un revisor lo vio").
- Rasch calibrado con anclas: habilidades `a_r` estimadas sobre los plantados, donde la celda
  "no lo vio nadie" sí se observa, y distribución de dificultad de los naturales estimada con
  esas habilidades fijas.
- Corrección por recuperación: aplicar el estimador a los plantados fingiendo no conocer los
  que nadie vio, comparar con la verdad y corregir la estimación de los naturales con ese
  cociente. Es la lógica de la recuperación de un patrón añadido en química analítica.

Escenarios de `tools/sim_anchors.py`, 500 réplicas cada uno: bien especificado; naturales más
heterogéneos que los plantados; naturales desplazados hacia difícil; una cola del 20 % de
naturales casi indetectables; un revisor que es mejor con plantados que con naturales; y 3
revisores frente a 8.

Entregable: `results/anchors-sim.md` con sesgo y error cuadrático de cada estimador en cada
escenario, y una recomendación clara: qué estimador se fija en el protocolo y en qué condiciones
no debe usarse. Si ninguno queda dentro de un 20 % de error en los escenarios realistas, se dice
y el brazo de errores naturales sale del experimento de lanzamiento.

## 2. Curva psicométrica y bootstrap por contrato

Ajuste logístico por revisor y familia sobre los niveles, con intervalos por bootstrap de
contratos (no de observaciones). Añadirlo al informe cuando haya al menos 30 observaciones por
celda.

## 3. Corredor por API para otros laboratorios

`ptd/runner.py` contra un endpoint compatible con OpenAI (`LLM_BASE_URL`, clave como secreto de
red del entorno cloud, dominio añadido a la lista de red del entorno). Mismo prompt que los
subagentes, sin herramientas ni ficheros: ese es el aislamiento de verdad. Registrar modelo,
fecha, temperatura y tokens de cada llamada.

## 4. Corpus fresco de EDGAR

Descargar anexos EX-10 presentados después del corte de entrenamiento más reciente. Requiere un
entorno cloud con `sec.gov` permitido y respetar el acceso justo de la SEC (User-Agent con
contacto y ritmo moderado). Filtrar por longitud y por número de huecos con `ptd census`.

## 5. Familias sustantivas con hueco validado

Un modelo propone el hueco (dos pasajes que afirman la misma cantidad u obligaciones
compatibles), se edita uno, y dos modelos distintos más una muestra revisada por una persona
confirman que el resultado es un defecto real. La dosis es la distancia en tokens entre los dos
pasajes.

Hecho: cantidades repetidas (`ptd/gaps.py`, familia `sub`, diseño en `docs/PROTOCOLO.md`,
sección 4). Falta:

- La auditoría humana. `python3 -m ptd gaps audit` deja la muestra en `library/audit.md`.
- Revalidar las bibliotecas existentes. Se validaron preguntando si el ancla fija la cifra,
  sin decir a qué valor cambiaba, y así se coló un hueco en el que subir el plazo no es una
  contradicción clara. Los validadores ya reciben `new_value`.
- Obligaciones que se contradicen y sumas de tablas que no cuadran. Ahí la edición ya no es
  cambiar una cifra, así que hay que decidir quién escribe el texto nuevo sin dejar rastro de
  estilo. El filtro de realismo del punto 6 pasa a ser requisito.
- Un proponente de otro laboratorio, para que los huecos no los elija la misma familia que
  luego revisa.
- Controles sustantivos. Con un hueco plantable por contrato no quedó ninguno sin editar, así
  que la tasa de falsas alarmas del nivel 4 está sin medir.

## 5 bis. El juez ve la omisión y no la puntúa

En siete tandas el juez Sonnet nombró el defecto omitido en 34 de 42 pares y solo puso menos
nota a la versión peor en 17. Marcó como inválidos 24 de 24 hallazgos falsos y bajó la nota en
17. Y de los sustantivos que la revisión no había cazado, solo encontró 1 de 20. Son dos
cosas distintas: una nota entera del 1 al 10 no recoge lo que el propio juez ha escrito, y el
juez no añade cobertura sobre lo que al revisor se le escapa. El informe ya da la
descomposición por par. Qué hacer:

- Probar un segundo modo de juez con elección forzada entre dos versiones de la misma revisión
  y ver si la sensibilidad sube.
- Repetir con Opus de juez y con un juez de otro laboratorio: H3 predice que el segundo sí
  añade cobertura.
- Si se confirma, añadirlo al protocolo como hipótesis propia.

## 6. Filtro de realismo

Discriminador: dado solo el pasaje, ¿está editado? Si acierta por encima del azar en una
familia, esa familia deja rastro y se corrige el generador.

## 7. Línea base humana

El mismo test a profesionales, como sujetos y no como correctores: 3 variantes cada uno con
tiempo limitado. Da la comparación que un comprador entiende: el agente frente a su propio
equipo, sobre los mismos estímulos.

## 8. Pre-registro

Congelar `docs/PROTOCOLO.md` con su hash y la fecha antes de la tanda completa.
