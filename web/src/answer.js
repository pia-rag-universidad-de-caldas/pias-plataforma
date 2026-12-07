// Una respuesta de /consultas con sus citas [n] enlazadas a sus fuentes (052): la usan el chat y el comparador (061).
// 066: el texto se dibuja como Markdown y las fuentes de cada respuesta van plegadas tras su propio botón.

import { h, replace } from "./dom.js";
import { attachmentLine, citationParts, dateTime, seconds, sourceDetails, sourceTitle, sourcesLabel, uniqueCourses } from "./format.js";
import { parseInline, parseMarkdown } from "./markdown.js";
import { documentTitle, scoresLine } from "./similar.js";
import { documentsShown } from "./chat-ui.js";
import { answerDocuments } from "./viewer.js";

let serial = 0; // ids de las fuentes en la página: [n] enlaza a la suya

function sourceName(source) {
  if (source.origin || source.sha256) return sourceTitle(source);
  return source.headings?.at(-1) || `fragmento ${source.id}`; // lo guardado no trae origen ni sha256
}

export function sourceList(sources, prefix) {
  return h(
    "ol",
    { class: "sources" },
    sources.map((source, i) =>
      h(
        "li",
        { id: `${prefix}-${i + 1}` },
        h(
          "details",
          {},
          h(
            "summary",
            {},
            h("span", { class: "source-number" }, `[${i + 1}]`),
            " ",
            h("strong", {}, sourceName(source)),
            h("span", { class: "muted" }, ` ${sourceDetails(source)}`),
          ),
          source.headings?.length ? h("p", { class: "headings" }, source.headings.join(" › ")) : null,
          h("blockquote", { class: "fragment" }, source.text ?? ""),
          source.origin ? h("p", { class: "muted small" }, source.origin) : null,
        ),
      ),
    ),
  );
}

/**
 * Las fuentes de una respuesta, plegadas (066): un botón «Ver todas las fuentes (N)» ⇄ «Ocultar fuentes (N)» y su
 * lista, solo de esta respuesta. `reveal()` la abre (lo usa una cita [n]).
 */
export function sourcesPanel(sources, prefix) {
  const list = sourceList(sources, prefix);
  list.id = `${prefix}-list`;
  list.hidden = true;
  const button = h("button", { type: "button", class: "sources-toggle", "aria-expanded": "false", "aria-controls": list.id });
  const set = (open) => {
    list.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    button.textContent = sourcesLabel(sources.length, open);
  };
  button.addEventListener("click", () => set(list.hidden));
  set(false);
  return { element: h("div", { class: "sources-panel" }, button, list), reveal: () => set(true) };
}

function citeLink(n, prefix, reveal) {
  return h(
    "a",
    {
      class: "cite",
      href: `#${prefix}-${n}`,
      onclick: (event) => {
        event.preventDefault();
        reveal?.();
        const target = document.getElementById(`${prefix}-${n}`);
        target?.querySelector("details")?.setAttribute("open", "");
        target?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      },
    },
    `[${n}]`,
  );
}

/** Los trozos de un texto (negrita, cursiva, código) con sus citas [n] enlazadas. */
function inline(text, links) {
  return parseInline(text).flatMap((part) => inlinePart(part, links));
}

function inlinePart(part, links) {
  if (part.type === "text") return cited(part.text, links);
  if (part.type === "code") return h("code", {}, part.text);
  return h(part.type, {}, part.children.flatMap((child) => inlinePart(child, links)));
}

function cited(text, { count, prefix, reveal }) {
  return citationParts(text, count).map((part) => (part.cite === undefined ? part.text : citeLink(part.cite, prefix, reveal)));
}

const HEADINGS = { 1: "h3", 2: "h4" }; // la página ya tiene h1 (la aplicación) y h2 (el chat)

function blocks(list, links) {
  return list.map((block) => {
    if (block.type === "heading") return h(HEADINGS[block.level] ?? "h5", { class: `md-h${Math.min(block.level, 3)}` }, inline(block.text, links));
    if (block.type === "paragraph") return h("p", {}, inline(block.text, links));
    if (block.type === "code") return h("pre", {}, h("code", {}, block.text));
    if (block.type === "quote") return h("blockquote", { class: "md-quote" }, blocks(block.blocks, links));
    if (block.type === "rule") return h("hr", {});
    return h(
      block.ordered ? "ol" : "ul",
      { start: block.ordered && block.start !== 1 ? block.start : null },
      block.items.map((item) => h("li", {}, inline(item.text, links), blocks(item.blocks, links))),
    );
  });
}

/** El texto de una respuesta como Markdown, con sus citas [n] enlazadas a las fuentes `prefix-n`. */
export function answerText(answer, count, prefix, reveal) {
  return h("div", { class: "answer-text" }, blocks(parseMarkdown(answer), { count, prefix, reveal }));
}

/**
 * Los documentos oficiales más parecidos a cada adjunto (065): curso, PIAA, puntajes y títulos en común. Con
 * `actions` (el chat): `preview(document)` da la vista previa en vivo del documento, embebida debajo de la lista (el
 * más parecido al empezar; un clic en otro la cambia), `attached(name)` el adjunto incrustado a su izquierda, y `view(name, document, beside)` abre el visor grande, con el
 * adjunto al lado si `hasFile(name)` (el navegador aún tiene el archivo).
 */
export function similarBlock(similar, { preview, attached, view, hasFile } = {}) {
  return similar.map((found) => {
    const mine = attached && hasFile?.(found.name) ? attached(found.name) : null; // su adjunto, a la izquierda
    const shown = preview ? h("div", { class: `inline-preview${mine ? " two" : ""}` }) : null;
    const items = [];
    const show = (index) => {
      replace(shown, mine, preview(found.documents[index]));
      items.forEach((item, i) => item.classList.toggle("selected", i === index));
    };
    found.documents.forEach((document, index) => {
      items.push(
        h(
          "li",
          {},
          preview
            ? h("button", { type: "button", class: "link doc-name", title: "Ver aquí", onclick: () => show(index) }, documentTitle(document))
            : h("strong", {}, documentTitle(document)),
          h("span", { class: "muted small" }, ` · ${scoresLine(document.scores)}`),
          view && hasFile?.(found.name)
            ? h(
                "span",
                { class: "view-buttons" },
                h("button", { type: "button", class: "link small", onclick: () => view(found.name, document, true) }, "Ver al lado del adjunto"),
              )
            : null,
          document.shared_headings?.length
            ? h("p", { class: "muted small" }, `Títulos en común: ${document.shared_headings.join(", ")}`)
            : null,
        ),
      );
    });
    const block = h("div", { class: "similar-in-chat" }, h("h4", {}, `Documentos más parecidos a ${found.name}`), h("ol", {}, items), shown);
    if (preview && found.documents.length) show(0);
    return block;
  });
}

/**
 * Una lista de documentos oficiales que se ven aquí mismo (066): un clic en uno lo muestra incrustado debajo (uno a la
 * vez). `detail(document)`: lo que va al lado del nombre. `first`: mostrar el primero al empezar.
 */
function pickBlock(title, documents, detail, preview, { first = false, long = false } = {}) {
  const shown = preview ? h("div", { class: "inline-preview" }) : null;
  const items = [];
  const show = (index) => {
    replace(shown, preview(documents[index]));
    items.forEach((item, i) => item.classList.toggle("selected", i === index));
  };
  documents.forEach((document, index) => {
    items.push(
      h(
        "li",
        {},
        preview
          ? h("button", { type: "button", class: "link doc-name", title: "Ver aquí", onclick: () => show(index) }, documentTitle(document))
          : h("strong", {}, documentTitle(document)),
        h("span", { class: "muted small" }, ` · ${detail(document)}`),
      ),
    );
  });
  const block = h("div", { class: "similar-in-chat" }, h("h4", {}, title), h("ol", { class: long ? "long-list" : null }, items), shown);
  if (preview && first && documents.length) show(0);
  return block;
}

/** Los documentos que nombró la pregunta (066), el más nuevo primero, el primero ya a la vista. */
export function namedBlock(documents, preview) {
  const title = documents.length === 1 ? "El documento que pidió" : `Los documentos que pidió (${documents.length} versiones)`;
  return pickBlock(title, documents, (d) => d.origin ?? "", preview, { first: true });
}

/** Todos los documentos que cumplen lo que pidió la pregunta (066): exacto, de data; un clic los ve aquí. */
export function listingBlock(listing, preview) {
  const shown = listing.documents.length;
  const title = listing.total
    ? `${listing.total} documento${listing.total === 1 ? "" : "s"} con ${listing.criteria}${shown < listing.total ? ` (los primeros ${shown})` : ""}`
    : `Ningún documento con ${listing.criteria}`;
  return pickBlock(title, listing.documents, (d) => d.detail, preview, { long: true });
}

/** El documento de la respuesta (066): el que cita primero, ya a la vista; los otros que cita, a un clic. */
export function sourcesBlock(documents, preview) {
  const title = documents.length === 1 ? "Documento de la respuesta" : "Documentos de la respuesta";
  return pickBlock(title, documents, (d) => d.origin ?? "", preview, { first: true });
}

/** 067: modelo, tiempos y fecha como etiquetas, y «Copiar» el texto de la respuesta. */
function answerMeta(facts, answer) {
  const copy = h("button", { type: "button", class: "link small copy", title: "Copiar el texto de la respuesta" }, "⧉ Copiar");
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(answer ?? "");
      copy.textContent = "✓ Copiado";
    } catch {
      copy.textContent = "No se pudo copiar";
    }
    setTimeout(() => (copy.textContent = "⧉ Copiar"), 1800);
  });
  return h("div", { class: "answer-meta" }, facts.map((fact) => h("span", { class: "meta-chip" }, fact)), answer ? copy : null);
}

/**
 * Lo de dentro de una respuesta: cursos, documentos para ver (065/066), texto con citas (Markdown), lo que buscó cada
 * adjunto, fuentes plegadas y modelo/tiempos. `turn`: {answer, sources, found, model, seconds, courses, uses, similar,
 * documents, listing, created}. `actions`: la vista previa de los documentos, si quien la dibuja la ofrece (el chat).
 */
export function answerBody(turn, actions = {}) {
  const prefix = `src-${++serial}`;
  const courses = uniqueCourses(turn.courses);
  const sources = turn.sources ?? [];
  const panel = sources.length ? sourcesPanel(sources, prefix) : null;
  const shown = documentsShown(turn, actions.documents !== false); // 067: el check «Traer documento»
  const facts = [
    turn.model ? `modelo ${turn.model}` : "",
    turn.seconds ? `búsqueda ${seconds(turn.seconds.search)} · respuesta ${seconds(turn.seconds.answer)}` : "",
    turn.created ? dateTime(turn.created) : "",
  ].filter(Boolean);
  return [
    courses.length ? h("p", { class: "courses" }, "Cursos de la pregunta: ", courses.map((c) => h("span", { class: "chip" }, c))) : null,
    shown.named ? namedBlock(turn.documents, actions.preview) : null,
    turn.similar?.length ? similarBlock(turn.similar, actions) : null,
    shown.sources && actions.preview ? sourcesBlock(answerDocuments(turn.answer, sources), actions.preview) : null,
    turn.listing ? listingBlock(turn.listing, actions.preview) : answerText(turn.answer, sources.length, prefix, panel?.reveal),
    turn.uses?.length ? h("ul", { class: "muted small uses" }, turn.uses.map((u) => h("li", {}, `Buscó con ${attachmentLine(u)}`))) : null,
    panel?.element,
    answerMeta(facts, turn.answer),
  ];
}

/** Lo que responde POST /consultas/ask (o un panel de /compare) → lo que dibuja `answerBody`. */
export function fromAnswer(answer) {
  return {
    answer: answer.answer,
    sources: answer.sources ?? [],
    found: answer.found,
    model: answer.model,
    seconds: answer.seconds,
    courses: answer.courses ?? [],
    uses: answer.attachments ?? [],
    // 066: lo que mostró la respuesta; un panel de /compare lo trae en `view`, como un chat guardado
    similar: answer.similar ?? answer.view?.similar ?? [],
    documents: answer.documents ?? answer.view?.documents ?? [],
    listing: answer.listing ?? answer.view?.listing ?? null,
  };
}
