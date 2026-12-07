# Revisión de UX/UI del front (feature 067)

Revisión de `web/` con las **10 heurísticas de usabilidad de Jakob Nielsen**: qué incumplíamos, qué se arregló en la
067 y qué queda pendiente. Capturas hechas con Chromium a 1300×900 (computador) y 390×844 (celular).

| # | Heurística | Qué incumplíamos | Qué se hizo (067) | Pendiente |
|---|---|---|---|---|
| 1 | Visibilidad del estado del sistema | La espera decía «Buscando y respondiendo…» y nada más: un LLM local tarda 10–60 s y no se sabía si seguía vivo. La pestaña activa solo cambiaba de fondo. | Puntos animados y un reloj en la espera; `aria-current` y color en la pestaña activa; chat activo marcado con una barra. | Respuesta en streaming (Ollama lo permite; `llm` aún no). |
| 2 | Relación con el mundo real | Palabras técnicas a la vista: «k», «embeddings», «sha256» en el chat. | El chat habla de «documento», «PIA», «Traer documento». | En «Comparar», explicar «k» y «Embeddings» con una ayuda corta. |
| 3 | Control y libertad | La lista de chats siempre ocupaba 280 px; tras un error había que reescribir la pregunta. | La lista se abre y se cierra (☰, Alt+C; recuerda la elección); «Volver a intentar» devuelve la pregunta y sus adjuntos al campo. | Cancelar una pregunta en curso. |
| 4 | Consistencia y estándares | Sin foco visible al usar el teclado; botones sin estado al pasar el mouse. | Anillo de foco en todo; hover uniforme en botones, enlaces y chats. | Unificar tamaños de títulos entre pantallas. |
| 5 | Prevención de errores | Borrar un chat estaba siempre a la vista, al lado de cada título. | La papelera aparece al pasar el mouse (y siempre en el celular), con confirmación. | — |
| 6 | Reconocer antes que recordar | Una conversación vacía no decía qué se podía pedir. | Cuatro preguntas de ejemplo que se ponen en el campo con un clic. | Ejemplos según lo que más se pregunta. |
| 7 | Flexibilidad y eficiencia | Solo Enter para enviar. | Alt+C abre/cierra los chats; Esc cierra el panel en el celular; el check «Traer documento» se recuerda. | Atajo para chat nuevo. |
| 8 | Diseño estético y minimalista | El campo y los controles sueltos sobre la línea del borde; todo con el mismo peso visual. | El compositor es una tarjeta con sombra; burbujas con sombra suave y esquina de «cola»; los bloques de documentos con un fondo propio. | Una sola fuente de iconos en vez de emojis. |
| 9 | Ayudar a reconocer y recuperarse de errores | Un error mostraba el texto y nada más. | Además del motivo (066), un botón «Volver a intentar». | — |
| 10 | Ayuda y documentación | No había ayuda dentro de la app. | Textos de ayuda en el check, en ☰ y en «Adjuntar» (`title`); la pantalla vacía explica qué hace el chat. | Una guía corta de «cómo preguntar». |

## Celular (≤ 760 px)

- La lista de chats es un panel que entra desde la izquierda, con fondo oscuro detrás (toque fuera o Esc lo cierra);
  al abrir un chat se cierra solo. Empieza cerrada.
- Las pestañas se desplazan de lado; el título y el estado del servidor quedan arriba.
- Campos con letra de 16 px (el iPhone no hace zoom al escribir) y botones de al menos 44 px de alto.
- Burbujas al 88 % del ancho, la vista previa de documentos a 70 % de la altura y el visor grande a pantalla completa.
- En «Comparar», el historial no pasa de un cuarto de la pantalla.
- `100dvh`: la barra del navegador del celular no tapa el compositor.

## Otros cambios de la 067 en el front

- **Check «Traer documento»** en el chat (`src/chat-ui.js`, `documentsShown`): encendido, cada respuesta trae su
  documento para verlo; apagado, solo el texto del LLM. Una pregunta directa («dame el pia de…») trae el documento
  siempre; los parecidos a un adjunto y las listas también, porque son la respuesta.
- **«Carga de documentos» oculta** por ahora: se quitaron su pestaña y su pantalla (`index.html`, `main.js`); `upload.js`
  sigue en el repositorio.

## Comparador igual al chat (067)

- Cada panel responde con las mismas reglas del chat (066): una pregunta directa muestra el documento; los parecidos a
  un adjunto y las listas salen igual. `PanelAnswer.view` lleva lo que mostró (`documents`, `similar`, `listing`),
  también en una comparación guardada (`vista` de su `CONSULTA`).
- La web dibuja cada panel con `answerBody` y la misma vista previa (`officialPane`), con el check «Traer documento».
- Respuesta: citas `[n]` como etiquetas, fuentes como tarjetas numeradas, modelo y tiempos como etiquetas, «Copiar»;
  paneles con cabecera y la misma espera (puntos y reloj). En el celular los paneles se pasan de lado.
