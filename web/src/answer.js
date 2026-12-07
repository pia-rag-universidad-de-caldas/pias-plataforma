// Una respuesta de /consultas con sus citas [n] enlazadas a sus fuentes (052): la usan el chat y el comparador (061).
// 066: el texto se dibuja como Markdown y las fuentes de cada respuesta van plegadas tras su propio botón.

import { h } from "./dom.js";
import { attachmentLine, citationParts, dateTime, seconds, sourceDetails, sourceTitle, sourcesLabel, uniqueCourses } from "./format.js";
import { parseInline, parseMarkdown } from "./markdown.js";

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
 * Lo de dentro de una respuesta: cursos, texto con citas, lo que buscó cada adjunto, fuentes plegadas y
 * modelo/tiempos. `turn`: {answer, sources, found, model, seconds, courses, uses, created}.
 */
export function answerBody(turn) {
  const prefix = `src-${++serial}`;
  const courses = uniqueCourses(turn.courses);
  const sources = turn.sources ?? [];
  const panel = sources.length ? sourcesPanel(sources, prefix) : null;
  const facts = [
    turn.model ? `modelo ${turn.model}` : "",
    turn.seconds ? `búsqueda ${seconds(turn.seconds.search)} · respuesta ${seconds(turn.seconds.answer)}` : "",
    turn.created ? dateTime(turn.created) : "",
  ].filter(Boolean);
  return [
    courses.length ? h("p", { class: "courses" }, "Cursos de la pregunta: ", courses.map((c) => h("span", { class: "chip" }, c))) : null,
    answerText(turn.answer, sources.length, prefix, panel?.reveal),
    turn.uses?.length ? h("ul", { class: "muted small uses" }, turn.uses.map((u) => h("li", {}, `Buscó con ${attachmentLine(u)}`))) : null,
    panel?.element,
    facts.length ? h("p", { class: "muted small" }, facts.join(" · ")) : null,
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
  };
}
