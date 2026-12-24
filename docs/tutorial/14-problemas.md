# 14. Solución de problemas

[Tutorial](README.md) · Anterior: [Tu rutina semanal](13-rutina-semanal.md) · Siguiente: [Lo que se sabe de cómo recomienda YouTube](15-conocimiento.md)

Cuando algo falla por un dato tuyo, raxcs escribe una sola línea que empieza con `Error:` y termina con código 2. Busca aquí el inicio de ese mensaje.

Los avisos que empiezan con `⚠` o `aviso:` no detienen el comando: te dicen qué revisar.

## Primero: `raxcs doctor`

```bash
raxcs doctor
```

Revisa Python, tu `config.toml`, la base de datos y las herramientas opcionales (ffmpeg y sus filtros, faster-whisper, Ollama). Si algo falta, te dice qué instalar.

## Configuración

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `No existe el archivo de configuración …` | La ruta de `--config` o `RAXCS_CONFIG` no existe | Corrige la ruta, o corre el comando dentro de la carpeta que tiene `config.toml` |
| `… no es TOML válido: …` | Hay un error de formato en el archivo | El mensaje dice la línea. Revisa comillas y corchetes |
| `Revisa …: …` | Un valor del config no es válido | El mensaje lista cada problema. Corrígelos y corre `raxcs doctor` |
| `No pude crear la carpeta …` | No hay permiso para escribir ahí | Cambia `paths` en el config a una carpeta tuya |
| `Ya existe … Usa --force para reemplazarlo` | `init` encontró un `config.toml` | Usa otra carpeta, o `--force` si quieres empezar de cero |

## Ideas y temas

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `No hay ideas: revisa la conexión o pasa un CSV con --csv` | No llegó nada de las fuentes ni de un CSV | Revisa tu internet, o trabaja con `--offline --csv ideas.csv` |
| `Todas las ideas quedaron fuera por niche.exclude o no tenían título` | Tus exclusiones descartan todo | Revisa `niche.exclude` en el config |
| `No existe el CSV …` | La ruta del CSV está mal | Revísala |
| `… no está en UTF-8; guárdalo como CSV UTF-8` | Excel lo guardó en otra codificación | En Excel: Guardar como > CSV UTF-8 |
| `… necesita una columna 'title'` | Al CSV le falta el encabezado `title` | Agrega `title` en la primera fila |
| `aviso: [youtube] …; sigo sin este canal` | Una fuente falló, el resto siguió | Revisa el canal en el config o prueba más tarde |
| `--offline necesita --series con tus datos` | `topics --offline` sin archivo | Pasa `--series temas.json` |
| `--series debe ser un JSON {tema: [vistas diarias]}` | El archivo no tiene esa forma | Mira `practica/temas.json` como modelo |
| `No hay temas: agrega [topics] al config …` | No hay temas configurados | Agrega `[topics]` o usa `--series` |

Si una columna de `topics` dice `sin dato (hacen falta 12 semanas)` o `sin dato (hacen falta 35 días)`, no es un error: la serie es corta para calcular ese valor, y el sistema no pone un cero inventado.

## Investigación

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `No hay canales: agrega sources.youtube_channels al config …` | No hay canales que leer | Agrega canales en `[sources]`, o usa `--channel` o `--rss` |
| `Ningún canal respondió …` | No llegó ningún video | Revisa tu internet, o trabaja con un feed guardado y `--rss` |
| `aviso: [youtube] no pude resolver el canal …` | El `@handle` no existe o está mal escrito | Revísalo en la página del canal |
| `aviso: [youtube api] …; uso su RSS` | La API falló para ese canal | Revisa la clave y la cuota; mientras tanto se usan los últimos 15 videos del RSS |
| `aviso: [youtube api] …; sin oferta para este término` | La API falló en la búsqueda | Si dice 403, puede ser la cuota del día; prueba mañana o usa `--busqueda` con un archivo guardado |
| `aviso: [autocompletar] …; sigo` | El autocompletar no respondió | No es una API oficial; prueba más tarde o usa `--sugerencias` |
| `No existe el archivo RSS …` o `… no es un RSS de YouTube …` | La ruta está mal o el archivo no es un `videos.xml` | Guarda el feed de `youtube.com/feeds/videos.xml?channel_id=…` |
| `… necesita las columnas canal,suscriptores …` | Al CSV de suscriptores le falta un encabezado | Mira `practica/suscriptores.csv` |
| `…, línea N: '…' no es un número de suscriptores` | Escribiste "20K" o "20 mil" | Escribe el número completo: `20000` |
| `--hoy debe ser una fecha AAAA-MM-DD …` | La fecha está mal escrita | Ejemplo: `--hoy 2026-12-15` |
| `… debe ser un JSON {término: [sugerencias]}` | El archivo de sugerencias no tiene esa forma | Mira `practica/sugerencias.json` |
| `…: '…' debe tener las listas reciente y evergreen` | El archivo de búsqueda no tiene esa forma | Mira `practica/busqueda.json` |
| `… necesita la columna busqueda …` | Al CSV de audiencia le falta el encabezado | Mira `practica/audiencia.csv` |
| `… no es un JSON válido …` | Hay un error de formato | El mensaje dice la línea |
| `Evergreen medido: sin dato …` | Ningún video tiene 90 días o más | Con RSS solo llegan los últimos 15 videos; usa la clave de la API o espera a que tus videos cumplan 90 días |
| `--series debe ser un JSON {tema: [vistas diarias]}` | El archivo de series no tiene esa forma | Mira `practica/interes.json` |
| `evergreen.… debe ser un número …` | Un valor de `[evergreen]` en el config no es un número | Escribe solo el número, sin comillas |
| `No encontré ninguna sección de Investigación …` | El archivo no trae la línea «Analizar vídeos» de cada sección | Copia la página completa de Studio > Investigación, con los títulos de sección, y Studio en español |
| `Encontré las secciones, pero ningún video …` | Se copiaron los títulos pero no las tarjetas | Selecciona también las tarjetas de videos antes de copiar |
| `aviso: …: «…» sin línea de visualizaciones; la salto` | Una tarjeta llegó incompleta | Las demás se guardan; si son muchas, vuelve a copiar |
| `--fecha debe ser una fecha AAAA-MM-DD …` | La fecha está mal escrita | Ejemplo: `--fecha 2026-12-17` |
| `--tema-en necesita los dos idiomas …` | Pasaste términos en inglés sin `--idiomas es en` | Agrega `--idiomas es en` |
| `Por ahora [idiomas] admite español como principal …` | `[idiomas]` tiene otro idioma | Deja `principal = "es"` y `otros = ["en"]` |
| `idiomas.investigar debe ser …` y parecidos | Un valor de `[idiomas]` está mal escrito | Mira el capítulo 2 |
| `Un par necesita los dos lados …` | A `pares --agregar` le falta uno de los dos términos | `raxcs pares --agregar "en inglés" "en español"` |
| La tabla Entre mercados dice `sin traducción` | No hay par, ni enlace de Wikipedia, ni traducción automática | Agrega el par con `raxcs pares --agregar`, o instala Argos Translate (capítulo 5) |
| La tabla dice `sin validar: no se pudo leer el autocompletar` | No hubo internet o el autocompletar no respondió | Prueba más tarde; nada se rellena mientras tanto |
| `aviso: [traducción automática] …` | Argos Translate está, pero le falta el paquete de idioma | `argospm update` y `argospm install translate-en_es` |
| `aviso: [traducción automática] Argos Translate no pudo cargar su modelo de Stanza …` | Tu Argos es anterior a la 1.10 o tiene `ARGOS_CHUNK_TYPE=STANZA`, y tu PyTorch (2.6 o más nuevo) rechaza los modelos viejos de Stanza | `pip install -U argostranslate`, y quita `ARGOS_CHUNK_TYPE` si lo definiste. No desactives la revisión de PyTorch: cargar esos archivos sin ella puede ejecutar código |
| `aviso: [wikipedia] …` en una traducción | Wikipedia no respondió | El término sigue con el siguiente método; se dice cuál |

## Proyecto y guion

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `No existe el proyecto …` | El nombre no coincide con una carpeta de `projects/` | Créalo con `raxcs new <nombre>` |
| `Usa un nombre simple para el proyecto, sin barras` | El nombre tiene `/` o `\` | Usa algo como `busqueda-binaria` |
| `…: Falta una demo o resultado tuyo en pantalla (campo video.demo)` | El proyecto no tiene tu demo | Llena `video.demo` |
| `…: Falta tu opinión o conclusión … (campo video.own_take)` | El proyecto no tiene tu aporte | Llena `video.own_take` |
| `…: El guion no tiene secciones` | No hay `[[sections]]` | Agrega al menos una sección con `start` y `title` |
| `la sección N …` | Una sección tiene un tiempo o título mal | Los `start` van en segundos y en orden creciente |
| `No pude hablar con Ollama …` | Ollama no está abierto | Ábrelo, o usa `brief` sin `--llm` |
| `Ollama respondió 404. ¿Descargaste el modelo? …` | Falta el modelo | `ollama pull <modelo>` |

## Grabación, cortes y Shorts

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `Falta ffmpeg o no está en el PATH …` | ffmpeg no está instalado, o la terminal se abrió antes de instalarlo | En Windows: `winget install --id Gyan.FFmpeg -e`, cierra la terminal y abre una nueva. Pasos completos en el [capítulo 1](01-instalar.md#instalar-ffmpeg) |
| `'ffmpeg' no se reconoce como un comando …` (Windows) | Lo mismo, dicho por Windows | Abre una terminal nueva; si sigue, agrega la carpeta `bin` de ffmpeg al PATH (capítulo 1) |
| `Tu ffmpeg no trae el filtro subtitles (libass)` | Tu ffmpeg se compiló sin libass | Instala el de Gyan: `winget install --id Gyan.FFmpeg -e`. `raxcs doctor` dice qué filtros tienes |
| `… está en silencio o no tiene audio: no hay volumen que medir` | `volumen` no encontró sonido | Revisa que el archivo tenga audio |
| `La salida no puede ser el mismo archivo de entrada` | `--out` apunta al archivo original | Usa otro nombre; el sistema nunca escribe sobre tu original |
| `--out sirve con un solo archivo …` | Pasaste varios archivos y `--out` | Quita `--out`: cada uno queda como `<nombre>.volumen.<ext>` |
| `⚠ quedó a más de 1 LU de la meta …` | Audio muy corto o casi todo silencio | Normal en clips de pocos segundos; en un video completo, revisa el audio |
| `--quemar necesita --render y --segments …` | Falta una de las dos opciones | `raxcs shorts <proyecto> <grabación> --segments <…>.segments.json --render --quemar` |
| `… no tiene video: no hay dónde poner los subtítulos` | Pasaste audio a `quemar` | Usa un archivo con imagen |
| `Falta faster-whisper …` | El paquete de transcripción no está | `pip install faster-whisper` |
| `No existe el archivo …` | La ruta de la grabación está mal | Revísala |
| `ffmpeg no encontró la duración de …; ¿tiene audio?` | El archivo no tiene audio legible | Revisa la grabación |
| `⚠ No se oyó voz …` | La transcripción salió vacía | Revisa el audio o el idioma con `--lang` |
| `⚠ Todo el archivo quedó como silencio …` | `--noise` es muy alto para tu micrófono | Baja `--noise`, por ejemplo a -45 |
| `No quedó nada que conservar …` | Los cortes se llevan todo | Baja `--noise` o sube `--min-silence` |
| `… no es una transcripción de raxcs transcribe` | Pasaste otro JSON | Usa el `.segments.json` que genera `transcribe` |
| `⚠ N capítulos usan el tiempo del plan …` | No se oyó la palabra clave de ese capítulo | Revisa esos capítulos o ajusta sus `cues` |
| `No hay …shorts.json: corre raxcs chapters primero` | `shorts` va después de `chapters` | Corre `raxcs chapters` |
| `--render necesita la grabación …` | Falta el video como segundo argumento | `raxcs shorts <proyecto> <grabación> --render` |
| `… no tiene video: un Short necesita imagen` | Pasaste un archivo de solo audio | Usa la grabación con imagen |

## Publicar

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `N cosas por corregir antes de subir` | `publish --strict` encontró problemas | Los ⚠ de arriba dicen cuáles (capítulo 10) |

## Métricas, horas y meta

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `Descomprime el zip de YouTube Studio …` | Pasaste el zip | Descomprímelo y usa `Table data.csv` |
| `La exportación no trae …` | El CSV no tiene título o vistas | Exporta desde la pestaña Contenido (capítulo 11) |
| `… no tiene filas de videos` | La exportación está vacía | Revisa el rango de fechas en Studio |
| `… necesita las columnas video, variant, watch_time_share` | Al CSV de pruebas A/B le falta una columna | Mira `practica/experimentos.csv` |
| `--period debe ser AAAA-MM-DD..AAAA-MM-DD …` | La fecha está mal escrita o al revés | Primero el inicio, luego el final |
| `⚠ N videos sin fecha legible quedaron fuera …` | Studio dejó fechas vacías | Normal en filas raras. Si son muchos, vuelve a exportar |
| `Falta la meta …` | No hay `goal.monthly_views_target` | Ponla en el config o usa `--target` |
| `--v y --per-month deben ser mayores que 0` | Pasaste 0 o un negativo | Usa valores positivos |
| `Uso: raxcs horas <video> <etapa> <horas> …` | Faltan argumentos | Ejemplo: `raxcs horas mi-video guion 1.5` |
| `Etapa desconocida …` | La etapa no existe | El mensaje lista las válidas |
| `Las horas deben estar entre 0 y 24 por registro` | Un registro fuera de rango | Registra cada etapa por separado |

## Radar

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `El radar no leyó nada …` | Ninguna fuente respondió, o usaste `--offline` sin archivos | Revisa la conexión. Sin internet, pasa `--guardado`, `--rss` o `--series` |
| `aviso: [arxiv] …: HTTPError; sigo sin este término` | Una fuente no respondió para ese término (por ejemplo, demasiadas consultas) | Nada: el resto sigue. Si se repite, deja más horas entre revisiones o quita términos |
| `… sin términos en inglés (agrega radar.temas_en o [idiomas.pares])` | Hacker News, arXiv y GitHub solo se consultan en inglés | Agrega `temas_en` en `[radar]` o pares en `[idiomas.pares]` |
| `… necesita familia (youtube, hackernews, …), titulo y url` | Un elemento de `--guardado` está incompleto | Usa el `output/radar-items.json` que deja el radar, o completa ese elemento |
| `radar.fuentes debe ser una lista con algunas de: …` | Escribiste una fuente que no existe, como `reddit` | Usa `youtube`, `hackernews`, `arxiv`, `noticias`, `github` o `wikipedia` |
| `… no está en lo que leyó el radar …` | `--marcar` recibió una dirección que el radar no leyó | Copia la dirección de `output/radar.md` o de `output/radar-relevancia.csv` |
| `No hay nada leído en los últimos 7 días …` | `--calibrar` no tiene con qué calibrar | Corre `raxcs radar` primero, o usa `--calibrar 14` |
| `La relevancia está apagada …` | `radar.relevancia.activar = false` | Ponlo en `true` para usar `--probar` y `--calibrar` |
| `radar.relevancia.lexicos: '…' no existe …` | Ese vocabulario no viene con raxcs | Usa `programacion` o `fintech`, y pon tus palabras en `nicho_en` |
| `aviso: usar_embeddings = true, pero sentence-transformers no está instalado …` | Pediste embeddings y no están | `pip install ".[embeddings]"`, o déjalo en `false`; mientras, usa las pistas del título |
| `Aviso: tu perfil de nicho no cambia desde …` | Tu descripción, palabras clave y sentidos son los mismos desde hace 90 días | Si tu canal cambió, ponlos al día; si no, sigue igual |
| Algo de tu nicho queda fuera | No tiene ninguna pista en el título | `raxcs radar --probar "título"` dice por qué. Agrega la palabra a `nicho_en`, o a `si` del término en `[radar.sentidos]`, o márcalo con `--marcar URL si` (capítulo 17) |
| `Veces su inicio normal` siempre "sin dato" | El radar todavía no midió 3 videos del canal a esa edad | Déjalo correr cada pocas horas unas semanas (capítulo 16); mientras, mira "Veces la mediana del canal" |

## Formatos, series, audiencia y actualizar

| Mensaje | Qué pasa | Cómo arreglarlo |
|---|---|---|
| `No hay videos: corre raxcs studio-import, …` | No hay CSV en `output/studio/` ni canales en el config | Corre `raxcs studio-import` (capítulo 5) o usa `--studio`, `--rss` o `--csv` |
| `… no parece un CSV de studio-import (faltan title y channel)` | `--studio` recibió otro CSV | Usa el CSV que escribe `studio-import`, o pásalo con `--csv` |
| `… necesita las columnas title (o titulo) y channel (o canal)` | Tu CSV no tiene esas columnas | Renombra las columnas del CSV |
| `Formatos: 0 de tu nicho, …` | Pocos videos, o tu relevancia no reconoce sus títulos | Junta más copias de Studio, prueba `--sin-relevancia` o baja `--min-canales` |
| `No sé de qué trata …: sus columnas son …` | Una exportación de Studio que `audiencia` no reconoce | Exporta una de las dimensiones del capítulo 19, o agrega el nombre de la columna a `CAMPOS` en `audiencia.py` |
| `… no tiene filas con datos (Studio a veces oculta …)` | Studio no muestra esa dimensión con pocos espectadores | Prueba con un periodo más largo, o deja ese campo para más adelante |
| `No hay datos de audiencia: …` | Nunca se importó nada | Corre `raxcs audiencia --exportacion archivo.csv` |
| `No encontré el clon del repositorio …` | `actualizar` no sabe dónde clonaste raxcs | Corre el comando dentro del clon o usa `--carpeta` |
| `Cambiaste archivos del repositorio: …` | Hay cambios tuyos en archivos de git | Guárdalos aparte o descártalos (`git restore`) antes de actualizar |
| `git pull --ff-only no pudo avanzar: …` | Tu copia y GitHub tomaron caminos distintos, o no hay conexión | Nada cambió. Revisa `git status`; si hiciste commits propios, pide ayuda antes de seguir |
| `… pip no pudo instalarlo: …` | En Windows, `raxcs.exe` estaba en uso | Corre `python -m raxcs actualizar` desde la carpeta del clon |

## Otros

- **`usage: raxcs …` y `error: the following arguments are required`:** faltan argumentos del comando. Corre `raxcs <comando> --help` para ver cuáles.
- **Un error que no empieza con `Error:`** es un fallo del programa, no tuyo. Repórtalo en el repositorio con el comando que corriste y el mensaje completo, sin datos privados.
