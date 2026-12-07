// Pantalla de documentos parecidos (065): subir un documento o la foto de uno y ver los PIAA más parecidos, con su
// puntaje de contenido, de estructura y combinado. No guarda nada.

import { h, replace } from "./dom.js";
import { bytesToBase64 } from "./files.js";
import { pageRanges, seconds } from "./format.js";
import { openViewer } from "./viewer-view.js";
import { barWidth, documentTitle, fileSummary, ORDERS, SIMILAR_K, similarBody, similarMime, similarProblem } from "./similar.js";

function bar(label, score) {
  return h(
    "div",
    { class: "score-row" },
    h("span", { class: "score-label small" }, label),
    h("span", { class: "score-bar" }, h("span", { style: `width: ${barWidth(score)}%` })),
    h("span", { class: "score-value small" }, `${barWidth(score)} %`),
  );
}

function documentCard(document, number, view) {
  const scores = document.scores ?? {};
  return h(
    "article",
    { class: "similar-doc" },
    h("h3", {}, `${number}. ${documentTitle(document)}`),
    h(
      "p",
      { class: "view-buttons" },
      h("button", { type: "button", class: "link small", onclick: () => view(document, false) }, "Ver documento"),
      h("button", { type: "button", class: "link small", onclick: () => view(document, true) }, "Ver al lado del mío"),
    ),
    h("p", { class: "small muted" }, document.origin ?? document.sha256),
    bar("Combinado", scores.combined),
    bar("Contenido", scores.content),
    bar("Estructura", scores.structure),
    document.shared_headings?.length
      ? h("p", { class: "small" }, h("strong", {}, "Títulos en común: "), document.shared_headings.join(" · "))
      : null,
    document.matches?.length
      ? h(
          "details",
          {},
          h("summary", { class: "small" }, `Fragmentos que más se parecen (${document.matches.length})`),
          document.matches.map((m) =>
            h(
              "blockquote",
              { class: "small" },
              h("div", { class: "muted" }, [(m.headings ?? []).join(" › "), m.pages?.length ? `pág. ${pageRanges(m.pages)}` : "", `${barWidth(m.score)} %`].filter(Boolean).join(" · ")),
              m.text,
            ),
          ),
        )
      : null,
  );
}

export function createSimilar(root, api, { onError }) {
  const file = h("input", { type: "file", accept: ".pdf,.doc,.docx,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp" });
  const order = h("select", {}, ORDERS.map((o) => h("option", { value: o.value }, o.label)));
  const k = h("input", { type: "number", min: 1, max: 50, placeholder: String(SIMILAR_K) });
  const submit = h("button", { type: "submit", class: "primary" }, "Buscar parecidos");
  const results = h("div", { class: "similar-results" });

  async function search(event) {
    event.preventDefault();
    const chosen = file.files[0];
    const problem = similarProblem(chosen);
    if (problem) return onError(new Error(problem));
    submit.disabled = true;
    replace(results, h("p", { class: "muted" }, `Leyendo ${chosen.name}… (una imagen pasa por OCR: puede tardar)`));
    try {
      const content = bytesToBase64(new Uint8Array(await chosen.arrayBuffer()));
      const sent = { name: chosen.name, mime: similarMime(chosen.name, chosen.type), content };
      const answer = await api.similar(similarBody(sent, { k: k.value, order: order.value }));
      const view = (document, beside) => openViewer(api, [beside ? { file: chosen } : null, { document }]);
      replace(
        results,
        h("p", { class: "small" }, h("strong", {}, answer.file.name), " · ", fileSummary(answer.file)),
        answer.file.headings?.length ? h("p", { class: "small muted" }, "Sus títulos: ", answer.file.headings.join(" · ")) : null,
        answer.documents.length
          ? answer.documents.map((d, i) => documentCard(d, i + 1, view))
          : h("p", { class: "muted" }, "Ningún documento del corpus se parece (¿el corpus tiene vectores con el modelo activo?)."),
        h("p", { class: "small muted" }, `Modelo de embeddings: ${answer.model} · lectura ${seconds(answer.seconds.read)} · búsqueda ${seconds(answer.seconds.search)}`),
      );
    } catch (error) {
      replace(results, h("p", { class: "error" }, error.status === 422 ? `No se puede comparar: ${error.message}` : error.message));
    } finally {
      submit.disabled = false;
    }
  }

  replace(
    root,
    h(
      "section",
      { class: "card" },
      h("h2", {}, "Documentos parecidos"),
      h(
        "p",
        { class: "small muted" },
        "Sube un documento (pdf, docx, doc) o la foto o el escaneo de uno: se buscan los PIAA más parecidos por contenido y por estructura (sus títulos). Una imagen que no es de un documento se rechaza. No se guarda nada.",
      ),
      h(
        "form",
        { class: "upload-form", onsubmit: search },
        h("label", {}, "Archivo ", file),
        h("label", {}, "Ordenar por ", order),
        h("label", {}, "Cuántos ", k),
        h("div", { class: "row" }, submit),
      ),
    ),
    h("section", { class: "card" }, results),
  );

  return {};
}
