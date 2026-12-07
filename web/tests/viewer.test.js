import assert from "node:assert/strict";
import { test } from "node:test";

import { answerDocuments, markCited, officialFileUrl, officialKind, previewSections, sectionTitle, viewKind } from "../src/viewer.js";

test("un pdf y una imagen se ven tal cual; un Word, por su texto (065)", () => {
  assert.equal(viewKind("plan.PDF"), "pdf");
  assert.equal(viewKind("foto.jpeg"), "image");
  assert.equal(viewKind("plan.docx"), "text");
  assert.equal(viewKind("escaneo.tiff"), "text");
});

test("un oficial se ve como archivo solo si es pdf y tiene origen", () => {
  assert.equal(officialKind({ type: "pdf", origin: "2024/x.pdf" }), "pdf");
  assert.equal(officialKind({ origin: "2024/x.pdf" }), "pdf");
  assert.equal(officialKind({ type: "pdf", origin: null }), "text");
  assert.equal(officialKind({ type: "doc", origin: "2024/x.doc" }), "text");
});

test("la URL del original va a ingesta, para verlo o para bajarlo", () => {
  assert.equal(officialFileUrl("", "2024/a b.pdf"), "/ingesta/data/content?origin=2024%2Fa%20b.pdf&inline=true");
  assert.equal(officialFileUrl("http://s", "x.pdf", false), "http://s/ingesta/data/content?origin=x.pdf");
});

test("la lectura de parsing queda como las secciones de data", () => {
  const preview = { sections: [{ headings: ["I. OBJETIVOS"], text: "Comprender.", pages: [1] }, { headings: [], text: "" }] };
  assert.deepEqual(previewSections(preview), [
    { headings: ["I. OBJETIVOS"], chunks: [{ id: null, text: "Comprender.", pages: [1] }] },
    { headings: [], chunks: [] },
  ]);
});

test("lo citado se marca por el id de su chunk", () => {
  const sections = [{ headings: ["A", "B"], chunks: [{ id: "x:0", text: "uno" }, { id: "x:1", text: "dos" }] }];
  const marked = markCited(sections, ["x:1"]);
  assert.deepEqual(marked[0].chunks.map((c) => c.cited), [false, true]);
  assert.equal(sectionTitle(sections[0]), "A › B");
});

test("answerDocuments puts first the documents the answer cites, each once", () => {
  const sources = [
    { sha256: "a", origin: "a.pdf", code: "1", activity: "A" },
    { sha256: "b", origin: "b.pdf", code: "2" },
    { sha256: "a", origin: "a.pdf", code: "1" },
    { sha256: "c", origin: "c.pdf", code: "3" },
    { sha256: "d", origin: "d.pdf", code: "4" },
  ];
  assert.deepEqual(answerDocuments("Ver [4] y [2, 1].", sources).map((d) => d.sha256), ["c", "b", "a"]);
  assert.deepEqual(answerDocuments("Sin citas.", sources, 2).map((d) => d.sha256), ["a", "b"]);
  assert.deepEqual(answerDocuments("[1]", sources)[0], { sha256: "a", name: "A", code: "1", origin: "a.pdf" });
});
