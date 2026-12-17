# 1. Instalar

[Tutorial](README.md) · Siguiente: [Configurar tu nicho](02-configurar.md)

## Lo que necesitas

- **Python 3.11 o más nuevo.** Compruébalo con `python --version`.
- **ffmpeg**, para cortar silencios y sacar Shorts. En Windows: `winget install ffmpeg`. En macOS: `brew install ffmpeg`. En Linux: el gestor de paquetes de tu distribución.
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
pip install ".[transcribe]"     # faster-whisper, para transcribir (capítulo 6)
pip install ".[embeddings]"     # sentence-transformers, relevancia por significado (capítulo 3)
```

Para un borrador de guion con un modelo local, instala [Ollama](https://ollama.com) y descarga un modelo: `ollama pull llama3.1:8b` (capítulo 5).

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
raxcs 0.3.0
  ✓ Python 3.13.18
  ✓ Configuración: /ruta/mi-canal/config.toml
  ✓ Base de datos: /ruta/mi-canal/data/raxcs.db
Opcional (solo para los comandos que lo usan):
  ✓ ffmpeg: cut, shorts --render, pruebas de audio
  · faster-whisper: no instalado; lo usa transcribe
  · sentence-transformers: no instalado; lo usa use_embeddings = true
  · Ollama: no responde en localhost:11434; lo usa brief --llm ollama
```

- **✓** está listo.
- **·** es opcional y no está: solo lo necesitan los comandos que se nombran.
- **✗** es un problema. `doctor` termina con código 2 y dice qué corregir.

## Lo que se creó

```
mi-canal/
├── config.toml                  # tu configuración (capítulo 2)
├── projects/ejemplo/project.toml  # un video de ejemplo (capítulo 5)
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
