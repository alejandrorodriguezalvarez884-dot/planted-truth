# Lo que falta, por orden

Cada punto se puede pedir tal cual a una sesión de Claude Code: "Lee docs/SIGUIENTE.md y haz el
punto N".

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

## 6. Filtro de realismo

Discriminador: dado solo el pasaje, ¿está editado? Si acierta por encima del azar en una
familia, esa familia deja rastro y se corrige el generador.

## 7. Línea base humana

El mismo test a profesionales, como sujetos y no como correctores: 3 variantes cada uno con
tiempo limitado. Da la comparación que un comprador entiende: el agente frente a su propio
equipo, sobre los mismos estímulos.

## 8. Pre-registro

Congelar `docs/PROTOCOLO.md` con su hash y la fecha antes de la tanda completa.
