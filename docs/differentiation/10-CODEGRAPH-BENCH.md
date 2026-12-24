# 10 — Benchmark: spoor vs CodeGraph

Orden de Zozi (00:15 CST 2026-12-24): antes de publicar, ver si vencemos a
codegraph. Medido el 2026-12-24 en esta VM (Linux x86-64, 1.5 CPU
compartidas — los absolutos son conservadores para ambas herramientas; las
razones entre ellas son la señal).

## El rival, identificado

**CodeGraph de Colby McHenry** — `github.com/colbymchenry/codegraph`,
paquete npm `@colbymchenry/codegraph`, **v1.6.7** (instalado por la vía
oficial npm con prefijo aislado `~/workspace/cg-tools`; no se corrió su
`codegraph install`, que reconfigura agentes). Es el codegraph de grafo de
conocimiento para agentes: parsea con tree-sitter, guarda símbolos y
relaciones (calls, imports, extends) en SQLite (`.codegraph/codegraph.db`,
WAL+FTS5) y expone MCP + CLI (`query`, `explore`, `callers`, `callees`,
`impact`, `context`, `node`…). No es Sourcegraph (búsqueda hospedada) ni el
fork gvago/codegraph. ~72–81k estrellas según agregadores de la semana.

**spoor medido:** binario construido de `main` @ `0c32871` (spoor v0.1.0 +
fixes de evals portados), Blood 0.0.22, `--release`.

## Metodología

La de BENCHMARKS.md: mediana de 7 con 1 warmup, caché caliente. Corpus
sintético de 51,008 archivos (`bench/gen_corpus.py`, regenerado), corpus
real Django (clon fresco, 7,138 archivos, 74 MB) y una variante sintética
de 10,006 archivos añadida cuando el corpus grande no completó (abajo).
Terreno común medido: consultas que ambas herramientas pueden responder
(búsqueda por nombre de símbolo / literal). Datos crudos:
`~/workspace/cg-bench/results_v2.json` y `bench_v2.py` en la misma carpeta.

## Resultados

### Indexado en frío

| Corpus | spoor | CodeGraph | Razón |
|---|---|---|---|
| sintético-51k (51,008 archivos) | **4,778 ms** | **no completó**: detenido a los 39 min 26 s con el índice parcial en 420 MB (proceso en fase de escritura WAL, ~1 GB RSS) | >490× y contando |
| Django (7,138 archivos) | **2,240 ms** | 77,081 ms | 34× |
| sintético-10k (10,006 archivos) | **396 ms** | 101,791 ms | 257× |

### Re-indexado sin cambios

| Corpus | spoor `index` | CodeGraph `sync` |
|---|---|---|
| sintético-51k | **236 ms** | n/m (índice nunca completó) |
| Django | **200 ms** | 2,485 ms |

### Tamaño del índice en disco

| Corpus | spoor `.spoor/` | CodeGraph `.codegraph/` | Razón |
|---|---|---|---|
| sintético-51k | **6.1 MB** | ≥420 MB (parcial, sin terminar) | ≥69× |
| Django | **7.2 MB** | 185.9 MB | 26× |
| sintético-10k | **1.2 MB** | 56.4 MB | 46× |

### Velocidad de búsqueda (CLI, mediana de 7, modo `-l` donde aplica)

| Consulta | spoor daemon | spoor disco | CodeGraph `query` |
|---|---|---|---|
| sintético-51k aguja `ZQX_NEEDLE_SYMBOL` | **3.7 ms** | **2.6 ms** | n/m |
| sintético-51k `compute_total` | **77.9 ms** | 602.6 ms | n/m |
| sintético-51k regex `fn [a-z_]+_handler` | **3.5 ms** | **9.5 ms** | sin equivalente (no es búsqueda de texto) |
| Django `class QuerySet` / símbolo `QuerySet` | **2.5 ms** | — | 370.1 ms |
| sintético-10k `compute_total` | **17.5 ms** | — | 356.3 ms |

Nota de equidad: cada invocación CLI de CodeGraph paga el arranque de su
runtime Node (~300 ms de suelo observado); su modo MCP residente evita ese
coste por llamada, igual que el daemon de spoor evita el suyo. La
comparación CLI-contra-CLI es el arnés común disponible; incluso
descontando el arranque completo, el orden de magnitud no cambia en
indexado ni en tamaño.

### Paridad / exactitud en consultas comunes

- **Django `QuerySet`**: spoor (literal `class QuerySet`) devuelve los
  **4 archivos** que definen la clase; CodeGraph `query QuerySet` devuelve
  **139 archivos** con algún nodo de ese nombre (definiciones, subclases,
  referencias). Los 4 de spoor ⊂ los 139. No es un error de ninguno: es
  semántica distinta (definición textual vs símbolo en el grafo), y cada
  una es la correcta para su pregunta.
- **Aguja sintética**: la aguja es el *valor* de una constante
  (`pub const SYM: &str = "ZQX_NEEDLE_SYMBOL"`), no un símbolo. spoor la
  encuentra (1 archivo en 10k, exacto); CodeGraph devuelve 0 — esperado:
  su búsqueda es por símbolo, no por contenido. La búsqueda de texto
  arbitraria (regex, literales, cadenas) está fuera de su superficie.
- **Regex y texto libre**: spoor los responde (3.5 ms la regex del corpus);
  CodeGraph no tiene equivalente.

### Coste en tokens de la salida (bytes; tokens ≈ bytes/4)

| Consulta | spoor (salida completa, con presupuesto) | CodeGraph |
|---|---|---|
| `compute_total` en sintético-51k (está en los 51,008 archivos) | **6,141 B (~1,535 tok)** — el presupuesto de tokens recorta | sin equivalente de texto |
| `class QuerySet` en Django | **791 B (~198 tok)** | `query` (límite 10): 911 B (~228 tok); `explore`: 8,130 B (~2,033 tok) |

### Huella residente

- spoor: daemon global único por usuario, **2,640 KB RSS** medidos tras las
  consultas (más su caché RAM acotada, 256 MiB por defecto).
- CodeGraph: sin proceso residente tras consultas CLI (0 KB medidos); su
  daemon/watcher solo vive al servir MCP. Durante el indexado su proceso
  llegó a ~1 GB RSS (observado), frente a un indexado de spoor que no
  levanta proceso residente.

## Veredicto por eje

| Eje | Ganador |
|---|---|
| Indexado en frío | **spoor** (34×–257×; en 51k, CodeGraph no terminó en 39 min) |
| Re-indexado / sync sin cambios | **spoor** (200–236 ms vs 2,485 ms) |
| Tamaño de índice | **spoor** (26×–69× más chico) |
| Velocidad de búsqueda | **spoor** (ms de un dígito vs suelo ~350 ms por invocación CLI) |
| Tokens de salida | **spoor** (presupuesto por diseño; `explore` de CodeGraph entrega ~10× más) |
| Huella residente | Empate con formas distintas (daemon mínimo siempre listo vs nada residente y arranque por llamada) |
| Exactitud en su semántica | Empate (definición textual ⊂ símbolo; la aguja-cadena solo la ve el texto) |
| **Alcance / grafo** | **CodeGraph**: callers/callees, impacto, contexto con rutas de llamada, AST de 30+ lenguajes — spoor no tiene capa de símbolos ni de relaciones |

**Veredicto central:** en los ejes centrales fijados por Zozi (velocidad de
búsqueda, tamaño de índice, tokens) **spoor vence en los tres, por órdenes
de magnitud en dos de ellos**. CodeGraph gana en **alcance**: es un grafo
semántico y spoor es búsqueda de texto indexada; no compiten en esa capa
porque spoor aún no la tiene. Esa brecha de alcance es la que aborda el
plan co-diseñado con Opus (informe 11).

## Caveats

- VM con 1.5 CPU compartidas: penaliza sobre todo al indexado paralelo de
  CodeGraph; en una máquina de desarrollo típica su indexado sería más
  rápido que aquí, pero la brecha de tamaño de índice es estructural
  (SQLite+FTS5 con grafo completo vs índice de trigramas mmap) y la de
  arranque CLI también.
- El corpus sintético es patológico para un grafo (51k archivos con los
  mismos nombres de símbolo); por eso se añadió el de 10k y el real de
  Django, donde la conclusión se mantiene.
- `q_compute_disk 602.6 ms` de spoor en 51k es peor que su histórico
  (BENCHMARKS.md) y que su propio daemon (77.9 ms): es la cifra medida en
  esta corrida, con la VM compartida; se reporta tal cual.
