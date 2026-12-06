# Guía: consultas con imágenes (feature 064)

El RAG responde tres consultas nuevas sobre **las imágenes de las materias** de los PIAA:

| Consulta | Ruta | Desde la terminal |
|---|---|---|
| texto → imagen | `POST /consultas/images/search {"text": ...}` | `prueba-chunking images "ciclo de Krebs"` |
| imagen → imagen | `POST /consultas/images/search {"image": ...}` | `prueba-chunking images --image foto.png` |
| imagen → texto | `POST /consultas/images/ask {"image": ...}` | `prueba-chunking images --image foto.png --ask` |

Los PIAA no traen figuras (son texto con plantilla), así que las imágenes las pone el equipo: **una carpeta por
materia** en `data/imagenes/`. El módulo `imagenes` las convierte en vectores con **SigLIP 2**
(`google/siglip2-base-patch16-224`), un modelo que pone textos e imágenes en el mismo espacio: "ciclo de Krebs" y la
foto del diagrama quedan cerca. Cada imagen queda en el grafo ilustrando su materia:

```
(:IMAGEN)-[:ILUSTRA]->(:ASIGNATURA)-[:PERTENECE]->(:PIAA)-[:ES]->(:JSON)
```

## 1. Instalar el modelo

```bash
uv sync --extra data --extra parse --extra chunk --extra embed --extra images
```

El extra `images` trae `torch`, `transformers` y `pillow`. El modelo (~1,5 GB) se descarga en `.cache/imagenes` la
primera vez que se usa; `GET /imagenes/health` dice si está instalado (`model`) y descargado (`cached`). Sin el extra,
`imagenes` arranca igual y lo que necesita el modelo responde 503.

## 2. Poner las imágenes

`data/imagenes/` ya tiene 20 carpetas de materias que están en los PIAA parseados:

```
ALGEBRA_LINEAL  ANALISIS_INSTRUMENTAL  ANTROPOLOGIA_BIOLOGICA  APRECIACION_MUSICAL  BIOQUIMICA  CARDIOLOGIA
DEPORTE_I  ENDOCRINOLOGIA  ESTADISTICA  FISICOQUIMICA  FISIOLOGIA  GASTROENTEROLOGIA  GEOFISICA  QUIMICA_ANALITICA
REUMATOLOGIA  TEORIA_EVOLUCIONISTA  TERMODINAMICA  TOPOGRAFIA  UROLOGIA  USO_MANEJO_Y_CONSERVACION_DE_SUELOS
```

- El nombre de una carpeta es el de la materia **plegado**: en mayúsculas, sin tildes y con `_` en vez de espacios y
  signos. `BIOQUIMICA` junta "BIOQUÍMICA" y "BIOQUIMICA" de todos los programas: una imagen se pone una vez.
- Para crear las de otras materias: `POST /imagenes/folders {"courses": ["Topografía", "Física I"]}` (o
  `{"limit": 50}`: las 50 con más documentos). No toca las que existen. `GET /imagenes/folders` dice cuántas imágenes
  tiene cada una y si `data` conoce su materia.
- Tipos: png, jpg, jpeg, webp, gif o bmp, hasta 8 MiB.
- **La descripción** de una imagen es el texto de un `.txt` con su mismo nombre (`krebs.txt` junto a `krebs.png`) o,
  sin él, su nombre de archivo: `ciclo_de_krebs.png` → "ciclo de krebs". Un buen nombre ayuda a `bridge` (sección 4) y
  a quien mira los resultados.
- La misma imagen en dos carpetas ilustra las dos materias (se guarda una vez). Una carpeta con un nombre que no es de
  ninguna materia conocida se carga igual, pero no lleva a ningún PIAA (`unknown_folders` en la corrida).
- Los archivos sueltos en `data/imagenes/` (el `LEEME.txt`, los casos) y los ocultos (`.gitkeep`) no se cargan.

## 3. Cargarlas

```http
POST /imagenes/runs {"simulate": true}     # qué embebería y qué borraría, sin calcular ni escribir
POST /imagenes/runs {}                     # 202: en la fila; seguirla con GET /imagenes/runs/{id} o /processes
```

O desde la consola: **imagenes ▸ corridas**. Una corrida **sincroniza**: lo nuevo se embebe, lo que no cambió se salta
(misma imagen, mismo modelo, mismas materias y descripción) y lo que se quitó de su carpeta se borra del grafo. Mover
una imagen de carpeta o cambiar su `.txt` la vuelve a embeber. Una imagen dañada falla sola (`failures`); sin modelo o
sin `data`, la corrida se corta. `{"force": true}` vuelve a embeber todo.

El servidor lee la carpeta de `--images` (por defecto `data/imagenes`): `prueba-chunking serve --images D:/fotos`.

## 4. Consultar: dos estrategias

Cada consulta se puede responder de dos formas, para compararlas (`strategy`, por defecto `direct`):

| Consulta | `direct`: el espacio compartido de SigLIP 2 | `bridge`: por el texto |
|---|---|---|
| texto → imagen | el vector del texto → las imágenes más cercanas. Si el texto nombra una materia ("diagramas de bioquímica"), solo entre las suyas (`courses` dice cuáles) | el RAG de texto encuentra fragmentos (`sources`) → sus documentos → las imágenes de sus materias, ordenadas por el mejor fragmento |
| imagen → imagen | el vector de la imagen → las imágenes más cercanas | un modelo de visión de `llm` la describe (`description`) → esa descripción, como texto → imagen por el puente |
| imagen → texto | las 5 imágenes del corpus más parecidas → sus materias y descripciones → solo los fragmentos de los PIAA de esas materias → el LLM responde citando | la imagen como adjunto de la 048: su descripción busca en todos los fragmentos → el LLM |

`bridge` con una imagen necesita un modelo de visión en `llm` (`qwen2.5vl:3b`: `POST /llm/models/pull`); sin él, 503
diciendo cuál bajar. `direct` no usa el LLM para buscar, solo para la respuesta de imagen → texto.

```bash
uv run prueba-chunking images "electrocardiograma" --k 8
uv run prueba-chunking images --image foto.jpg --strategy bridge
uv run prueba-chunking images --image foto.jpg "¿en qué materia se estudia esto?"   # con texto: imagen → texto
uv run prueba-chunking images --image foto.jpg --ask --chat <id>                     # seguir un chat
```

Cada imagen encontrada trae su materia, su descripción, su puntaje y su archivo; `GET /imagenes/images/{id}/file` la
sirve. La respuesta de imagen → texto se guarda en su chat como cualquier pregunta (`GET /consultas/chats/{id}`).
Peticiones listas en `http/consultas/images.http` y `http/imagenes/`.

## 5. Comparar las estrategias

`prueba-chunking evaluate-images CASOS.json` corre cada caso por las dos estrategias y mide:

- **Recall@k**: la proporción de casos con al menos una imagen correcta entre las primeras `k`.
- **MRR**: el promedio de 1/posición de la primera imagen correcta (0 si no hay ninguna entre las primeras `k`).

Una imagen es correcta si ilustra una de las materias `expected` del caso. Plantilla: `data/imagenes/casos.ejemplo.json`
(cópiala a `casos.json` y ajústala a tus imágenes). Un caso de imagen lleva su ruta relativa al archivo de casos;
pon esas fotos **fuera** de las carpetas de materias (p. ej. `data/imagenes_consulta/`) para que no entren al corpus.

```bash
uv run prueba-chunking evaluate-images data/imagenes/casos.json --k 5 --output resultados.json
```

Un caso que falla (un módulo caído; `bridge` con imagen sin modelo de visión) se cuenta aparte, no como fallo de la
búsqueda.

## Por dentro

- `src/imagenes/` es un módulo de trabajo: **solo habla con `data`** (`tests/common/test_module_rule.py`). Lee la
  carpeta, plega los nombres (`domain/names.py`), agrupa las materias de `GET /data/documents/courses`
  (`domain/courses.py`), decide qué embeber (`domain/plan.py`) y escribe por lotes (`domain/graph.py`,
  `domain/runner.py`). El modelo vive en `adapters/siglip_encoder.py`, cargado de forma diferida.
- `consultas` (`domain/image_search.py`, `ImageSearcher`) es el consumidor: llama a `POST /imagenes/vectors` y a
  `POST /data/images/search` / `/by-documents`, y reutiliza el `Asker` para el puente y las respuestas.
- `data` guarda la `IMAGEN` con su archivo en base64 (`contenido`) y su vector en
  `embedding_siglip2_base_patch16_224_768`, con el índice `vec_imagen_siglip2_base_patch16_224_768`. Cambiar de modelo
  multimodal deja convivir los dos (como los modelos de texto desde la 055).
