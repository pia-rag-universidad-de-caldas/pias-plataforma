import assert from "node:assert/strict";
import { test } from "node:test";

import { barWidth, documentTitle, scoresLine, fileSummary, similarBody, similarKind, similarMime, similarProblem } from "../src/similar.js";

test("documents and pictures of documents can be compared, other files can't", () => {
  assert.equal(similarKind("plan.PDF"), "document");
  assert.equal(similarKind("foto.tiff"), "image");
  assert.equal(similarKind("cancion.mp3"), null);
});

test("a file is checked before sending it", () => {
  assert.equal(similarProblem(null), "Elige un archivo.");
  assert.match(similarProblem({ name: "a.mp3", size: 3 }), /solo pdf/);
  assert.match(similarProblem({ name: "a.pdf", size: 0 }), /vacío/);
  assert.match(similarProblem({ name: "a.pdf", size: 21 * 1024 * 1024 }), /20 MiB/);
  assert.equal(similarProblem({ name: "a.jpg", size: 10 }), null);
});

test("a picture's mime comes from its extension when the browser doesn't say it", () => {
  assert.equal(similarMime("escaneo.tif", ""), "image/tiff");
  assert.equal(similarMime("foto.jpg", "image/jpeg"), "image/jpeg");
});

test("the body only carries k and order when they change something", () => {
  const file = { name: "a.pdf", content: "eA==" };
  assert.deepEqual(similarBody(file, { k: "", order: "combined" }), { file });
  assert.deepEqual(similarBody(file, { k: "5", order: "structure" }), { file, k: 5, order: "structure" });
  assert.deepEqual(similarBody(file, { k: 80 }), { file });
});

test("scores become bars and documents get a title", () => {
  assert.equal(barWidth(0.714), 71);
  assert.equal(barWidth(1.4), 100);
  assert.equal(documentTitle({ name: "BIOQUÍMICA", code: "020055" }), "BIOQUÍMICA · PIAA 020055");
  assert.equal(documentTitle({ name: null, origin: "x.pdf", code: null }), "x.pdf");
});

test("the file summary says what was read", () => {
  const file = { kind: "imagen", pages: 1, characters: 900, headings: ["a", "b"], truncated: false };
  assert.equal(fileSummary(file), "Imagen de documento · 1 página · 900 caracteres · 2 títulos");
});

test("las cifras de un documento parecido van en porcentaje (chat, 065)", () => {
  assert.equal(
    scoresLine({ combined: 0.895, content: 0.85, structure: 1 }),
    "combinado 90 % (contenido 85 % · estructura 100 %)",
  );
  assert.equal(scoresLine(undefined), "combinado 0 % (contenido 0 % · estructura 0 %)");
});

test("documentTitle names a document without course by its file, without the upload date", () => {
  const doc = { sha256: "s", name: null, code: "014352", origin: "2025/01_Enero/Semana_04/014352/2025-01-24-07.58.25.000000_Teoria.docx" };
  assert.equal(documentTitle(doc), "Teoria.docx · PIAA 014352");
});
