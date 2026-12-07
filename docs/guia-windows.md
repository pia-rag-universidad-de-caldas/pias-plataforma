# Guía: ejecutar el proyecto en Windows desde cero

Al terminar esta guía tendrás el proyecto corriendo en tu computador: la consola, la API en
`http://127.0.0.1:8000`, Neo4j con los PIAA ya procesados y Ollama respondiendo preguntas.

**Todo corre dentro de Ubuntu (WSL), no en Windows.** Docling, el parser de los PDF, puede quedar bloqueado en Windows
por el Control de aplicaciones, y el proyecto da por hecho un Docker de Linux. Desde Windows solo usarás el navegador
y el Explorador de archivos.

## Antes de empezar

| Qué | Cuánto |
|---|---|
| Windows 10 (22H2) u 11, 64 bits | — |
| RAM | 16 GB recomendado (con 8 GB funciona, pero el LLM va lento) |
| Disco libre | unos **40 GB** (dependencias 6 GB, modelos ~10 GB, imágenes de Docker ~10 GB, datos ~4 GB) |
| GPU NVIDIA | opcional: acelera las respuestas del LLM |
| Internet | solo la primera vez: se descargan ~25 GB |
| Lo que te pasa el equipo | el respaldo de Neo4j `neo4j-data.tgz` (2 GB), para no procesar los PIAA desde cero |

Resumen de pasos (la primera vez toma más o menos una hora, casi toda de descargas):

1. Instalar WSL y Ubuntu.
2. Instalar Docker dentro de Ubuntu.
3. Preparar la GPU (o decir que no hay).
4. Instalar uv y clonar el repositorio.
5. Instalar las dependencias.
6. Cargar los datos.
7. Levantar la consola.
8. Probar preguntas e imágenes.

---

## 1. Instalar WSL y Ubuntu

1. Abre **PowerShell como administrador** (clic derecho en Inicio ▸ *Terminal (Administrador)*) y ejecuta:

   ```powershell
   wsl --install -d Ubuntu
   ```

2. Reinicia el computador si te lo pide.
3. Abre **Ubuntu** desde el menú Inicio. La primera vez te pide crear un usuario y una contraseña.
   **Anota la contraseña**: la vas a necesitar para `sudo`. Mientras la escribes no se ve nada; es normal.

**Comprueba** en PowerShell que Ubuntu está en la versión 2:

```powershell
wsl -l -v        # Ubuntu ... 2
```

> **¿Olvidaste la contraseña de Ubuntu?** En PowerShell: `wsl -d Ubuntu -u root passwd TU_USUARIO_DE_UBUNTU`.

**Desde aquí, todos los comandos van en la terminal de Ubuntu**, no en PowerShell. Para abrirla tienes tres caminos:
el menú Inicio ▸ *Ubuntu*, escribir `wsl` en PowerShell, o en VS Code la flecha junto al **+** de la terminal ▸
*Ubuntu (WSL)*.

## 2. Instalar Docker dentro de Ubuntu

> **Si ya tienes Docker Desktop** (por ejemplo, de otras materias), puedes dejarlo instalado, pero haz esto antes:
> en Docker Desktop ▸ *Settings* ▸ *Resources* ▸ *WSL integration*, **desactiva Ubuntu** y aplica. Este proyecto debe
> usar **un solo Docker**, el de Ubuntu. Con dos Docker quedan dos Neo4j distintos, y el que usa la consola puede
> estar vacío. Tampoco corras en Docker Desktop contenedores de Neo4j u Ollama mientras usas el proyecto: se pelean
> los puertos.

En la terminal de Ubuntu:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

Si el instalador avisa que detectó WSL y recomienda Docker Desktop, espera: a los 20 segundos sigue solo.

Después **cierra Ubuntu**. En PowerShell ejecuta `wsl --shutdown` y vuelve a abrir Ubuntu, para que tu usuario
quede en el grupo `docker`.

**Comprueba:**

```bash
docker run --rm hello-world      # "Hello from Docker!"
docker compose version
```

## 3. La GPU para Ollama

Ollama corre los modelos de lenguaje en Docker. **Este paso es obligatorio aunque no tengas GPU.** El proyecto, por
defecto, usa una GPU AMD (ROCm), que no funciona en WSL. Si no dices otra cosa, Ollama nunca arranca y la consola
muestra «ollama no responde».

Para saber qué GPU tienes, abre el Administrador de tareas ▸ *Rendimiento* ▸ *GPU*.

### Si tienes NVIDIA

1. Actualiza el driver de NVIDIA **en Windows**, el normal de su página o de GeForce Experience. No instales drivers
   dentro de Ubuntu. Comprueba en Ubuntu que se ve tu GPU:

   ```bash
   nvidia-smi
   ```

2. Instala el NVIDIA Container Toolkit, para que Docker pueda usar la GPU:

   ```bash
   curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
   curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
     sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
     sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
   sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
   sudo nvidia-ctk runtime configure --runtime=docker
   sudo systemctl restart docker
   ```

3. **Comprueba** que Docker ve la GPU. Tiene que salir una tabla con el nombre de tu tarjeta:

   ```bash
   docker run --rm --gpus all ubuntu nvidia-smi
   ```

4. Guarda la elección:

   ```bash
   echo 'export OLLAMA_GPU=nvidia' >> ~/.bashrc
   ```

### Si tienes Intel, AMD o ninguna

```bash
echo 'export OLLAMA_GPU=cpu' >> ~/.bashrc
```

Las respuestas tardan más, pero todo funciona.

## 4. Instalar uv y clonar el repositorio

[uv](https://docs.astral.sh/uv/) instala Python 3.12 y las dependencias del proyecto:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env
```

Clona el proyecto **en tu carpeta de Ubuntu**, no en `C:`. Desde Ubuntu, los archivos de `C:` (`/mnt/c/...`) son
mucho más lentos.

```bash
cd ~
git clone https://github.com/pia-rag-universidad-de-caldas/pias-plataforma.git
cd pias-plataforma
git switch prueba        # la rama con las consultas con imágenes (mientras no esté en main)
```

Si el repositorio te pide usuario y contraseña, la «contraseña» es un *token* de GitHub (*Settings* ▸ *Developer
settings* ▸ *Personal access tokens*), no tu clave.

Para ver la carpeta del proyecto desde Windows, ejecuta `explorer.exe .` dentro de ella. Se abre en el Explorador, en
`\\wsl.localhost\Ubuntu\home\TU_USUARIO\pias-plataforma`. Con VS Code instalado en Windows, `code .` abre el proyecto
conectado a Ubuntu.

Guarda la clave de Neo4j del proyecto (es local, solo para tu máquina):

```bash
echo 'export NEO4J_PASSWORD=prueba-chunking' >> ~/.bashrc
source ~/.bashrc
```

## 5. Instalar las dependencias

Desde la carpeta del proyecto:

```bash
uv sync --extra data --extra parse --extra chunk --extra embed --extra images
```

Baja unos 6 GB (Docling, PyTorch, transformers...) y tarda varios minutos.

> **Siempre con todos los `--extra`.** Un `uv sync` sin alguno lo **desinstala**, y su módulo deja de funcionar. Esto
> incluye cuando un `git pull` cambia `pyproject.toml`: repite exactamente este comando.

## 6. Cargar los datos

Elige **una** opción.

### Opción A (recomendada): restaurar el respaldo del equipo

Tarda unos minutos, y trae los PIAA ya parseados, fragmentados y con sus vectores: 1.028 documentos y 18.483
fragmentos. Hazlo **antes de abrir la consola por primera vez**, o con la consola cerrada.

1. Descarga `neo4j-data.tgz` del enlace que comparta el equipo y déjalo en tu carpeta **Descargas** de Windows.
2. En Ubuntu, cambia `TU_USUARIO_DE_WINDOWS` por el nombre de tu carpeta en `C:\Users\` y ejecuta:

   ```bash
   docker volume create prueba-chunking-neo4j-data
   docker run --rm -v prueba-chunking-neo4j-data:/data \
     -v "/mnt/c/Users/TU_USUARIO_DE_WINDOWS/Downloads":/backup:ro \
     --entrypoint sh neo4j:2026.07.1 \
     -c 'find /data -mindepth 1 -delete && tar xzpf /backup/neo4j-data.tgz -C /data && du -sh /data'
   ```

   Al final debe imprimir `3.6G /data`.

El comando **reemplaza** lo que tuviera tu Neo4j del proyecto. El respaldo ya trae la clave `prueba-chunking`.

Al abrir la consola, Docker Compose puede avisar que el volumen `prueba-chunking-neo4j-data` «no fue creado por
Docker Compose». Es normal: lo usa igual.

### Opción B: procesar los documentos desde cero

Usa esta opción solo si no tienes el respaldo. Puede tardar **horas**.

1. Pide al equipo la carpeta de documentos originales. No está en git.
2. Cópiala en `data/base/` del proyecto, con esta estructura:
   `data/base/<año>/<mes>/<semana>/<código>/<archivo>`.
3. Opcional, para parsear los `.doc` viejos, instala LibreOffice:
   `sudo apt install -y libreoffice-writer-nogui`.
4. Después del paso 7, en la consola: **pipeline ▸ corridas**, con la plantilla `produccion`. Ingiere, parsea,
   fragmenta y calcula los vectores de todo.

## 7. Levantar la consola

Desde la carpeta del proyecto:

```bash
uv run prueba-chunking
```

La primera vez hace varias cosas:

- Baja las imágenes de Neo4j y de Ollama y levanta sus contenedores con Docker Compose.
- Baja en segundo plano los modelos de lenguaje, unos 8 GB: `llama3.1:8b`, `qwen2.5vl:3b` y `qwen2.5:0.5b`. El
  avance se ve en el inicio.
- Arranca el servidor en `http://127.0.0.1:8000`.

**Deja esa terminal abierta** mientras uses el proyecto. Al salir (con «salir» o `Ctrl+C`) apaga el servidor, Neo4j y
Ollama.

**Comprueba:**

- En la línea de servicios de la consola, `neo4j`, `ollama`, `docling` y `vectores` aparecen activos.
- En el navegador de Windows, `http://127.0.0.1:8000/` abre el front web.
- En el navegador, `http://127.0.0.1:8000/health` devuelve el estado de cada módulo.

Para moverte por la consola: flechas y Enter para elegir, Esc para volver y F2 para enviar un formulario.

## 8. Probar

**Una pregunta.** En la consola, **consultas ▸ preguntar**. También puedes hacerla desde una **segunda** terminal de
Ubuntu, en la carpeta del proyecto:

```bash
uv run prueba-chunking ask "¿Qué evalúa el curso de bioquímica?"
```

**Imágenes.**

1. Pon imágenes en las carpetas de `data/imagenes/<MATERIA>/`. Pueden ser png, jpg, jpeg, webp, gif o bmp, de hasta
   8 MiB, directamente dentro de la carpeta de la materia.
2. En la consola, **imagenes ▸ corridas ▸ lanzar corrida**. Primero con `simulate` marcado, para ver qué haría;
   luego sin marcar.
3. Consulta:

   ```bash
   uv run prueba-chunking images "ciclo de Krebs"            # texto → imágenes
   uv run prueba-chunking images --image foto.jpg            # imagen → imágenes
   uv run prueba-chunking images --image foto.jpg --ask      # imagen → respuesta con fuentes
   ```

Todo lo de imágenes está explicado en [guia-imagenes.md](guia-imagenes.md).

---

## Uso diario

```bash
cd ~/pias-plataforma
git pull                       # si cambió pyproject.toml: repite el uv sync del paso 5
uv run prueba-chunking         # la consola (deja la terminal abierta)
```

## Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| «ollama no responde»; `docker ps -a` muestra `prueba-chunking-ollama-1` en `Created` | falta `OLLAMA_GPU`: el proyecto intenta usar una GPU AMD | paso 3; cierra y vuelve a abrir la consola |
| La consola espera a Docker o dice que no responde | el servicio de Docker está apagado | `sudo systemctl start docker` |
| Las preguntas no encuentran documentos, o `imagenes ▸ carpetas` muestra todo con `known: false` | Neo4j está vacío: falta el paso 6, o hay dos Docker (Docker Desktop y el de Ubuntu) | usa solo el de Ubuntu (paso 2) y repite la opción A del paso 6 con la consola cerrada |
| Neo4j rechaza la clave | el volumen se creó antes con otra clave | usa esa clave en `NEO4J_PASSWORD`, o repite la opción A del paso 6 |
| `permission denied ... docker.sock` | tu usuario no está en el grupo `docker` | `sudo usermod -aG docker $USER`, `wsl --shutdown` en PowerShell y vuelve a abrir Ubuntu |
| La consola dice «sin Docling», «sin torch»... | un `uv sync` sin todos los extras | repite el comando del paso 5 |
| La consola no arranca porque el puerto 8000 está ocupado | otro programa usa ese puerto | `uv run prueba-chunking --port 18000` |
| Las respuestas tardan mucho o falta memoria | `llama3.1:8b` sin GPU, o con poca RAM | en la consola, **llm ▸ configuración activa**: cambia el modelo a `qwen2.5:0.5b` |
| Todo va muy lento al leer archivos | el proyecto está en `C:` (`/mnt/c/...`) | clónalo en `~` (paso 4) |
