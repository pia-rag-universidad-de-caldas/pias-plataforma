// Ver documentos (065): el adjunto y el oficial, lado a lado. Funciones puras: qué se puede mostrar tal cual y cómo
// queda el texto de un documento por secciones.

import { extension } from "./files.js";

export const IMAGE_VIEW_TYPES = ["png", "jpg", "jpeg", "webp", "gif", "bmp"]; // lo que un navegador muestra solo

/** Cómo se muestra un archivo del navegador: "pdf" e "image" tal cual; "text" (doc, docx, tiff) por su lectura. */
export function viewKind(name) {
  const ext = extension(name);
  if (ext === "pdf") return "pdf";
  if (IMAGE_VIEW_TYPES.includes(ext)) return "image";
  return "text";
}

/** Un documento oficial: "pdf" si su archivo es un pdf con origen (ingesta lo sirve); si no, "text" (de data). */
export function officialKind(document) {
  const type = String(document?.type ?? extension(document?.origin ?? "")).toLowerCase();
  return type === "pdf" && document?.origin ? "pdf" : "text";
}

/** Dónde ver (o bajar) el archivo original de un documento oficial: GET /ingesta/data/content. */
export function officialFileUrl(base, origin, inline = true) {
  return `${base}/ingesta/data/content?origin=${encodeURIComponent(origin)}${inline ? "&inline=true" : ""}`;
}

/** La lectura de parsing (POST /parsing/preview) → secciones como las de data: [{headings, chunks: [{text}]}]. */
export function previewSections(preview) {
  return (preview?.sections ?? []).map((section) => ({
    headings: section.headings ?? [],
    chunks: section.text ? [{ id: null, text: section.text, pages: section.pages ?? [] }] : [],
  }));
}

/** Las secciones de un texto con lo citado marcado: cada chunk lleva `cited` si su id está en `cited`. */
export function markCited(sections, cited = []) {
  const ids = new Set(cited);
  return (sections ?? []).map((section) => ({
    headings: section.headings ?? [],
    chunks: (section.chunks ?? []).map((chunk) => ({ ...chunk, cited: chunk.id != null && ids.has(chunk.id) })),
  }));
}

/** Un título de sección: sus títulos unidos con › ("" si no tiene). */
export function sectionTitle(section) {
  return (section.headings ?? []).filter(Boolean).join(" › ");
}
