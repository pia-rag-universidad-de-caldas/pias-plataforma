# Guía: documentos parecidos (feature 065)

Sube un **documento** (pdf, docx, doc) o la **foto o el escaneo de uno** (png, jpg, jpeg, webp, tiff, bmp) y recibe
los PIAA del corpus que más se le parecen. Una imagen que **no es de un documento** (una foto de otra cosa) se
rechaza. No se guarda nada: ni el archivo ni la búsqueda.

| Desde | Cómo |
|---|---|
| Web | **Documentos parecidos** (`http://127.0.0.1:8000/web/#parecidos`) |
| Terminal | `uv run prueba-chunking similar plan.pdf [--k 10] [--order combined\|content\|structure]` |
| Consola | consultas ▸ documentos parecidos (abre la web) |
| API | `POST /consultas/similar {file: {name, content (base64), mime?}, k?, order?}` |

## Qué devuelve

Cada documento trae tres puntajes de 0 a 1 y por qué se parece:

- **Contenido**: el archivo se corta en trozos del tamaño del modelo de embeddings activo (hasta 24) y cada trozo
  busca los fragmentos oficiales más parecidos. Por documento: el promedio, sobre **todos** los trozos, del mejor
  coseno de sus fragmentos (0 donde no salió). Un documento parecido en todo el archivo gana a uno parecido en un
  solo párrafo.
- **Estructura**: los títulos del archivo contra los de cada documento del corpus (el último título de cada sección),
  sin tildes, sin mayúsculas y sin numeración («I.», «3.2», «a)»), en orden: dos esqueletos iguales dan 1. Se compara
  con **todo** el corpus fragmentado, así que con `order: structure` aparecen también documentos de otro tema con la
  misma forma.
- **Combinado** = 0,7 · contenido + 0,3 · estructura.

Además, por documento, los fragmentos que más se parecen y los títulos en común.

## Cómo se lee una imagen y cuándo se rechaza

`POST /parsing/preview` acepta imágenes desde la 065: Docling las lee con OCR de página completa (RapidOCR, del extra
`parse`). Si el OCR lee menos de **200 letras o números**, la imagen no es un documento: 422. Cuando el OCR no marca
títulos (une las líneas en un párrafo), se adivinan del texto: líneas en mayúsculas y tramos numerados en mayúsculas
(«II. CONTENIDO PROGRAMÁTICO»).

## Valores (en `src/consultas/config/settings.py`)

`SIMILAR_K` 10 · `MAX_SIMILAR_K` 50 · `MAX_SIMILAR_PIECES` 24 · `PIECE_K` 30 · `MIN_DOCUMENT_CHARACTERS` 200 ·
`CONTENT_WEIGHT` 0,7 · `MAX_MATCHES` 3 · `MAX_SIMILAR_BYTES` 20 MiB. Son un primer ajuste: conviene revisarlos con el
corpus real (el umbral de una imagen y el peso del contenido).

## Por dentro

`consultas` (consumidor) llama a `parsing` (`POST /parsing/preview`), a `embeddings` (`POST /embeddings/vectors`) y a
`data` (`POST /data/vectors/search`, un trozo por búsqueda, y `GET /data/documents/outlines`, los títulos de cada
documento, por páginas de 500). Las reglas son puras, en `consultas/domain/similarity.py`; el recorrido, en
`consultas/domain/similar.py` (`SimilarFinder`). Spec en `spec/features/065-documentos-parecidos/`.

## Limitaciones

- Leer los títulos de todo el corpus son unas 18 peticiones a data por búsqueda (~8900 documentos).
- Solo texto y títulos: no compara cómo se ve la página.
- El primer uso de OCR carga sus modelos: la primera imagen tarda más.

## En el chat

Si en el chat se adjunta un documento (o la foto de uno), la respuesta trae arriba los tres documentos
oficiales más parecidos a cada adjunto, con los mismos puntajes de esta guía, y el modelo los conoce: puede decir cuál
se parece más y en qué. Las fuentes citadas salen de esos documentos, no del texto de plantilla que comparten todos los
PIAA. Para el ranking completo (hasta 50, ordenado por contenido o estructura), `#parecidos` o `prueba-chunking similar`.

## Ver los documentos

En el chat, el documento más parecido se ve **incrustado en la respuesta** (un clic en otro de la lista lo cambia) y
**Ver al lado del adjunto** abre los dos lado a lado en grande;
el chip 📎 del adjunto lo abre solo. En `#parecidos`, **Ver documento** y **Ver al lado del mío**.

- El adjunto: un pdf o una imagen se ven tal cual (el navegador los tiene; no se suben otra vez). Un Word se lee con
  `POST /parsing/preview` y se muestra su texto. Solo los de la sesión: al recargar un chat ya no están.
- El oficial: si es pdf, su archivo original (`GET /ingesta/data/content?origin=...&inline=true`), con un botón para
  pasar al texto; si es Word, su texto por secciones (`GET /data/documents/{sha256}/text`), con los fragmentos citados
  en la respuesta resaltados. «Descargar» baja el original.
