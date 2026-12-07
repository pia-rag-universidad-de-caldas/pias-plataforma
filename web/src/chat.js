// Pantalla de chat (052): conversaciones de /consultas, preguntar con adjuntos y cada respuesta con sus fuentes. Una
// imagen adjunta trae además las imágenes del corpus más parecidas (064, SigLIP 2), la mejor primero.

import { answerBody, fromAnswer as answerTurn } from "./answer.js";
import { h, replace } from "./dom.js";
import { attachmentProblems, toAttachment } from "./files.js";
import { dateTime, uniqueCourses } from "./format.js";
import {
  CHAT_IMAGE_K,
  chatImageBody,
  chatPictures,
  chatRoute,
  dataUrl,
  emptyMessage,
  imageTopic,
  queryImageProblem,
  resultFacts,
  wantsImages,
} from "./image-query.js";
import { imageGrid } from "./images.js";

function questionBubble(question, names) {
  return h(
    "div",
    { class: "bubble question" },
    question || h("em", {}, "(solo adjuntos)"),
    names?.length ? h("div", { class: "chips" }, names.map((n) => h("span", { class: "chip" }, `📎 ${n}`))) : null,
  );
}

/** `turn`: {answer, sources, found, model, seconds, courses, uses (lo que buscó cada adjunto), created}. */
function answerBubble(turn) {
  return h("div", { class: `bubble answer${turn.found === false ? " not-found" : ""}` }, answerBody(turn));
}

/** Una pregunta guardada y su respuesta. `turn`: lo de answerBubble y {question, attachments (nombres)}. */
function turnView(turn) {
  return h("article", { class: "turn" }, questionBubble(turn.question, turn.attachments), answerBubble(turn));
}

/** La cabecera de las imágenes parecidas a una adjunta: su miniatura y su nombre. */
function similarHead(picture) {
  return h(
    "div",
    { class: "similar-head" },
    h("img", { src: dataUrl(picture.image), alt: picture.file.name, class: "query-thumb" }),
    h("h4", {}, "Imágenes del corpus más parecidas a ", h("em", {}, picture.file.name)),
  );
}

/** Una pregunta guardada (GET /consultas/chats/{id}) → un turno; sus fuentes vienen en el orden con que se citan. */
function fromStored(stored) {
  return {
    question: stored.question,
    attachments: stored.attachments ?? [],
    answer: stored.answer,
    sources: [...(stored.sources ?? [])].sort((a, b) => a.order - b.order),
    found: (stored.sources ?? []).length > 0,
    model: stored.llm_model,
    created: stored.created,
  };
}

export function createChat(root, api, { onError }) {
  let current = null; // el id del chat abierto; null: uno nuevo
  let pending = [];

  const list = h("ul", { class: "chat-list" });
  const messages = h("div", { class: "messages", "aria-live": "polite" });
  const question = h("textarea", { rows: 3, maxlength: 2000, placeholder: "Pregunta sobre los PIAA… (Enter envía, Mayús+Enter salta de línea)" });
  const files = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.doc,.png,.jpg,.jpeg,.webp", hidden: true });
  const chips = h("div", { class: "chips" });
  const send = h("button", { type: "submit", class: "primary" }, "Preguntar");
  const title = h("h2", {}, "Chat nuevo");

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
    replace(messages, h("p", { class: "muted empty" }, "Pregunta algo sobre los planes de asignatura. Cada respuesta cita sus fuentes."));
    loadChats();
    question.focus();
  }

  async function openChat(id) {
    try {
      const detail = await api.chat(id);
      current = id;
      replace(title, detail.chat.title || "Chat");
      replace(messages, detail.questions.map((q) => turnView(fromStored(q))));
      messages.scrollTop = messages.scrollHeight;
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

  /** Las imágenes del corpus más parecidas a una imagen adjunta (POST /consultas/images/search, direct), en `box` en
   * cuanto llegan, antes que la respuesta. Lo encontrado, o null si no se pudo buscar (la pregunta sigue igual). */
  async function similarImages(picture, box) {
    const problem = queryImageProblem(picture.file);
    if (problem) {
      replace(box, similarHead(picture), h("p", { class: "muted small" }, `No se buscaron imágenes parecidas: ${problem}`));
      return null;
    }
    try {
      const result = await api.imageSearch({ image: picture.image, strategy: "direct", k: CHAT_IMAGE_K });
      replace(
        box,
        similarHead(picture),
        result.images?.length ? imageGrid(api, result.images, { best: true }) : h("p", { class: "muted small" }, emptyMessage(result)),
        h("p", { class: "muted small" }, resultFacts(result)),
      );
      return result;
    } catch (error) {
      replace(box, similarHead(picture), h("p", { class: "error small" }, `No se pudieron buscar imágenes parecidas: ${error.message}`));
      return null;
    } finally {
      messages.scrollTop = messages.scrollHeight;
    }
  }

  /** Las imágenes del corpus que pide un texto (POST /consultas/images/search, direct: si nombra materias, solo las
   * suyas), en `box`. Lo encontrado, o null si no se pudo buscar. */
  async function textImages(topic, box) {
    const head = h("h4", {}, "Imágenes del corpus para ", h("em", {}, `«${topic}»`));
    try {
      const result = await api.imageSearch({ text: topic, strategy: "direct", k: CHAT_IMAGE_K });
      const courses = uniqueCourses(result.courses);
      const found = result.images?.length > 0;
      replace(
        box,
        head,
        courses.length ? h("p", { class: "courses" }, "La pregunta nombra ", courses.map((c) => h("span", { class: "chip" }, c)), ": solo entre sus imágenes.") : null,
        found ? imageGrid(api, result.images, { best: true }) : h("p", { class: "muted small" }, `${emptyMessage(result)} Se responde con los PIAA.`),
        found ? h("p", { class: "muted small" }, `${resultFacts(result)} · búsqueda de imágenes: no pasa por el LLM ni se guarda en el chat`) : null,
      );
      return result;
    } catch (error) {
      replace(box, head, h("p", { class: "error small" }, `No se pudieron buscar imágenes: ${error.message}. Se responde con los PIAA.`));
      return null;
    } finally {
      messages.scrollTop = messages.scrollHeight;
    }
  }

  async function ask(event) {
    event.preventDefault();
    const text = question.value.trim();
    if (!text && !pending.length) return;
    send.disabled = true;
    const files = pending;
    const names = files.map((f) => f.name);
    messages.querySelector(".empty")?.remove();
    const waiting = h("div", { class: "bubble answer muted" }, "Buscando y respondiendo…");
    messages.append(h("article", { class: "turn" }, questionBubble(text, names), waiting));
    messages.scrollTop = messages.scrollHeight;
    try {
      if (!files.length && wantsImages(text)) {
        // pide imágenes: se buscan en el corpus (el LLM no puede mostrarlas); si no hay, se pregunta como siempre
        const topic = imageTopic(text);
        const box = h("div", { class: "bubble answer similar" }, h("p", { class: "muted small thinking" }, `Buscando imágenes del corpus para «${topic}»…`));
        waiting.before(box);
        if ((await textImages(topic, box))?.images?.length) {
          waiting.remove();
          question.value = "";
          return;
        }
      }
      const attachments = await Promise.all(files.map(toAttachment));
      const searches = chatPictures(files, attachments).map((picture) => {
        const box = h("div", { class: "bubble answer similar" }, h("p", { class: "muted small thinking" }, `Buscando las imágenes del corpus más parecidas a ${picture.file.name}…`));
        waiting.before(box);
        return similarImages(picture, box);
      });
      // una imagen sola espera sus parecidas: ellas dicen de qué materias es y en qué PIAA buscar la respuesta
      const similar = files.length === 1 && searches.length === 1 ? [await searches[0]] : [];
      const answer =
        chatRoute(files, similar) === "image"
          ? await api.imageAsk(chatImageBody(attachments[0], text, current))
          : await api.ask({ question: text, chat: current, attachments });
      waiting.replaceWith(answerBubble(answerTurn(answer)));
      if (!current) replace(title, text.slice(0, 80) || "Chat");
      current = answer.chat;
      question.value = "";
      pending = [];
      showFiles();
      loadChats();
    } catch (error) {
      waiting.replaceWith(h("div", { class: "bubble answer error" }, error.message));
    } finally {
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

  replace(
    root,
    h(
      "aside",
      { class: "sidebar" },
      h("button", { class: "primary wide", onclick: newChat }, "＋ Chat nuevo"),
      list,
    ),
    h(
      "section",
      { class: "conversation" },
      title,
      messages,
      h(
        "form",
        { class: "ask", onsubmit: ask },
        question,
        chips,
        h(
          "div",
          { class: "row" },
          h("button", { type: "button", onclick: () => files.click(), title: "Documentos (pdf, docx, doc) o imágenes (png, jpg, webp); hasta 4 y 20 MiB" }, "📎 Adjuntar"),
          files,
          h("span", { class: "muted small grow" }, "Los adjuntos solo buscan lo parecido (una imagen, también las imágenes del corpus): no se guardan."),
          send,
        ),
      ),
    ),
  );
  newChat();
  return { refresh: loadChats, open: openChat };
}
