// Reglas puras de la pantalla de chat (067), sin DOM: qué se recuerda en el navegador (el check «Traer documento» y
// la lista de chats abierta o cerrada), qué documentos se muestran en una respuesta, las preguntas de ejemplo y el
// reloj de la espera.

export const DOCUMENTS_KEY = "prueba-chunking.web.chat.documents";
export const SIDEBAR_KEY = "prueba-chunking.web.chat.sidebar";
export const NARROW = 760; // px: por debajo, la lista de chats es un panel que se abre encima (celular)

/** Preguntas de ejemplo de una conversación vacía: muestran qué se puede pedir (reconocer antes que recordar). */
export const EXAMPLES = [
  "Dame el PIA de bases de datos relacionales",
  "¿Cómo se evalúa el curso de ética profesional?",
  "¿Qué bibliografía usa el PIA de estructuras de datos?",
  "Dame todos los documentos que solo tengan títulos y un par de renglones",
];

function read(storage, key) {
  try {
    return storage?.getItem(key) ?? null;
  } catch {
    return null; // almacenamiento bloqueado (ventana privada): vale lo de por defecto
  }
}

function write(storage, key, value) {
  try {
    storage?.setItem(key, value);
  } catch {
    // no se recuerda, pero sigue funcionando en esta pestaña
  }
}

/** Si las respuestas traen su documento para verlo: sí, salvo que la persona lo haya apagado. */
export function loadDocumentsChoice(storage) {
  return read(storage, DOCUMENTS_KEY) !== "no";
}

export function saveDocumentsChoice(storage, wanted) {
  write(storage, DOCUMENTS_KEY, wanted ? "si" : "no");
}

/** Si la lista de chats está abierta: lo último que eligió la persona; si nunca eligió, abierta salvo en celular. */
export function loadSidebar(storage, width) {
  const saved = read(storage, SIDEBAR_KEY);
  if (width < NARROW) return false; // en el celular siempre empieza cerrada: tapa la conversación
  return saved === null ? true : saved === "abierta";
}

export function saveSidebar(storage, open) {
  write(storage, SIDEBAR_KEY, open ? "abierta" : "cerrada");
}

/**
 * Qué documentos se ven en una respuesta. `wanted`: el check «Traer documento». Una pregunta directa («dame el pia
 * de…», que llega con sus documentos y sin fuentes) los trae siempre; los parecidos a un adjunto y las listas
 * también, porque son la respuesta. Con el check apagado, el resto queda en texto.
 */
export function documentsShown(turn, wanted) {
  const sources = turn.sources ?? [];
  const named = turn.documents?.length ?? 0;
  const direct = named > 0 && sources.length === 0;
  return {
    named: named > 0 && (wanted || direct),
    sources: wanted && !named && !(turn.similar?.length ?? 0) && !turn.listing && sources.length > 0,
  };
}

/** El reloj de la espera: "3 s", "1 min 05 s". */
export function elapsed(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  if (total < 60) return `${total} s`;
  return `${Math.floor(total / 60)} min ${String(total % 60).padStart(2, "0")} s`;
}
