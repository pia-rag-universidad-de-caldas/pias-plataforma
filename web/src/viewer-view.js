// Visor de documentos (065): una ventana con uno o dos documentos lado a lado, el adjunto (lo tiene el navegador) y
// el oficial (su archivo, de ingesta, si es pdf; si no, su texto, de data, con los fragmentos citados resaltados).

import { h, replace } from "./dom.js";
import { documentTitle } from "./similar.js";
import { markCited, officialKind, previewSections, sectionTitle, viewKind } from "./viewer.js";

let opened = null; // la ventana abierta: una a la vez

function textView(sections) {
  const parts = (sections ?? []).filter((section) => section.chunks.length);
  if (!parts.length) return h("p", { class: "muted" }, "No hay texto para mostrar.");
  return h(
    "div",
    { class: "viewer-text" },
    parts.map((section) =>
      h(
        "section",
        {},
        sectionTitle(section) ? h("h5", {}, sectionTitle(section)) : null,
        section.chunks.map((chunk) =>
          h("p", { class: chunk.cited ? "cited" : null, title: chunk.cited ? "Citado en la respuesta" : null }, chunk.text),
        ),
      ),
    ),
  );
}

function loading(body, promise, render) {
  replace(body, h("p", { class: "muted" }, "Cargando…"));
  promise
    .then((value) => {
      replace(body, render(value));
      body.querySelector(".cited")?.scrollIntoView({ block: "center" });
    })
    .catch((error) => replace(body, h("p", { class: "error" }, error.message)));
}

// Por archivo, una URL y una lectura de parsing: el adjunto se ve en el chat y en el visor sin leerlo dos veces.
const fileUrls = new WeakMap();
const fileReads = new WeakMap();

function fileUrl(file) {
  if (!fileUrls.has(file)) fileUrls.set(file, URL.createObjectURL(file));
  return fileUrls.get(file);
}

function fileRead(api, file) {
  if (!fileReads.has(file)) fileReads.set(file, api.preview(file));
  return fileReads.get(file);
}

/** Un archivo que tiene el navegador (el adjunto): pdf e imagen tal cual; doc y docx, leídos por parsing. También va
 * incrustado en la respuesta del chat, al lado del documento parecido. */
export function filePane(api, file) {
  const body = h("div", { class: "viewer-body" });
  const kind = viewKind(file.name);
  if (kind === "text") {
    loading(body, fileRead(api, file), (preview) => textView(previewSections(preview)));
  } else {
    const url = fileUrl(file);
    replace(body, kind === "pdf" ? h("iframe", { src: url, title: file.name }) : h("img", { src: url, alt: file.name }));
  }
  return h("div", { class: "viewer-pane" }, h("header", {}, h("strong", {}, `📎 ${file.name}`), h("span", { class: "muted small" }, "su adjunto")), body);
}

/** Un documento oficial: su pdf de ingesta o su texto de data; siempre se puede pasar al texto con lo citado. También
 * va embebido en la respuesta del chat (la vista previa en vivo). */
export function officialPane(api, document, cited) {
  const body = h("div", { class: "viewer-body" });
  let text = null; // se lee una vez
  const showText = () => {
    text ??= api.documentText(document.sha256);
    loading(body, text, (found) => textView(markCited(found.sections, cited)));
  };
  const showFile = () => replace(body, h("iframe", { src: api.officialFileUrl(document.origin), title: documentTitle(document) }));
  const tools = [];
  if (officialKind(document) === "pdf") {
    tools.push(h("button", { type: "button", class: "link small", onclick: showFile }, "Archivo"));
    tools.push(h("button", { type: "button", class: "link small", onclick: showText }, "Texto"));
    showFile();
  } else {
    showText();
  }
  if (document.origin) {
    tools.push(h("a", { class: "small", href: api.officialFileUrl(document.origin, false), download: "" }, "Descargar"));
  }
  return h(
    "div",
    { class: "viewer-pane" },
    h("header", {}, h("strong", {}, documentTitle(document)), h("span", { class: "muted small" }, document.origin ?? ""), h("span", { class: "tools" }, tools)),
    body,
  );
}

/**
 * Abre el visor. `panes`: 1 o 2 de {file: File} (el adjunto) o {document: {sha256, name, code, origin, type?},
 * cited?: [ids de chunks]} (el oficial). Esc o «Cerrar» lo cierran.
 */
export function openViewer(api, panes) {
  opened?.close();
  const shown = panes.filter(Boolean).map((pane) => (pane.file ? filePane(api, pane.file) : officialPane(api, pane.document, pane.cited ?? [])));
  const dialog = h(
    "dialog",
    { class: "viewer" },
    h("div", { class: "viewer-bar" }, h("strong", {}, shown.length > 1 ? "Documentos lado a lado" : "Documento"), h("button", { type: "button", onclick: () => dialog.close() }, "Cerrar")),
    h("div", { class: `viewer-panes panes-${shown.length}` }, shown),
  );
  dialog.addEventListener("close", () => {
    dialog.remove();
    if (opened === dialog) opened = null;
  });
  document.body.append(dialog);
  opened = dialog;
  dialog.showModal();
  return dialog;
}
