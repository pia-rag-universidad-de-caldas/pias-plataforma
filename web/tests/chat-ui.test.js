import assert from "node:assert/strict";
import { test } from "node:test";

import {
  DOCUMENTS_KEY,
  SIDEBAR_KEY,
  documentsShown,
  elapsed,
  loadDocumentsChoice,
  loadSidebar,
  saveDocumentsChoice,
  saveSidebar,
} from "../src/chat-ui.js";

function memory(initial = {}) {
  const data = new Map(Object.entries(initial));
  return { data, getItem: (k) => data.get(k) ?? null, setItem: (k, v) => data.set(k, v) };
}

const blocked = {
  getItem() {
    throw new Error("bloqueado");
  },
  setItem() {
    throw new Error("bloqueado");
  },
};

test("the document check starts on and remembers when it is turned off", () => {
  const storage = memory();
  assert.equal(loadDocumentsChoice(storage), true);
  saveDocumentsChoice(storage, false);
  assert.equal(storage.data.get(DOCUMENTS_KEY), "no");
  assert.equal(loadDocumentsChoice(storage), false);
  assert.equal(loadDocumentsChoice(blocked), true);
  saveDocumentsChoice(blocked, false); // no lanza
});

test("the chat list starts open on a wide screen, closed on a phone, and remembers the choice", () => {
  assert.equal(loadSidebar(memory(), 1300), true);
  assert.equal(loadSidebar(memory(), 400), false);
  const storage = memory();
  saveSidebar(storage, false);
  assert.equal(storage.data.get(SIDEBAR_KEY), "cerrada");
  assert.equal(loadSidebar(storage, 1300), false);
  assert.equal(loadSidebar(memory({ [SIDEBAR_KEY]: "abierta" }), 400), false);
});

const source = { id: "a:1", sha256: "a" };
const doc = { sha256: "a" };

test("a direct question always brings its document, even with the check off", () => {
  assert.deepEqual(documentsShown({ documents: [doc], sources: [] }, false), { named: true, sources: false });
});

test("with the check off an answer is only text", () => {
  assert.deepEqual(documentsShown({ documents: [doc], sources: [source] }, false), { named: false, sources: false });
  assert.deepEqual(documentsShown({ sources: [source] }, false), { named: false, sources: false });
});

test("with the check on an answer shows the document it cites first", () => {
  assert.deepEqual(documentsShown({ sources: [source] }, true), { named: false, sources: true });
  assert.deepEqual(documentsShown({ documents: [doc], sources: [source] }, true), { named: true, sources: false });
  assert.deepEqual(documentsShown({ sources: [source], listing: { documents: [] } }, true), { named: false, sources: false });
});

test("elapsed reads seconds and minutes", () => {
  assert.equal(elapsed(3400), "3 s");
  assert.equal(elapsed(65000), "1 min 05 s");
});
