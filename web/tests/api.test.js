import { test } from "node:test";
import assert from "node:assert/strict";
import { ApiError, compact, createApi, errorMessage, socketUrl } from "../src/api.js";

/** A fetch that records what it is asked and answers `reply` (status, body). */
function fakeFetch(status = 200, body = {}) {
  const calls = [];
  const send = async (url, init) => {
    calls.push({ url, ...init });
    const json = typeof body !== "string";
    return {
      status,
      ok: status >= 200 && status < 300,
      headers: new Map([["content-type", json ? "application/json" : "text/plain"]]),
      json: async () => body,
      text: async () => body,
    };
  };
  return { send, calls };
}

test("ask posts the question as JSON to consultas", async () => {
  const fake = fakeFetch(200, { answer: "sí" });
  await createApi({ base: "http://h", fetch: fake.send }).ask({ question: "¿qué?", chat: null, attachments: [] });
  assert.deepEqual([fake.calls[0].url, fake.calls[0].method, JSON.parse(fake.calls[0].body)], [
    "http://h/consultas/ask",
    "POST",
    { question: "¿qué?" },
  ]);
});

test("without a token there is no Authorization header", async () => {
  const fake = fakeFetch();
  await createApi({ fetch: fake.send }).chats();
  assert.equal("Authorization" in fake.calls[0].headers, false);
});

test("with a token every request carries it as Bearer", async () => {
  const fake = fakeFetch();
  await createApi({ token: "abc", fetch: fake.send }).chats();
  assert.equal(fake.calls[0].headers.Authorization, "Bearer abc");
});

test("upload sends the code and each file in a form", async () => {
  const fake = fakeFetch(200, []);
  class Form {
    constructor() {
      this.parts = [];
    }
    append(name, value, filename) {
      this.parts.push([name, filename ?? value]);
    }
  }
  await createApi({ fetch: fake.send }).upload("023560", [{ name: "a.pdf" }, { name: "b.docx" }], Form);
  assert.deepEqual(fake.calls[0].body.parts, [
    ["code", "023560"],
    ["files", "a.pdf"],
    ["files", "b.docx"],
  ]);
});

test("startProduction asks for the production template over what is new", async () => {
  const fake = fakeFetch(202, { status: "queued", run: null, batch: [] });
  await createApi({ fetch: fake.send }).startProduction();
  assert.deepEqual(JSON.parse(fake.calls[0].body), { template: "produccion", scope: "new" });
});

test("a refused request throws the module's detail", async () => {
  const fake = fakeFetch(404, { detail: "there is no chat x" });
  await assert.rejects(createApi({ fetch: fake.send }).chat("x"), new ApiError(404, "Error 404: there is no chat x"));
});

test("a network failure is an ApiError with status 0", async () => {
  const send = async () => {
    throw new TypeError("Failed to fetch");
  };
  await assert.rejects(createApi({ fetch: send }).health(), (error) => error.status === 0);
});

test("errorMessage reads ingesta's detalle", () => {
  assert.equal(errorMessage(422, { detalle: "código inválido" }), "Error 422: código inválido");
});

test("errorMessage joins pydantic's list", () => {
  const body = { detail: [{ loc: ["body", "question"], msg: "too long" }] };
  assert.equal(errorMessage(422, body), "Error 422: question: too long");
});

test("errorMessage points to the token on a 401", () => {
  assert.match(errorMessage(401, { detail: "missing token" }), /token en Ajustes/);
});

test("socketUrl follows the page without apiBase", () => {
  assert.equal(socketUrl("", "/processes/ws", { protocol: "https:", host: "h:8000" }), "wss://h:8000/processes/ws");
});

test("compact drops the empty values", () => {
  assert.deepEqual(compact({ a: "", b: null, c: [], d: 0, e: "x" }), { d: 0, e: "x" });
});

test("watchProcesses polls when there is no WebSocket", async () => {
  const fake = fakeFetch(200, { processes: [] });
  const api = createApi({ fetch: fake.send, WebSocket: null });
  const board = await new Promise((resolve) => {
    const stop = api.watchProcesses((b) => {
      stop();
      resolve(b);
    });
  });
  assert.deepEqual(board, { processes: [] });
});
