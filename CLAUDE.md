# Verdad plantada (planted-truth)

Banco de pruebas para medir agentes en trabajo profesional no verificable, sin juez LLM y sin
expertos corrigiendo: se plantan defectos conocidos en contratos reales, se pide a los agentes
que revisen el contrato y se puntúa contra una clave sellada. Con la misma clave se fabrican
pares controlados para medir cuánto ve de verdad un juez LLM.

Idioma: responde al usuario en español. Los contratos y los prompts de los subagentes están en
inglés a propósito.

## Reglas que no se rompen

1. **No abras el sobre.** No leas `work/sealed/` ni escribas código que lo abra. Solo
   `python3 -m ptd ...` toca la clave. Tú también eres un modelo evaluable: si ves la verdad
   plantada, la tanda queda contaminada y hay que repetirla.
2. **No abras las variantes** de `work/variants/`. No te hace falta y evita filtraciones a los
   prompts de los subagentes.
3. **A cada subagente, el prompt literal** que da `python3 -m ptd jobs ...`. Ni una palabra de
   contexto añadida, ni menciones a defectos plantados, niveles o experimento.
4. **No toques las salidas** de los subagentes. Si una falta o es inválida, se relanza ese
   trabajo, no se arregla a mano. Única excepción: si un subagente no consigue escribir su
   fichero, pídele el JSON en su respuesta y escríbelo tú en la ruta de salida sin cambiar ni
   una coma.
5. `report --reveal` solo cuando ya no quede ningún trabajo por lanzar.
6. Lo que salga de `mock` o `demo` es simulado. Dilo siempre que enseñes esas cifras.

## Cómo ejecutar una tanda

Hay dos tamaños. `mini`: 3 contratos, 9 revisiones y hasta 18 veredictos (unos 27 subagentes,
pensado para probar en minutos). `piloto`: 6 contratos, 54 revisiones y hasta 96 veredictos
(unos 150 subagentes). **Antes de lanzar `piloto`, confirma con el usuario**: consume mucha
cuota.

1. Comprobación en seco (segundos, sin modelos): `python3 -m ptd demo`. Si falla, para y
   arréglalo antes de gastar nada.
2. Plantar: `python3 -m ptd plant --preset mini --force` (o `piloto`).
3. Revisiones: `python3 -m ptd jobs reviews` devuelve un JSON con `agent` y `prompt`. Lanza un
   subagente por trabajo con la herramienta Agent, usando `agent` como tipo de subagente y
   `prompt` tal cual. Lánzalos en paralelo, en lotes de hasta 9.
4. `python3 -m ptd check`. Si faltan o hay inválidas, relanza solo las de
   `python3 -m ptd jobs reviews --pending`. Dos reintentos como máximo; lo que siga fallando
   se queda fuera y se dice en el informe.
5. `python3 -m ptd score` y después `python3 -m ptd pairs`.
6. Jueces: `python3 -m ptd jobs judges`, mismo procedimiento que en el paso 3, y de nuevo
   `check` con `jobs judges --pending`.
7. Informe: `python3 -m ptd report --reveal 3 --save`. Enséñaselo entero al usuario y añade tu
   lectura en cinco líneas como mucho: si la escalera de niveles ordena la detección, qué
   hace el juez con las omisiones frente a los hallazgos falsos, y qué no se puede concluir
   con ese tamaño de muestra.

Si un alias de modelo no está disponible en esta sesión, replanta sin él
(`plant --reviewers revisor-sonnet,revisor-opus --force`) y dilo en el informe.

No hagas commit de `work/`. `results/` sí se puede subir si el usuario lo pide.

## Mapa del repo

- `ptd/plant.py`: familias de defectos, niveles y selección de huecos. `ptd/score.py`: emparejado
  de hallazgos con huecos. `ptd/pairs.py`: versiones orig, minus, plus y swap para el juez.
  `ptd/judge.py`: análisis de veredictos. `ptd/report.py`: informe. `ptd/mock.py`: agentes
  simulados. `ptd/seal.py`: el sobre.
- `.claude/agents/`: `revisor-{haiku,sonnet,opus}` y `juez-{haiku,sonnet,opus}`. El cuerpo de
  los tres revisores debe ser idéntico, y el de los tres jueces también: solo cambia el modelo.
  Hay un test que lo vigila.
- `data/contracts/`: contratos de CUAD (CC BY 4.0) con líneas cortas. Para añadir más:
  `tools/prep_cuad.py`.
- `docs/ESTADO.md`: estado del proyecto (interrumpido), pruebas hechas y resultados.
- `docs/PROTOCOLO.md`: hipótesis, diseño y criterios del experimento de lanzamiento.
  `docs/SIGUIENTE.md`: lo que falta, con prompts listos.
- Tests: `python3 -m pytest -q`.

## Al cambiar código

Solo biblioteca estándar, Python 3.9 o superior. Tras cualquier cambio en `ptd/`, pasa los tests
y `python3 -m ptd demo`. Si cambias una familia de defectos, revisa a mano una muestra de la
clave en una carpeta temporal fuera de `work/` antes de darla por válida.
