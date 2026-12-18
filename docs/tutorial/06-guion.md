# 6. Del tema al guion

[Tutorial](README.md) · Anterior: [Investigación y evergreen](05-investigacion.md) · Siguiente: [Grabar, transcribir y cortar silencios](07-grabar.md)

Cada video es un proyecto: una carpeta con un `project.toml` que describe qué vas a hacer. Con él, `raxcs brief` arma tu brief de grabación y un prompt para escribir el guion.

## Crear el proyecto

```bash
raxcs new busqueda-binaria --title "Búsqueda binaria: 20 pasos para un millón"
```

```
Proyecto en /ruta/mi-canal/projects/busqueda-binaria/project.toml. Es el ejemplo: reemplaza cada campo con tu video.
```

El proyecto nuevo es una copia del ejemplo, con tu título de trabajo. En los demás comandos lo nombras por su carpeta: `busqueda-binaria`.

## Llenar el project.toml

Los campos más importantes:

```toml
[video]
working_title = "Búsqueda binaria: 20 pasos para un millón"
kind = "evergreen"                 # evergreen | trend
target_minutes = 8
voice = "real"                     # real | clone_fixes | clone_main
promise = "Qué se lleva el espectador"
demo = "Qué se ve funcionando en pantalla"       # tu aporte propio
own_take = "Tu opinión o conclusión"             # tu aporte propio
hook = "Lo que dices en los primeros 30 segundos"
title_options = ["Título 1", "Título 2"]          # 100 caracteres o menos cada uno

[[sections]]
start = 0                          # segundo en que planeas empezar la sección
title = "Adivino tu número"
cues = ["número", "millón"]        # palabras que vas a decir al empezar esa sección
notes = "Qué cuentas aquí"
show = "Qué se ve en pantalla"
```

- **`demo` y `own_take`** son tu aporte propio. Sin ellos, `brief` te avisa y `publish` no da el paquete por bueno: YouTube no monetiza contenido repetitivo o sin perspectiva propia.
- **`cues`** son la clave de los capítulos: cuando el sistema oye esas palabras en tu grabación, sabe dónde empieza la sección (capítulo 8).
- **`[[sources]]`**: cada fuente que citas, con `label` y `url`. Salen en la descripción.

La referencia completa de campos está en la sección 13 del [README](../../README.md#13-formato-de-un-proyecto-de-video).

## Generar el brief

```bash
raxcs brief busqueda-binaria
```

```
Brief en /ruta/mi-canal/projects/busqueda-binaria/brief.md; prompt para un modelo en /ruta/mi-canal/projects/busqueda-binaria/prompt.txt
```

`brief.md` es tu hoja para grabar: la promesa, tu aporte, el gancho, cada sección con su minuto, qué mostrar, las fuentes y una lista para revisar antes de grabar:

```
### 0:40 · La idea: partir por la mitad
Cada pregunta descarta la mitad. Mostrarlo con una lista ordenada.

### 2:00 · Por qué son 20 pasos
2 elevado a 20 pasa del millón; log2(n).
```

`prompt.txt` es un texto para pegar en el modelo de lenguaje que prefieras. Le pide frases cortas para cada sección y que escriba `[DATO]` donde falte un número, en lugar de inventarlo.

Si el proyecto tiene un error (una sección sin `start`, un `voice` que no existe), el comando lo dice y no genera nada.

## Borrador con un modelo local (opcional)

Con Ollama abierto:

```bash
raxcs brief busqueda-binaria --llm ollama --model llama3.1:8b
```

Guarda el borrador en `draft.md`. Es un punto de partida: corrígelo, comprueba cada dato y ponle tu voz antes de grabar.
