"""Default values of the imagenes module: the multimodal model, the folder of the pictures and the limits."""

# SigLIP 2 (feature 064): an image encoder and a text encoder trained together, so that "ciclo de Krebs" and the photo
# of its diagram end up close. Multilingual (it reads the questions in Spanish), it runs with transformers and torch
# (those of embeddings) and fits in a CPU. Another model is a new line here: its vectors get their own property and
# index by themselves (embedding_<model>_<dim>, vec_imagen_<model>_<dim>), next to these.
MODEL = "google/siglip2-base-patch16-224"
DIMENSIONS = 768
TEXT_TOKENS = 64  # SigLIP reads texts padded to 64 tokens: what it was trained with (a longer text is cut)
MODEL_CACHE = ".cache/imagenes"  # relative to the project root; downloaded there the first time
IMAGE_VERSION = 1  # raise it when the way of embedding changes: every image is embedded again
EMBEDDING_BATCH = 8  # images per forward pass of the model

# The folder of the pictures: one folder per course (its folded name: domain/names.py), put by hand.
IMAGES_FOLDER = "data/imagenes"  # relative to the project root (`serve --images` says another one)
README = "LEEME.txt"  # the instructions, at the root of the folder
DESCRIPTION_EXTENSION = ".txt"  # ciclo_de_krebs.txt next to ciclo_de_krebs.png: the description of the picture
IMAGE_TYPES = {  # extension → MIME type: what is read from the folders (and what POST /vectors accepts)
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # of one picture: it is kept in data, in base64, like a RAW
MAX_DESCRIPTION = 1000  # characters of a description (its .txt is cut there)

RUN_TIMEOUT = 300.0  # seconds per request to data during a run
MAX_WAITING = 20  # runs waiting in the line
MAX_TEXTS = 32  # texts per POST /vectors
MAX_TEXT = 2000  # characters of each one (SigLIP reads TEXT_TOKENS tokens of it)
MAX_IMAGES = 8  # images per POST /vectors

# What the folder's LEEME.txt says (for the people who put the pictures: in Spanish).
README_TEXT = """Imágenes de las materias (feature 064)
======================================

Cada carpeta es una materia (la ASIGNATURA de los PIAA), con su nombre en mayúsculas y sin tildes: BIOQUIMICA agrupa
"BIOQUÍMICA" y "BIOQUIMICA" de todos los programas. Pon en la carpeta de cada materia las imágenes que la ilustran:
diagramas, equipos de laboratorio, especímenes, mapas, obras, fórmulas...

- Tipos: png, jpg, jpeg, webp, gif o bmp; hasta 8 MiB cada una.
- La descripción de una imagen es el texto de un archivo .txt con su mismo nombre (ciclo_de_krebs.txt junto a
  ciclo_de_krebs.png) o, si no hay, su nombre de archivo: "ciclo_de_krebs.png" se describe "ciclo de krebs".
  Un buen nombre ayuda a la estrategia `bridge` y a quien mira los resultados.
- La misma imagen en dos carpetas ilustra las dos materias (se guarda una vez).
- Una carpeta con un nombre que no es de ninguna materia conocida igual se carga, pero no lleva a ningún PIAA.

Después de poner o quitar imágenes, sincroniza con POST /imagenes/runs (o desde la consola: imagenes → corridas):
lo nuevo se embebe, lo que no cambió se salta y lo que se quitó de la carpeta se borra del grafo.

Consultas (POST /consultas/images/search y /consultas/images/ask, o `prueba-chunking images`):
- texto → imagen:  prueba-chunking images "ciclo de krebs"
- imagen → imagen: prueba-chunking images --image foto.png
- imagen → texto:  prueba-chunking images --image foto.png --ask "¿en qué curso se estudia esto?"
- por el puente:   agrega --strategy bridge (por el texto en vez del espacio compartido de SigLIP 2)

Para comparar las dos estrategias: copia casos.ejemplo.json, pon tus casos (un texto o una imagen y las materias
cuyas imágenes son correctas) y corre `prueba-chunking evaluate-images casos.json` (Recall@k y MRR).
Los archivos sueltos en esta carpeta (este LEEME, los casos) no se cargan: solo las imágenes de cada materia.
"""
