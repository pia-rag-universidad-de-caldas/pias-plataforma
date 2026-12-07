// Pantalla de imágenes (064): texto → imágenes, imagen → imágenes e imagen → respuesta, por `direct` (el espacio de
// SigLIP 2) o `bridge` (por el texto); al buscar, también las dos lado a lado. Cada imagen encontrada se ve con su
// materia, su descripción y su puntaje; su archivo lo sirve GET /imagenes/images/{id}/file.

import { answerBody, fromAnswer, sourceList } from "./answer.js";
import { h, replace } from "./dom.js";
import { toAttachment } from "./files.js";
import { bytes, uniqueCourses } from "./format.js";
import {
  IMAGE_K,
  MAX_IMAGE_K,
  MAX_TEXT,
  MODES,
  STRATEGIES,
  askBody,
  emptyMessage,
  hitCourses,
  hitDescription,
  hitScore,
  queryProblems,
  resultFacts,
  searchBody,
  strategiesToRun,
  strategyChoices,
} from "./image-query.js";

const PLACEHOLDERS = {
  text: "Qué imágenes buscas: «ciclo de Krebs», «electrocardiograma», «diagramas de bioquímica»… (Enter busca)",
  ask: "Tu pregunta sobre la imagen (opcional): «¿en qué materia se estudia esto?»",
};

let serial = 0; // ids de las fuentes en la página

/** Una imagen encontrada: su archivo (GET /imagenes/images/{id}/file), sus materias, su descripción y su puntaje.
 * `best`: la más parecida, resaltada. */
function imageCard(api, hit, rank, best) {
  const url = api.imageUrl(hit.id);
  const description = hitDescription(hit);
  const courses = hitCourses(hit);
  const facts = [hitScore(hit) ? `puntaje ${hitScore(hit)}` : "", hit.file ?? ""].filter(Boolean).join(" · ");
  return h(
    "li",
    { class: best ? "image-card best" : "image-card" },
    h("a", { href: url, target: "_blank", rel: "noopener", title: "Abrir la imagen completa" }, h("img", { src: url, alt: description || hit.name, loading: "lazy" })),
    h(
      "div",
      { class: "image-info" },
      best ? h("span", { class: "best-badge" }, "La más parecida") : null,
      h("strong", { class: "image-name" }, `${rank}. ${hit.name}`),
      courses.length ? h("div", { class: "chips" }, courses.map((c) => h("span", { class: "chip" }, c))) : null,
      description ? h("p", { class: "small" }, description) : null,
      facts ? h("p", { class: "muted small" }, facts) : null,
    ),
  );
}

/** Las imágenes encontradas, la mejor primero; con `best`, la primera resaltada como la más parecida (también en el chat). */
export function imageGrid(api, hits, { best = false } = {}) {
  return h("ol", { class: "image-grid" }, hits.map((hit, i) => imageCard(api, hit, i + 1, best && i === 0)));
}

export function createImages(root, api, { onError, onOpenChat }) {
  let mode = "text";
  let strategy = "direct";
  let file = null; // la imagen que consulta
  let previewUrl = null; // su vista previa en el formulario
  let shownUrl = null; // la de la consulta cuyos resultados se ven
  let busy = false;

  const modeButtons = Object.entries(MODES).map(([key, m]) =>
    h("button", { type: "button", "data-mode": key, onclick: () => setMode(key) }, m.label),
  );
  const hint = h("p", { class: "muted small" });
  const text = h("textarea", { rows: 2, maxlength: MAX_TEXT });
  const picker = h("input", { type: "file", accept: ".png,.jpg,.jpeg,.webp", hidden: true });
  const dropZone = h("div", { class: "drop-zone" });
  const strategyBox = h("div", { class: "choices" });
  const strategyHint = h("p", { class: "muted small" });
  const k = h("input", { type: "number", min: 1, max: MAX_IMAGE_K, placeholder: String(IMAGE_K), class: "k-input" });
  const kLabel = h("label", { class: "row nowrap small", title: `De 1 a ${MAX_IMAGE_K}; vacío: ${IMAGE_K}` }, "Cuántas", k);
  const problems = h("div", { class: "error small problems" });
  const send = h("button", { type: "submit", class: "primary" }, "Buscar");
  const results = h(
    "div",
    { class: "image-results", "aria-live": "polite" },
    h("p", { class: "muted empty" }, "Busca imágenes de las materias con un texto o con una imagen, o pregunta qué dicen los PIAA de lo que muestra una imagen."),
  );

  function check() {
    const list = queryProblems({ mode, text: text.value, file, k: k.value });
    const missing = mode === "text" ? !text.value.trim() : !file; // lo que falta ya se ve en el formulario
    replace(problems, (missing ? list.slice(1) : list).map((p) => h("div", {}, p)));
    send.disabled = busy || list.length > 0;
    replace(send, busy ? (mode === "ask" ? "Preguntando…" : "Buscando…") : mode === "ask" ? "Preguntar" : "Buscar");
    replace(strategyHint, strategiesToRun(mode, strategy).length > 1 ? STRATEGIES.both.hint : `${strategy}: ${STRATEGIES[strategy].hint}`);
  }

  function setMode(key, focus = true) {
    mode = key;
    for (const button of modeButtons) {
      const active = button.dataset.mode === key;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    }
    replace(hint, MODES[key].hint);
    text.hidden = key === "image";
    text.placeholder = PLACEHOLDERS[key] ?? "";
    dropZone.hidden = key === "text";
    kLabel.hidden = key === "ask";
    if (!strategyChoices(key).includes(strategy)) strategy = "direct";
    replace(
      strategyBox,
      strategyChoices(key).map((choice) =>
        h(
          "label",
          { class: "choice", title: STRATEGIES[choice].hint },
          h("input", {
            type: "radio",
            name: "image-strategy",
            value: choice,
            checked: choice === strategy,
            onchange: () => {
              strategy = choice;
              check();
            },
          }),
          ` ${STRATEGIES[choice].label}`,
        ),
      ),
    );
    check();
    if (focus) (key === "text" ? text : dropZone.querySelector("button"))?.focus();
  }

  function setFile(chosen) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    file = chosen ?? null;
    previewUrl = file ? URL.createObjectURL(file) : null;
    if (file) {
      replace(
        dropZone,
        h("img", { src: previewUrl, alt: file.name, class: "drop-preview" }),
        h(
          "div",
          { class: "drop-info" },
          h("strong", {}, file.name),
          h("span", { class: "muted small" }, bytes(file.size)),
          h(
            "div",
            { class: "row" },
            h("button", { type: "button", onclick: () => picker.click() }, "Cambiar"),
            h("button", { type: "button", class: "link danger", onclick: () => setFile(null) }, "Quitar"),
          ),
        ),
      );
    } else {
      replace(
        dropZone,
        h(
          "div",
          { class: "drop-info" },
          h("span", {}, "Arrastra una imagen aquí, pégala con Ctrl+V o ", h("button", { type: "button", onclick: () => picker.click() }, "elige un archivo")),
          h("span", { class: "muted small" }, "png, jpg o webp; hasta 8 MiB. Una foto que no esté en data/imagenes/ prueba de verdad la búsqueda."),
        ),
      );
    }
    check();
  }

  picker.addEventListener("change", () => {
    if (picker.files?.length) setFile(picker.files[0]);
    picker.value = "";
  });
  dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropZone.classList.add("over");
  });
  dropZone.addEventListener("dragleave", () => dropZone.classList.remove("over"));
  dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("over");
    const dropped = event.dataTransfer?.files?.[0];
    if (dropped) setFile(dropped);
  });
  text.addEventListener("input", check);
  k.addEventListener("input", check);
  text.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!send.disabled) submit(event);
    }
  });

  /** Una imagen pegada (Ctrl+V) mientras se ve esta pantalla: la que consulta. */
  function onPaste(event) {
    const pasted = [...(event.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
    if (!pasted) return;
    event.preventDefault();
    if (mode === "text") setMode("image");
    setFile(pasted);
  }

  /** Lo que encontró una búsqueda (POST /consultas/images/search); de una imagen por `direct`, la primera es la más parecida. */
  function searchView(result) {
    const courses = uniqueCourses(result.courses);
    const sources = result.sources ?? [];
    return [
      h("p", { class: "muted small" }, resultFacts(result)),
      courses.length ? h("p", { class: "courses" }, "El texto nombra ", courses.map((c) => h("span", { class: "chip" }, c)), ": solo entre sus imágenes.") : null,
      result.description ? h("p", { class: "seen" }, "Lo que vio el modelo de visión: ", h("em", {}, `«${result.description}»`)) : null,
      result.images?.length
        ? imageGrid(api, result.images, { best: result.query === "image" && result.strategy === "direct" })
        : h("p", { class: "muted" }, emptyMessage(result)),
      sources.length
        ? h("details", { class: "bridge-sources" }, h("summary", {}, `Fragmentos que llevaron a estas imágenes (${sources.length})`), sourceList(sources, `img-src-${++serial}`))
        : null,
    ];
  }

  /** La respuesta de POST /consultas/images/ask: el texto con sus fuentes y las imágenes del corpus que se le parecen. */
  function askView(answer) {
    const images = answer.images ?? [];
    const bridge = answer.strategy === "bridge";
    return h(
      "div",
      { class: "ask-result" },
      h("div", { class: `bubble answer${answer.found === false ? " not-found" : ""}` }, answerBody(fromAnswer(answer))),
      h(
        "div",
        { class: "row" },
        h("span", { class: "muted small grow" }, `${answer.strategy} · guardada en un chat nuevo`),
        onOpenChat ? h("button", { type: "button", onclick: () => onOpenChat(answer.chat) }, "Seguir en el chat") : null,
      ),
      h("h3", {}, bridge ? "Imágenes de las materias de los documentos citados" : "Imágenes del corpus parecidas (se consultaron sus materias)"),
      images.length
        ? imageGrid(api, images, { best: !bridge })
        : h("p", { class: "muted" }, bridge ? "Las materias de los documentos citados no tienen imágenes cargadas." : "Ninguna imagen del corpus se le parece: se buscó en todos los PIAA."),
    );
  }

  function queryLine(run) {
    const said = run.mode === "text" ? `«${run.text}»` : [run.file.name, run.text ? `«${run.text}»` : ""].filter(Boolean).join(" · ");
    return h(
      "div",
      { class: "query-line" },
      run.url ? h("img", { src: run.url, alt: run.file.name, class: "query-thumb" }) : null,
      h("div", {}, h("span", { class: "muted small" }, MODES[run.mode].label), h("p", { class: "query-text" }, said)),
    );
  }

  async function search(run, image) {
    const columns = run.strategies.map((s) => ({ strategy: s, box: h("div", { class: "strategy-result" }, h("p", { class: "muted thinking" }, "Buscando…")) }));
    replace(
      results,
      queryLine(run),
      columns.length > 1
        ? h(
            "div",
            { class: "strategy-columns" },
            columns.map((c) => h("section", {}, h("h3", {}, `${STRATEGIES[c.strategy].label}`, h("span", { class: "muted small" }, ` · ${STRATEGIES[c.strategy].hint}`)), c.box)),
          )
        : columns[0].box,
    );
    await Promise.all(
      columns.map(async (c) => {
        try {
          replace(c.box, searchView(await api.imageSearch(searchBody({ mode: run.mode, text: run.text, image, strategy: c.strategy, k: run.k }))));
        } catch (error) {
          replace(c.box, h("p", { class: "error" }, error.message));
        }
      }),
    );
  }

  async function ask(run, image) {
    const box = h("div", { class: "bubble answer muted thinking" }, "Buscando en los PIAA y respondiendo… (el LLM puede tardar un minuto)");
    replace(results, queryLine(run), box);
    try {
      box.replaceWith(askView(await api.imageAsk(askBody({ image, text: run.text, strategy: run.strategies[0] }))));
    } catch (error) {
      box.replaceWith(h("div", { class: "bubble answer error" }, error.message));
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (busy || queryProblems({ mode, text: text.value, file, k: k.value }).length) return;
    if (shownUrl) URL.revokeObjectURL(shownUrl);
    shownUrl = mode === "text" ? null : URL.createObjectURL(file);
    const run = { mode, text: text.value.trim(), file, k: k.value, strategies: strategiesToRun(mode, strategy), url: shownUrl };
    busy = true;
    check();
    try {
      const image = mode === "text" ? undefined : await toAttachment(file);
      await (mode === "ask" ? ask(run, image) : search(run, image));
    } catch (error) {
      onError(error); // leer el archivo falló: lo demás se muestra en los resultados
    } finally {
      busy = false;
      check();
    }
  }

  replace(
    root,
    h(
      "section",
      { class: "images-main" },
      h(
        "form",
        { class: "card image-form", onsubmit: submit },
        h("h2", {}, "Consultas con imágenes"),
        h("div", { class: "segmented" }, modeButtons),
        hint,
        text,
        dropZone,
        picker,
        h("div", { class: "row" }, h("span", { class: "small muted" }, "Estrategia:"), strategyBox, kLabel, h("span", { class: "grow" }), send),
        strategyHint,
        problems,
      ),
      results,
    ),
  );
  setFile(null);
  setMode("text", false);

  return {
    show: () => document.addEventListener("paste", onPaste),
    hide: () => document.removeEventListener("paste", onPaste),
  };
}
