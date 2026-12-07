// Consultas con imágenes (064): las tres consultas, qué falta para enviarlas, sus cuerpos y cómo se muestra cada imagen
// encontrada. Funciones puras, sin DOM; los límites son los de consultas, revisados antes para no esperar un 422.

import { attachmentKind, extension } from "./files.js";
import { scorePercent, seconds } from "./format.js";

export const MAX_IMAGE_BYTES = 8 * 1024 * 1024; // consultas: MAX_IMAGE_BYTES
export const QUERY_IMAGE_TYPES = ["png", "jpg", "jpeg", "webp"]; // consultas: IMAGE_TYPES
export const IMAGE_K = 6; // consultas: IMAGE_K (lo que trae sin `k`)
export const MAX_IMAGE_K = 50; // consultas: MAX_IMAGE_K
export const MAX_TEXT = 2000; // consultas: MAX_QUESTION
export const CHAT_IMAGE_K = 4; // las imágenes del corpus que el chat muestra por cada imagen adjunta

/** Las imágenes adjuntas a una pregunta del chat, con su adjunto ya leído: `files` y `attachments` van en el mismo orden. */
export function chatPictures(files, attachments) {
  return files.map((file, i) => ({ file, image: attachments[i] })).filter(({ file }) => attachmentKind(file.name) === "image");
}

/**
 * A dónde va una pregunta del chat (064): una imagen sola, cuyas parecidas del corpus se encontraron, a
 * POST /consultas/images/ask por `direct` (sus materias eligen los PIAA que se buscan y el LLM sabe a qué se parece);
 * todo lo demás (sin adjuntos, documentos, varias imágenes, o una imagen sin parecidas) a POST /consultas/ask.
 * `similar`: lo que encontró cada imagen adjunta (null si no se pudo buscar).
 */
export function chatRoute(files, similar) {
  const alone = files.length === 1 && attachmentKind(files[0].name) === "image";
  return alone && similar[0]?.images?.length ? "image" : "ask";
}

/** El cuerpo de POST /consultas/images/ask desde el chat: la imagen, la pregunta si hay y el chat abierto si hay. */
export function chatImageBody(image, text, chat) {
  return { ...askBody({ image, text, strategy: "direct" }), ...(chat ? { chat } : {}) };
}

// Pedir imágenes en el chat: un verbo que pide («muéstrame», «¿hay…?», «quiero ver») y, a lo sumo 3 palabras después,
// lo que se pide («una imagen», «fotos», «diagramas»); o empezar por lo que se pide y su tema («imágenes de cardiología»).
// Sin eso no: «¿qué dice el PIAA de procesamiento de imágenes?» es una pregunta sobre un tema.
const ASK_VERB =
  "mu[eé]stra(?:me|nos)?|mostrar(?:me|nos)?|ens[eé][nñ]a(?:me|nos)?|ense[nñ]ar(?:me|nos)?|ver|quiero|quisiera|necesito|" +
  "d[aá](?:me|nos)|busca(?:me|nos)?|buscar|encuentra(?:me|nos)?|trae(?:me|nos)?|pon(?:me|nos)?|hay|tienes|tienen|existen?";
const PICTURE = "im[aá]gen(?:es)?|fotos?|fotograf[ií]as?|figuras?|ilustraci[oó]n(?:es)?|dibujos?|diagramas?|esquemas?";
const ABOUT = "que\\s+tengan?\\s+que\\s+ver\\s+con|relacionad[ao]s?\\s+con|acerca\\s+de|sobre|del?|con|para";
const ASKED = `(?:${ASK_VERB})(?:\\s+[\\p{L}\\p{N}]+){0,3}?\\s+(?:${PICTURE})(?![\\p{L}])`;
const ASKS_PICTURES = new RegExp(
  `(?:^|[^\\p{L}])${ASKED}|^[\\s¿¡]*(?:un[ao]?s?\\s+)?(?:${PICTURE})\\s+(?:${ABOUT})(?![\\p{L}])`,
  "iu",
);
const REQUEST = new RegExp(
  `^[\\s¿¡]*(?:por\\s+favor,?\\s+)?(?:${ASKED}|(?:un[ao]?s?\\s+)?(?:${PICTURE})(?![\\p{L}]))\\s*(?:(?:${ABOUT})(?![\\p{L}]))?`,
  "iu",
);
const COURTESY = /[\s,]*(?:por\s+favor)?[\s?!.¿¡]*$/iu;

/** Si una pregunta del chat pide imágenes («muéstrame una imagen de álgebra lineal»): las busca en vez de preguntar al LLM. */
export function wantsImages(text) {
  return ASKS_PICTURES.test(String(text ?? ""));
}

/** Lo que una pregunta que pide imágenes quiere ver: sin el pedido ni la cortesía («álgebra lineal»), o ella entera. */
export function imageTopic(text) {
  const asked = String(text ?? "").trim();
  const topic = asked.replace(REQUEST, "").replace(COURTESY, "").trim();
  return topic || asked;
}

/** Un adjunto ({mime, content en base64}) como URL para un <img>: no hay que liberarla, como una de createObjectURL. */
export function dataUrl(attachment) {
  return `data:${attachment.mime || "application/octet-stream"};base64,${attachment.content}`;
}

/** Las tres consultas: qué piden y a qué ruta van. */
export const MODES = {
  text: { label: "Texto → imágenes", hint: "Las imágenes de las materias más parecidas a un texto." },
  image: { label: "Imagen → imágenes", hint: "Las imágenes del corpus más parecidas a una imagen tuya." },
  ask: { label: "Imagen → respuesta", hint: "Qué dicen los PIAA de lo que muestra una imagen, citando sus fuentes." },
};

export const STRATEGIES = {
  direct: { label: "direct", hint: "el espacio que SigLIP 2 comparte entre textos e imágenes" },
  bridge: { label: "bridge", hint: "por el texto: los fragmentos que encuentra, o lo que un modelo de visión ve" },
  both: { label: "las dos", hint: "direct y bridge lado a lado, para compararlas" },
};

/** Las estrategias que se pueden elegir en una consulta: comparar las dos solo al buscar (preguntar llama al LLM). */
export function strategyChoices(mode) {
  return mode === "ask" ? ["direct", "bridge"] : ["direct", "bridge", "both"];
}

/** Las estrategias que corre una consulta: "both" son las dos; una que no va con la consulta, direct. */
export function strategiesToRun(mode, strategy) {
  if (!strategyChoices(mode).includes(strategy)) return ["direct"];
  return strategy === "both" ? ["direct", "bridge"] : [strategy];
}

/** Por qué no puede consultar esta imagen (objeto con name y size), o null. */
export function queryImageProblem(file) {
  if (!file) return "Elige una imagen: arrástrala, pégala (Ctrl+V) o búscala.";
  if (!QUERY_IMAGE_TYPES.includes(extension(file.name))) return `${file.name}: solo png, jpg o webp.`;
  if (!file.size) return `${file.name}: está vacía.`;
  if (file.size > MAX_IMAGE_BYTES) return `${file.name}: pesa más de 8 MiB.`;
  return null;
}

/** El `k` de una búsqueda: vacío → undefined (el del servidor); si no, un entero de 1 a MAX_IMAGE_K, o NaN. */
export function kValue(raw) {
  const text = String(raw ?? "").trim();
  if (!text) return undefined;
  const k = Number(text);
  return Number.isInteger(k) && k >= 1 && k <= MAX_IMAGE_K ? k : Number.NaN;
}

/** Lo que impide enviar la consulta (lista vacía: se puede). `query`: {mode, text, file, k (lo escrito)}. */
export function queryProblems({ mode, text, file, k }) {
  const problems = [];
  if (mode === "text") {
    if (!String(text ?? "").trim()) problems.push("Escribe qué imágenes buscas.");
  } else {
    const problem = queryImageProblem(file);
    if (problem) problems.push(problem);
  }
  if (String(text ?? "").length > MAX_TEXT) problems.push(`El texto pasa de ${MAX_TEXT} caracteres.`);
  if (mode !== "ask" && Number.isNaN(kValue(k))) problems.push(`Cuántas imágenes: de 1 a ${MAX_IMAGE_K}.`);
  return problems;
}

/** El cuerpo de POST /consultas/images/search: el texto o la imagen (exactamente uno), la estrategia y `k`. */
export function searchBody({ mode, text, image, strategy, k }) {
  const body = mode === "text" ? { text: String(text).trim() } : { image };
  body.strategy = strategy;
  const value = kValue(k);
  if (value !== undefined && !Number.isNaN(value)) body.k = value;
  return body;
}

/** El cuerpo de POST /consultas/images/ask: la imagen, la pregunta si hay y la estrategia (un chat nuevo). */
export function askBody({ image, text, strategy }) {
  const question = String(text ?? "").trim();
  return question ? { image, question, strategy } : { image, strategy };
}

/** Las materias de una imagen: sus nombres como los tiene data, sin repetir; si no vienen, sus carpetas. */
export function hitCourses(hit) {
  const names = (hit.course_names ?? []).filter(Boolean);
  const listed = names.length ? names : (hit.courses ?? []).map((c) => String(c).replaceAll("_", " "));
  return [...new Set(listed)];
}

function words(text) {
  return String(text ?? "")
    .toLowerCase()
    .split(/[\s_.\-]+/)
    .filter(Boolean)
    .join(" ");
}

/** La descripción de una imagen, o null si solo repite su nombre de archivo (no tiene .txt). */
export function hitDescription(hit) {
  const description = String(hit.description ?? "").trim();
  if (!description) return null;
  const stem = String(hit.name ?? "").replace(/\.[^.]+$/, "");
  return words(description) === words(stem) ? null : description;
}

/** El puntaje de una imagen ("57 %"), o "" si no trae (las de un documento, sin búsqueda). */
export function hitScore(hit) {
  return hit.score === null || hit.score === undefined ? "" : scorePercent(hit.score);
}

/** Los datos de una búsqueda en una línea: "6 imágenes · direct · siglip2-base-patch16-224 · 0,5 s". */
export function resultFacts(result) {
  const count = result.images?.length ?? 0;
  return [
    `${count} ${count === 1 ? "imagen" : "imágenes"}`,
    result.strategy ?? "",
    result.model ? String(result.model).split("/").at(-1) : "",
    result.seconds === undefined ? "" : seconds(result.seconds),
  ]
    .filter(Boolean)
    .join(" · ");
}

/** Qué decir cuando una búsqueda no trae imágenes. */
export function emptyMessage(result) {
  if (result.strategy === "bridge" && !(result.sources ?? []).length) {
    return "Ningún fragmento de los PIAA se pareció lo suficiente: el puente no llegó a ninguna materia.";
  }
  if (result.strategy === "bridge") {
    return "Las materias de los documentos encontrados no tienen imágenes cargadas.";
  }
  return "No hay imágenes cargadas todavía: ponlas en data/imagenes/<MATERIA>/ y lanza imagenes ▸ corridas.";
}
