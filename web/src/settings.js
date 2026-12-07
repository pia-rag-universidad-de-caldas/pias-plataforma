// Ajustes del front: los de config.js (066: sin diálogo ni lo guardado en el navegador, que ya no se podría editar).

const KEYS = ["apiBase", "token"];

/** Quita espacios y las barras del final: "http://h:8000/" → "http://h:8000". */
export function normalizeBase(url) {
  return String(url ?? "").trim().replace(/\/+$/, "");
}

function clean(values) {
  const out = {};
  for (const key of KEYS) {
    if (typeof values?.[key] === "string") out[key] = key === "apiBase" ? normalizeBase(values[key]) : values[key].trim();
  }
  return out;
}

/** Los ajustes vigentes: los de config.js, limpios. */
export function loadSettings(defaults) {
  return { apiBase: "", token: "", ...clean(defaults) };
}
