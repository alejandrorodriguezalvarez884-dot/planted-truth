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
   prompts de los subagentes. Lo mismo vale para la biblioteca de huecos sustantivos: no abras
   `library/proposals/`, `library/validate/`, `library/sealed/` ni `library/audit.md`. Los
   resúmenes de `python3 -m ptd gaps ...` solo dan recuentos y sí se pueden leer.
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

## Sustantivos: la biblioteca de huecos

Las familias formales dan techo con los modelos actuales (ver `docs/SIGUIENTE.md`). La familia
`sub` planta una cantidad coherente por sí sola que otro pasaje contradice, y necesita una
biblioteca de huecos validados en `library/`. Si existe, `plant` la usa sin pedirlo y solo
entran los contratos que tienen algún hueco (`plant --no-sub` la ignora). Para construirla:

1. `python3 -m ptd gaps jobs propose`: un subagente `proponente` por contrato original.
2. `python3 -m ptd gaps ingest`: descarta lo que no se puede editar sin dejar rastro y mezcla
   señuelos.
3. `python3 -m ptd gaps jobs validate`: subagentes `validador-sonnet` y `validador-opus`.
4. `python3 -m ptd gaps accept`: se quedan los huecos que dan por ligados los dos. Mira la
   tasa de señuelos aceptados: si no es baja, la validación no vale y no se planta.
5. `python3 -m ptd gaps jobs audit`: un subagente `auditor` (Fable) por contrato, sobre la
   misma lista ciega. Después `python3 -m ptd gaps audited` deja en la biblioteca solo lo que
   confirma y guarda lo retirado, con el motivo, en `library/audit-rechazados.md`.
6. `python3 -m ptd gaps audit` deja en `library/audit.md` una muestra para que la revise el
   usuario. Ni esa ni la de rechazados las abras tú.
7. Auditoría humana desde el móvil: `python3 -m ptd humana build --pairs
   library=data/contracts library-largos=data/contracts-largos ... --works work-a work-a-r2 ...`
   escribe `auditoria/index.html`, una tarjeta por hueco con tres botones, y se la mandas al
   usuario con SendUserFile. No la abras ni le hagas capturas: lleva la clave. Para probar
   cambios en la página, genera una con `mock gaps` en una carpeta temporal. El usuario pega
   en el chat un código `PTDAUD1...` y tú lo aplicas con `python3 -m ptd humana apply --pairs
   ... --code CÓDIGO`: da recuentos, y lo que la persona no da por defecto deja de contar en
   `pool`, `compare` y `reliability` con `--libraries`. No abras `auditoria/notas-humanas.md`.

Los pasos 1, 3 y 5 siguen las reglas 3 y 4 y admiten `--pending`. Si la sesión arrancó antes de
que existieran esos agentes y la herramienta Agent no los reconoce, añade `--inline`: da
trabajos para `general-purpose` con el campo `model` que hay que pasar. Comprobación en seco con
sustantivos simulados: `python3 -m ptd demo --sub`.

Si un alias de modelo no está disponible en esta sesión, replanta sin él
(`plant --reviewers revisor-sonnet,revisor-opus --force`) y dilo en el informe.

No hagas commit de las carpetas `work*/`. Las bibliotecas `library*/` sí están en el repo por
decisión del usuario (21-11-2026), porque fuera del repo se perdían al reciclarse el
contenedor. Vale mientras el repo sea privado: la biblioteca es lo que no debe poder entrenarse,
así que antes de hacerlo público hay que sacarlas, también del historial. Que estén en el repo
no cambia la regla 2: no las abras.
`results/` sí se puede subir si el usuario lo pide.

## Mapa del repo

- `ptd/pool.py`: análisis conjunto por contrato.
- `ptd/plant.py`: familias de defectos, niveles y selección de huecos. `ptd/gaps.py`: biblioteca
  de huecos sustantivos y reescritura de cantidades. `ptd/score.py`: emparejado
  de hallazgos con huecos. `ptd/pairs.py`: versiones orig, minus, plus y swap para el juez.
  `ptd/judge.py`: análisis de veredictos. `ptd/report.py`: informe. `ptd/mock.py`: agentes
  simulados. `ptd/seal.py`: el sobre. `ptd/humana.py`: página de auditoría humana y su código
  de vuelta. `ptd/dentro.py`: los mismos defectos en el contrato entero y en su primera parte
  (`python3 -m ptd --work work-X dentro plant` crea `work-X-entero` y `work-X-recortado`;
  `dentro report --long ... --short ...` los empareja).
- `.claude/agents/`: `revisor-{haiku,sonnet,opus}`, `juez-{haiku,sonnet,opus}`, `proponente`,
  `validador-{sonnet,opus}`, `auditor` y `revisor30-{haiku,sonnet,opus}`, que son los revisores
  con tope de 30 hallazgos en vez de 12. Para repetir una tanda con ellos sobre las mismas
  variantes: `python3 -m ptd --work work-X-30 recap --from work-X`, y `compare` para emparejar.
  Para repetir pasadas con el mismo instrumento, `recap --max-findings 12 --tag r2` y después
  `python3 -m ptd reliability work-X work-X-r2 work-X-r3`. El cuerpo de los tres revisores debe ser idéntico, y lo mismo el
  de los jueces y el de los validadores: solo cambia el modelo. Hay tests que lo vigilan.
- `data/contracts/`: contratos de CUAD (CC BY 4.0) con líneas cortas. Para añadir más:
  `tools/prep_cuad.py`. Hay tres carpetas más por longitud: `data/contracts-largos/` (93.000
  a 165.000 caracteres), `data/contracts-muy-largos/` (225.000 a 250.000) y
  `data/contracts-extra-largos/` (290.000 a 301.000). Para usarlas,
  `--contracts data/contracts-largos --library library-largos` delante de la orden (`plant`,
  `gaps`, `report`), y lo mismo con las otras. Cada tanda en su carpeta con `--work work-nombre`,
  para poder juntarlas después con `python3 -m ptd pool work-a work-b`. Con
  `--libraries library-a library-b` no cuentan los huecos que la auditoría retiró.
- `docs/PROTOCOLO.md`: hipótesis, diseño y criterios del experimento de lanzamiento.
  `docs/SIGUIENTE.md`: lo que falta, con prompts listos. `docs/PRODUCTO.md`: plan para
  convertir esto en un producto y lo que dicen los datos hasta ahora.
- Tests: `python3 -m pytest -q`.

## Al cambiar código

Solo biblioteca estándar, Python 3.9 o superior. Tras cualquier cambio en `ptd/`, pasa los tests
y `python3 -m ptd demo`. Si cambias una familia de defectos, revisa a mano una muestra de la
clave en una carpeta temporal fuera de `work/` antes de darla por válida. Para `sub`, hazlo con
un solo contrato y déjalo fuera de la tanda siguiente (`plant --exclude PREFIJO`).
