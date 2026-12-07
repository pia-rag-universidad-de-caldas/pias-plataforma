// Markdown de las respuestas (066) en bloques y trozos: funciones puras, sin DOM. answer.js los dibuja con h(), sin
// innerHTML. Un subconjunto: títulos, párrafos, listas (anidadas), código, citas en bloque, separadores y, dentro del
// texto, **negrita**, *cursiva* y `código`. Lo que no entiende queda como texto.

const FENCE = /^\s*(```|~~~)/;
const HEADING = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const QUOTE = /^\s{0,3}>\s?(.*)$/;
const ITEM = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;

function indent(line) {
  return line.match(/^\s*/)[0].replace(/\t/g, "    ").length;
}

function blank(line) {
  return !line.trim();
}

/** Lo que empieza un bloque distinto de un párrafo (corta el párrafo en curso). */
function opensBlock(line) {
  return FENCE.test(line) || HEADING.test(line) || RULE.test(line) || QUOTE.test(line) || ITEM.test(line);
}

function readCode(lines, start) {
  const fence = lines[start].trim().slice(0, 3);
  const body = [];
  let i = start + 1;
  while (i < lines.length && !lines[i].trim().startsWith(fence)) body.push(lines[i++]);
  return { block: { type: "code", text: body.join("\n") }, next: i + 1 };
}

function readQuote(lines, start) {
  const body = [];
  let i = start;
  while (i < lines.length && QUOTE.test(lines[i])) body.push(lines[i++].match(QUOTE)[1]);
  return { block: { type: "quote", blocks: parseMarkdown(body.join("\n")) }, next: i };
}

/**
 * Una lista desde `start`: sus ítems con el mismo sangrado y tipo (con o sin número). Lo que sigue a un ítem con más
 * sangría (otra lista, otro párrafo) es su contenido; una línea sin sangría justo después continúa su texto.
 */
function readList(lines, start) {
  const [, lead, marker] = lines[start].match(ITEM);
  const base = lead.length;
  const ordered = /\d/.test(marker);
  const items = [];
  let i = start;
  while (i < lines.length) {
    const found = lines[i].match(ITEM);
    if (!found || found[1].length !== base || /\d/.test(found[2]) !== ordered) break;
    const text = [found[3]];
    const inner = [];
    i++;
    while (i < lines.length) {
      const line = lines[i];
      if (blank(line)) {
        const next = lines.slice(i + 1).find((l) => !blank(l));
        if (next === undefined || indent(next) <= base) break; // la lista (o el ítem) terminó
        inner.push("");
        i++;
      } else if (indent(line) > base) {
        inner.push(line);
        i++;
      } else if (!inner.length && !opensBlock(line)) {
        text.push(line.trim()); // continuación perezosa del texto del ítem
        i++;
      } else break;
    }
    const cut = Math.min(...inner.filter((l) => !blank(l)).map(indent));
    items.push({ text: text.join(" "), blocks: inner.length ? parseMarkdown(inner.map((l) => l.slice(cut)).join("\n")) : [] });
    while (i < lines.length && blank(lines[i])) {
      const next = lines.slice(i).find((l) => !blank(l));
      const sibling = next?.match(ITEM);
      if (!sibling || sibling[1].length !== base || /\d/.test(sibling[2]) !== ordered) break;
      i++; // una línea en blanco entre ítems de la misma lista
    }
  }
  const block = { type: "list", ordered, items };
  if (ordered) block.start = Number.parseInt(marker, 10);
  return { block, next: i };
}

/**
 * El texto en bloques: {type: "heading", level, text}, {type: "paragraph", text}, {type: "list", ordered, start?,
 * items: [{text, blocks}]}, {type: "code", text}, {type: "quote", blocks} y {type: "rule"}.
 */
export function parseMarkdown(text) {
  const lines = String(text ?? "").replace(/\r\n?/g, "\n").split("\n");
  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (blank(line)) {
      i++;
      continue;
    }
    let read;
    if (FENCE.test(line)) read = readCode(lines, i);
    else if (HEADING.test(line)) {
      const [, marks, title] = line.match(HEADING);
      read = { block: { type: "heading", level: marks.length, text: title }, next: i + 1 };
    } else if (RULE.test(line)) read = { block: { type: "rule" }, next: i + 1 };
    else if (QUOTE.test(line)) read = readQuote(lines, i);
    else if (ITEM.test(line)) read = readList(lines, i);
    else {
      const body = [line.trim()];
      let j = i + 1;
      while (j < lines.length && !blank(lines[j]) && !opensBlock(lines[j])) body.push(lines[j++].trim());
      read = { block: { type: "paragraph", text: body.join(" ") }, next: j };
    }
    blocks.push(read.block);
    i = read.next;
  }
  return blocks;
}

const INLINE = /`([^`]+)`|\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__|\*(?=[^\s*])(.+?)(?<=[^\s*])\*/g;

/** El texto de un bloque en trozos: {type: "text", text}, {type: "code", text} y {type: "strong" | "em", children}. */
export function parseInline(text) {
  const source = String(text ?? "");
  const parts = [];
  let last = 0;
  for (const match of source.matchAll(INLINE)) {
    if (match.index > last) parts.push({ type: "text", text: source.slice(last, match.index) });
    const [, code, strong, underlined, em] = match;
    if (code !== undefined) parts.push({ type: "code", text: code });
    else if (em !== undefined) parts.push({ type: "em", children: parseInline(em) });
    else parts.push({ type: "strong", children: parseInline(strong ?? underlined) });
    last = match.index + match[0].length;
  }
  if (last < source.length) parts.push({ type: "text", text: source.slice(last) });
  return parts;
}
