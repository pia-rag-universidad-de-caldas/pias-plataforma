// Cómo se muestra lo que responde el servidor: funciones puras, sin DOM.

const NUMBER = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 });

/** [3, 4, 5, 8] → "3–5, 8". */
export function pageRanges(pages) {
  const sorted = [...new Set(pages ?? [])].filter(Number.isInteger).sort((a, b) => a - b);
  const parts = [];
  for (let i = 0; i < sorted.length; i++) {
    const start = sorted[i];
    while (i + 1 < sorted.length && sorted[i + 1] === sorted[i] + 1) i++;
    parts.push(start === sorted[i] ? `${start}` : `${start}–${sorted[i]}`);
  }
  return parts.join(", ");
}

/** 0.8234 → "82 %". */
export function scorePercent(score) {
  return `${Math.round((Number(score) || 0) * 100)} %`;
}

/** 1.234 → "1,2 s". */
export function seconds(value) {
  return `${NUMBER.format(Number(value) || 0)} s`;
}

/** 1536 → "1,5 KB". */
export function bytes(value) {
  const units = ["B", "KB", "MB", "GB"];
  let size = Number(value) || 0;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit++;
  }
  return `${NUMBER.format(size)} ${units[unit]}`;
}

/** El último tramo de una ruta: "2024/05_Mayo/Semana_02/023560/plan.pdf" → "plan.pdf". */
export function fileName(path) {
  if (!path) return "";
  const parts = String(path).split(/[\\/]/);
  return parts[parts.length - 1];
}

/** El nombre de un archivo del corpus sin carpetas ni la fecha de subida delante ("2025-01-24-07.58.25.000000_"). */
export function plainFileName(path) {
  return fileName(path).replace(/^\d{4}-\d{2}-\d{2}-[\d.]+_/, "");
}

/**
 * El texto de una respuesta en trozos: {text} y {cite: n} por cada "[n]" (también "[2][3]" y "[2, 3]") con n entre 1
 * y `count` (las fuentes que hay). Un número fuera de rango queda como texto.
 */
export function citationParts(answer, count) {
  const parts = [];
  const pattern = /\[(\d+(?:\s*,\s*\d+)*)\]/g;
  let last = 0;
  for (const match of String(answer ?? "").matchAll(pattern)) {
    const numbers = match[1].split(",").map((n) => Number(n.trim()));
    if (!numbers.every((n) => n >= 1 && n <= count)) continue;
    if (match.index > last) parts.push({ text: answer.slice(last, match.index) });
    for (const n of numbers) parts.push({ cite: n });
    last = match.index + match[0].length;
  }
  if (last < String(answer ?? "").length) parts.push({ text: String(answer).slice(last) });
  return parts;
}

/** El título de una fuente: el archivo, o el comienzo de su sha256 si no se sabe. */
export function sourceTitle(source) {
  return fileName(source.origin) || (source.sha256 ? `documento ${source.sha256.slice(0, 12)}…` : source.id);
}

/** Los datos de una fuente en una línea: "PIAA 023560 · Cálculo I · págs. 3–5 · 82 %". */
export function sourceDetails(source) {
  const pages = pageRanges(source.pages);
  return [
    source.code ? `PIAA ${source.code}` : "",
    source.activity ?? "",
    pages ? `pág${source.pages.length > 1 ? "s" : ""}. ${pages}` : "",
    source.score === undefined ? "" : scorePercent(source.score),
  ]
    .filter(Boolean)
    .join(" · ");
}

/** Un curso que nombró la pregunta (057): "Cálculo I (0100105)". */
export function courseLabel(course) {
  const name = course.name || fileName(course.origin) || course.sha256?.slice(0, 12) || "";
  return course.activity_code ? `${name} (${course.activity_code})` : name;
}

/** Los cursos sin repetir: un curso puede tener varios documentos. */
export function uniqueCourses(courses) {
  const seen = new Set();
  const out = [];
  for (const course of courses ?? []) {
    const label = courseLabel(course);
    if (seen.has(label)) continue;
    seen.add(label);
    out.push(label);
  }
  return out;
}

/** Lo que buscó un adjunto: "informe.pdf: 12 trozos (leído en parte)". */
export function attachmentLine(use) {
  if (use.kind === "image") return `${use.name}: ${use.description ? `«${use.description}»` : "imagen descrita"}`;
  const pieces = `${use.pieces} trozo${use.pieces === 1 ? "" : "s"}`;
  return `${use.name}: ${pieces}${use.truncated ? " (leído en parte)" : ""}`;
}

export const UPLOAD_STATES = { guardado: "Guardado", ya_existe: "Ya estaba", rechazado: "Rechazado" };

const RUN_STATES = {
  queued: "En la fila",
  running: "En curso",
  waiting: "Esperando",
  done: "Terminada",
  finished: "Terminado",
  partial: "Parcial",
  failed: "Falló",
  cancelled: "Cancelada",
  interrupted: "Interrumpida",
};

export function stateLabel(state) {
  return RUN_STATES[state] ?? state ?? "";
}

/** Una fecha ISO en hora local legible; lo que no es fecha queda igual. */
export function dateTime(iso) {
  const when = new Date(iso);
  if (!iso || Number.isNaN(when.getTime())) return iso ?? "";
  return when.toLocaleString("es-CO", { dateStyle: "short", timeStyle: "short" });
}

/** El botón de las fuentes de una respuesta (066): "Ver todas las fuentes (3)" / "Ocultar fuentes (3)". */
export function sourcesLabel(count, open) {
  return open ? `Ocultar fuentes (${count})` : `Ver todas las fuentes (${count})`;
}

/**
 * Las opciones del selector «Modelo de IA» (066): GET /llm/models y GET /llm/config → {options: [nombres], selected}.
 * Los admitidos que Ollama tiene, el de la configuración por defecto primero; el activo, seleccionado (y en la lista
 * aunque no esté descargado: es el que usaría el servidor). Sin nada: `selected` vacío (el servidor decide).
 */
export function modelChoices(models, config) {
  const installed = (models?.admitted ?? []).filter((m) => m.installed);
  const names = [...installed].sort((a, b) => Number(Boolean(b.default)) - Number(Boolean(a.default))).map((m) => m.name);
  const active = config?.model || "";
  if (active && !names.includes(active)) names.unshift(active);
  return { options: names, selected: active || names[0] || "" };
}

const LLM_DOWN = /\bllm is not answering\b/i;

/**
 * El error de una consulta para la persona (066), distinto de «no hay información»: {title, detail}. Sin respuesta
 * del servidor (status 0), el servicio del modelo caído (503 de llm), otro servicio caído (503) o lo demás.
 */
export function failureText(error) {
  const detail = error?.message ?? String(error ?? "");
  if (error?.status === 0) {
    return { title: "🔌 No se pudo conectar con el servidor. Revisa tu conexión o que el servidor esté encendido e inténtalo de nuevo.", detail };
  }
  if (error?.status === 503 && LLM_DOWN.test(detail)) {
    return { title: "⚠️ El servicio del modelo de IA no respondió, así que no se generó una respuesta. Inténtalo de nuevo o elige otro modelo.", detail };
  }
  if (error?.status === 503) {
    return { title: "⚠️ Un servicio del servidor no respondió y la consulta no se pudo completar. Inténtalo de nuevo en un momento.", detail };
  }
  return { title: "⚠️ No se pudo procesar la consulta.", detail };
}
