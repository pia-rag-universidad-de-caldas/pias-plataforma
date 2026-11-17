# Front web (feature 052)

Chat con los PIAA (RAG con fuentes y adjuntos), comparador de hasta 4 LLMs (061) y carga de documentos con su avance. HTML + CSS + JavaScript modular,
sin build ni dependencias; habla solo por HTTP con el servidor único. Ningún módulo de Python lo importa.

## Abrirlo

```bash
NEO4J_PASSWORD=... uv run prueba-chunking serve      # o la consola: uv run prueba-chunking
# → http://127.0.0.1:8000/  (redirige a /web/)
```

El servidor lo sirve en `/web/`, en el mismo origen que la API: no hace falta CORS y el avance en vivo usa
`/processes/ws`. Para verlo desde otra máquina, `serve --host 0.0.0.0 --allowed-host <nombre>` (cuando exista la 051,
con su token).

## Pantallas

- **Chat** (`#chat`): chats (`GET/DELETE /consultas/chats`), preguntar (`POST /consultas/ask`) con adjuntos (pdf, docx,
  doc, png, jpg, webp; hasta 4 y 20 MiB, en base64), cada respuesta con citas `[n]` enlazadas a sus fuentes (documento,
  PIAA, curso, páginas, puntaje, fragmento), los cursos que nombró la pregunta (057), lo que buscó cada adjunto, el
  modelo y los tiempos.
- **Comparar LLMs** (`#comparar`, 061): de 1 a 4 paneles (agregar, quitar, duplicar; etiqueta editable, «Panel N» por
  defecto), cada uno con su **modelo LLM** (los admitidos y descargados de `GET /llm/models`; se pueden repetir),
  temperatura y `k` opcionales, **dónde busca** («Oficial» o un experimento de chunking) y **con qué embeddings** (para
  oficial, los modelos con vectores oficiales, con dimensiones y documentos hechos; para un experimento, sus experimentos
  de embeddings), todo de `GET /consultas/targets` (060). Una pregunta (y adjuntos) va a todos con
  `POST /consultas/compare`; mientras, cada panel dice «Pensando…» con su reloj (sin timeout: 4 LLM locales en serie
  tardan minutos). Las respuestas se ven lado a lado (4 columnas en pantalla ancha, 2 en mediana, 1 en móvil) con citas
  y fuentes como en el chat, o el error de ese panel. Historial: `GET/DELETE /consultas/comparisons[/{id}]`. La última
  configuración de paneles se recuerda en el navegador (`localStorage`, `prueba-chunking.web.compare`). Un servidor sin
  la 060 (`/consultas/targets` 404) muestra un aviso y no deja comparar.
- **Carga de documentos** (`#carga`): código PIAA + archivos → `POST /ingesta/uploads`, resultado por archivo;
  «Procesar lo nuevo» → `POST /pipeline/runs {"template": "produccion", "scope": "new"}` y sus etapas
  (`GET /pipeline/runs/{id}`), los procesos del servidor en vivo y lo subido (`GET /ingesta/uploads`).
- Arriba: estado del servidor (`GET /health`) y «Ajustes».

## Configuración

`config.js`: `apiBase` (vacío = el mismo origen) y `token` (vacío = sin cabecera). «Ajustes» los cambia y los guarda
en este navegador. Con token, cada petición lleva `Authorization: Bearer <token>` (051).

Servirlo aparte (otro origen, p. ej. `python -m http.server` en `web/`) necesita CORS en el servidor, que hoy no tiene;
y `/processes/ws` rechaza otro origen, así que el avance cae a sondeo de `GET /processes`.

## Pruebas

```bash
cd web && node --test tests/*.test.js     # o: npm test (sin instalar nada)
```

Cubren el cliente HTTP (`src/api.js`, con un `fetch` falso) y la lógica pura (`format.js`, `files.js`, `settings.js`,
`progress.js`, `panels.js` —los paneles del comparador: límites 1–4, validar, el cuerpo de `/compare`, agrupar los
destinos, recordarlos—). `answer.js` (una respuesta con citas y fuentes, compartida por el chat y el comparador),
`chat.js`, `compare.js`, `upload.js`, `dom.js` y `main.js` arman el DOM con esas piezas y se prueban a mano.
