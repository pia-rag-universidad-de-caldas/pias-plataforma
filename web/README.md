# Front web (feature 052)

Chat con los PIAA (RAG con fuentes y adjuntos) y carga de documentos con su avance. HTML + CSS + JavaScript modular,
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
`progress.js`). `chat.js`, `upload.js`, `dom.js` y `main.js` arman el DOM con esas piezas y se prueban a mano.
