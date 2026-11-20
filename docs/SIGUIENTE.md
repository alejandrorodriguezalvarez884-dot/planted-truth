# Lo que falta, por orden

Cada punto se puede pedir tal cual a una sesión de Claude Code: "Lee docs/SIGUIENTE.md y haz el
punto N".

## 0. Replicar la curva de longitud

Las cuatro tandas `mini` del 20 de noviembre de 2026 (cifras en `docs/PRODUCTO.md`) dan techo
en contratos de 26.000 a 44.000 caracteres y lo pierden al crecer el documento. A 225.000
caracteres Haiku caza el 79 %, Sonnet el 82 % y Opus el 89 %, los sustantivos bajan a 25 de 36
y el juez deja de nombrar las omisiones (2 de 6). Cada punto sale de tres contratos, así que
antes de enseñarlo hay que replicarlo:

- **Más contratos por punto.** Al menos seis más en `data/contracts-largos/` y seis más en
  `data/contracts-muy-largos/`, y analizar por contrato, no por observación.
- **Mismo contrato, distinta longitud.** Comparar contratos distintos mezcla longitud con tipo
  de contrato. La versión limpia recorta un contrato muy largo por secciones enteras y planta
  los mismos huecos en la versión corta y en la larga.
- **Separar leer de razonar.** Dos revisiones de Sonnet se pararon antes de acabar el fichero.
  Con el corredor por API (punto 3) el documento entra entero. Hasta entonces, registrar en
  `check` hasta qué línea cita cada revisión.
- **Un cuarto punto.** CUAD tiene contratos de 290.000 a 335.000 caracteres.

Cómo traer contratos cuando el entorno no deja bajar CUAD: el conector de Hugging Face lee
`hf://datasets/theatticusproject/cuad/CUAD_v1/full_contract_txt/...` por trozos de 70.000 bytes,
y `tools/prep_cuad.py --txt` los prepara. Antes de gastar un subagente, comprobar que el fichero
ensamblado tiene los bytes esperados y ningún tramo repetido: un trozo mal colocado ya costó dos
proponentes.

Criterio: si al replicar Opus vuelve a pasar del 95 % en el nivel 4 de los muy largos, las
cantidades repetidas no sirven de escalera para los modelos punteros y se pasa a obligaciones
contradictorias (punto 5).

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

En contratos cortos y largos el juez Sonnet nombró el defecto omitido en 16 de 18 pares y marcó
como inválido el hallazgo falso en 18 de 18, pero solo puso menos nota a la versión peor en 8
de 18 y en 12 de 18. No es la ceguera de H1: es que una nota entera del 1 al 10 no recoge lo
que el propio juez ha escrito. La ceguera de H1 aparece aparte, en los contratos muy largos,
donde solo nombra la omisión en 2 de 6. Con 24 pares y un solo juez son pistas, no resultados. El informe ya da la
descomposición por par (vio y bajó la nota, vio y no la bajó, no vio). Qué hacer:

- Probar un segundo modo de juez con elección forzada entre dos versiones de la misma revisión
  y ver si la sensibilidad sube.
- Si se confirma con más pares y otro juez, añadirlo al protocolo como hipótesis propia.

## 6. Filtro de realismo

Discriminador: dado solo el pasaje, ¿está editado? Si acierta por encima del azar en una
familia, esa familia deja rastro y se corrige el generador.

## 7. Línea base humana

El mismo test a profesionales, como sujetos y no como correctores: 3 variantes cada uno con
tiempo limitado. Da la comparación que un comprador entiende: el agente frente a su propio
equipo, sobre los mismos estímulos.

## 8. Pre-registro

Congelar `docs/PROTOCOLO.md` con su hash y la fecha antes de la tanda completa.
