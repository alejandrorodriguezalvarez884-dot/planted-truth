# Lo que falta, por orden

Cada punto se puede pedir tal cual a una sesión de Claude Code: "Lee docs/SIGUIENTE.md y haz el
punto N".

## 0. Romper el techo: contratos largos

Va el primero porque las dos tandas `mini` del 20 de noviembre de 2026 dieron techo (cifras en
`docs/PRODUCTO.md`): Haiku, Sonnet y Opus cazan entre el 91 y el 100 % de lo plantado, formal y
sustantivo, en contratos de 26.000 a 44.000 caracteres. Con techo no hay escalera, no se puede contrastar H1 y no hay
nada que venderle a quien quiera saber qué se le escapa a su agente.

La palanca más barata es la longitud, y es además el caso de uso bancario: un contrato de
crédito pasa de 300.000 caracteres. Qué hacer:

- Añadir con `tools/prep_cuad.py` entre 6 y 8 contratos de CUAD de 100.000 a 190.000 caracteres.
  El límite de 1.900 líneas del test `test_contracts_fit_the_read_tool` existe para que el
  contrato quepa en una sola lectura. Por encima hay que decidir si se permite paginar.
- Construir la biblioteca de sustantivos sobre ellos (`python3 -m ptd gaps ...`). En los
  contratos cortos solo se pudo plantar un hueco por contrato (en el que se revisó a mano,
  porque los demás compartían ancla). En los largos debería haber muchos más.
- Tanda `mini` con `--kinds A,B` y comparar la detección con la de los contratos cortos, por
  nivel y por distancia al ancla.

Criterio: si con 150.000 caracteres sigue habiendo techo en el nivel 4, las cantidades
repetidas no sirven de escalera y se pasa a obligaciones contradictorias (punto 5) antes de
gastar más en corpus.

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
- Obligaciones que se contradicen y sumas de tablas que no cuadran. Ahí la edición ya no es
  cambiar una cifra, así que hay que decidir quién escribe el texto nuevo sin dejar rastro de
  estilo. El filtro de realismo del punto 6 pasa a ser requisito.
- Un proponente de otro laboratorio, para que los huecos no los elija la misma familia que
  luego revisa.
- Controles sustantivos. Con un hueco plantable por contrato no quedó ninguno sin editar, así
  que la tasa de falsas alarmas del nivel 4 está sin medir.

## 5 bis. El juez ve la omisión y no la puntúa

En las dos tandas el juez Sonnet nombró el defecto omitido en 11 de 12 pares y marcó como
inválido el hallazgo falso en 12 de 12, pero solo puso menos nota a la versión peor en 5 de 12
y en 8 de 12. No es la ceguera de H1, que exige defectos que el juez no detecte y todavía no
los tenemos. Es otra cosa: una nota entera del 1 al 10 no recoge lo que el propio juez ha
escrito. Con 12 pares y un solo juez es una pista, no un resultado. Qué hacer:

- Añadir al informe la descomposición por par: vio y bajó la nota, vio y no la bajó, no vio.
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
