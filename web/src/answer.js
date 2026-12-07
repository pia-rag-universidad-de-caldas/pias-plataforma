// Una respuesta de /consultas con sus citas [n] enlazadas a sus fuentes (052): la usan el chat y el comparador (061).

import { h, replace } from "./dom.js";
import { attachmentLine, citationParts, dateTime, seconds, sourceDetails, sourceTitle, uniqueCourses } from "./format.js";
import { documentTitle, scoresLine } from "./similar.js";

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

export function answerText(answer, count, prefix) {
  const parts = citationParts(answer, count).map((part) =>
    part.cite === undefined
      ? part.text
      : h(
          "a",
          {
            class: "cite",
            href: `#${prefix}-${part.cite}`,
            onclick: (event) => {
              event.preventDefault();
              const target = document.getElementById(`${prefix}-${part.cite}`);
              target?.querySelector("details")?.setAttribute("open", "");
              target?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            },
          },
          `[${part.cite}]`,
        ),
  );
  return h("div", { class: "answer-text" }, parts);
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
 * Lo de dentro de una respuesta: cursos, texto con citas, aviso si no encontró, lo que buscó cada adjunto, fuentes y
 * modelo/tiempos. `turn`: {answer, sources, found, model, seconds, courses, uses, similar, created}. `actions`: los
 * botones del visor de `similarBlock` (065), si quien la dibuja los ofrece.
 */
export function answerBody(turn, actions = {}) {
  const prefix = `src-${++serial}`;
  const courses = uniqueCourses(turn.courses);
  const sources = turn.sources ?? [];
  const facts = [
    turn.model ? `modelo ${turn.model}` : "",
    turn.seconds ? `búsqueda ${seconds(turn.seconds.search)} · respuesta ${seconds(turn.seconds.answer)}` : "",
    turn.created ? dateTime(turn.created) : "",
  ].filter(Boolean);
  return [
    courses.length ? h("p", { class: "courses" }, "Cursos de la pregunta: ", courses.map((c) => h("span", { class: "chip" }, c))) : null,
    turn.similar?.length ? similarBlock(turn.similar, actions) : null,
    answerText(turn.answer, sources.length, prefix),
    turn.found === false ? h("p", { class: "muted small" }, "Ningún fragmento pasó el puntaje mínimo: no se consultó el modelo.") : null,
    turn.uses?.length ? h("ul", { class: "muted small uses" }, turn.uses.map((u) => h("li", {}, `Buscó con ${attachmentLine(u)}`))) : null,
    sources.length ? h("h4", {}, `Fuentes (${sources.length})`) : null,
    sources.length ? sourceList(sources, prefix) : null,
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
    similar: answer.similar ?? [],
  };
}
