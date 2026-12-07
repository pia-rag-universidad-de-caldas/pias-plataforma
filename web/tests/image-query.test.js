import { test } from "node:test";
import assert from "node:assert/strict";
import {
  MAX_IMAGE_BYTES,
  askBody,
  chatImageBody,
  chatPictures,
  chatRoute,
  dataUrl,
  imageTopic,
  wantsImages,
  emptyMessage,
  hitCourses,
  hitDescription,
  hitScore,
  kValue,
  queryImageProblem,
  queryProblems,
  resultFacts,
  searchBody,
  strategiesToRun,
  strategyChoices,
} from "../src/image-query.js";

const IMAGE = { name: "foto.JPG", mime: "image/jpeg", content: "aG9sYQ==" };
const HIT = {
  id: "f".repeat(64),
  score: 0.62,
  name: "apreciacion musical.png",
  file: "APRECIACION_MUSICAL/apreciacion musical.png",
  mime: "image/png",
  description: "apreciacion musical",
  courses: ["APRECIACION_MUSICAL"],
  course_names: ["APRECIACIÓN MUSICAL", "APRECIACIÓN MUSICAL", "Apreciación musical"],
  sha256s: ["a".repeat(64)],
};

test("comparing both strategies is only for searches: asking calls the LLM", () => {
  assert.deepEqual(strategyChoices("text"), ["direct", "bridge", "both"]);
  assert.deepEqual(strategyChoices("ask"), ["direct", "bridge"]);
  assert.deepEqual(strategiesToRun("image", "both"), ["direct", "bridge"]);
  assert.deepEqual(strategiesToRun("ask", "bridge"), ["bridge"]);
  assert.deepEqual(strategiesToRun("ask", "both"), ["direct"]);
});

test("an image that asks is a png, jpg or webp within 8 MiB", () => {
  assert.equal(queryImageProblem({ name: "a.webp", size: 10 }), null);
  assert.match(queryImageProblem(null), /Elige una imagen/);
  assert.match(queryImageProblem({ name: "a.gif", size: 10 }), /solo png, jpg o webp/);
  assert.match(queryImageProblem({ name: "a.png", size: 0 }), /vacía/);
  assert.match(queryImageProblem({ name: "a.png", size: MAX_IMAGE_BYTES + 1 }), /8 MiB/);
});

test("k is empty (the server's) or an integer from 1 to 50", () => {
  assert.deepEqual(["", " 8 ", "50"].map(kValue), [undefined, 8, 50]);
  assert.ok(["0", "51", "2.5", "x"].map(kValue).every(Number.isNaN));
});

test("each query says what it lacks, the missing input first", () => {
  assert.deepEqual(queryProblems({ mode: "text", text: "krebs", file: null, k: "" }), []);
  assert.match(queryProblems({ mode: "text", text: "  ", file: null, k: "" })[0], /Escribe/);
  assert.match(queryProblems({ mode: "image", text: "", file: null, k: "" })[0], /Elige una imagen/);
  assert.deepEqual(queryProblems({ mode: "ask", text: "", file: { name: "a.png", size: 1 }, k: "999" }), []);
  assert.match(queryProblems({ mode: "image", text: "", file: { name: "a.png", size: 1 }, k: "0" })[0], /de 1 a 50/);
});

test("a search sends the text or the image, never both", () => {
  assert.deepEqual(searchBody({ mode: "text", text: " krebs ", image: IMAGE, strategy: "direct", k: "" }), {
    text: "krebs",
    strategy: "direct",
  });
  assert.deepEqual(searchBody({ mode: "image", text: "ignorado", image: IMAGE, strategy: "bridge", k: "8" }), {
    image: IMAGE,
    strategy: "bridge",
    k: 8,
  });
});

test("asking with an image sends its question only if there is one", () => {
  assert.deepEqual(askBody({ image: IMAGE, text: "  ", strategy: "direct" }), { image: IMAGE, strategy: "direct" });
  assert.deepEqual(askBody({ image: IMAGE, text: "¿qué es?", strategy: "bridge" }), {
    image: IMAGE,
    question: "¿qué es?",
    strategy: "bridge",
  });
});

test("a picture shows its courses once, by their names or by their folders", () => {
  assert.deepEqual(hitCourses(HIT), ["APRECIACIÓN MUSICAL", "Apreciación musical"]);
  assert.deepEqual(hitCourses({ ...HIT, course_names: [] }), ["APRECIACION MUSICAL"]);
});

test("a description that only repeats the file's name is not shown", () => {
  assert.equal(hitDescription(HIT), null);
  assert.equal(hitDescription({ ...HIT, name: "ciclo_de_krebs.png", description: "ciclo de krebs" }), null);
  assert.equal(hitDescription({ ...HIT, description: "Partitura de una sonata" }), "Partitura de una sonata");
});

test("the score is a percent, or nothing when the picture came without one", () => {
  assert.equal(hitScore(HIT), "62 %");
  assert.equal(hitScore({ ...HIT, score: null }), "");
});

test("a search is told in one line", () => {
  const result = { strategy: "direct", images: [HIT], model: "google/siglip2-base-patch16-224", seconds: 0.5 };
  assert.equal(resultFacts(result), "1 imagen · direct · siglip2-base-patch16-224 · 0,5 s");
  assert.equal(resultFacts({ strategy: "bridge", images: [], model: null, seconds: 2 }), "0 imágenes · bridge · 2 s");
});

test("an empty search says why", () => {
  assert.match(emptyMessage({ strategy: "direct", images: [] }), /imagenes ▸ corridas/);
  assert.match(emptyMessage({ strategy: "bridge", images: [], sources: [] }), /Ningún fragmento/);
  assert.match(emptyMessage({ strategy: "bridge", images: [], sources: [{ id: "f1" }] }), /no tienen imágenes/);
});

test("the chat searches pictures with its attached images, each with what it read", () => {
  const files = [{ name: "plan.pdf" }, { name: "foto.JPG" }, { name: "otra.webp" }];
  const read = [{ name: "plan.pdf" }, IMAGE, { name: "otra.webp" }];
  assert.deepEqual(chatPictures(files, read), [
    { file: files[1], image: IMAGE },
    { file: files[2], image: read[2] },
  ]);
  assert.deepEqual(chatPictures([], []), []);
});

test("only an image alone, with pictures like it, asks by its pictures; anything else is a question", () => {
  const found = { images: [HIT] };
  assert.equal(chatRoute([{ name: "foto.png" }], [found]), "image");
  assert.equal(chatRoute([{ name: "foto.png" }], [{ images: [] }]), "ask");
  assert.equal(chatRoute([{ name: "foto.png" }], [null]), "ask");
  assert.equal(chatRoute([{ name: "foto.png" }, { name: "plan.pdf" }], [found]), "ask");
  assert.equal(chatRoute([{ name: "plan.pdf" }], [found]), "ask");
  assert.equal(chatRoute([], []), "ask");
});

test("the chat asks an image by direct, in the open chat, with its question only if there is one", () => {
  assert.deepEqual(chatImageBody(IMAGE, "  ", null), { image: IMAGE, strategy: "direct" });
  assert.deepEqual(chatImageBody(IMAGE, " ¿qué materia? ", "c1"), { image: IMAGE, question: "¿qué materia?", strategy: "direct", chat: "c1" });
});

test("an attachment is shown from its own base64", () => {
  assert.equal(dataUrl(IMAGE), "data:image/jpeg;base64,aG9sYQ==");
  assert.equal(dataUrl({ content: "eA==" }), "data:application/octet-stream;base64,eA==");
});

test("a chat question asks for pictures when it requests them, not when it only talks about them", () => {
  for (const asked of [
    "muestrame una imagen que tenga que ver con algebra lineal",
    "¿Hay imágenes de bioquímica?",
    "quiero ver diagramas sobre termodinámica",
    "dame una foto del corazón por favor",
    "Imágenes de cardiología",
  ]) {
    assert.equal(wantsImages(asked), true, asked);
  }
  for (const asked of [
    "¿Qué dice el PIAA sobre procesamiento de imágenes?",
    "¿hay algún tema de procesamiento de imágenes en el PIAA?",
    "muéstrame los objetivos de álgebra lineal",
    "¿Qué es un diagrama de Bode?",
    "",
  ]) {
    assert.equal(wantsImages(asked), false, asked);
  }
});

test("what a request for pictures wants to see, without the request; the whole text if nothing is left", () => {
  assert.equal(imageTopic("muestrame una imagen que tenga que ver con algebra lineal"), "algebra lineal");
  assert.equal(imageTopic("¿Hay imágenes de bioquímica?"), "bioquímica");
  assert.equal(imageTopic("dame una foto del corazón por favor"), "corazón");
  assert.equal(imageTopic("Por favor, enséñame alguna ilustración relacionada con la evolución."), "la evolución");
  assert.equal(imageTopic(" muéstrame una imagen "), "muéstrame una imagen");
});
