# HANDOFF — spoor v0.2.0 (programa de diferenciación vs bgrep/CodeGraph)

**Fecha:** 2026-12-24 ~11:05 CST · **Entrega:** Bulma → Zozi (él continúa en una sesión aparte de Claude Code)
**Estado de mis agentes:** coordinador detenido a petición de Zozi; ningún proceso claude/agy escribiendo en el repo.

## Dónde está el código

- Repo: `~/workspace/spoor` (github.com/Zozi96/spoor), rama **`feat/v0.2-differentiators`**, HEAD = origin = **`7c6a47b`**, todo lo commiteado está pusheado.
- `main` intacta en `29fad17`. Versión ya puesta a **0.2.0** en paquete/manifiestos/website (commit `0ec33bc`).
- Decisión vigente de Zozi: **un solo release v0.2.0 con TODO el programa**; nada de releases intermedios; commit+push al cierre de cada paso verificado.

## Trabajo de N2 a medias (checkpoint commiteado — OJO)

La sesión de N2 fue terminada a mitad de camino. Ese WIP quedó **commiteado como checkpoint** en la rama (mensaje `wip(symbols): N2 find_symbol checkpoint — builds, tests unverified`, justo después de `7c6a47b`) para que exista en cualquier clon:

- Modificados (11 archivos, +161/−48): `src/ask/ask.blood`, `src/budget/{budget,page}.blood`, `src/cli/cli.blood`, `src/contract/contract.blood`, `src/explain/explain.blood`, `src/main.blood`, `src/mcp/{server,worker}.blood`, `src/rank/rank.blood`, `src/search/search.blood`
- Nuevos: `src/budget/symbols.blood`, `src/cli/def.blood`, `src/define/`, `src/search/symbol.blood`, `src/symbols/`
- **Verificado por Bulma al entregar: `blood build` OK (34 s)** — el WIP compila. Estado de tests de este WIP: NO verificado. Primer paso de quien retome: correr la suite, decidir si N2 quedó funcional o hay que completarlo/rehacer partes.

## Portabilidad (añadido 2026-12-24 11:07, para continuar en otro entorno)

- Todo el material fuera del repo vive ahora TAMBIÉN dentro del repo, en **`docs/differentiation/`** (esta misma carpeta que estás leyendo si abriste la copia del repo): el informe de diferenciación, el plan anti-CodeGraph (10/11/13), la baseline y el prompt de continuación.
- **Corpora NO están en git** (274 MB): se regeneran — Django: `git clone https://github.com/django/django.git` (la copia medida iba en `bb4be85`); sintético-51k: `bench/gen_corpus.py` del propio repo (51,006 archivos).
- La baseline se midió corriendo como **root** en la VM de Muse: sus únicos fallos (1 en blood test, 10 en test_cli.sh) son artefactos de root. En un usuario no-root (p. ej. `antigravity`) esos fallos no deberían aparecer: ahí la expectativa es suite limpia, y cualquier fallo es señal real.

## Hecho y verificado (en la rama)

| Bloque | Commits | Verificación registrada |
|---|---|---|
| ADR-0005 reescrito por Opus 5.6 (rareza sobre resultados verificados; duplicados se relegan, no se ocultan) | `6791993`, `abc6761` | — |
| Ola 1: C10 contrato `spoor.search/v1` + C1 ranking + C4 rollups | `d841b48`, `7491c41`, `21c9c47`, `c535d42` | build OK, blood test 104/105; texto plano idéntico al anterior (45 comparaciones, 0 diferencias) |
| Medición preliminar C1 | `b08317f` | recall de definiciones (Python, Django) **98–100% en 1ª página vs 21–58%** en orden de recorrido |
| Ola 2: C3 cero-resultados + near-miss | `4110ae6`, `1bd4db0`, `3a17b4b`, `79681cc` | verificado en vivo: `getResponce` → sugiere `get_response` (309 matches); conteos de saltados reales. blood test 113/114 |
| Ola 3: C5 batch + C9 working-set + C11 telemetría | `0f95c02`, `0ec33bc` | blood test 125/126, CLI 198 ok, integrations ALL PASSED, install OK, e2e 28/28 |
| C2 memoria de sesión (back-references, delta, puerta de frescura de 4 condiciones) | `abc551b`, `2e446a1`, `285ffab` | blood test 138/139 |
| Fix del test de sesión (página que cabalga pista perdida del journal) | `b26125f` | commiteado; **la prueba formal de 3 corridas verdes consecutivas sigue pendiente** |
| N1: eval de agente MCP-vs-MCP (puerta de grafos) | `7c6a47b` | harness en el repo (`bench(eval)`) |

Baseline pre-cambios (sobre main `29fad17`): blood test 82/83, test_cli.sh 194 ok / 10 FAIL, integrations ALL PASSED, test_install 22/22 — en `~/workspace/spoor-differentiation/v02-work/baseline.txt`. Los únicos fallos aceptables son los **artefactos de correr como root** (1 en blood test: uninstall symlink; 10 en test_cli.sh), idénticos a la baseline.
Corpora de medición: `~/workspace/spoor-differentiation/v02-work/corpora/` (sintético-51k y Django).

## Pendiente (en orden)

1. **Cerrar N2** — revisar el WIP sin commitear (arriba), correr suites, completar `find_symbol` (CLI `spoor def`, MCP `find_symbol`, outline de archivo; definiciones al consultar, 0 bytes de índice), commit+push.
2. **Prueba formal C2** — 3 corridas verdes consecutivas de `tests/test_session.py` + suite completa ≥ baseline.
3. **N3** — referencias ordenadas (clasificación definición/llamada/import/comentario, agrupación por función contenedora) y callers/callees aproximados **declarando la ambigüedad por nombre**.
4. **N4** — herramienta `explore` con presupuesto (default 1,000 tokens) combinando N2/N3.
5. **Decisión C7** — sidecar `sym.bgi` indexado SOLO si la medición N1/N3 prueba que calcular al consultar es el cuello de botella; si no, documentar el no (ADR/BENCHMARKS).
6. **C6** — push por hooks con gating estricto (hot map <250 tokens; guardarraíl pre-edición con umbrales altos). Nota de C2: falta diseñar el vínculo sesión-hook ↔ sesión-MCP (ADR primero).
7. **Medición completa §6** del informe → BENCHMARKS.md (tokens por tarea + recall@presupuesto 2,000, rankeado vs recorrido, ambos corpora; números tal cual salgan).
8. **Aterrizaje único** — suites ≥ baseline sin regresiones nuevas, docs/README/website/skill sincronizados, merge a main y **release v0.2.0** por el workflow del repo: assets verificados + install.sh por red probado + notas con los diferenciadores. Si una puerta falla: no aterrizar; reportar el bloqueo.

## Guardrails (del plan anti-CodeGraph, vigentes)

Índice +20% máx · indexado en frío +15% máx · latencia `search_code` ±5% · daemon idle +1 MB máx · toda salida nueva bajo presupuesto de tokens (2,000 default; lo omitido se cuenta, nunca se cae en silencio) · nada de clonar el grafo completo de CodeGraph · embeddings/AST fuera (ver informe §5).

## Referencias

- Informe de diferenciación (candidatos C1–C11, §6 medición, §7 orden): `~/workspace/spoor-differentiation/REPORT.md`
- Plan anti-CodeGraph (N1–N4, guardrails, horizonte): `~/workspace/bloodgrep-review-out-v013/11-CODEGRAPH-ACTION-PLAN.md` (salida íntegra de Opus: `opus-plan-raw.md` en la misma carpeta)
- Diseño vigente: `docs/adr/0005-agent-output-contract-and-ranking.md` en el repo (incluye §§8–11: Ola 3 y C2 tal como se construyeron)
- Revisión rendimiento/calidad vs CodeGraph (insumo N1): informe 12 en `~/workspace/bloodgrep-review-out-v013/`

## Cuentas / motor

- Motor elegido por Zozi: **Claude Code, modelo `claude-opus-5-6`** (CLI v2.1.358 en esta VM, `~/.local/bin/claude`).
- Cuenta Pro (zozi.fer96@gmail.com): límite de 5 h alcanzado 2026-12-24 ~10:29 CST; **reset 13:50 CST**.
- Cuenta arkus (`claude-arkus` / `claude2`, config `~/.claude-second`): Zozi autorizó usarla para este programa el 2026-12-24 10:33 CST; Opus 5.6 verificado disponible en ella.

## Suggested skills (para la sesión que retome)

- `blood` — lenguaje y toolchain del repo (pines, errores, trampas).
- `diagnosing-bugs` — para la prueba formal de C2 y cualquier fallo de suite no explicado.
- `tdd` — las piezas nuevas (N3/N4/C6) nacieron con tests en las olas previas; mantener el patrón.
