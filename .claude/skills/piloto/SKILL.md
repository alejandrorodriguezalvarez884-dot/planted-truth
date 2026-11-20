---
name: piloto
description: Ejecuta una tanda de verdad plantada de punta a punta (plantar, revisar con subagentes, puntuar, juez, informe). Úsalo cuando pidan "el piloto", "el mini" o "probar el experimento".
argument-hint: "[mini|piloto]"
---

Ejecuta la tanda `$ARGUMENTS` (si viene vacío, `mini`) siguiendo al pie de la letra la sección
"Cómo ejecutar una tanda" de `CLAUDE.md`, sin saltarte las reglas de aislamiento.

Al terminar, enseña el informe completo y debajo tu lectura en un máximo de cinco líneas.
