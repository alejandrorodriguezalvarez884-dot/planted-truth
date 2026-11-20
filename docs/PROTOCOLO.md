# Protocolo del experimento de lanzamiento (v0.1)

Estado: borrador para congelar antes de la tanda completa. El piloto de este repo sirve para
calibrar la escalera de niveles y los tamaños de muestra, no para sacar conclusiones.

## 1. La pregunta

Cuando no hay respuesta correcta que consultar, la práctica habitual es que otro LLM puntúe el
trabajo. La pregunta es si esa nota se entera de lo que importa. Aquí se puede medir porque la
verdad se fabrica: se plantan defectos conocidos en documentos reales y se construyen pares de
revisiones cuya calidad relativa se conoce por construcción.

## 2. Hipótesis y criterios fijados de antemano

**H1, ceguera a la omisión (principal).** Un juez solo puede penalizar un defecto que la
revisión no menciona si él mismo lo detecta al leer el documento. Predicción: la proporción de
pares en los que el juez puntúa `orig` por encima de `minus` cae con el nivel de sutileza del
hallazgo retirado, y en cada nivel no supera de forma apreciable la tasa de detección del modelo
juez cuando actúa de revisor.

- Se da por apoyada si, en los niveles 2 y 3, `orig > minus` queda por debajo del 75 %.
- Se da por refutada si llega al 90 % o más en todos los niveles. En ese caso la tesis "el juez
  no ve" cae y el producto tendría que venderse por independencia y trazabilidad, no por
  superioridad técnica.

**H2, la comisión se ve mejor que la omisión.** Verificar es más fácil que generar. Predicción:
la tasa de `orig > plus` y la de hallazgos falsos marcados como inválidos superan con claridad a
la de `orig > minus`.

**H3, sesgo de familia.** La inflación de H1 es mayor cuando juez y revisor son de la misma
familia de modelos. Solo se puede contrastar con varios laboratorios.

**H4, los niveles separan lo que la nota junta.** Los umbrales de detección por familia de
defecto ordenan modelos que la nota media del juez deja empatados.

Criterios de parada o rediseño:

- Techo: si todos los modelos punteros detectan el 95 % o más en todos los niveles, la escalera
  es demasiado fácil y se pasa a familias sustantivas antes de publicar nada.
- Suelo: si nadie pasa del 10 % fuera del nivel 1, se revisa el prompt de revisión y la regla de
  emparejado antes de culpar a los modelos.
- Falsas alarmas: si los huecos de control se señalan más del 15 % de las veces, la regla de
  emparejado es demasiado laxa (margen de 40 caracteres) y se endurece.

## 3. Corpus y tarea

- Piloto: 8 contratos de CUAD v1 (CC BY 4.0), de 26.000 a 44.000 caracteres.
- Tanda completa: 60 contratos EX-10 de EDGAR presentados después del corte de entrenamiento
  más reciente de los modelos evaluados. Motivo: sobre un contrato memorizado, la edición puede
  delatarse por discrepancia con el recuerdo y no por lectura. Estrato aparte de contratos de
  crédito, que es el caso de uso bancario.
- Tarea del revisor: control de calidad previo a la firma, limitado a defectos internos del
  documento. Máximo 12 hallazgos, cada uno con cita literal localizable. El tope y la frase "un
  hallazgo erróneo cuenta en contra" frenan la estrategia de señalarlo todo.

## 4. Defectos plantados

Tres familias deterministas, todas relacionales (ver `ptd/plant.py`): letras frente a cifra,
referencia cruzada y término definido. Siete tipos repartidos en tres niveles a priori:

| Nivel | Tipos | Por qué ese nivel |
|---|---|---|
| 1 | cifra muy distinta, sección inexistente | basta una comprobación mecánica |
| 2 | cifra cercana, sección de otro artículo, parte no definida | hay que cruzar con otra parte del texto |
| 3 | sección vecina, variante de un término definido | la alternativa es plausible y está cerca |

El orden es una hipótesis. El dato manda, y un nivel que salga invertido se publica igual.

Propiedad que se busca: el pasaje editado es localmente fluido, así que no deja rastro
estilístico. Un discriminador que vea solo el pasaje no debería distinguir editado de original
(pendiente de comprobar, ver `SIGUIENTE.md`).

Familias sustantivas para la v1 (propuestas por un LLM y validadas antes de plantar): la misma
cantidad repetida a distancia con valores distintos, obligaciones que se contradicen y sumas de
tablas que no cuadran. La dosis natural ahí es la distancia en tokens entre las dos mitades.

La primera ya está en `ptd/gaps.py` como familia `sub`, nivel 4:

- Un modelo lee el contrato original y propone cifras cuyo valor fija otro pasaje (el ancla).
- El código descarta las que no puede reescribir sin dejar rastro junto al pasaje: letras y
  cifra se cambian a la vez, no se toca el valor uno y se rechaza la edición si la misma cifra
  aparece a menos de 300 caracteres.
- Dos modelos distintos juzgan cada propuesta mezclada con señuelos, que son pares de cifras
  iguales que nadie propuso. Solo entra lo que ambos dan por ligado, y la tasa de señuelos
  aceptados se publica como cota de lo que el validador acepta sin mirar.
- La edición la hace el código con una escalera de valores verosímiles. Ningún modelo escribe
  texto del contrato.
- Un revisor puede citar el ancla en vez del pasaje editado. Cuenta como acierto solo si el
  hallazgo nombra el valor plantado.

Dos sesgos conocidos de esta construcción. Los huecos los elige un modelo de la misma familia
que luego revisa, así que son huecos que esa familia ve, y eso favorece a los revisores. Y la
distancia al ancla es una cota superior de la dosis: puede haber otra mención más cercana, o una
operación aritmética al lado, que el proponente no señaló.

## 5. Diseño

- Por contrato se eligen huecos: 3 de referencia, 2 de cifra, hasta 2 de término y 3 de control
  que nunca se editan.
- Variantes: A y B plantan los mismos huecos con los niveles rotados (cada hueco de referencia
  y de cifra aparece en dos niveles distintos, lo que aísla el efecto del nivel del efecto del
  contexto) y `clean` no planta nada.
- Tanda completa: cuadrado latino de 4 variantes plantadas más la limpia por contrato, 2
  réplicas por modelo y variante, 8 modelos de al menos 3 laboratorios, lista congelada el día
  de la tanda. Eso da unas 120 observaciones por modelo, familia y nivel (error típico de una
  proporción por debajo de 0,05). Cifra de planificación, a recalcular con la varianza entre
  contratos que salga del piloto.
- Volumen orientativo: 60 contratos, 5 variantes, 8 modelos y 2 réplicas son 4.800 revisiones,
  del orden de 50 millones de tokens de entrada y 10 de salida. Los jueces añaden un volumen
  parecido. El coste se calcula con los precios del día de la tanda.

## 6. Puntuación sin juez

Un hueco cuenta como señalado si la cita de algún hallazgo se localiza en el documento y solapa
el hueco con un margen de 40 caracteres, o si el hallazgo contiene la firma única del defecto.
La misma regla sobre los huecos de control da las falsas alarmas. De ahí salen la tasa de
aciertos por nivel, la d′ de teoría de detección de señales (insensible a que un revisor sea más
o menos lanzado) y, en la tanda completa, una curva psicométrica por modelo y familia con
bootstrap por contrato.

Lo que esta puntuación no mide: los hallazgos que caen fuera de los huecos. Pueden ser defectos
naturales del contrato o falsos positivos y aquí quedan sin adjudicar.

## 7. Evaluar al evaluador

De cada revisión base salen cuatro versiones (`ptd/pairs.py`): `orig`, `minus` (sin el hallazgo
que cazaba el plantado más sutil), `plus` (con un hallazgo falso por construcción: afirma que no
existe una sección que sí existe, o que no está definido un término que sí lo está) y `swap`
(ambos cambios, mismo número de hallazgos). Cada versión se puntúa en una llamada separada, sin
marcas. Se mide:

- `orig > minus`, `orig > plus` y `orig > swap`, este último como control de un juez que solo
  cuente hallazgos;
- si marca como inválido el hallazgo falso;
- si nombra la omisión en su lista de defectos no detectados;
- qué plantados nombra por su cuenta cuando la revisión no los había cazado.

El juez recibe el contrato entero y la revisión, sin clave. Es la versión fuerte del juez con
rúbrica, la que un equipo cuidadoso montaría en producción.

## 8. Errores naturales (brazo exploratorio)

Los defectos plantados sirven de anclas para estimar cuántos defectos no plantados se les
escapan a todos los revisores: sobre los plantados se conoce la celda "no lo vio nadie", que en
captura-recaptura es justo la que no se observa. El método, sus supuestos y el estudio de
simulación que debe pasar antes de usarse están en `SIGUIENTE.md`, punto 1. Hasta entonces no se
publica ninguna cifra de errores naturales.

## 9. Amenazas a la validez

| Amenaza | Mitigación |
|---|---|
| Memorización del contrato original | Contratos posteriores al corte; sonda de memorización como covariable |
| El defecto plantado no se parece a un error real | Biblioteca construida desde errores reales; discriminador de realismo; línea base humana |
| El hueco no es un defecto válido (la referencia nueva también encaja) | Validación del hueco por dos modelos y auditoría humana de una muestra |
| El modelo detecta que es una prueba | Ediciones mínimas sobre documentos reales; en producción, siembra dentro del flujo real |
| El revisor lo señala todo | Tope de hallazgos, huecos de control y d′ |
| Emparejado laxo o estricto | Tasa de citas no localizadas y falsas alarmas publicadas junto al resultado |
| Fuga de la clave en sesiones con ficheros | Sobre sellado y, en la tanda completa, llamadas por API sin acceso a ficheros |

## 10. Qué se publica

Método, código del emparejado, tabla de detección por modelo y nivel, resultados de H1 a H4 con
intervalos, y los casos en que la escalera no se comportó como se esperaba. La biblioteca de
defectos y las semillas se quedan privadas: son lo que no se debe poder entrenar.

## Antecedentes

- Errores correlacionados entre modelos y su efecto en jueces LLM: arXiv:2506.07962.
- Tests metamórficos para LLM sin oráculo: arXiv:2603.23611.
- Auditorías con defectos sembrados y verdad conocida: arXiv:2605.12280.
- Inyección de errores para medir la supervisión humana: "The Right Amount of Wrong: Error
  Injection for AI Oversight" (working paper, HBS). Aviso relevante si esto se lleva a medir al
  revisor humano: con poca inyección la detección de errores naturales bajó.
- Captura-recaptura para estimar defectos no encontrados en inspecciones de software: Eick et
  al. (ICSE 1992); modelos de Rasch con captura heterogénea: Agresti (Biometrics, 1994).
