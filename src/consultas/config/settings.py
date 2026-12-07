"""Default values of consultas: what the active configuration (CONFIG_OFICIAL/consultas) falls back to, and the limits
of a question."""

K = 50  # chunks searched for a question if no other number is asked for
MAX_K = 50  # data searches at most 100; a context of more than this wouldn't fit in a small model anyway
MAX_SEARCH = 100  # the most chunks data's search gives
MIN_SCORE = 0.3  # cosine: a chunk under it isn't context (with nothing over it, the LLM isn't called)
HISTORY = 3  # previous turns (question and answer) of the chat that go to the LLM
MAX_HISTORY = 20
MAX_QUESTION = 2000  # characters of a question
MAX_PROMPT = 8000  # characters of the prompt template
TITLE_LENGTH = 80  # a new chat is titled with the beginning of its first question

# The courses a question names (feature 057, domain/courses.py): data's full-text search gives candidates, these
# rules decide. A question that names one searches only the chunks of its documents (every version of its PIAA).
COURSE_CANDIDATES = 30  # documents data's full-text search gives (each version of a PIAA is one)
MAX_COURSE_DOCUMENTS = 50  # the most documents a question's search is limited to (data admits 200)
MIN_COVERAGE = 0.75  # of the words of a course's name the question must have
COURSE_SEARCH = 4  # within a named course, k times this many chunks are read and reranked (data gives 100 at most)
LEXICAL_WEIGHT = 0.15  # the bonus of a chunk with every word of the question's topic (cosines differ by ~0.2)
TEXT_SHARE = 1 / 3  # of that bonus, for a word only in the chunk's text (in its headings, its section, it is whole)
ROOT = 5  # letters of a word compared by the reranking: "evalúa" and "evaluación" share "evalu"
# Other names of a PIAA's sections, by root: a question about the "bibliografía" finds the section "LIBROS".
SECTION_SYNONYMS: dict[str, tuple[str, ...]] = {
    "bibli": ("libro", "refer", "lectu", "texto", "fuent"),
    "libro": ("bibli", "refer", "lectu"),
    "evalu": ("calif", "crite", "porce", "examen", "parci"),
    "calif": ("evalu", "nota"),
    "metod": ("estra", "didac", "pedag"),
    "objet": ("propo", "compe", "resul"),
    "conte": ("tema", "unida", "temat"),
    "tema": ("conte", "unida", "temat"),
    "credi": ("horas",),
    "horar": ("horas",),
}
STOP_WORDS = frozenset(
    {
        "a",
        "al",
        "ante",
        "con",
        "de",
        "del",
        "el",
        "en",
        "es",
        "la",
        "las",
        "lo",
        "los",
        "o",
        "para",
        "por",
        "que",
        "se",
        "su",
        "sus",
        "un",
        "una",
        "uno",
        "y",
        "e",
        "u",
        "cual",
        "cuales",
        "como",
        "donde",
        "cuando",
        "sobre",
        "entre",
        "sin",
        "mas",
        "muy",
        "ya",
        "le",
        "les",
        "me",
        "mi",
        "nos",
    }
)
COURSE_CUES = frozenset(
    {
        "curso",
        "cursos",
        "asignatura",
        "asignaturas",
        "materia",
        "materias",
        "actividad",
        "piaa",
        "catedra",
        "seminario",
        "electiva",
    }
)

# The prompt: the instructions and the context go in the user's last message. {context} and {question} are replaced
# (both must be there); every other brace stays as it is.
PROMPT = """Responde la pregunta usando solo la información del contexto: fragmentos de los PIAA (los planes de \
curso) de la universidad. Cita cada dato con el número de su fragmento entre corchetes, como [1] o [2][3]. Responde \
en español y no inventes datos.

Formato (Markdown):
- Si la respuesta es corta, ve directo al punto en una o dos frases, sin títulos.
- Si es larga, empieza con un título (# Título), separa las partes con subtítulos (## Subtítulo) y deja una línea en \
blanco entre párrafos.
- Usa listas (- o 1.) cuando ordenen la información: temas, criterios de evaluación, bibliografía, pasos.
- Resalta lo clave con **negrita** y usa algún emoji con moderación para destacar ideas importantes (📌, ✅, ⚠️).

Cuando falte información:
- Si el contexto trae el PIA por el que se pregunta, pero no el dato pedido, responde exactamente: "La información \
que buscas sobre este PIA no está disponible en las fuentes consultadas."
- Si la pregunta es por varios PIA y solo hay información de algunos, responde con lo que encontraste e indica por \
su nombre cuáles quedaron sin información.
- No uses frases genéricas como "No tengo suficiente información para responderte": di qué PIA o qué dato falta.

Contexto:
{context}

Pregunta: {question}"""
CONTEXT_MARK = "{context}"
QUESTION_MARK = "{question}"
# What is answered when no chunk passes min_score: the LLM isn't called, so nothing is made up (feature 066).
NOT_FOUND = "No hay información disponible sobre los PIA que consultaste."
# The sentence the prompt asks for when the PIA is in the sources but the data asked for isn't (feature 066).
MISSING_FIELD = "La información que buscas sobre este PIA no está disponible en las fuentes consultadas."
# Added after the answer when the question named several PIA and some have no cited chunk (feature 066).
MISSING_COURSES = "⚠️ Sin información en las fuentes consultadas para:"

CONFIG_ID = "consultas"  # its CONFIG_OFICIAL node (embeddings' is `embeddings`, chunking's `activa`)
FINISHED_EXPERIMENT = "finished"  # the status of an embeddings experiment that can be asked (GET /embeddings/...)
RUN_TIMEOUT = 300.0  # seconds per request to another module: an answer of a local LLM takes long
LIST_PAGE = 500  # nodes per page when listing the chats

# Comparisons (feature 060): one question to several panels, run one after another (a local Ollama, one GPU).
MAX_PANELS = 4
MAX_LABEL = 80  # characters of a panel's label

# Attachments (feature 048, phase 2): documents and images to search what is similar. They never enter the corpus nor
# data: the CONSULTA keeps only their names, types and the length of the text they gave.
MAX_ATTACHMENTS = 4  # per question
MAX_ATTACHMENTS_BYTES = 20 * 1024 * 1024  # all of them together, decoded (the server's body limit counts base64)
MAX_PIECES = 48  # pieces searched per question (of every attachment); a longer document is sampled evenly
MAX_TEXTS = 64  # texts per POST /embeddings/vectors (embeddings' MAX_TEXTS)
# A piece of a document has about this many characters per token of the embeddings model: short enough for Spanish
# with a multilingual tokenizer (what is longer, embeddings cuts: a piece never fails).
CHARS_PER_TOKEN = 3
DOCUMENT_TYPES = {  # extension → MIME type: what POST /parsing/preview reads
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "doc": "application/msword",
}
IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
VISION_MODEL = "qwen2.5vl:3b"  # the llm model that describes an image; if it isn't downloaded, any vision model llm has
# What is asked when a question only brings attachments.
ATTACHMENT_QUESTION = "¿Qué documentos oficiales se parecen a lo adjunto y en qué se parecen?"
# What the vision model is asked of an image: its description is the text that searches.
DESCRIBE_PROMPT = (
    "Describe en español, en un párrafo, el contenido de esta imagen: el texto que se lea en ella, los temas, las "
    "tablas o los diagramas. Solo la descripción, sin comentarios."
)

# The pictures of the courses (feature 064): imagenes puts texts and images in the same space of vectors (SigLIP 2)
# and data keeps them, each one illustrating its courses. `direct` searches in that space; `bridge`, through the text.
IMAGE_K = 6  # pictures a search gives if no other number is asked for
MAX_IMAGE_K = 50
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # of the image that asks (imagenes' MAX_IMAGE_BYTES)
IMAGE_NEIGHBOURS = 5  # corpus pictures closest to an asked image: the courses its answer searches are theirs
BRIDGE_CHUNKS = 20  # chunks the bridge reads: the courses of their documents are those whose pictures it gives
DESCRIPTION_CUT = 200  # characters of a neighbour's description that go into the question (direct)
# What is asked of an image when nothing else is.
IMAGE_QUESTION = "¿Qué dicen los documentos oficiales de lo que muestra esta imagen?"
# What `direct` adds to the question of an image: the LLM doesn't see it, only what the corpus pictures like it show.
SIMILAR_TO = "La imagen se parece a: {images}."
BRIDGE_IMAGES = 100  # pictures of the courses of those documents read to order them (data gives 100 at most)
# Similar documents (feature 065): a document, or the picture of one, against the corpus, by content and by structure.
# Nothing is stored. The values are a first guess: tune them against the real corpus.
SIMILAR_K = 10  # documents answered if no other number is asked for
MAX_SIMILAR_K = 50
MAX_SIMILAR_BYTES = 20 * 1024 * 1024  # the file, decoded (parsing's preview reads up to that)
MAX_SIMILAR_PIECES = 24  # pieces of the file that search; a longer one is sampled evenly
PIECE_K = 30  # chunks each piece searches (data gives at most MAX_SEARCH)
# Letters and numbers the OCR of a picture must read for it to be a document: a photo of something else gives none or a
# few words (a sign, a label).
MIN_DOCUMENT_CHARACTERS = 200
CONTENT_WEIGHT = 0.7  # of the combined score; the rest is the structure's
MAX_MATCHES = 3  # chunks shown per document: those most similar to the file
OUTLINE_PAGE = 500  # documents per page when reading the outlines of the corpus (data's MAX_PER_PAGE)
SIMILAR_IMAGE_TYPES = {  # a photo or a scan of a page: POST /parsing/preview reads it with OCR
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "tiff": "image/tiff",
    "tif": "image/tiff",
    "bmp": "image/bmp",
}
