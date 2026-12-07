// Arranque del front: cliente, pestañas (#chat, #comparar, #parecidos; #carga oculta desde la 067), estado y avisos.
// 066: sin diálogo de «Ajustes»; la URL del servidor y el token vienen de config.js.

import config from "../config.js";
import { createApi } from "./api.js";
import { createChat } from "./chat.js";
import { createCompare } from "./compare.js";
import { h, replace } from "./dom.js";
import { loadSettings } from "./settings.js";
import { createSimilar } from "./similar-view.js";

const HEALTH_EVERY = 30000; // ms

function storage() {
  try {
    return window.localStorage;
  } catch {
    return undefined; // sin almacenamiento (ventana privada estricta): valen los de config.js
  }
}

const settings = loadSettings(config);
const api = createApi({ base: settings.apiBase, token: settings.token });

const notice = document.getElementById("notice");

function showError(error) {
  replace(notice, h("span", {}, error.message), h("button", { class: "link", onclick: () => replace(notice) }, "×"));
}

async function checkHealth() {
  const dot = document.getElementById("health");
  try {
    const health = await api.health();
    const down = Object.entries(health.modules ?? {}).filter(([, m]) => m.status !== "ok");
    dot.className = `dot ${health.status === "ok" ? "ok" : "warn"}`;
    dot.title = down.length ? `Sin responder: ${down.map(([name, m]) => `${name} (${m.detail ?? ""})`).join(", ")}` : `Servidor ${health.version}: todo responde`;
  } catch (error) {
    dot.className = "dot down";
    dot.title = error.message;
  }
}

const screens = {
  chat: createChat(document.getElementById("chat"), api, { onError: showError, storage: storage() }),
  comparar: createCompare(document.getElementById("comparar"), api, { onError: showError, storage: storage() }),
  // 067: «Carga de documentos» queda oculta por ahora (upload.js sigue ahí; volverla = esta línea, su <a> y su <div>)
  parecidos: createSimilar(document.getElementById("parecidos"), api, { onError: showError }),
};

function route() {
  const name = location.hash.slice(1) in screens ? location.hash.slice(1) : "chat";
  for (const [key, screen] of Object.entries(screens)) {
    const visible = key === name;
    document.getElementById(key).hidden = !visible;
    const link = document.querySelector(`nav a[href="#${key}"]`);
    link.classList.toggle("active", visible);
    if (visible) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
    if (visible) screen.show?.();
    else screen.hide?.();
  }
}

window.addEventListener("hashchange", route);
route();
checkHealth();
setInterval(checkHealth, HEALTH_EVERY);
