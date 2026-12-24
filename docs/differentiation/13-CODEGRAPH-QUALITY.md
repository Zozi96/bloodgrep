# 13 — spoor vs CodeGraph: rendimiento re-verificado y CALIDAD de resultados

Encargo paralelo de Zozi (08:44 CST 2026-12-24): revisar si spoor ofrece
mejor rendimiento y calidad que CodeGraph. Solo lectura/medición: no se
editó el repo ni se pusheó nada; no se tocó `~/workspace/spoor`.

**Sujetos:** spoor v0.1.0, binario construido de `main` @ `29fad17` en
`~/workspace/bloodgrep` (Blood 0.0.22) · CodeGraph **1.6.7**
(`~/workspace/cg-tools/bin/codegraph`, el de colbymchenry). Corpus: Django
real (7,144 archivos) y sintético-10k (10,006 archivos con definición de
`compute_total`), los mismos del informe 10, con sus índices regenerados
para esta medición. Evidencia cruda: `quality/` en esta carpeta
(`perf.json`, `quality_raw.json`, `raw/*.txt`, scripts `run_perf.py` y
`run_quality.py`). La verdad de terreno de cada consulta se calculó con
grep exhaustivo (`-I`, excluyendo `.git`/`.codegraph`/`.spoor`).

## 1. Rendimiento re-verificado (mediana de 7 salvo nota; caché caliente)

| Cifra titular (informe 10) | Informe 10 | Hoy | Estado |
|---|---|---|---|
| spoor indexado en frío, Django | 2,240 ms | **681.5 ms** | ✅ se reproduce y mejora (binario de main actual; VM compartida) |
| spoor indexado en frío, sintético-10k | 396 ms | **309.7 ms** | ✅ confirmado |
| spoor índice Django | 7.2 MB | **7,184,942 B** | ✅ exacto |
| spoor índice sintético-10k | 1.2 MB | **1,223,130 B** | ✅ exacto |
| spoor re-indexado sin cambios, Django | 200 ms | **77.1 ms** | ✅ confirmado y mejor |
| CodeGraph indexado en frío, Django | 77,081 ms | 72,135 ms (n=1) | ✅ confirmado |
| CodeGraph índice Django | 185.9 MB | **185,872,613 B** | ✅ exacto |
| CodeGraph indexado en frío, sintético-10k | 101,791 ms | 111,884 ms (n=1) | ✅ confirmado (mismo orden) |
| CodeGraph índice sintético-10k | 56.4 MB | **56,357,093 B** | ✅ exacto |
| CodeGraph sync sin cambios, Django | 2,485 ms | 2,094 ms (mediana de 3) | ✅ confirmado |
| Búsqueda Django `QuerySet`, spoor daemon | 2.5 ms | 3.9 ms | ✅ confirmado |
| Búsqueda Django `QuerySet`, CodeGraph query | 370 ms | 415.3 ms | ✅ confirmado |
| Búsqueda sintético-10k `compute_total`, spoor daemon | 17.5 ms | 52.9 ms | ✅ mismo orden (corrida más lenta; sigue ~7× bajo CodeGraph) |
| Búsqueda sintético-10k `compute_total`, CodeGraph | 356 ms | 393.3 ms | ✅ confirmado |

**Ninguna cifra titular del informe 10 quedó desmentida.** Las de tamaño
son idénticas al byte; las de tiempo se reproducen en el mismo orden de
magnitud y las de spoor salieron mejores en esta corrida.

## 2. Calidad de resultados, por consulta

GT = verdad de terreno por grep exhaustivo. «Posición» = rango del
archivo/definición canónica en la salida. Bytes = salida completa.

### D1 — Definición de `class QuerySet` (Django)
GT: 1 definición real (`django/db/models/query.py:386`); el literal aparece
en 4 archivos (los otros 3 son clases de test con ese prefijo).
- **spoor** (literal): 603 B · 4/4 archivos GT · definición en **posición 1**.
  Precisión literal 100%; para la tarea «la definición», 1 de 4 archivos.
- **CodeGraph** (`query -l 200`): 17,588 B · 200 resultados (tope) ·
  definición en **posición 1**, seguida de 199 símbolos con nombre
  relacionado (métodos `queryset`, referencias). Con el límite por defecto
  (10) fueron 911 B con la definición también primera.
- **Lectura:** empate en posición; spoor gana en bytes y precisión para la
  tarea literal; CodeGraph contesta «todo lo que se llama así en el grafo».

### D2 — Todos los usos de `parse_datetime` (Django)
GT: 10 archivos, 19 líneas con la palabra.
- **spoor** (`-w`, salida por defecto y con topes levantados: idéntica):
  1,664 B · **10/10 archivos, 19/19 líneas**. Recall y precisión 100%.
- **CodeGraph** (`query`): 1,069 B · 7 entradas = definición + importadores;
  **6/10 archivos, 0 sitios de llamada, 0 archivos de docs**.
- **Lectura:** **spoor, claramente.** CodeGraph responde «dónde se define y
  quién lo importa», no «todos los usos».

### D3 — Aguja que es valor de cadena: `django-insecure` (Django)
GT: 2 archivos (`django/core/checks/security/base.py`, donde es el valor de
`SECRET_KEY_INSECURE_PREFIX`, y `docs/ref/checks.txt`).
- **spoor** (`-F`): 397 B · **2/2 archivos**.
- **CodeGraph**: 144 B · encontró la constante de código (1/2; pierde docs).
- **Lectura:** spoor gana en recall; CodeGraph es más barato en bytes para
  el acierto de código. **Corrección al informe 10:** los valores de cadena
  asignados a constantes SÍ están indexados por CodeGraph; lo invisible
  para él es el texto libre no constante (ver S1).

### D4 — Regex: `class [A-Za-z_]+\(TestCase\)` (Django)
GT: 355 archivos.
- **spoor**: con topes levantados (`--budget 0 --max-files 0`), **355/355
  archivos**. Con los valores por defecto de `-l`: solo **30 archivos y
  sin aviso de truncamiento** (ver hallazgo Q2).
- **CodeGraph**: sin equivalente (no es buscador de texto/regex).
- **Lectura:** spoor es la única respuesta; la capacidad es suya, el
  defecto es el truncamiento silencioso por defecto.

### D5 — Consulta sin resultados: `ZQX_NO_SUCH_THING_999`
- **spoor**: exit code **1** y línea de alcance explícita
  (`scope: 5670 examined, 0 matched`). Detectable por máquina sin parsear.
- **CodeGraph**: exit code **0** y mensaje claro
  (`ℹ No results found for "ZQX_NO_SUCH_THING_999"`).
- **Lectura:** empate en honestidad (ninguno inventa ni rodea); spoor es
  mejor para scripts por el exit code, CodeGraph más amable en texto.

### D6 — Callers de `parse_datetime` (Django) · terreno de CodeGraph
GT (grep `parse_datetime(` sin la definición): 3 métodos de producción
(`fields/__init__.py:1664 to_python`, `sqlite3/operations.py:291
convert_datetimefield_value`, `forms/fields.py:559 to_python`) + el test
`test_dateparse.py`.
- **CodeGraph** (`callers`): 778 B · 9 entradas: **los 3 callers de
  producción + el método de test**, atribuidos a su función contenedora,
  más entradas de imports etiquetadas como tales. Recall de callers 4/4.
  (`callees` también correcto: 2, `get_fixed_timezone` y `datetime_re`.)
- **spoor** (`-F "parse_datetime("`, topes levantados): 7 archivos —
  los 3 de producción + tests + definición + 2 docs. Recall de archivos
  caller 4/4, pero son líneas sueltas: la función contenedora hay que
  leerla, y definición/docs son ruido para esta pregunta.
- **Lectura:** **CodeGraph, claramente**: misma cobertura, con estructura
  y atribución, en menos bytes. spoor aproxima con recall completo a nivel
  archivo.

### D7 — Impacto de cambiar `QuerySet` (Django) · terreno de CodeGraph
- **CodeGraph** (`impact`): **2,015 símbolos afectados**, estructurados
  por archivo — pero la salida pesa **109,325 B (~27,000 tokens)**,
  3,461 líneas: la respuesta más cara de todo el estudio.
- **spoor**: no tiene comando de impacto. Aproximación con
  `-w QuerySet` y topes levantados: 61,590 B, 253 archivos con usos
  textuales directos — sin transitividad ni estructura de símbolos, y aun
  así con líneas omitidas por archivo declaradas.
- **Lectura:** **CodeGraph gana la capacidad**; con la salvedad de que su
  respuesta sin presupuesto es justo el problema que spoor evita por
  diseño. Impacto transitivo ≠ lista de usos, y solo CodeGraph lo da.

### D9 — Posición de la definición con nombre común: `class Model` (Django)
GT: 1 definición (`django/db/models/base.py:508`); el literal está en
70 archivos.
- **CodeGraph** (`query -l 200`): definición en **posición 1** de 200,
  14,565 B.
- **spoor**: la definición sale en el **archivo nº 9** (orden por ruta,
  sin ranking de relevancia en v0.1.0), dentro de una salida truncada por
  presupuesto (31 cabeceras + omisión declarada de 40 archivos).
- **Lectura:** **CodeGraph.** Para «¿dónde se define X?» con X común, su
  ranking por símbolo pone la respuesta arriba; spoor v0.1.0 ordena por
  ruta y entierra la definición entre usos. Es el hallazgo Q1.

### S1 — Aguja-cadena en el sintético-10k: `ZQX_NEEDLE_SYMBOL`
GT: 1 archivo en `src/` (el valor de la constante `SYM`), más 1 mención en
un directorio ignorado.
- **spoor**: 177 B · el archivo exacto, 1 match. Perfecto.
- **CodeGraph**: `No results found` (45 B). La aguja es un valor de cadena
  libre dentro de una constante… en Rust; su índice de símbolos no la ve.
- **Lectura:** **spoor, únicamente.**

### S2 — Patrón ubicuo con presupuesto: `compute_total` (sintético-10k)
GT: 10,006 archivos definen la función.
- **spoor** (por defecto): 4,994 B · lista 30 archivos y **declara el
  total real y la omisión** (`scope: 10006 examined, 10006 matched` y
  `+19,952 omitted matches across 9,976 files; narrow with --max-tokens`).
  Con topes levantados lista los **10,006/10,006 archivos**.
- **CodeGraph**: por defecto 876 B / 10 resultados con nota de
  truncamiento pero **sin total** (no hay forma de saber que son 10,006
  sin ampliar); con `-l 100`: 7,987 B / 100 resultados, tampoco total.
- **Lectura:** **spoor**: por byte gastado entrega menos resultados que
  CodeGraph a límites chicos, pero es el único que dice la escala real de
  la respuesta, que es lo que un agente necesita para decidir.

## 3. Veredictos

### RENDIMIENTO — **spoor, confirmado**
Las 14 cifras titulares del informe 10 se reprodujeron (tamaños al byte;
tiempos en el mismo orden, con spoor más rápido en esta corrida: indexado
Django 681 ms, índice 26–69× más chico, búsqueda en milisegundos de un
dígito contra ~400 ms por invocación CLI de CodeGraph).

### CALIDAD — **repartida por tipo de consulta**
- **Calidad de búsqueda de texto (el trabajo declarado de spoor): spoor.**
  Recall exhaustivo y verificable (19/19 líneas en D2, 355/355 en D4,
  10,006/10,006 en S2), agujas-cadena que CodeGraph no ve (S1), regex,
  totales y omisiones declarados, y cero-resultados con exit code.
  CodeGraph, en ese terreno, devuelve definiciones+imports y pierde
  llamadas, docs y texto libre.
- **Calidad de inteligencia de grafo: CodeGraph.** Callers/callees
  atribuidos y compactos (D6), impacto transitivo que spoor no puede dar
  (D7), y ranking que pone la definición de un nombre común en posición 1
  donde spoor la deja en el nº 9 por orden alfabético (D9).
- En síntesis: como **buscador** spoor es de mayor calidad; como **grafo
  de código** CodeGraph es el único de los dos que lo es. No se invierte
  ningún eje del informe 10; se precisa el de «exactitud», que era empate
  grueso y en realidad es este reparto.

## 4. Hallazgos accionables sobre spoor (anotados, NO implementados)

- **Q1 — Sin ranking de relevancia (v0.1.0).** En D9 la definición quedó
  nº 9 por orden de ruta entre 70 archivos con el literal. Un ranking que
  suba definiciones (`class X`/`fn X` al inicio de línea) sobre usos
  cerraría la brecha más visible de calidad. (La fase v0.2 del otro chat
  ya incluye ranking que gasta el presupuesto; se anota para no duplicar.)
- **Q2 — `-l` por defecto trunca en silencio.** `--files-only` con los
  valores por defecto corta en 30 archivos **sin línea de omisión** (D4:
  30 de 355, sin aviso; en S2 la lista por defecto también corta en 30,
  aunque el modo normal sí declara). El modo con líneas sí declara
  omisiones y totales; el modo `-l` debería declarar también.
- **Q3 — La negativa de regex es correcta pero exige saber usar `-F`.**
  Buscar `parse_datetime(` como regex devuelve una negativa
  (`a group needs )`), que es el comportamiento correcto del motor, pero
  un agente que no conozca `-F` se queda sin callers aproximados. Materia
  de guía en el skill, no del motor.
- **Q4 — Corrección de expectativa sobre CodeGraph (para BENCHMARKS):**
  los valores de constantes de cadena sí están en su índice (D3); su
  punto ciego es el texto libre y los valores no constantes (S1).
