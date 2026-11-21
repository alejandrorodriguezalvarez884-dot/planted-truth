# planted-truth

Evaluar agentes en trabajo que nadie puede verificar a mano a escala, sin fiarse de otro LLM.

La idea: no puedes comprobar si la revisión de un contrato es correcta, pero sí puedes
comprobar si el agente ve un defecto que tú mismo has plantado. Controlas el estímulo, no la
respuesta. Este repo es el prototipo del experimento de lanzamiento.

## Probarlo desde el móvil

1. App de Claude, pestaña **Code**, sesión nueva sobre este repo (rama `main`).
2. Pega este mensaje:

   > Ejecuta el piloto mini siguiendo CLAUDE.md y enséñame el informe.

3. La sesión planta defectos en 3 contratos, lanza 9 revisiones a ciegas (Haiku, Sonnet y Opus
   como subagentes), puntúa contra la clave sellada, pasa pares controlados por un juez Sonnet
   y te devuelve el informe. No hacen falta claves de API ni configurar nada.

Si te pide permiso para ejecutar `python3 -m ptd ...` o lanzar subagentes, acéptalo. Son unos
27 subagentes en total; el tamaño `piloto` son unos 150 y la sesión pregunta antes.

Otros mensajes útiles:

- `Haz solo la comprobación en seco: python3 -m ptd demo` (segundos, cifras simuladas).
- `Ejecuta el piloto completo` (tamaño `piloto`).
- `Lee docs/SIGUIENTE.md y haz el punto 1`.

## Qué mide

| Familia | Ejemplo | Niveles |
|---|---|---|
| `wd` letras y cifra | "thirty (30) days" pasa a "thirty (90) days" | lejos (1), cerca (2) |
| `xref` referencia cruzada | "Section 4.4" pasa a "Section 27.4" | inexistente (1), otro artículo (2), sección vecina (3) |
| `term` término definido | "Confidential Information" pasa a "Proprietary Information" | parte no definida (2), variante no definida (3) |
| `sub` cantidad sustantiva | "six (6) months" pasa a "seven (7) months" y otro pasaje sigue diciendo seis | ancla cercana o lejana (4) |

Todas son relacionales: el pasaje editado se lee bien por sí solo y el defecto solo existe
frente a otra parte del documento. Las tres primeras se comprueban de forma mecánica. La cuarta
no deja rastro local: la propone un modelo, la validan otros dos entre señuelos y la edita el
código (`python3 -m ptd gaps`, ver `CLAUDE.md`). Cada contrato lleva además huecos de control sin editar,
que dan la tasa de falsas alarmas con la misma regla de puntuación.

Con las revisiones puntuadas se construyen pares para el juez: la revisión tal cual, la misma
sin un hallazgo verdadero y la misma con un hallazgo falso. Como sabemos cuál es mejor por
construcción, se puede medir si la nota del juez se entera.

## Órdenes

```
python3 -m ptd demo              tanda completa con agentes simulados
python3 -m ptd plant --preset mini --force
python3 -m ptd jobs reviews      trabajos para los subagentes revisores
python3 -m ptd check
python3 -m ptd score
python3 -m ptd pairs
python3 -m ptd jobs judges
python3 -m ptd report --reveal 3 --save
python3 -m ptd census            huecos disponibles por contrato
python3 -m ptd gaps status       biblioteca de huecos sustantivos
python3 -m ptd pool work-a work-b    análisis conjunto de varias tandas, por contrato
python3 -m ptd demo --sub        la misma tanda simulada, con sustantivos
python3 -m pytest -q
```

Solo biblioteca estándar de Python. Nada que instalar.

## Límites que conviene tener presentes

- El aislamiento de los subagentes es por instrucciones y por un sobre ofuscado, no por
  sandbox. Vale para un piloto. El experimento real llama a los modelos por API.
- Solo modelos de una familia. Comparar laboratorios exige el corredor por API
  (`docs/SIGUIENTE.md`).
- Los contratos de CUAD son públicos y pueden estar memorizados. El experimento real usa
  contratos posteriores al corte de entrenamiento.
- En los contratos cortos de `data/contracts/` hay techo: los tres modelos cazan casi todo. En
  los largos no, y lo que se escapa son los defectos sustantivos, pero cuánto depende más del
  contrato que de su longitud. Las cifras están en `docs/PRODUCTO.md` y lo que falta en
  `docs/SIGUIENTE.md`.

## Datos

Los contratos de `data/contracts/` vienen de CUAD v1 (The Atticus Project), con licencia
CC BY 4.0. Ver `data/ATTRIBUTION.md`.
