# spoor vs bgrep — Descubrimiento de diferenciadores

- **Fecha:** 2026-12-24
- **Alcance:** solo investigación y diseño. Nada implementado.
- **Método:** lectura con evidencia de ambos códigos (repo `anomalyco/blood` y `~/workspace/spoor` post-rename, main `7c8bd2b`), más consultas independientes a Claude Opus y a Antigravity Orchestrator Neon (listas atribuidas en §4, sin fusionar).

---

## 1. Mapa de bgrep (con evidencia)

**Qué es.** El buscador oficial de Blood, dentro del repo del lenguaje: `anomalyco/blood/apps/bgrep`. Su propio `package.blood` lo define en una línea:

> "`bgrep`: a recursive searcher with ripgrep's contract; literals take the SIMD path and regex patterns run through `pkg/regex`'s DFA. Pure Blood with zero C code and zero unsafe blocks"

**Qué hace hoy** (README de `apps/bgrep` y su `AGENTS.md`):

- Escaneo recursivo línea a línea con el contrato completo de rg: flags, formato de salida humano y `--json` compatible con ripgrep (pensado incluso como binario sustituible vía la costura `OPENCODE_RG_BIN` de OpenCode, según su `AGENTS.md`).
- Contexto `-A/-B/-C`, filtros `-g/--glob` y `-t/-T` por tipo (231 tipos de `rg --type-list` versionados en `apps/bgrep/walk/types.blood`), multilínea `-U`, PCRE2 con lookaround y backreferences (`-P`), búsqueda en comprimidos `-z` (gzip/zstd puros en Blood), encodings `-E`, `--replace`, ordenamientos, conteos, `--vimgrep`, hipervínculos OSC-8.
- Instalación madura: Homebrew (`anomalyco/tap/bgrep`), Arch, binarios para linux-x64/baseline/arm64, macos-arm64 y **windows-x64**; `--self-update` desde la 0.1.6. Versión actual de la app: 0.1.9 (CHANGELOG, 2026-12-15); binarios de ~4.25 MiB (Linux) / 3.82 MiB (macOS).
- **Caché opcional y apagada por defecto**: `--cache` / `BGREP_CACHE=1`. Vive en `apps/bgrep/fragments.blood` + `fragments/`: guarda nombres de archivo, metadatos, prefijos de búsqueda de dos bytes y bitsets de fragmentos hasheados (detalle en su `AGENTS.md`). Sirve para saltarse archivos en búsquedas repetidas sin ordenar de un mismo directorio; si falta o no ayuda, cae a escaneo. No se usa en Windows. Es un filtro de descarte, **no** un índice consultable: no conoce símbolos, no rankea, no tiene estado entre directorios ni entre sesiones.

**Límites declarados** (sección "Limits" de su README): encodings CJK fuera (`Shift_JIS`, `EUC-JP`, `GBK`, `Big5` → exit 2); el motor default rechaza lookbehind/backreferences/lookahead >1 símbolo (eso va por `-P`); verbos PCRE `(*SKIP)`, `(*PRUNE)`, subrutinas `(?1)`, `\g<…>` fuera; `-z` con `-U`/`--null-data` topa en 128 MiB descomprimidos; divergencias documentadas de NUL tras los primeros 64 KiB frente a rg; mensajes de error con redacción propia.

**Hacia dónde apunta su diseño: paridad con rg, y la evidencia es estructural, no declarativa:**

1. Su infraestructura de calidad es **bconform**, una suite de conformidad *contra rg*: manifiesto en `tools/bconform/manifests/bgrep.json` (contraparte `"rg": "rg"`, divergencias registradas una a una: `closed-stdout@rg`, `dev-full@rg`, EPIPE, SIGINT…) y suite en `tools/bconform/src/suites/bgrep.blood`. El éxito de bgrep se *mide* como "cero divergencias con rg".
2. Su CHANGELOG (0.1.5 → 0.1.9) es exclusivamente paridad + rendimiento de escaneo: Unicode 16.0 completo, Aho–Corasick multi-patrón, paridad PCRE2 en casos extremos (50k paréntesis anidados), `-z` más rápido que `rg -z`, streaming con memoria acotada.
3. Su `AGENTS.md` interno documenta "Known deviations" contra rg con precisión de bytes: la deuda que persigue es la divergencia con rg, nada fuera de ese eje.

**Conclusión del mapa:** bgrep es stateless por invocación, de un solo árbol por corrida, con salida en orden de recorrido pensada para humanos y pipes. Cualquier capacidad que requiera estado persistente, ranking global, presupuesto de salida o conciencia de lenguaje queda *fuera de su función objetivo* — adoptarla rompería la paridad que su propia suite de conformidad protege.

---

## 2. Mapa de spoor post-rename (honesto)

Repo local `~/workspace/spoor`, main `7c8bd2b` ("rename: bloodgrep -> spoor (v0.1.0, versioning restarts)"), release v0.1.0.

**Qué hace hoy:**

- **Índice primero:** índice binario mmap de trigramas (`base.bgi` + `delta.bgi` en `<repo>/.spoor/`), fanout de 257 por primer byte, bitsets densos vs postings delta-varint; nominación que descarta archivos sin decidir matches (ADR-0002).
- **Daemon global por usuario, multi-repo:** un solo proceso, token de 256 bits en loopback, caché LRU compartida de 256 MiB en 16 shards, drenado sincrónico de `pkg/watch` en cada búsqueda (frescura ~0 ms), overlay que se compacta a `base.bgi` por umbrales (ADR-0002 §3).
- **Presupuesto de tokens real:** `src/budget/budget.blood` recorta la salida *renderizada* (texto o JSON) a `max_tokens × 4` bytes (default 2,000 tokens), con topes por archivo y de archivos, sin tirar resultados en silencio (avisos de omisión).
- **Superficie de agente:** MCP con 4 tools (`search_code`, `index_repo`, `index_status`, `drop_index`, con annotations e `initialize.instructions`; ADR-0003), motor de hooks que redirige llamadas `Grep`/`rg`/`grep`/`git grep` del agente solo cuando hay índice o el repo supera 2,000 archivos examinables, warm-up en `SessionStart`, e integraciones nativas para 6 agentes gestionadas por `setup`/`doctor` con estado reversible.
- **Benchmarks existentes** (`BENCHMARKS.md`, medidos como bloodgrep 0.1.2/Blood 0.0.21, mediana de 7): gana en huella de índice (3.3–6.1× más chico que tgrep) y en búsquedas selectivas sobre repos grandes vía índice; tgrep gana en velocidad bruta. **No existe aún una corrida contra bgrep.**

**Límites declarados** (README, "Read before adopting", líneas 34–40):

- Búsqueda de texto por líneas: **sin `--symbols`**, sin líneas de contexto (`-A/-B/-C`), sin filtros glob/tipo, sin multilínea (`-U`), sin lookaround/backreferences PCRE (regex topado a 4,096 B; literal `-F` a 1 MiB).
- Frescura por `mtime + size` fuera del daemon (un cambio que preserve ambos exige `index --rebuild`); el daemon con watch sí captura cambios al momento.
- Repos sin indexar de <2,000 archivos se escanean directo; filtros ampliados (`--hidden`, `--no-ignore`, `--include-noise`) y consultas sin texto requerido degradan a escaneo con aviso en stderr; la LRU salta archivos >4 MiB.
- Sin binario Windows (APIs portables, sin probar en CI); Blood pineado a 0.0.22 pre-alfa.

**Lo que YA lo diferencia de bgrep hoy:** categoría (agente vs humano), presupuesto de tokens, index-first + daemon con watch, MCP + hooks. Lo que NO lo diferencia: "escrito en Blood" (bgrep también, y es el oficial) y velocidad de escaneo (terreno de bgrep, donde además spoor cae a escaneo en patrones sin trigramas extraíbles).

---

## 3. La línea de falla estructural (síntesis de ambos mapas)

El contrato de ripgrep es: *sin estado, una invocación, un árbol, salida en orden de recorrido, pensada para humanos*. bgrep no puede salir de ahí sin dejar de ser bgrep — su suite bconform lo castiga.

spoor posee tres activos que bgrep no adoptará: **(a)** estadísticas de corpus precomputadas (el índice sabe cardinalidades antes de leer un byte de fuente), **(b)** estado persistente multi-repo y multi-turno (el daemon ve mutaciones e historial de consultas), **(c)** un protocolo nativo de agente (MCP + hooks + presupuesto) en vez de stdout POSIX.

Todo diferenciador durable debe requerir al menos uno de esos tres activos. Todo lo demás (más flags, más velocidad de escaneo, más formatos) es terreno que bgrep absorbe por diseño.

---

## 4. Consultas externas (listas atribuidas, sin fusionar)

### 4.1 Claude Opus — vía Claude Code headless, `--model opus`, cuenta Pro de Zozi (verificado con `auth status`; sin fallback)

Marco de Opus: el contrato rg es "stateless, one-shot scan"; spoor solo debe reclamar lo que exija (1) estado persistente, (2) ranking, (3) presupuesto, o (4) conciencia de lenguaje. Y una regla: **mantener la entrada compatible con rg** (los agentes traen priors de sintaxis rg); diferenciar en lo que *regresa*, no en el dialecto de consulta.

Su ranking (★ = su núcleo de posicionamiento):

| # | Diferenciador | Esfuerzo | Núcleo |
|---|---|---|---|
| 1 | **Empaquetado rankeado con presupuesto de tokens + continuación**: rankear hits (definiciones > código no-test > tests/vendored; rutas cortas y archivos recientes primero), fusionar ventanas solapadas, deduplicar, llenar el presupuesto y devolver cursor para el resto | M | ★ |
| 2 | **Diagnóstico de cero resultados y casi-aciertos (near-miss)**: explicar el vacío ("3 matches saltados por .gitignore", "1 archivo binario saltado", "¿quisiste decir `getUserByID`? 7 hits") con variantes de caso, snake/camel y similitud por trigramas | S–M | ★ |
| 3 | **Deltas de sesión y supresión de hits ya vistos**: el daemon versiona generaciones; "re-corre Q y muestra solo lo que cambió desde la época E" y "no reenvíes hits que ya tengo" | M | ★ |
| 4 | Handles de hit y expansión de scope envolvente (`expand(hit7)`, `enclosing(hit7)` con heurística de llaves/indentación) | S–M | |
| 5 | Clasificación de hits (definición/referencia/import/comentario/string) con taggers léxicos por lenguaje guardados en el índice; habilitar `def:Foo`. Él mismo la baja de núcleo: heurística ~85–90%, un tagger por lenguaje que mantener, y los LSP de los harnesses ya cubren parte; propone lanzarla en 6–8 lenguajes como *señal de ranking* del #1, con etiqueta de confianza | M (heurístico) | |
| 6 | Modo overview por facetas (conteos por directorio/lenguaje/test-vs-source sin cuerpos): lo baja porque `rg --count \| awk` se acerca; mejor como modo del #1 | S | |
| 7 | Consultas multi-repo con índice caliente: real pero estrecho; "publica números medidos, no afirmaciones" | ya construido | |

Su síntesis: los tres del núcleo cuentan una sola historia — **spoor gestiona el presupuesto de contexto del agente durante toda la sesión**: las respuestas caben, nunca regresan vacías sin explicación y nunca se repiten.

Trampas según Opus: frescura read-your-writes es *table stakes*, no diferenciador (si el índice sirve algo viejo tras la edición del propio agente, se pierde la confianza); "más rápido que rg" como pitch (bgrep perseguirá velocidad de escaneo y en patrones sin trigramas spoor *es* un escáner más); embeddings/búsqueda semántica (categoría equivocada, imposible sin deps); AST estructural tipo ast-grep (parsers por lenguaje en Blood puro = L+, y ast-grep ya existe); minería de historial git (sin libgit2, tocaría escribir parseo de packfiles e inflate en Blood: L para una señal que aproxima el mtime); tokenizadores exactos por modelo (trampa de datos y churn; conteo aproximado con margen); y hooks de 6 agentes como pitch central (es canal de distribución, no capacidad; liderar con MCP). Nota de esfuerzo: con Blood pre-alfa, sumar ~un nivel a lo que toque stdlib faltante (JSON, hashing, folding Unicode). Recomendación estratégica suya: **presentar a bgrep como complemento, no rival** — "bgrep para humanos y búsquedas sueltas, spoor para agentes en un loop".

### 4.2 Antigravity Orchestrator Neon — vía `agy --print --model gemini-pro-orchestrator-neon` (pairing guardado: planner Neon High, executor Hydrogen High; corrida desde /tmp, exit 0)

Marco de Neon: la línea de falla son tres activos estructurales de spoor (estadísticas de corpus precomputadas, estado persistente multi-repo/multi-turno, protocolo nativo de agente); la diferenciación durable vive solo en capacidades que requieran ≥1 de esos activos.

Su ranking (POSITIONING CORE = su top 3):

| # | Diferenciador | Esfuerzo | Núcleo |
|---|---|---|---|
| 1 | **Retrieval rankeado por corpus con proximidad multi-término (BM25 + boosts estructurales)**: DF/IDF del índice, longitud de documento, co-ocurrencia de términos en ventana de líneas (p. ej. `rate_limit` Y `redis` a ≤40 líneas, no necesariamente en la misma línea), boosts por ruta/nombre, no-test/no-vendored, líneas de declaración | M | ★ |
| 2 | **Divulgación progresiva consciente de cardinalidad (rollups facetados adaptativos)**: sonda de cardinalidad en <1 ms; si hay pocos hits, snippets completos; si hay 400, rollup jerárquico (por repo/directorio/extensión/top archivos) + 1 muestra diversa por cluster + consultas de estrechamiento y cursores de drill-down, todo dentro del presupuesto | S–M | ★ |
| 3 | **Memoria de sesión con estado (deduplicación de contexto + staleness en vivo)**: el daemon recuerda `(file_id, generación, rangos)` ya servidos por sesión; los spans ya vistos colapsan a back-references de 1 línea (`[in context: auth.rs:40-68, unchanged]`) y se marca si un archivo servido cambió desde que el agente lo vio | M | ★ |
| 4 | Push de contexto por hooks y guardarraíles pre-edición: en `UserPromptSubmit`/falla de test, extraer identificadores raros y frames de stack trace e inyectar un "hot map" de <250 tokens antes del turno 1; en `PreToolUse` antes de editar un símbolo, avisar su fan-out (`MAX_RETRIES: 14 refs en 3 repos`) | S–M | |
| 5 | Consultas compuestas en lote con presupuesto compartido: 3–8 subconsultas en una llamada MCP (definición + callers + config + fixture) o álgebra booleana a nivel archivo (`(A AND B) NOT C`), con deduplicación global y reparto justo del presupuesto (water-filling) | S | |
| 6 | Indexación léxica de símbolos y solo-código sin dependencias: scanner léxico table-driven para ~8–12 lenguajes que separa comentarios/strings y registra líneas de declaración e imports en una tabla mmap secundaria; expone `code_only`, `find_def(symbol)`, `importers_of(module)`. Estrictamente léxico y best-effort | L | |
| 7 | Federación polirepo y búsqueda de radio de impacto entre repos: grupos de workspace con nombre sobre el daemon, boost al repo del cwd y sección agrupada de consumidores en otros repos (checks de API/proto/env-var/error-code entre repos en una llamada) | S | |
| 8 | Búsqueda temporal / de working-set: journal rodante de ediciones del watch (`file_id`, timestamp, sesión) para acotar o ponderar por recencia (`modified_since: "15m"`, `changed_this_session`), más garantía explícita de frescura | S | |

Su posicionamiento propuesto: *"bgrep is a fast text scanner. spoor is stateful codebase memory for agents: ranked for a token budget, adaptive when results explode, and aware of what the agent already read."* Y emparejar el núcleo con #5 y #7 como victorias rápidas S, dejando #4 y #6 para cuando el loop de retrieval esté sólido.

Trampas según Neon: embeddings vectoriales (rompe el contrato cero-deps y offline; el BM25+proximidad captura ~80–85% de la ganancia práctica); AST/tree-sitter o grafos de llamadas con tipos (eso es de compiladores/LSP, agujero de mantenimiento en Blood pre-alfa); liderar con velocidad bruta en un solo repo (invisible para el agente cuando un turno LLM dura 2–5 s, y bgrep cerrará esa brecha); truncamiento ingenuo de presupuesto o "tenemos JSON" como foso (rg ya trae `--json`, `-C`, `--max-count` y los harnesses ya truncan: el foso es gastar el presupuesto *con inteligencia*); historial git completo (packfiles/deltas en Blood puro = esfuerzo masivo para el 2% de casos que cubre `git log -S`; la recencia por watch da ~90% del valor al ~5% del costo); y expandirse a editar archivos o "chat con el codebase" (categoría equivocada: el agente ya posee edición, permisos e inferencia; spoor debe quedarse en retrieval y memoria de solo lectura).

**Convergencia notable:** sin verse, Opus y Neon pusieron en su núcleo las mismas dos piezas — **ranking que gasta el presupuesto** y **memoria de sesión** — y ambos marcaron símbolos como potente pero caro/de riesgo, velocidad bruta como trampa, y embeddings/AST como fuera de categoría.

---

## 5. Análisis propio: candidatos evaluados

Escala: Diferenciación y Valor de 1 (bajo) a 5 (máximo). Esfuerzo para spoor en Blood puro sin dependencias externas: S (≤ ~1 semana de trabajo enfocado), M (varias semanas / toca índice+daemon+salida), L (subsistema nuevo). "Versión" = dónde cabe de forma realista.

| # | Candidato | Dif. | Valor | Esfuerzo | Riesgo principal | Versión |
|---|---|---|---|---|---|---|
| C1 | **Ranking que gasta el presupuesto** (ranking por señales del índice + boosts estructurales, fusión de ventanas, deduplicación, empaquetado al presupuesto con **cursor de continuación**) | 5 | 5 | M | Señales de ranking mediocres degradan precisión percibida; exige telemetría para afinar | v0.2 |
| C2 | **Memoria de sesión en el daemon** (supresión de lo ya visto con back-references, deltas "solo lo que cambió desde la época E", aviso de staleness de archivos ya servidos) | 5 | 5 | M | Identidad de sesión entre MCP/hooks/CLI hay que diseñarla una vez y bien; falsos "sin cambios" serían graves | v0.2–v0.3 |
| C3 | **Diagnóstico de cero resultados y near-miss** (por qué no hubo hits: ignorados, binarios, fuera de scope; sugerencias por variantes de caso/snake-camel y similitud de trigramas) | 4 | 5 | S–M | Sugerencias ruidosas si el umbral de similitud es laxo | v0.2 |
| C4 | **Divulgación progresiva / rollups facetados** (modo overview y forma adaptativa según cardinalidad: conteos por repo/dir/extensión + muestra por cluster + cursores de drill-down) | 4 | 4 | S | Que el agente ignore el rollup y pida todo igual; mitigable con defaults por cardinalidad | v0.2 |
| C5 | **Consultas compuestas en lote + álgebra a nivel archivo** (batch MCP con presupuesto compartido y reparto justo; `(A AND B) NOT C` entre archivos/ventanas, no solo en la misma línea) | 4 | 4 | S–M | Superficie de API nueva que documentar en las 6 integraciones | v0.2 |
| C6 | **Push por hooks: entrada por stack trace/error + guardarraíl pre-edición** (hot map <250 tokens al inicio del turno; aviso de fan-out antes de editar un símbolo/clave) | 5 | 4 | S–M | Ruido en contexto si el gating es malo — un hook que spamea destruye el canal; umbrales altos obligatorios | v0.3 |
| C7 | **Símbolos léxicos (symbol-lite)**: tabla secundaria en el índice con líneas de declaración/imports y clasificación def/ref/comentario/string para 6–10 lenguajes; `find_def`, `code_only`, boost de ranking. Explícitamente best-effort, sin AST | 4 | 5 | L | Precisión ~85–90%: un `find_def` que falla en silencio es peor que no tenerlo; mantenimiento por lenguaje | v0.3 |
| C8 | **Federación multi-repo / radio de impacto** (grupos de workspace, boost al repo activo, sección de consumidores cross-repo en una llamada) | 4 | 3 | S | Valor concentrado en quien trabaja con varios repos locales; para un solo repo no aporta | v0.2–v0.3 |
| C9 | **Working-set temporal** (journal de ediciones del watch: `changed_this_session`, `modified_since`, decaimiento por recencia en el ranking, sello de frescura en la respuesta) | 4 | 4 | S | El journal debe ser acotado y no crecer con el daemon | v0.2 |
| C10 | **Contrato de salida para agentes** (JSON versionado y estable, cursores opacos reutilizables, handles de hit direccionables, `expand`/`enclosing` por handle) | 3 | 4 | S–M | bgrep podría adoptar JSON versionado sin romper paridad (su `--json` ya es el de rg); diferenciación media, pero es el sustrato de C1/C2/C4 | v0.2 (base) |
| C11 | **Telemetría de costo por query** (en cada respuesta: tokens servidos, tokens *ahorrados* estimados vs escaneo crudo, latencia, archivos descartados por nominación, edad del índice) | 3 | 3 | S | Cifras de "ahorro" deben ser honestas y reproducibles o se vuelven marketing | v0.2 |

**Evaluados y descartados como diferenciador** (útiles o no, no son foso):

- **Paridad rg faltante** (contexto, glob/tipo, multilínea, PCRE, comprimidos): es el roadmap *de bgrep*; perseguirlo pone a spoor a competir en su cancha, con su suite de conformidad como juez. A lo sumo, contexto acotado *dentro* del empaquetado (C1) porque ahí sirve al presupuesto, no a la paridad.
- **Búsqueda semántica / embeddings:** imposible de forma creíble en Blood puro sin dependencias (no hay runtime de inferencia), rompe offline/local, y los harnesses la absorberán. Coinciden Opus y Neon.
- **AST estructural / grafo de llamadas con tipos:** territorio de ast-grep y de los LSP; parsers por lenguaje en un lenguaje pre-alfa es un agujero de mantenimiento. La versión léxica acotada (C7) captura la mayor parte del valor.
- **Minería de historial git completa** (co-change, blame, búsqueda entre commits): exige parsear packfiles e inflar zlib en Blood; `git log -S` cubre el caso raro. La recencia por watch (C9) da el valor práctico.
- **"Más rápido que bgrep" como posicionamiento:** en repos chicos el escaneo ya es suficientemente rápido y en patrones sin trigramas spoor degrada a escaneo; la velocidad del índice es *habilitador* (de C4, C6, C8), no el titular.
- **Tokenizadores exactos por modelo:** datos externos + churn constante; el conteo aproximado actual (bytes/4) con margen basta.

**Por qué bgrep no sigue ninguno de C1–C9 (evidencia, no opinión):** su función objetivo está fijada por bconform (`tools/bconform/manifests/bgrep.json`): salida idéntica a rg. Ranking (C1) rompe el orden de recorrido; memoria de sesión (C2) rompe el stateless; rollups adaptativos (C4) rompen el esquema de salida; símbolos (C7) rompen el modelo byte/línea; push por hooks (C6) no existe en un binario pensado para pipes y para sustituir a rg vía `OPENCODE_RG_BIN`. No es que no puedan: es que cada una de esas capacidades *reduce* su métrica de éxito declarada.

---

## 6. Benchmark spoor vs bgrep: diseño de la corrida (no ejecutada)

**¿Conviene? Sí, pero no como duelo de velocidad.** Una corrida ingenua (quién escanea más rápido un repo) la gana o la empata bgrep en su terreno y no prueba el posicionamiento. La corrida útil mide **costo por tarea de agente**, que es la categoría de spoor.

**Metodología base:** la de `BENCHMARKS.md` (mediana de 7, 1 warmup, caché caliente, mismos corpus: sintético-51k y Django real) para los ejes comparables, extendida con una suite de tareas de agente.

**Ejes justos y con sentido:**

| Eje | Cómo se mide | Por qué es justo |
|---|---|---|
| Latencia de consulta repetida (caliente) | Mismas queries selectivas, mediana; spoor-daemon vs bgrep y bgrep `--cache` | Es el régimen real de un loop de agente; incluye la mejor configuración de cada uno |
| Costo en tokens por tarea | Suite de ~10 tareas ("localiza la definición de X", "dónde se usa la clave Y") ejecutadas con salida cruda de bgrep vs salida presupuestada/rankeada de spoor; tokens totales hasta incluir el archivo correcto en contexto | Mide la categoría de spoor con la herramienta de bgrep usada como lo usaría un agente |
| Recall@presupuesto | Con budget de 2,000 tokens: ¿el archivo/línea objetivo está en lo devuelto? (spoor rankeado vs bgrep en orden de recorrido truncado) | Es exactamente la promesa C1 |
| Vueltas hasta el objetivo | Nº de llamadas de búsqueda que un agente necesita encadenar (con near-miss/rollups vs sin ellos) | Mide C3/C4 sin depender de un modelo concreto, con guion fijo |
| Latencia multi-repo | Una query sobre N repos registrados vs N invocaciones de bgrep | Único régimen donde el daemon global es estructural |
| Huella y costo de índice | Tamaño en disco del índice spoor vs caché de fragmentos de bgrep, y tiempo de construcción | Dato honesto en ambos sentidos |
| Frescura tras edición | Editar un archivo y consultar a los X ms: ¿el resultado refleja el cambio? (spoor-daemon vs bgrep-escaneo vs bgrep `--cache`) | bgrep-escaneo es la referencia perfecta (nunca stale); spoor debe empatar, no ganar |

**Ejes injustos o irrelevantes (excluir explícitamente):**

- Velocidad de escaneo frío en repos chicos sin índice: categoría de bgrep, y spoor ahí escanea por diseño (piso de 2,000 archivos).
- Paridad de flags rg (PCRE, `-z`, encodings, contexto): spoor no compite; medirlo solo documenta el mapa de §1.
- Una sola query fría incluyendo construcción del índice vs escaneo único: penaliza la amortización, que es justo el modelo de spoor; si se reporta, que sea junto al punto de equilibrio (nº de queries donde el índice se paga, como ya hace `BENCHMARKS.md` con rg/tgrep).
- Tokens "ahorrados" sin tarea definida: cifra no reproducible.

**Veredicto de diseño:** correrla cuando C1–C3 existan en una beta, no antes: hoy la corrida solo mediría velocidad y huella, que no son el posicionamiento. El titular publicable futuro es de la forma *"en tareas de localización, spoor puso el archivo correcto en contexto con N× menos tokens y M menos llamadas que un escáner tipo rg"*, y esa frase exige C1–C3 implementados.

---

## 7. Recomendación: el posicionamiento de spoor

Opus y Neon convergieron sin verse: **ranking que gasta el presupuesto** y **memoria de sesión** están en el núcleo de ambos. Mi recomendación toma esa convergencia y ordena por valor/esfuerzo:

### El núcleo (los 3 que deberían SER el posicionamiento)

1. **C1 — Ranking que gasta el presupuesto** (con C4 rollups como su modo de desborde y C10 cursores/handles como sustrato). spoor ya tiene el presupuesto; lo que falta es gastar bien: ranking por señales del índice y boosts estructurales, deduplicación y continuación por cursor. Es la diferencia entre "salida recortada" (absorbible) y "salida *editada* para un agente" (no absorbible por paridad rg).
2. **C2 — Memoria de sesión.** Supresión de lo ya visto con back-references, deltas desde una época y aviso de staleness. Es el diferenciador más imposible de copiar para un stateless, y ataca el costo real de los loops de agente: repetir contexto. Nadie en el espacio rg puede decir "nunca te mando dos veces el mismo código".
3. **C3 — Diagnóstico de cero resultados y near-miss.** El más barato del núcleo (S–M) y el de mayor valor por esfuerzo según Opus: convierte el fallo más común del agente (identificador mal recordado) de un loop de 3–5 búsquedas en una sola llamada que explica el vacío y sugiere el nombre correcto desde el índice de trigramas.

**Frase de posicionamiento resultante:** *bgrep is a fast text scanner. spoor is codebase memory for agents: it ranks for your token budget, never sends you the same code twice, and never answers silence when a search comes up empty.* (La primera mitad es de Neon; el cierre incorpora C2/C3.)

### Orden sugerido

- **v0.2 (el lanzamiento del posicionamiento):** C1 (ranking + empaquetado + cursor) con C4 como modo overview y C10 como contrato JSON versionado mínimo → C3 (near-miss y diagnóstico de vacíos) → victorias S que lo refuerzan: C5 (batch con presupuesto compartido), C9 (working-set temporal), C11 (telemetría honesta en cada respuesta).
- **v0.2–v0.3:** C2 (memoria de sesión) — es M y toca el protocolo del daemon; merece su propio ciclo con la identidad de sesión bien diseñada. Si hay que elegir entre adelantar C2 o C7, C2 primero: es único de spoor, C7 compite parcialmente con LSPs.
- **v0.3 (titular técnico):** C7 symbol-lite léxico (6–10 lenguajes, best-effort declarado, confianza por hit) alimentando el ranking de C1, y C6 push por hooks con gating estricto, solo cuando el loop pull ya sea sólido. C8 (federación) cuando haya demanda real de usuarios multi-repo.

### Riesgos del plan

- **Precisión del ranking:** un ranking malo es peor que el orden de archivos, porque *parece* inteligente. Mitigación: C11 desde el día uno y la corrida de §6 (recall@presupuesto) como puerta de calidad antes de anunciar C1.
- **Frescura como confianza:** C2/C9 venden memoria; un solo resultado stale tras la edición del propio agente destruye la promesa. La garantía de frescura (watch + sello en la respuesta) es requisito de C2, no adorno.
- **Superficie:** cada capacidad nueva debe llegar a CLI, MCP y las 6 integraciones sin romper la reversibilidad de `setup`/`uninstall` (ADR-0003); presupuestar ese costo en cada M.

---

## Fuentes

- bgrep: `anomalyco/blood` → `apps/bgrep/{package.blood, README.md, AGENTS.md, CHANGELOG.md, fragments.blood}`, `apps/bgrep/walk/types.blood`, `tools/bconform/manifests/bgrep.json`, `tools/bconform/src/suites/bgrep.blood` (vía GitHub API, 2026-12-24).
- spoor: `~/workspace/spoor` @ `7c8bd2b` → `README.md` (límites, líneas 34–40), `BENCHMARKS.md`, `docs/adr/0002-binary-index-and-global-daemon.md`, `docs/adr/0003-agent-integrations.md`, `docs/adr/0004-rename-to-spoor.md`, `src/budget/budget.blood`, `src/mcp/{server,worker}.blood`, `src/daemon/`, `src/index/`.
- Consultas: Claude Opus vía Claude Code headless (`--model opus`, cuenta Pro, ~72 s, sin fallback) y Antigravity Orchestrator Neon vía agy headless (`gemini-pro-orchestrator-neon`, ~120 s, exit 0), ambas el 2026-12-24 con el mismo prompt en sentido.
