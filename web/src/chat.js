// Pantalla de chat (052): conversaciones de /consultas, preguntar con adjuntos y cada respuesta con sus fuentes.
// 066: el selector «Modelo de IA» elige el LLM de cada consulta; un fallo del servicio se ve distinto de «sin información».

import { answerBody, fromAnswer as answerTurn } from "./answer.js?v=069";
import { EXAMPLES, elapsed, loadDocumentsChoice, loadSidebar, NARROW, saveDocumentsChoice, saveSidebar } from "./chat-ui.js";
import { h, replace } from "./dom.js";
import { attachmentProblems, toAttachment } from "./files.js";
import { dateTime, failureText, modelChoices } from "./format.js";
import { filePane, officialPane, openViewer } from "./viewer-view.js";

/** Lo que el visor necesita de un turno (065): sus archivos (solo los de esta sesión: no se guardan) y lo citado de
 * cada documento oficial. */
function viewActions(api, turn) {
  const fileOf = (name) => turn.files?.find((file) => file.name === name) ?? null;
  const cited = (sha256) => (turn.sources ?? []).filter((s) => s.sha256 === sha256).map((s) => s.id);
  return {
    documents: turn.showDocuments !== false, // 067: el check «Traer documento» cuando se preguntó
    hasFile: (name) => fileOf(name) !== null,
    preview: (document) => officialPane(api, document, cited(document.sha256)),
    attached: (name) => filePane(api, fileOf(name)),
    view: (name, document, beside) =>
      openViewer(api, [beside ? { file: fileOf(name) } : null, { document, cited: cited(document.sha256) }]),
    attachment: (name) => (fileOf(name) ? openViewer(api, [{ file: fileOf(name) }]) : null),
  };
}

function chip(name, actions) {
  return actions.hasFile(name)
    ? h("button", { type: "button", class: "chip", title: "Ver el adjunto", onclick: () => actions.attachment(name) }, `📎 ${name}`)
    : h("span", { class: "chip" }, `📎 ${name}`);
}

/** Una pregunta y su respuesta. `turn`: {question, attachments (nombres), files (los File de esta sesión), answer,
 * sources, found, model, seconds, courses, uses (lo que buscó cada adjunto), similar, created}. */
function turnView(turn, api) {
  const actions = viewActions(api, turn);
  return h(
    "article",
    { class: "turn" },
    h(
      "div",
      { class: "bubble question" },
      turn.question || h("em", {}, "(solo adjuntos)"),
      turn.attachments?.length ? h("div", { class: "chips" }, turn.attachments.map((n) => chip(n, actions))) : null,
    ),
    h("div", { class: `bubble answer${turn.found === false ? " not-found" : ""}` }, answerBody(turn, actions)),
  );
}

/** Lo que responde POST /consultas/ask → un turno. */
function fromAnswer(question, files, answer) {
  return { question, attachments: files.map((f) => f.name), files, ...answerTurn(answer) };
}

/** Una pregunta guardada (GET /consultas/chats/{id}) → un turno; sus fuentes vienen en el orden con que se citan. */
function fromStored(stored) {
  return {
    question: stored.question,
    attachments: stored.attachments ?? [],
    answer: stored.answer,
    sources: [...(stored.sources ?? [])].sort((a, b) => a.order - b.order),
    found: (stored.sources ?? []).length > 0 || Boolean(stored.view),
    model: stored.llm_model,
    created: stored.created,
    // 066: lo que mostró la respuesta, para verlo otra vez (los adjuntos no: el navegador ya no tiene el archivo)
    documents: stored.view?.documents ?? [],
    similar: stored.view?.similar ?? [],
    listing: stored.view?.listing ?? null,
  };
}

export function createChat(root, api, { onError, storage = globalThis.localStorage }) {
  let current = null; // el id del chat abierto; null: uno nuevo
  let pending = [];
  const narrow = () => (globalThis.innerWidth ?? 1300) < NARROW;

  const list = h("ul", { class: "chat-list" });
  const messages = h("div", { class: "messages", "aria-live": "polite" });
  const question = h("textarea", { rows: 3, maxlength: 2000, placeholder: "Pregunta sobre los PIAA… (Enter envía, Mayús+Enter salta de línea)" });
  const files = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.doc,.png,.jpg,.jpeg,.webp", hidden: true });
  const chips = h("div", { class: "chips" });
  const send = h("button", { type: "submit", class: "primary" }, "Preguntar");
  const title = h("h2", {}, "Chat nuevo");
  const model = h("select", { id: "chat-model", name: "model", title: "El modelo de lenguaje que responde la siguiente consulta" });
  const picker = h("label", { class: "model-picker", for: "chat-model" }, h("span", {}, "Modelo de IA"), model);

  // 067: traer el documento de la respuesta o solo el texto del LLM (una pregunta directa lo trae siempre)
  const documents = h("input", { type: "checkbox", id: "chat-documents", checked: loadDocumentsChoice(storage) });
  documents.addEventListener("change", () => saveDocumentsChoice(storage, documents.checked));
  const documentsToggle = h(
    "label",
    { class: "switch", for: "chat-documents", title: "Encendido: cada respuesta trae su documento para verlo. Apagado: solo el texto. «Dame el pia de…» lo trae siempre." },
    documents,
    h("span", { class: "switch-track", "aria-hidden": "true" }),
    h("span", {}, "Traer documento"),
  );

  // 067: la lista de chats se abre y se cierra (en el celular, encima de la conversación)
  const sidebarId = "chat-sidebar";
  const toggle = h("button", { type: "button", class: "icon-button", "aria-controls": sidebarId, title: "Mostrar u ocultar los chats (Alt+C)" }, "☰");
  function setSidebar(open, remember = true) {
    root.classList.toggle("sidebar-closed", !open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? "Ocultar los chats" : "Mostrar los chats");
    if (remember && !narrow()) saveSidebar(storage, open);
  }
  toggle.addEventListener("click", () => setSidebar(root.classList.contains("sidebar-closed")));
  const backdrop = h("div", { class: "sidebar-backdrop", "aria-hidden": "true", onclick: () => setSidebar(false, false) });

  /** Los modelos de llm, con el activo seleccionado; si no se pueden leer, decide el servidor (sin `llm.model`). */
  async function loadModels() {
    const [models, config] = await Promise.allSettled([api.llmModels(), api.llmConfig()]);
    const choices = modelChoices(models.value, config.value);
    replace(
      model,
      choices.options.length ? choices.options.map((name) => h("option", { value: name, selected: name === choices.selected }, name)) : h("option", { value: "" }, "Modelo activo del servidor"),
    );
    model.value = choices.selected;
    model.title = models.status === "rejected" ? `No se pudieron leer los modelos: ${models.reason.message}` : "El modelo de lenguaje que responde la siguiente consulta";
  }

  function showFiles() {
    const problems = attachmentProblems(pending);
    replace(
      chips,
      pending.map((file, i) =>
        h("span", { class: "chip" }, `📎 ${file.name} `, h("button", { type: "button", class: "link", title: "Quitar", onclick: () => removeFile(i) }, "×")),
      ),
      problems.map((p) => h("span", { class: "error small" }, p)),
    );
    send.disabled = problems.length > 0;
  }

  function removeFile(index) {
    pending = pending.filter((_, i) => i !== index);
    showFiles();
  }

  files.addEventListener("change", () => {
    pending = [...pending, ...files.files];
    files.value = "";
    showFiles();
  });

  async function loadChats() {
    try {
      const chats = (await api.chats()).filter((c) => !c.laboratory);
      replace(
        list,
        chats.length ? null : h("li", { class: "muted small" }, "Todavía no hay chats."),
        chats.map((chat) =>
          h(
            "li",
            { class: chat.id === current ? "active" : null },
            h("button", { class: "chat-item", onclick: () => openChat(chat.id) }, h("span", {}, chat.title || "(sin título)"), h("small", { class: "muted" }, dateTime(chat.modified))),
            h("button", { class: "link danger", title: "Borrar el chat", onclick: () => deleteChat(chat) }, "🗑"),
          ),
        ),
      );
    } catch (error) {
      replace(list, h("li", { class: "error small" }, error.message));
    }
  }

  function newChat() {
    current = null;
    replace(title, "Chat nuevo");
    replace(
      messages,
      h(
        "div",
        { class: "empty" },
        h("h3", {}, "¿Qué quiere saber de los PIA?"),
        h("p", { class: "muted" }, "Cada respuesta cita sus fuentes y puede traer el documento para verlo aquí mismo."),
        h(
          "div",
          { class: "examples" },
          EXAMPLES.map((example) =>
            h("button", { type: "button", class: "example", onclick: () => { question.value = example; question.focus(); } }, example),
          ),
        ),
      ),
    );
    if (narrow()) setSidebar(false, false);
    loadChats();
    question.focus();
  }

  async function openChat(id) {
    try {
      const detail = await api.chat(id);
      current = id;
      replace(title, detail.chat.title || "Chat");
      replace(messages, detail.questions.map((q) => turnView({ ...fromStored(q), showDocuments: documents.checked }, api)));
      messages.scrollTop = messages.scrollHeight;
      if (narrow()) setSidebar(false, false);
      loadChats();
    } catch (error) {
      onError(error);
    }
  }

  async function deleteChat(chat) {
    if (!confirm(`¿Borrar el chat «${chat.title}» y sus preguntas?`)) return;
    try {
      await api.deleteChat(chat.id);
      if (chat.id === current) newChat();
      else loadChats();
    } catch (error) {
      onError(error);
    }
  }

  async function ask(event) {
    event.preventDefault();
    const text = question.value.trim();
    if (!text && !pending.length) return;
    send.disabled = true;
    const sentFiles = [...pending]; // el visor los muestra después (065)
    messages.querySelector(".empty")?.remove();
    const clock = h("span", { class: "muted small" }, "0 s");
    const status = h("div", { class: "bubble answer waiting", role: "status" }, h("span", { class: "dots", "aria-hidden": "true" }, h("i"), h("i"), h("i")), h("span", {}, "Buscando en los PIA y respondiendo…"), clock);
    const started = Date.now();
    const ticking = setInterval(() => replace(clock, elapsed(Date.now() - started)), 1000);
    const waiting = h("article", { class: "turn" }, h("div", { class: "bubble question" }, text || h("em", {}, "(solo adjuntos)")), status);
    messages.append(waiting);
    messages.scrollTop = messages.scrollHeight;
    try {
      const attachments = await Promise.all(pending.map(toAttachment));
      const answer = await api.ask({ question: text, chat: current, attachments, llm: model.value ? { model: model.value } : undefined });
      waiting.replaceWith(turnView({ ...fromAnswer(text, sentFiles, answer), showDocuments: documents.checked }, api));
      if (!current) replace(title, text.slice(0, 80) || "Chat");
      current = answer.chat;
      question.value = "";
      pending = [];
      showFiles();
      loadChats();
    } catch (error) {
      const failure = failureText(error);
      const retry = h("button", { type: "button", onclick: () => { waiting.remove(); question.value = text; pending = sentFiles; showFiles(); question.focus(); } }, "↻ Volver a intentar");
      waiting.querySelector(".answer").replaceWith(h("div", { class: "bubble answer error", role: "alert" }, h("p", {}, failure.title), h("p", { class: "small muted" }, failure.detail), retry));
    } finally {
      clearInterval(ticking);
      send.disabled = attachmentProblems(pending).length > 0;
      messages.scrollTop = messages.scrollHeight;
    }
  }

  question.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!send.disabled) ask(event);
    }
  });

  globalThis.addEventListener?.("keydown", (event) => {
    if (root.hidden) return;
    if (event.key === "Escape" && narrow() && !root.classList.contains("sidebar-closed")) setSidebar(false, false);
    if (event.altKey && (event.key === "c" || event.key === "C")) {
      event.preventDefault();
      setSidebar(root.classList.contains("sidebar-closed"));
    }
  });

  replace(
    root,
    h(
      "aside",
      { class: "sidebar", id: sidebarId, "aria-label": "Chats" },
      h("button", { class: "primary wide", onclick: newChat }, "＋ Chat nuevo"),
      h("h2", { class: "side-title" }, "Recientes"),
      list,
    ),
    backdrop,
    h(
      "section",
      { class: "conversation" },
      h("div", { class: "conversation-head" }, toggle, title),
      messages,
      h(
        "form",
        { class: "ask", onsubmit: ask },
        h("div", { class: "ask-input" }, question, picker),
        chips,
        h(
          "div",
          { class: "row" },
          h("button", { type: "button", onclick: () => files.click(), title: "Documentos (pdf, docx, doc) o imágenes (png, jpg, webp); hasta 4 y 20 MiB" }, "📎 Adjuntar"),
          files,
          documentsToggle,
          h("span", { class: "muted small grow hint" }, "Los adjuntos solo buscan lo parecido: no se guardan."),
          send,
        ),
      ),
    ),
  );
  setSidebar(loadSidebar(storage, globalThis.innerWidth ?? 1300), false);
  newChat();
  loadModels();
  return { refresh: loadChats };
}
