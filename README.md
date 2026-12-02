# planted-truth

Evaluar agentes en trabajo que nadie puede verificar a mano a escala, sin fiarse de otro LLM.

La idea: no puedes comprobar si la revisión de un contrato es correcta, pero sí puedes
comprobar si el agente ve un defecto que tú mismo has plantado. Controlas el estímulo, no la
respuesta. Este repo es el prototipo del experimento de lanzamiento.

> **Estado: interrumpido (diciembre de 2026).** El prototipo funciona de punta a punta y se ha
> ejecutado una tanda `mini` con modelos reales. El piloto y el experimento completo no se han
> hecho. Pruebas, resultados, trabajos parecidos y plan pendiente: [`docs/ESTADO.md`](docs/ESTADO.md).

## Qué salió en la única tanda real

Tanda `mini` del 2 de diciembre de 2026: 3 contratos, 20 defectos plantados, 9 revisiones a
ciegas y 18 veredictos de un juez Sonnet. Informe completo en
[`results/20261202-1412-mini.md`](results/20261202-1412-mini.md).

| Revisor | Nivel 1 | Nivel 2 | Nivel 3 | Total | Falsas alarmas |
|---|---|---|---|---|---|
| Haiku | 6/6 | 8/8 | 3/6 | 17/20 | 1/9 |
| Sonnet | 6/6 | 8/8 | 5/6 | 19/20 | 1/9 |
| Opus | 6/6 | 8/8 | 6/6 | 20/20 | 1/9 |

- Los niveles 1 y 2 están en el techo. Solo el nivel 3 separa a los modelos.
- El juez marcó el hallazgo falso en 6 de 6 pares y bajó la nota un punto de media.
- El juez nombró el defecto omitido en 5 de 6 pares, pero solo bajó la nota en 2 de 6.
- La muestra es demasiado pequeña para ordenar modelos o generalizar sobre jueces. Sirve para
  comprobar que la tubería funciona y que la escalera necesita defectos más difíciles.
- Coste: unos 630.000 tokens entre los 27 subagentes.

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

Todas son relacionales: el pasaje editado se lee bien por sí solo y el defecto solo existe
frente a otra parte del documento. Cada contrato lleva además huecos de control sin editar,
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
- Los defectos de esta versión son formales. Los sustantivos (una obligación que contradice a
  otra, una cifra que no cuadra con su anexo) necesitan validar el hueco y están en el plan.

## Documentación

- [`docs/ESTADO.md`](docs/ESTADO.md): pruebas hechas, resultados, trabajos parecidos y por
  dónde seguir.
- [`docs/PROTOCOLO.md`](docs/PROTOCOLO.md): hipótesis, diseño y criterios fijados de antemano.
- [`docs/SIGUIENTE.md`](docs/SIGUIENTE.md): lo que falta, punto por punto.
- [`CLAUDE.md`](CLAUDE.md): reglas para ejecutar una tanda desde Claude Code.
- [`docs/contexto-asistente-web.md`](docs/contexto-asistente-web.md): resumen en inglés del
  proyecto, pensado como contexto para un asistente web.

## Licencia

Código bajo licencia MIT (ver [`LICENSE`](LICENSE)). Los contratos de `data/contracts/` no
entran en ella: son de CUAD v1, con licencia CC BY 4.0.

## Datos

Los contratos de `data/contracts/` vienen de CUAD v1 (The Atticus Project), con licencia
CC BY 4.0. Ver `data/ATTRIBUTION.md`.
