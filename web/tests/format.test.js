import { test } from "node:test";
import assert from "node:assert/strict";
import {
  attachmentLine,
  citationParts,
  courseLabel,
  fileName,
  pageRanges,
  scorePercent,
  sourceDetails,
  sourceTitle,
  uniqueCourses,
  failureText,
  modelChoices,
  sourcesLabel,
} from "../src/format.js";

test("pageRanges joins consecutive pages", () => {
  assert.equal(pageRanges([8, 3, 4, 5, 4]), "3–5, 8");
});

test("pageRanges of no pages is empty", () => {
  assert.equal(pageRanges([]), "");
});

test("scorePercent rounds the cosine", () => {
  assert.equal(scorePercent(0.8234), "82 %");
});

test("fileName keeps the last segment", () => {
  assert.equal(fileName("2024/05_Mayo/Semana_02/023560/plan.pdf"), "plan.pdf");
});

test("citationParts splits the citations in range", () => {
  assert.deepEqual(citationParts("Evalúa X [1] y Y [2][3].", 3), [
    { text: "Evalúa X " },
    { cite: 1 },
    { text: " y Y " },
    { cite: 2 },
    { cite: 3 },
    { text: "." },
  ]);
});

test("citationParts reads a list inside one bracket", () => {
  assert.deepEqual(citationParts("a [1, 2]", 2), [{ text: "a " }, { cite: 1 }, { cite: 2 }]);
});

test("citationParts leaves a number out of range as text", () => {
  assert.deepEqual(citationParts("ver [7]", 2), [{ text: "ver [7]" }]);
});

test("sourceTitle falls back to the sha256", () => {
  assert.equal(sourceTitle({ id: "x", origin: null, sha256: "abcdef0123456789" }), "documento abcdef012345…");
});

test("sourceDetails shows PIAA, course, pages and score", () => {
  const source = { code: "023560", activity: "Cálculo I", pages: [3, 4], score: 0.5 };
  assert.equal(sourceDetails(source), "PIAA 023560 · Cálculo I · págs. 3–4 · 50 %");
});

test("courseLabel adds the activity code", () => {
  assert.equal(courseLabel({ sha256: "s", name: "Cálculo I", activity_code: "0100105" }), "Cálculo I (0100105)");
});

test("uniqueCourses removes a course with two documents", () => {
  const course = { name: "Cálculo I", activity_code: "0100105" };
  assert.deepEqual(uniqueCourses([{ ...course, sha256: "a" }, { ...course, sha256: "b" }]), ["Cálculo I (0100105)"]);
});

test("attachmentLine says a document was read in part", () => {
  const use = { name: "a.pdf", kind: "document", pieces: 12, truncated: true };
  assert.equal(attachmentLine(use), "a.pdf: 12 trozos (leído en parte)");
});

test("attachmentLine shows an image's description", () => {
  assert.equal(attachmentLine({ name: "f.png", kind: "image", pieces: 1, description: "un plano" }), "f.png: «un plano»");
});

// 066

test("sourcesLabel says how many and whether it opens or hides them", () => {
  assert.equal(sourcesLabel(3, false), "Ver todas las fuentes (3)");
  assert.equal(sourcesLabel(3, true), "Ocultar fuentes (3)");
});

test("modelChoices lists the installed models with the active one selected", () => {
  const models = {
    admitted: [
      { name: "gemma3:4b", installed: true, default: false },
      { name: "llama3.2:3b", installed: false, default: false },
      { name: "qwen3:8b", installed: true, default: true },
    ],
  };
  assert.deepEqual(modelChoices(models, { model: "gemma3:4b" }), { options: ["qwen3:8b", "gemma3:4b"], selected: "gemma3:4b" });
});

test("modelChoices keeps the active model even if it is not installed", () => {
  assert.deepEqual(modelChoices({ admitted: [{ name: "a", installed: true }] }, { model: "b" }), { options: ["b", "a"], selected: "b" });
});

test("modelChoices without llm leaves the choice to the server", () => {
  assert.deepEqual(modelChoices(undefined, undefined), { options: [], selected: "" });
  assert.deepEqual(modelChoices({ admitted: [{ name: "a", installed: true }] }, undefined), { options: ["a"], selected: "a" });
});

test("failureText tells a lost connection, llm down and another service apart", () => {
  const offline = failureText({ status: 0, message: "No se pudo conectar con el servidor (este origen): Failed to fetch" });
  const llm = failureText({ status: 503, message: "Error 503: llm is not answering: Ollama doesn't answer" });
  const data = failureText({ status: 503, message: "Error 503: data is not answering: Neo4j" });
  const other = failureText({ status: 422, message: "Error 422: question: too long" });
  assert.match(offline.title, /No se pudo conectar con el servidor/);
  assert.match(llm.title, /servicio del modelo de IA no respondió/);
  assert.match(data.title, /Un servicio del servidor no respondió/);
  assert.match(other.title, /No se pudo procesar la consulta/);
  assert.equal(llm.detail, "Error 503: llm is not answering: Ollama doesn't answer");
  for (const failure of [offline, llm, data, other]) assert.doesNotMatch(failure.title, /No hay información disponible/);
});
