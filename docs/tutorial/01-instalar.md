# 1. Instalar

[Tutorial](README.md) · Siguiente: [Configurar tu nicho](02-configurar.md)

## Lo que necesitas

- **Python 3.11 o más nuevo.** Compruébalo con `python --version`.
- **ffmpeg**, para lo repetitivo de la edición: cortar silencios, dejar el volumen parejo, sacar Shorts y quemar subtítulos. Cómo instalarlo está abajo.
- **Git**, para descargar el repositorio.

## Instalar

```bash
git clone https://github.com/raxinlab/rax-content-system.git
cd rax-content-system
pip install .
cd ..
```

`pip install .` instala el comando `raxcs`. Si prefieres no instalar nada, `python -m raxcs` funciona igual desde la carpeta del repositorio.

Opcionales, todos gratis:

```bash
pip install ".[transcribe]"     # faster-whisper, para transcribir (capítulo 7)
pip install ".[embeddings]"     # sentence-transformers, relevancia por significado (capítulo 3)
pip install ".[traducir]"       # Argos Translate, traducción automática sin internet (capítulo 5)
pip install ".[pdf]"            # pypdf, para leer PDF en tu biblioteca de hechos (capítulo 20)
```

Para un borrador de guion con un modelo local, instala [Ollama](https://ollama.com) y descarga un modelo: `ollama pull llama3.1:8b` (capítulo 6).

## Actualizar a una versión nueva

`pip install .` copia el código dentro de Python. Por eso un `git pull` solo pone al día la carpeta: el comando `raxcs` sigue en la versión de antes hasta que vuelvas a correr `pip install .`. `raxcs actualizar` hace los dos pasos en orden:

```bash
raxcs actualizar --revisar          # compara tu versión con la de GitHub y muestra lo nuevo; no cambia nada
raxcs actualizar                    # git pull --ff-only, pip install . y raxcs doctor
raxcs actualizar --completar-config # además agrega a tu config.toml las secciones nuevas, con una copia antes
```

Busca el clon en la carpeta donde estás, en la carpeta donde corriste `pip install .` y en la de tu `config.toml`; si no lo encuentra, dilo con `--carpeta`. Se detiene sin cambiar nada si modificaste archivos del repositorio o si tu copia y GitHub tomaron caminos distintos. Tu `config.toml`, `data/`, `output/`, `projects/` y `privado/` están fuera de git: el `pull` nunca los toca, y el comando nunca cambia un valor que escribiste.

En Windows, si pip no puede reemplazar `raxcs.exe` porque está en uso, corre `python -m raxcs actualizar` desde la carpeta del clon.

## Instalar ffmpeg

ffmpeg es gratis y de código abierto. raxcs lo llama por ti; no tienes que aprender sus comandos.

**En Windows**, abre PowerShell y corre:

```powershell
winget install --id Gyan.FFmpeg -e
```

Luego cierra esa ventana y abre una nueva, porque el PATH solo cambia en ventanas nuevas. Comprueba que quedó:

```powershell
ffmpeg -version
```

La primera línea debe empezar con `ffmpeg version`. Si dice que no reconoce el comando, ffmpeg no está en el PATH.

Si no tienes winget:

1. Descarga `ffmpeg-release-essentials.zip` de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/).
2. Descomprímelo en `C:\ffmpeg`, de modo que exista `C:\ffmpeg\bin\ffmpeg.exe`.
3. Agrega `C:\ffmpeg\bin` al PATH: busca "variables de entorno" en el menú Inicio, abre **Editar las variables de entorno del sistema**, pulsa **Variables de entorno**, elige `Path`, pulsa **Editar → Nuevo** y pega la ruta.
4. Abre una terminal nueva y corre `ffmpeg -version`.

Con Chocolatey también sirve: `choco install ffmpeg`.

**En macOS:** `brew install ffmpeg`. **En Linux:** el gestor de paquetes de tu distribución, por ejemplo `sudo apt install ffmpeg`.

`raxcs doctor` (abajo) te dice si lo encuentra y si trae los dos filtros que usa el sistema: `loudnorm` para el volumen y `subtitles` para quemar subtítulos. Las versiones de Gyan traen los dos.

## Crear tu carpeta de trabajo

Tu carpeta de trabajo guarda tu configuración, tus proyectos y tus métricas. Créala fuera del repositorio, al lado:

```bash
raxcs init mi-canal
cd mi-canal
```

```
Listo en /ruta/mi-canal:
  config.toml        edítalo con tu nicho, tus fuentes y tu meta
  projects/ejemplo/  un proyecto de video de ejemplo
Siguiente: `raxcs doctor` para revisar qué tienes instalado.
```

En este tutorial, todos los comandos se corren dentro de `mi-canal`. Los archivos de práctica están en `../rax-content-system/docs/tutorial/practica/`.

## Revisar la instalación

```bash
raxcs doctor
```

```
raxcs 0.13.0
  ✓ Python 3.13.18
  ✓ Configuración: /ruta/mi-canal/config.toml
  ✓ Base de datos: /ruta/mi-canal/data/raxcs.db
Opcional (solo para los comandos que lo usan):
  ✓ ffmpeg 6.1.1-3ubuntu5: cut, volumen, quemar, shorts --render
  ✓   filtro loudnorm: volumen
  ✓   filtro subtitles: quemar, shorts --quemar
  · faster-whisper: no instalado; lo usa transcribe
  · sentence-transformers: no instalado; lo usa use_embeddings = true
  · argostranslate: no instalado; lo usa la traducción automática de pares e investigar --idiomas
  · pypdf: no instalado; lo usa hechos importar con archivos PDF
  · Ollama: no responde en localhost:11434; lo usa brief --llm ollama
```

- **✓** está listo.
- **·** es opcional y no está: solo lo necesitan los comandos que se nombran.
- La versión de ffmpeg que veas será la tuya, no esta.
- **✗** es un problema. `doctor` termina con código 2 y dice qué corregir.

## Lo que se creó

```
mi-canal/
├── config.toml                  # tu configuración (capítulo 2)
├── projects/ejemplo/project.toml  # un video de ejemplo (capítulo 6)
├── data/raxcs.db                # base de datos local
└── output/                      # aquí salen ideas.md, topics.md y dashboard.html
```

Si guardas `mi-canal` en Git, no subas `config.toml`, `data/` ni `output/`: tienen tus métricas.

## Plataformas

```bash
raxcs platforms
```

```
- youtube: lista. Métricas desde la exportación CSV de YouTube Studio; paquete de subida para videos largos y Shorts, y render vertical de los Shorts. La API de YouTube Analytics está en la hoja de ruta.
- tiktok: pendiente. Mismos cortes verticales que los Shorts. Falta un archivo real de métricas para mapear sus columnas.
...
```

Hoy el tutorial cubre YouTube. Las demás plataformas se suman cuando haya una exportación real de sus métricas para leer.
