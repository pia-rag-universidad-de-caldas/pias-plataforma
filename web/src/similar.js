// Documentos parecidos (065): reglas puras de la pantalla #parecidos, sin DOM. POST /consultas/similar recibe un
// documento (pdf, docx, doc) o la foto o el escaneo de uno; una imagen que no es de un documento vuelve con 422.

import { DOCUMENT_TYPES, extension } from "./files.js";
import { plainFileName } from "./format.js";

export const SIMILAR_IMAGE_TYPES = ["png", "jpg", "jpeg", "webp", "tiff", "tif", "bmp"]; // consultas: SIMILAR_IMAGE_TYPES
export const MAX_SIMILAR_BYTES = 20 * 1024 * 1024; // consultas: MAX_SIMILAR_BYTES
export const SIMILAR_K = 10;
export const MAX_SIMILAR_K = 50;
export const ORDERS = [
  { value: "combined", label: "Combinado (70 % contenido, 30 % estructura)" },
  { value: "content", label: "Contenido" },
  { value: "structure", label: "Estructura (títulos)" },
];
export const KINDS = { documento: "Documento", imagen: "Imagen de documento" };

const IMAGE_MIMES = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", tiff: "image/tiff", tif: "image/tiff", bmp: "image/bmp" };

/** "document", "image" o null (no se puede comparar). */
export function similarKind(name) {
  const ext = extension(name);
  if (DOCUMENT_TYPES.includes(ext)) return "document";
  if (SIMILAR_IMAGE_TYPES.includes(ext)) return "image";
  return null;
}

/** Por qué no se puede enviar el archivo, o null. `file`: {name, size}. */
export function similarProblem(file) {
  if (!file) return "Elige un archivo.";
  if (!similarKind(file.name)) return `${file.name}: solo pdf, docx, doc o una imagen (png, jpg, webp, tiff, bmp).`;
  if (!file.size) return `${file.name}: está vacío.`;
  if (file.size > MAX_SIMILAR_BYTES) return `${file.name}: pasa de 20 MiB.`;
  return null;
}

/** El MIME de una imagen que el navegador no sabe nombrar (tiff, bmp en algunos): por su extensión. */
export function similarMime(name, browserType) {
  return browserType || IMAGE_MIMES[extension(name)] || "";
}

/** El cuerpo de POST /consultas/similar; `k` fuera de 1–50 o vacío no se envía (el servidor pone 10). */
export function similarBody(file, { k, order } = {}) {
  const body = { file };
  const number = Number(k);
  if (Number.isInteger(number) && number >= 1 && number <= MAX_SIMILAR_K) body.k = number;
  if (order && order !== "combined") body.order = order;
  return body;
}

/** El ancho de una barra: 0–100. */
export function barWidth(score) {
  return Math.max(0, Math.min(100, Math.round((Number(score) || 0) * 100)));
}

/** "BIOQUÍMICA · PIAA 020055" o el archivo si no tiene curso. */
export function documentTitle(document) {
  const name = document.name || plainFileName(document.origin) || document.sha256;
  return document.code ? `${name} · PIAA ${document.code}` : name;
}

/** Las cifras de un documento parecido: "combinado 89 % (contenido 85 % · estructura 100 %)". */
export function scoresLine(scores) {
  const pct = (value) => `${barWidth(value)} %`;
  return `combinado ${pct(scores?.combined)} (contenido ${pct(scores?.content)} · estructura ${pct(scores?.structure)})`;
}

/** "Documento · 1.234 caracteres · 12 títulos · leído en parte". */
export function fileSummary(file) {
  const parts = [KINDS[file.kind] ?? file.kind, `${file.characters} caracteres`, `${(file.headings ?? []).length} títulos`];
  if (file.pages) parts.splice(1, 0, `${file.pages} ${file.pages === 1 ? "página" : "páginas"}`);
  if (file.truncated) parts.push("leído en parte");
  return parts.join(" · ");
}
