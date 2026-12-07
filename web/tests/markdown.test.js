import { test } from "node:test";
import assert from "node:assert/strict";
import { parseInline, parseMarkdown } from "../src/markdown.js";

test("plain text is one paragraph, its lines joined", () => {
  assert.deepEqual(parseMarkdown("Se evalúa con\ndos parciales [1]."), [{ type: "paragraph", text: "Se evalúa con dos parciales [1]." }]);
});

test("empty or missing text has no blocks", () => {
  assert.deepEqual(parseMarkdown(""), []);
  assert.deepEqual(parseMarkdown(undefined), []);
});

test("headings keep their level and drop closing marks", () => {
  assert.deepEqual(parseMarkdown("# Cálculo I\n## Evaluación ##\n### Detalle"), [
    { type: "heading", level: 1, text: "Cálculo I" },
    { type: "heading", level: 2, text: "Evaluación" },
    { type: "heading", level: 3, text: "Detalle" },
  ]);
});

test("a hash without a space is text, not a heading", () => {
  assert.deepEqual(parseMarkdown("#hashtag"), [{ type: "paragraph", text: "#hashtag" }]);
});

test("paragraphs are split by blank lines and cut by a heading", () => {
  assert.deepEqual(parseMarkdown("uno\n\ndos\n## Tres"), [
    { type: "paragraph", text: "uno" },
    { type: "paragraph", text: "dos" },
    { type: "heading", level: 2, text: "Tres" },
  ]);
});

test("a bullet list with its items", () => {
  assert.deepEqual(parseMarkdown("- Parcial 1 [1]\n- Parcial 2\n* Taller"), [
    {
      type: "list",
      ordered: false,
      items: [
        { text: "Parcial 1 [1]", blocks: [] },
        { text: "Parcial 2", blocks: [] },
        { text: "Taller", blocks: [] },
      ],
    },
  ]);
});

test("a numbered list keeps where it starts, even with blank lines between items", () => {
  const [list] = parseMarkdown("3. tres\n\n4. cuatro");
  assert.equal(list.ordered, true);
  assert.equal(list.start, 3);
  assert.deepEqual(
    list.items.map((i) => i.text),
    ["tres", "cuatro"],
  );
});

test("an indented list goes inside its item", () => {
  const [list] = parseMarkdown("1. Unidad 1\n   - Límites\n   - Derivadas\n2. Unidad 2");
  assert.equal(list.items.length, 2);
  assert.deepEqual(list.items[0].blocks, [
    {
      type: "list",
      ordered: false,
      items: [
        { text: "Límites", blocks: [] },
        { text: "Derivadas", blocks: [] },
      ],
    },
  ]);
  assert.deepEqual(list.items[1], { text: "Unidad 2", blocks: [] });
});

test("a line right after an item continues its text", () => {
  const [list] = parseMarkdown("- primera parte\nque sigue");
  assert.deepEqual(list.items, [{ text: "primera parte que sigue", blocks: [] }]);
});

test("a list ends at a blank line followed by text", () => {
  assert.deepEqual(
    parseMarkdown("- a\n\nFin.").map((b) => b.type),
    ["list", "paragraph"],
  );
});

test("a bullet list and a numbered list are two lists", () => {
  assert.deepEqual(
    parseMarkdown("- a\n1. b").map((b) => b.ordered),
    [false, true],
  );
});

test("code fences keep their text as is", () => {
  assert.deepEqual(parseMarkdown("```\n# no es título\n- ni lista\n```\ndespués"), [
    { type: "code", text: "# no es título\n- ni lista" },
    { type: "paragraph", text: "después" },
  ]);
});

test("quotes are parsed inside and rules are rules", () => {
  assert.deepEqual(parseMarkdown("> ⚠️ **Ojo**\n> sigue\n\n---"), [
    { type: "quote", blocks: [{ type: "paragraph", text: "⚠️ **Ojo** sigue" }] },
    { type: "rule" },
  ]);
});

test("inline: bold, italics and code; the rest is text", () => {
  assert.deepEqual(parseInline("Se evalúa **con dos** parciales *y* `un taller` [1]."), [
    { type: "text", text: "Se evalúa " },
    { type: "strong", children: [{ type: "text", text: "con dos" }] },
    { type: "text", text: " parciales " },
    { type: "em", children: [{ type: "text", text: "y" }] },
    { type: "text", text: " " },
    { type: "code", text: "un taller" },
    { type: "text", text: " [1]." },
  ]);
});

test("inline: italics inside bold", () => {
  assert.deepEqual(parseInline("**muy *importante* hoy**"), [
    {
      type: "strong",
      children: [{ type: "text", text: "muy " }, { type: "em", children: [{ type: "text", text: "importante" }] }, { type: "text", text: " hoy" }],
    },
  ]);
});

test("inline: a lone asterisk, snake_case and 2 * 3 stay text", () => {
  for (const text of ["2 * 3 = 6", "nota_final y nota_parcial", "* suelto"]) {
    assert.deepEqual(parseInline(text), [{ type: "text", text }]);
  }
});
