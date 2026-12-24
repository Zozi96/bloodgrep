Continúa y TERMINA el programa de diferenciación de **spoor** (github.com/Zozi96/spoor) hasta publicar el release **v0.2.0**. Trabajas en el clon local del repo, en la rama `feat/v0.2-differentiators`. Lee primero el handoff completo: `docs/differentiation/HANDOFF-v0.2.0.md` dentro del repo — este prompt lo resume, el handoff manda en caso de duda. Todo el material del programa vive en `docs/differentiation/` del repo.

CONTEXTO MÍNIMO
- spoor es búsqueda de código indexada para agentes (índice de trigramas mmap, daemon global, presupuesto de tokens, MCP). Compite contra bgrep (paridad con ripgrep) y CodeGraph (grafo semántico) como *memoria de codebase para agentes*, no como escáner.
- Diseño y plan: `docs/differentiation/REPORT-differentiation.md` (candidatos C1–C11, medición §6, orden §7), `docs/differentiation/11-CODEGRAPH-ACTION-PLAN.md` (grafos N1–N4 y guardrails) y `docs/adr/0005-agent-output-contract-and-ranking.md` en el repo.
- Decisión del dueño: UN solo release v0.2.0 con todo el programa; commit+push al cierre de cada paso verificado; si una puerta de calidad falla, NO aterrices y reporta el bloqueo con evidencia.

ESTADO ACTUAL (verificado)
- Rama en `7c6a47b` (== origin), main intacta en `29fad17`, versión ya en 0.2.0.
- HECHO: Ola 1 (C10 contrato spoor.search/v1 + C1 ranking + C4 rollups; recall preliminar de definiciones 98–100% en 1ª página vs 21–58% en orden de recorrido), Ola 2 (C3 diagnóstico de cero resultados + near-miss), Ola 3 (C5 batch, C9 working-set, C11 telemetría), C2 memoria de sesión con puerta de frescura, N1 eval MCP-vs-MCP en el repo.
- HAY UN CHECKPOINT WIP de N2 (`find_symbol`) commiteado tras `7c6a47b` (mensaje `wip(symbols): N2 find_symbol checkpoint…`): 11 archivos modificados + nuevos `src/symbols/`, `src/define/`, `src/cli/def.blood`, `src/search/symbol.blood`, `src/budget/symbols.blood`. **Compila** (`blood build` OK) pero su estado de tests NO está verificado.

LO QUE FALTA, EN ORDEN
1. Revisa el WIP de N2: corre la suite, completa `find_symbol` (definiciones calculadas al consultar, 0 bytes de índice; CLI `spoor def NAME`, tool MCP `find_symbol`, outline de archivo), commit+push.
2. Prueba formal de C2: 3 corridas verdes consecutivas de `tests/test_session.py` (el fix `b26125f` ya está; falta la prueba) y suite completa ≥ baseline.
3. N3: referencias ordenadas con clasificación por línea (definición/llamada/import/comentario) y callers/callees aproximados, declarando siempre la ambigüedad por nombre.
4. N4: herramienta `explore` con presupuesto (default 1,000 tokens) que combine N2+N3 en una llamada.
5. Decisión C7: sidecar de símbolos indexado `sym.bgi` SOLO si la medición N1/N3 prueba que calcular al consultar es el cuello de botella; si no, documenta el no en el ADR/BENCHMARKS.
6. C6: push por hooks con gating estricto (hot map <250 tokens al inicio del turno; aviso de fan-out antes de editar, umbrales altos). Diseña primero en el ADR el vínculo sesión-hook ↔ sesión-MCP que C2 dejó pendiente.
7. Medición completa §6 del informe en BENCHMARKS.md: tokens por tarea y recall@presupuesto de 2,000 tokens, rankeado vs orden de recorrido. Corpora (no están en git): Django = `git clone https://github.com/django/django.git` (medido en `bb4be85`); sintético-51k = `bench/gen_corpus.py` del repo. Publica los números tal cual salgan.
8. Aterrizaje: merge a main y release v0.2.0 con el workflow del repo; verifica assets e instalación por red (`install.sh`) y redacta notas con los diferenciadores.

REGLAS DE VERIFICACIÓN
- Baseline en `docs/differentiation/baseline.txt` (medida como root en la VM de origen). Si corres como usuario no-root, los artefactos de root de esa baseline (1 en blood test, 10 en test_cli.sh) no deberían aparecer: la expectativa es suite limpia y cualquier fallo es señal real. Cero regresiones nuevas respecto a los conteos buenos de la baseline.
- Guardrails: índice +20% máx, indexado en frío +15% máx, latencia de `search_code` ±5%, daemon idle +1 MB máx, toda salida nueva bajo presupuesto de tokens contando lo omitido.
- No clones el grafo completo de CodeGraph; nada de embeddings ni AST. Cada capacidad llega a CLI, MCP y las copias del skill/integraciones sincronizadas, con docs actualizados.

Al terminar cada paso, repórtalo con evidencia (hashes, conteos de tests, números de medición). Al final: hash de main y URL del release v0.2.0 verificado.
