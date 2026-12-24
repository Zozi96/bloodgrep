# 11 — Plan de acción contra CodeGraph (co-diseñado con Claude Opus xhigh)

Encargo de Zozi (00:18 CST 2026-12-24): si codegraph gana en algo — y ganó
en ALCANCE (grafo semántico) — diseñar con Opus un plan para vencerlo.
Método: Claude Code Opus, `--model opus --effort xhigh`, solo lectura
(allowedTools Read/Grep/Glob), con el benchmark del informe 10 y las
restricciones del proyecto (todo en Blood pre-alpha, sin bindings de
tree-sitter; prohibido canjear las ventajas estructurales: índice mmap
diminuto, búsqueda de un dígito de ms, salida con presupuesto de tokens,
daemon mínimo, indexado rápido). Opus verificó además el repo por su
cuenta (13.7 KLOC de Blood en src/, 4 herramientas MCP, daemon con modo
`nominate_only` ya existente). Salida íntegra de Opus:
`opus-plan-raw.md` en esta carpeta. Esto es DISEÑO; no se implementó nada.

## Guardrails que todo el plan debe cumplir (del propio plan)

- Índice: +20% máximo (Django ≤ 8.6 MB); los ítems cercanos añaden 0 bytes.
- Indexado en frío: +15% máximo; re-indexado sin cambios ≤ 250 ms.
- `search_code`: latencia mediana ±5% y paridad intacta.
- Daemon idle: +1 MB máximo sobre los 2,640 KB actuales.
- Toda salida nueva sigue la regla de presupuesto (2,000 tokens por
  defecto; lo omitido se cuenta, nunca se cae en silencio).

## Cerca (línea 0.1.x), por impacto/esfuerzo

- **N1 (S, medición primero):** medir MCP contra MCP (no CLI) y construir
  un eval de tareas de agente (~6 casos Django en evals/, 3 brazos: spoor,
  CodeGraph, ambos) con pass rate, llamadas, bytes y tiempo. Es la puerta
  de todo lo demás: decide si la ventaja de velocidad se sostiene en uso
  de agente y pone las metas de N2–N4. Mover el harness del benchmark al
  repo (`bench/`) para que la tabla sea reproducible.
- **N2 (S–M, alcance):** `find_symbol` — definiciones calculadas AL
  CONSULTAR, sin tocar el índice: el daemon nomina archivos con el nombre
  (modo `nominate_only` existente) y el worker confirma con patrones de
  definición por familia de lenguaje (tier 1: Python, Go, Rust, Ruby,
  PHP, JS/TS, Kotlin/Swift y Blood; tier 2 con confianza baja o fuera).
  Nueva herramienta MCP `find_symbol` + CLI `spoor def NAME` y outline
  de archivo. Ganado cuando las definiciones igualen la precisión del
  grafo en tier 1 sin añadir bytes al índice.
- **N3 (M, alcance):** referencias ordenadas y callers APROXIMADOS:
  búsqueda de palabra completa + clasificación por línea (definición,
  llamada, import, comentario) y agrupación por función contenedora;
  callees por cuerpo de la definición. Siempre declarando la ambigüedad
  por nombre ("save tiene 41 definiciones; los callers son por nombre").
- **N4 (S–M, alcance/empaque):** herramienta MCP `explore` que combina
  N2/N3 en una sola llamada con presupuesto (default 1,000 tokens):
  meta — explorar `QuerySet` en ≤4,065 B (la mitad de los 8,130 B de
  CodeGraph) pasando el caso de eval "entender X antes de editar" al
  menos igual de seguido.
- **N6 (S, ecosistema):** posicionamiento — liderar con lo que el modo
  MCP residente rival no puede borrar (indexado 34–257×, índice 26–47×
  menor, sync 12×, cobertura de texto/regex/literales, huella mínima) y
  no reclamar velocidad por llamada en modo agente hasta que N1 lo
  respalde.

## Horizonte (0.2)

El plan contempla además (detalle en la salida íntegra): H1, un sidecar
de definiciones `sym.bgi` solo si N1/N3 demuestran que el cálculo al
consultar es el cuello de botella; H2, universal-ctags opcional por
subproceso como refuerzo de tier 2 (Opus descarta expresamente el CLI de
tree-sitter por subproceso: cada usuario tendría que montar las
gramáticas); H3, análisis de impacto acotado (profundidad ≤2, parando en
nombres ambiguos) e `impact --diff`; H4, "recetas" de frameworks como
presets de regex. Nada de esto como núcleo ni por defecto. Y dice qué NO construir: un clon del grafo completo
tipo CodeGraph — costaría justo las ventajas que ganan el benchmark
(tamaño, indexado, simplicidad) para competir en el terreno del rival.

## Top 3 de Opus

1. **N2, `find_symbol` al consultar** — mejor impacto/esfuerzo: spoor
   pasa de "solo texto" a "texto + dónde se define" en tier 1, con 0
   bytes de índice y respuestas nunca desactualizadas.
2. **N3 + N4** — referencias ordenadas, callers aproximados honestos y
   `explore` con presupuesto: cubre el flujo que los agentes usan de
   CodeGraph, con la mitad de bytes y viendo referencias en archivos no
   código que un grafo de símbolos no ve.
3. **N1 primero en el tiempo** — la medición MCP-vs-MCP con eval de
   agente (días, no semanas): decide si la afirmación de velocidad vale
   en modo agente y si el sidecar de símbolos hace falta alguna vez.

## Lectura propia (coordinación)

El plan no pide tocar ningún eje perdido de rendimiento — no lo hay:
CodeGraph solo ganó alcance. La secuencia segura para spoor es N1 → N2 →
N3/N4, con los guardrails como puerta de cada paso; cada ítem declara su
medición de victoria antes de construirse. Nada de esto se implementó:
queda para decisión de Zozi.
