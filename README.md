# RaxLab Content System (`raxcs`)

Un sistema local, gratuito y de código abierto para creadores que programan: te ayuda a encontrar ideas con datos, ver qué videos rinden más de lo normal en tu nicho, preparar el guion, editar más rápido, publicar con todo revisado y medir resultados sin inventar ningún número.

Empieza por YouTube y está pensado para sumar otras plataformas (TikTok, Reels, Twitch, Kick) como módulos.

**Qué automatiza y qué no.** `raxcs` se encarga del trabajo **alrededor** del contenido: buscar y puntuar ideas, preparar el guion, transcribir, cortar silencios, armar capítulos, preparar la subida y analizar métricas. El contenido en sí lo pones tú, con tu voz y tu criterio. Es a propósito: YouTube no monetiza contenido hecho con plantillas, repetitivo o generado por IA sin aporte propio.

**Para quién es:**
- Creadores de YouTube que saben algo de Python y quieren un flujo de trabajo propio, sin suscripciones.
- Quien quiera decidir con métricas reales, con su fuente y su fecha, en lugar de corazonadas.
- Canales que combinan contenido **evergreen** (útil por años) con contenido de **tendencia** (alcance rápido).

> **Estado:** versión 0.10. Todos los comandos funcionan de punta a punta y tienen 246 pruebas automáticas; las fuentes de internet y la importación en DaVinci Resolve todavía se están probando en uso real. Lee los [límites conocidos](#16-límites-conocidos) y lo [pendiente antes del lanzamiento](docs/PENDIENTES.md).

Creado por Raymond Paradell ([@raxinlab](https://github.com/raxinlab), [RaxLab.Tech](https://raxlab.tech)).

**¿Primera vez?** Empieza por el [tutorial](docs/tutorial/README.md): te lleva de la instalación a la rutina semanal con archivos de práctica. Este README es la referencia completa. Los cambios de cada versión están en el [registro de cambios](CHANGELOG.md). Lo nuevo de cada versión, explicado parte por parte con diagramas, está en los reportes visuales (en inglés): [0.13.0](docs/reports/0.13.0.md), [0.12.2](docs/reports/0.12.2.md), [0.12.1](docs/reports/0.12.1.md), [0.12.0](docs/reports/0.12.0.md), [0.11.0](docs/reports/0.11.0.md), [0.10.0](docs/reports/0.10.0.md), [0.9.0](docs/reports/0.9.0.md), [0.8.0](docs/reports/0.8.0.md) y [0.7.0](docs/reports/0.7.0.md).

---

## Índice

1. [Características](#1-características)
2. [Principio de datos: ningún número inventado](#2-principio-de-datos-ningún-número-inventado)
3. [Actores y casos de uso (UML)](#3-actores-y-casos-de-uso-uml)
4. [Arquitectura](#4-arquitectura)
5. [Módulos: entradas, salidas y fórmulas](#5-módulos-entradas-salidas-y-fórmulas)
6. [Modelo de datos](#6-modelo-de-datos)
7. [Ciclo de vida de un video](#7-ciclo-de-vida-de-un-video)
8. [Flujo de trabajo semanal](#8-flujo-de-trabajo-semanal)
9. [Meta de vistas mensuales](#9-meta-de-vistas-mensuales)
10. [Estructura de carpetas](#10-estructura-de-carpetas)
11. [Instalación y configuración](#11-instalación-y-configuración)
12. [Referencia de comandos](#12-referencia-de-comandos)
13. [Formato de un proyecto de video](#13-formato-de-un-proyecto-de-video)
14. [Voz, IA y reglas de YouTube](#14-voz-ia-y-reglas-de-youtube)
15. [Pruebas](#15-pruebas)
16. [Límites conocidos](#16-límites-conocidos)
17. [Hoja de ruta](#17-hoja-de-ruta)
18. [Privacidad y costos](#18-privacidad-y-costos)
19. [Licencia](#19-licencia)
20. [Contribuir](#20-contribuir)

---

## 1. Características

| Característica | Cómo funciona |
|---|---|
| Un ecosistema modular | Un CLI (`raxcs`) con un módulo por etapa del trabajo y un módulo por plataforma (`raxcs/platforms/`) |
| Listo en minutos | `pip install .` crea el comando `raxcs`; `raxcs init` arma tu carpeta de trabajo y `raxcs doctor` revisa qué tienes instalado |
| Costo cero | Python, SQLite, ffmpeg y faster-whisper, todo en tu computadora. Sin suscripciones obligatorias |
| Solo tecnologías gratuitas | Fuentes públicas sin clave (RSS de YouTube, Hacker News, GitHub, Wikipedia) y exportaciones CSV |
| Aporte humano obligatorio | `brief` y `publish` rechazan un video sin demostración propia ni opinión propia |
| Divulgación de IA correcta | `video.voice` en cada proyecto; `publish` indica cuándo marcar "Uso de IA" en YouTube |
| Investigación como la de YouTube Studio | `raxcs investigar` arma una página local con videos atípicos (recientes y evergreen), búsquedas del autocompletar, vacíos de contenido y las búsquedas de tu audiencia |
| Español e inglés a la vez | `raxcs investigar --idiomas es en` investiga cada tema en los dos idiomas, uno al lado del otro, y marca los temas fuertes en inglés con poca oferta en español. Traduce con tus pares primero, valida cada término en el autocompletar en español y nunca suma las cifras de los dos idiomas ([5.12](#512-dos-idiomas-idiomaspy-cachepy)) |
| Menos consultas repetidas | Lo que la investigación descarga se guarda con su fecha real y se reusa por un tiempo; al final dice cuántas consultas y cuánta cuota de la API ahorró, contadas |
| Tu Investigación de Studio guardada | `raxcs studio-import` lee lo que copias de YouTube Studio > Investigación y lo guarda en un CSV local con fecha, con los números tal como los muestra Studio |
| Lo que se sabe de cómo recomienda YouTube | `raxcs conocimiento` guarda lo que YouTube publicó y lo que midieron estudios, cada dato con fuente, fecha y una confianza calculada con una regla fija. Vigila las páginas oficiales y el blog, avisa de cambios y de fuentes viejas, y no se edita sola. El brief, el paquete de subida y evergreen muestran lo que aplica ([5.13](#513-lo-que-se-sabe-de-cómo-recomienda-youtube-conocimientopy)) |
| Radar de tendencias | `raxcs radar` lee cada pocas horas el RSS de tus canales, Hacker News, arXiv, Google Noticias, GitHub y Wikipedia, y marca los videos que despegan en su primer día, tus temas que salen en varias fuentes y los temas que aparecen en varias a la vez sin que los busques. Horas, no minutos: las fuentes gratis no tienen un "en vivo" ([5.14](#514-radar-de-tendencias-radarpy)) |
| Solo lo de tu nicho | Cada elemento del radar recibe un puntaje de relevancia para tu nicho con su motivo: "python" cuenta como lenguaje, no como serpiente. Usa las pistas del título y de la descripción, los sentidos de tus términos ambiguos, lo que publican tus canales y tus propias marcas; muestra lo que quedó fuera, lo dudoso y lo nuevo que no se parece a tu perfil, y calibra el umbral con lo ya leído ([5.15](#515-relevancia-para-tu-nicho-relevanciapy)) |
| Mezcla evergreen / tendencia configurable | `mix.evergreen_share` (por defecto 0.8, es decir 80% evergreen); la selección semanal la respeta |
| Evergreen definido y medido | `raxcs evergreen` escribe los criterios (tipo de video, datos del video y datos del tema), revisa cada video contra ellos y mide qué parte de tu biblioteca es evergreen de verdad |
| Meta de vistas configurable | `goal.monthly_views_target`; `raxcs goal` proyecta solo con tus datos medidos |
| Ningún número inventado | Cada métrica guarda su fuente y su fecha; lo que falta se muestra como "sin dato" |
| Matemática para tendencia y relevancia | Percentiles, z robusto, TF-IDF o embeddings, regresión sobre series de tiempo |
| Tiempo medido, no supuesto | `goal.hours_per_week` es tu presupuesto; `raxcs horas` registra cuánto tardas de verdad |
| Edición en DaVinci Resolve | `raxcs resolve` entrega cortes, marcadores y subtítulos que la versión gratis importa sin scripts |
| Shorts del mismo material | `raxcs chapters` propone los cortes; `raxcs shorts` hace el `.srt` de cada uno, el video vertical 9:16 a 1080×1920 y, con `--quemar`, la versión con los subtítulos en la imagen |
| Lo repetitivo de la edición, con ffmpeg | Cortes de silencios (`cut`), volumen parejo medido antes y después (`volumen`), subtítulos quemados (`quemar`) y Shorts verticales; tú pules en DaVinci Resolve |
| Errores claros | Un archivo que falta, un CSV o TOML mal escrito o un valor fuera de rango dan un mensaje de una línea, sin traza de Python |
| Documentado con UML | Actores, casos de uso, componentes, clases, datos, estados y secuencia, en Mermaid |

## 2. Principio de datos: ningún número inventado

Es la regla más importante del sistema, y el código la hace cumplir:

1. **Toda métrica tiene fuente y fecha.** La tabla `metrics` exige `source` y `fetched_at`. `db.record()` rechaza una fila sin ellas.
2. **Cada número declara qué tipo es** (`kind`):
   - `measured`: leído de la fuente tal cual, por ejemplo las vistas de una exportación de Studio.
   - `derived`: calculado a partir de números medidos. La fórmula queda en `inputs`.
   - `projection`: un escenario. Cada supuesto queda en `inputs`, y en pantalla sale con la etiqueta "PROYECCIÓN, no dato".
3. **Lo que falta, falta.** Un valor ausente se guarda como `NULL` y se muestra como **"sin dato"**. No se estima, no se interpola y no se pone en cero.
   - Una idea sin demanda o sin fecha queda marcada como incompleta y va al final de la lista.
   - Un total que no tiene el valor de todos los videos dice en cuántos falta.
4. **Trazabilidad de archivos.** Cada CSV importado se identifica por su nombre, una huella `sha256` (12 caracteres) y su fecha de modificación.
5. **Proyecciones solo con datos tuyos.** `raxcs goal` se niega a proyectar sin un `v` medido o un ritmo medido. Los escenarios hipotéticos aparecen solo con `--escenarios`, y salen marcados como supuestos.
6. **Los datos de prueba están aislados.** Los CSV de `tests/fixtures/` son inventados y llevan "[EJEMPLO]" en los títulos. Existen solo para las pruebas automáticas. Ningún comando los lee por defecto.
7. **Los capítulos no se adivinan.** Si una sección del guion no se oye en la transcripción, el capítulo conserva el tiempo de tu plan y queda marcado como "plan, sin confirmar".

---

## 3. Actores y casos de uso (UML)

### 3.1 Actores

| Actor | Tipo | Rol |
|---|---|---|
| **Creador** | Principal, humano | Elige ideas, escribe y graba, revisa cortes, publica y decide con los datos |
| **YouTube Studio** | Sistema externo | Exporta métricas en CSV; el creador sube los videos a mano |
| **Fuentes públicas** | Sistemas externos | RSS de YouTube, API de Hacker News (Algolia), API de GitHub, Wikimedia Pageviews |
| **Fuentes de YouTube sobre su sistema** | Sistemas externos | Blog oficial de YouTube (RSS) y cuatro páginas del Centro de ayuda, que `raxcs conocimiento --revisar-fuentes` compara con la copia anterior |
| **YouTube Data API v3** | Sistema externo, opcional | Con una clave gratis del creador: biblioteca de cada canal, suscriptores y búsqueda de la oferta por tema |
| **vidIQ** | Sistema externo | El creador exporta listas de palabras clave en CSV |
| **Herramientas locales** | Sistemas externos | ffmpeg, faster-whisper, Ollama (opcional) y sentence-transformers (opcional) |
| **DaVinci Resolve** | Sistema externo | Editor de video; importa los archivos de `raxcs resolve`. Las animaciones (Fusion, Manim, etc.) son opcionales |
| **Programador de tareas** | Secundario | cron o el Programador de tareas de Windows, para correr `ideas` y `topics` cada semana |

### 3.2 Diagrama de casos de uso

Mermaid no tiene un diagrama de casos de uso propio, así que se dibuja como un diagrama de flujo: los rectángulos son actores, los óvalos son casos de uso y el recuadro es el límite del sistema.

```mermaid
flowchart LR
    R["Creador"]
    YS["YouTube Studio"]
    FP["Fuentes públicas<br/>RSS, HN, GitHub, Wikipedia"]
    VQ["vidIQ (CSV)"]
    HL["Herramientas locales<br/>ffmpeg, whisper, Ollama"]
    DR["DaVinci Resolve"]
    PT["Programador de tareas"]

    subgraph S["Sistema raxcs"]
        UC1(["UC1 Buscar y puntuar ideas"])
        UC2(["UC2 Clasificar tema: estable o pico"])
        UC3(["UC3 Armar la selección evergreen/tendencia"])
        UC4(["UC4 Preparar brief y guion"])
        UC5(["UC5 Transcribir y subtitular"])
        UC6(["UC6 Cortar silencios"])
        UC7(["UC7 Generar capítulos y candidatos a Shorts"])
        UC8(["UC8 Preparar paquete de subida"])
        UC9(["UC9 Importar métricas y ver el panel"])
        UC10(["UC10 Registrar horas de trabajo"])
        UC11(["UC11 Medir avance hacia la meta"])
        UC12(["UC12 Consultar plataformas"])
        UC13(["UC13 Preparar la edición en Resolve"])
        UC14(["UC14 Preparar Shorts verticales"])
        UC15(["UC15 Instalar y revisar el entorno"])
        UC16(["UC16 Investigar el nicho"])
        UC18(["UC18 Guardar la Investigación de Studio"])
        UC19(["UC19 Dejar el volumen parejo"])
        UC20(["UC20 Quemar subtítulos"])
        UC17(["UC17 Medir la mezcla evergreen"])
        UC21(["UC21 Investigar en español e inglés"])
        UC22(["UC22 Mantener los pares de términos"])
        UC23(["UC23 Consultar y mantener lo que se sabe de YouTube"])
        UC24(["UC24 Vigilar qué empieza a moverse en el nicho"])
        UC25(["UC25 Decidir qué es de tu nicho y afinarlo"])
    end

    R --- UC1 & UC3 & UC4 & UC5 & UC6 & UC7 & UC8 & UC9 & UC10 & UC11 & UC12 & UC13 & UC14 & UC15 & UC16 & UC17 & UC18 & UC19 & UC20 & UC21 & UC22 & UC23 & UC24 & UC25
    DR --- UC13
    PT --- UC1 & UC2
    FP --- UC1 & UC2
    VQ --- UC1
    HL --- UC4 & UC5 & UC6 & UC14 & UC19 & UC20
    YS --- UC9 & UC11 & UC16 & UC18
    FP --- UC16 & UC21
    YS --- UC22
    UC16 -. "extend" .-> UC1
    UC17 -. "include" .-> UC16
    UC21 -. "extend" .-> UC16
    UC22 -. "include" .-> UC21
    FP --- UC23
    UC4 -. "include" .-> UC23
    UC8 -. "include" .-> UC23

    UC1 -. "include" .-> UC3
    UC2 -. "extend" .-> UC1
    UC5 -. "include" .-> UC7
    UC7 -. "include" .-> UC8
    UC5 -. "include" .-> UC13
    UC6 -. "extend" .-> UC13
    UC9 -. "include" .-> UC11
    UC10 -. "include" .-> UC11
    UC14 -. "extend" .-> UC7
    UC20 -. "extend" .-> UC14
```

Grabar y publicar en la plataforma quedan **fuera** del sistema a propósito. Los hace el creador: grabar es el aporte humano, y publicar es su decisión.

### 3.3 Casos de uso descritos

| ID | Caso de uso | Actor principal | Precondición | Flujo principal | Resultado |
|---|---|---|---|---|---|
| UC1 | Buscar y puntuar ideas | Creador / Programador | `config.toml` (de `raxcs init`) con nicho y fuentes | `raxcs ideas` lee fuentes públicas y CSV, guarda una lectura de vistas, calcula relevancia, demanda, frescura y tipo | `output/ideas.md` con fuente y fecha por idea |
| UC2 | Clasificar tema | Programador | `[topics]` en config | `raxcs topics` baja un año de vistas diarias de Wikipedia por tema y calcula rasgos de la serie | `output/topics.md`: evergreen, tendencia o mixto |
| UC3 | Armar la selección evergreen/tendencia | Creador | UC1 ejecutado | Toma las mejores ideas respetando `evergreen_share` | Lista de la semana, con el hueco reportado si falta un tipo |
| UC4 | Preparar brief y guion | Creador | `projects/<video>/project.toml` (de `raxcs new`) | `raxcs brief` valida el proyecto y el aporte propio, y arma estructura, gancho, fuentes y prompt | `brief.md`, `prompt.txt`, y `draft.md` con Ollama |
| UC5 | Transcribir y subtitular | Creador | Video grabado | `raxcs transcribe` usa faster-whisper | `.segments.json`, `.srt`, `.txt` |
| UC6 | Cortar silencios | Creador | Video grabado, ffmpeg | `raxcs cut` detecta silencios y arma la lista de cortes | `.cuts.json` y `_cut.mp4` con `--render` |
| UC7 | Capítulos y Shorts | Creador | UC5 | `raxcs chapters` ubica cada sección del guion en la transcripción | `chapters.txt` validado, `shorts.json` |
| UC8 | Paquete de subida | Creador | UC4, UC7 | `raxcs publish` arma título, descripción, etiquetas y la casilla de IA, y lo valida contra los límites de YouTube | `upload_pack.md` (no sube nada) |
| UC9 | Importar métricas y ver el panel | Creador | CSV exportado de Studio | `raxcs dashboard` importa con procedencia y genera el panel | `output/dashboard.html` y filas en `metrics` |
| UC10 | Registrar horas | Creador | Ninguna | `raxcs horas <video> <etapa> <h>` | Horas reales en `metrics` |
| UC11 | Medir avance a la meta | Creador | UC9 con videos de más de 90 días, o UC10 | `raxcs goal --csv` calcula `v` y ritmo reales y proyecta | Tabla de proyección con cada entrada declarada |
| UC12 | Consultar plataformas | Creador | Ninguna | `raxcs platforms` | Estado de cada plataforma |
| UC14 | Preparar Shorts verticales | Creador | UC7, ffmpeg para el render | `raxcs shorts` toma los candidatos elegidos, recorta la transcripción de cada uno y, con `--render`, corta la grabación a 9:16 | `shorts/shortN.srt` y `shorts/shortN.mp4` (1080×1920) |
| UC15 | Instalar y revisar el entorno | Creador | Python 3.11 o más nuevo | `pip install .`, `raxcs init` y `raxcs doctor` | `config.toml`, un proyecto de ejemplo y la lista de lo que está instalado |
| UC16 | Investigar el nicho | Creador | Canales en `sources.youtube_channels` o feeds guardados; clave de la API opcional | `raxcs investigar` lee los videos de cada canal, calcula cuántas veces la mediana y los suscriptores saca cada uno, consulta el autocompletar, el interés y la oferta por término, y cruza las búsquedas copiadas de Studio | `output/investigacion.html`, `outliers.md` y `outliers.csv` listo para `ideas --csv` |
| UC17 | Medir la mezcla evergreen | Creador | Videos de 90 días o más (con la clave de la API) o ideas en un CSV | `raxcs evergreen` revisa cada video contra los criterios de tipo, datos del video y datos del tema, y compara la parte evergreen medida y declarada con `mix.evergreen_share` | `output/evergreen.md` |
| UC18 | Guardar la Investigación de Studio | Creador | La página de Investigación copiada de YouTube Studio (en español) | `raxcs studio-import` lee las cuatro secciones, guarda cada tarjeta con el texto de Studio y su número aproximado, y revisa el tipo de cada título | `output/studio/investigacion-AAAA-MM-DD.csv` y su resumen `.md`, listos para `ideas --csv` y `evergreen --titulos` |
| UC19 | Dejar el volumen parejo | Creador | Video exportado, ffmpeg con `loudnorm` | `raxcs volumen` mide el volumen (EBU R128), lo corrige en una segunda pasada con esa medición y vuelve a medir el resultado; la imagen se copia sin recomprimir | `<nombre>.volumen.mp4` y el volumen antes y después, medido por ffmpeg |
| UC20 | Quemar subtítulos | Creador | Video y `.srt`, ffmpeg con `subtitles` | `raxcs quemar`, o `raxcs shorts --render --quemar` para cada Short, dibuja el texto en la imagen | `<video>.subs.mp4` o `shorts/shortN.subs.mp4` |
| UC21 | Investigar en español e inglés | Creador | `--idiomas es en` (o `idiomas.investigar`); términos con `--tema` o `--tema-en` | `raxcs investigar` traduce cada término (pares, audiencia, Wikipedia, traducción automática), valida el español en el autocompletar en español y lee sugerencias, oferta e interés de cada idioma por separado | Sección 5 de `output/investigacion.html` y `output/entre-mercados.md`: oportunidades, "sin validar" y una prueba con un Short |
| UC22 | Mantener los pares de términos | Creador | Ninguna; el CSV de tu audiencia para `--importar` | `raxcs pares` lista, agrega, quita, importa o prueba pares inglés-español | Pares en `data/raxcs.db`, confirmados o no, con su origen |
| UC23 | Consultar y mantener lo que se sabe de YouTube | Creador | La base que trae raxcs o tu copia (`[conocimiento] archivo`) | `raxcs conocimiento` lista datos con fuente, fecha y confianza; `--revisar-fuentes` compara las páginas oficiales y el blog con la copia anterior; `--marcar-revisado` cierra un cambio | `output/conocimiento.md` con datos, tensiones, cambios por revisar y fuentes para leer de nuevo; secciones en `brief.md`, `upload_pack.md` y `evergreen.md` |
| UC24 | Vigilar qué empieza a moverse en el nicho | Creador; el Programador de tareas si lo programas | `[radar]`, tus canales, `[topics]` e `[idiomas.pares]` | `raxcs radar` lee seis fuentes gratis, guarda cada revisión y la compara con las anteriores; `--programar` muestra la línea para correrlo cada pocas horas | `output/radar.md`, `radar-resumen.txt` y `radar-items.json`; revisiones, elementos y vistas en `data/raxcs.db` |
| UC25 | Decidir qué es de tu nicho y afinarlo | Creador | `[niche]`, `[radar.relevancia]`, `[radar.sentidos]`, tus canales y tus marcas | `raxcs radar` puntúa cada elemento; `--probar` explica un título; `--marcar` enseña con tus decisiones; `--calibrar` compara umbrales con lo ya leído | Sección 5 de `output/radar.md` y `output/radar-relevancia.csv`; marcas y huella del perfil en `data/raxcs.db` |
| UC13 | Preparar la edición en Resolve | Creador | UC5 (y UC6 si cortaste silencios) | `raxcs resolve` pasa cortes, capítulos, candidatos a Shorts y subtítulos a la línea de tiempo cortada | Carpeta `resolve/` con `timeline.edl`, `marcadores.edl`, `subtitulos.srt` y `LEEME.txt` |

**Flujos alternativos importantes:**

- UC1: si una fuente no responde, se avisa y se sigue con las demás. Si no hay ninguna idea, el comando termina con un mensaje.
- UC4 y UC8: si falta `video.demo`, `video.own_take` o hay secciones vacías, el brief y el paquete muestran "Corrige antes de grabar" o "Corrige antes de subir".
- UC11: sin `v` medido y sin ritmo medido, el comando explica qué falta y no proyecta.
- UC13: sin lista de cortes, la línea de tiempo es la grabación entera. Un capítulo que no se oyó queda como marcador rojo para revisarlo.
- UC16: sin clave de la API, se usa el RSS (15 videos por canal) y los vacíos salen "sin dato". Si el autocompletar o la API no responden, esa parte sale "sin dato" y las demás siguen.
- UC17: un video de menos de 90 días no se juzga por sus datos; si ningún video tiene la edad, el porcentaje sale "sin dato". "Sigue vivo" sale "sin dato" hasta la segunda lectura.
- UC18: una tarjeta sin línea de visualizaciones se salta con un aviso; la antigüedad o el "19x" que Studio no muestra quedan vacíos. Una segunda copia del mismo día no pisa la primera.
- UC14: un Short de más de 180 s se marca para corregir. Con un archivo de solo audio, el render se niega: un Short necesita imagen.
- UC19: un archivo en silencio da "no hay volumen que medir" en vez de un número; si el resultado queda a más de 1 LU de la meta, se avisa. Nunca escribe sobre el original.
- UC20: si ffmpeg no trae el filtro `subtitles`, el comando lo dice y explica cómo instalar uno que lo traiga.
- UC23: una página que no responde sale "sin dato" y las demás siguen. Un cambio nunca edita la base: queda "por revisar" hasta `--marcar-revisado`. Una copia de la base con errores (cita larga, fuente sin https, dato de otra plataforma como transferencia directa) detiene el comando con la lista de errores.
- UC21: un término sin traducción, o sin oferta en un idioma, sale "sin dato" con el motivo; uno que no aparece en el autocompletar en español sale "sin validar". Si el autocompletar no responde, la validación dice que no se pudo leer.
- Todos: un archivo que falta, un JSON o TOML inválido, o un `config.toml` con valores fuera de rango terminan con `Error: …` en una línea y código de salida 2.

---

## 4. Arquitectura

### 4.1 Componentes

```mermaid
flowchart TB
    subgraph CLI["raxcs (CLI: __main__.py)"]
        direction LR
        C0[init · new · doctor] --- C1[ideas] --- C2[topics] --- C3[brief] --- C4[transcribe] --- C5[cut]
        C6[chapters] --- C13[shorts] --- C12[resolve] --- C7[publish] --- C8[dashboard] --- C9[horas] --- C10[goal] --- C11[platforms]
        C14[outliers · investigar · evergreen · studio-import · pares · conocimiento]
    end

    subgraph CORE["Módulos"]
        I[ideas.py<br/>fuentes y puntaje]
        SG[signals.py<br/>matemática]
        B[brief.py<br/>guion]
        M[media.py<br/>audio y video]
        RV[resolve.py<br/>EDL y subtítulos]
        P[publish.py<br/>paquete]
        A[analytics.py<br/>panel]
        G[goal.py<br/>meta]
        OL[outliers.py<br/>videos atípicos]
        RS[research.py<br/>búsquedas, vacíos, audiencia]
        EV[evergreen.py<br/>criterios y mezcla]
        ST[studio.py<br/>copia de Investigación]
        ID[idiomas.py<br/>pares, traducción, validación]
        CA[cache.py<br/>caché de consultas]
        KB[conocimiento.py<br/>base de conocimiento]
        SB[saber/youtube.toml<br/>datos con fuente]
        PL[platforms/<br/>plug-ins]
        CF[config.py<br/>carga y valida]
        ER[errors.py<br/>UserError]
        TP[templates/<br/>config y proyecto de ejemplo]
    end

    DB[("data/raxcs.db<br/>ideas, snapshots, metrics,<br/>cache, pares, audiencia_es,<br/>conocimiento_*")]
    OUT[/"output/ y projects/<video>/<br/>Markdown, HTML, JSON, SRT"/]

    CLI --> CORE
    I --> SG
    I --> DB
    A --> DB
    G --> DB
    SG --> DB
    OL --> DB
    RS --> OL
    RS --> SG
    EV --> OL
    EV --> SG
    ST --> EV
    RS --> ID
    ID --> DB
    RS --> CA
    SG --> CA
    CA --> DB
    KB --> SB
    KB --> CA
    KB --> DB
    B --> KB
    P --> KB
    EV --> KB
    EXT8[["Blog de YouTube (RSS) · Centro de ayuda"]] --> KB
    EXT7[["Argos Translate (opcional, sin internet)"]] --> ID
    CORE --> OUT

    EXT1[["RSS YouTube · HN · GitHub · Wikimedia"]] --> I
    EXT1 --> SG
    EXT2[["CSV de YouTube Studio y vidIQ"]] --> I
    EXT2 --> A
    EXT6[["Investigación de Studio (copiada a mano)"]] --> ST
    EXT5[["YouTube Data API · autocompletar (opcionales)"]] --> OL
    EXT5 --> RS
    EXT3[["ffmpeg · faster-whisper · Ollama"]] --> M
    EXT3 --> B
    RV --> M
    RV --> EXT4[["DaVinci Resolve (importa EDL y SRT)"]]
```

### 4.2 Clases y módulos

```mermaid
classDiagram
    class ideas {
        +fetch_youtube(channels) list
        +fetch_hackernews(queries) list
        +fetch_github(queries) list
        +load_csv(path, label) list
        +score_ideas(items, cfg) list
        +classify(item, cfg) str
        +build_slate(ranked, n, share) list
    }
    class signals {
        +TfidfRelevance(profile, candidates)
        +embedding_relevance(profile, texts)
        +robust_z(values) list
        +channel_outliers(items, age_fn)
        +ts_features(daily) dict
        +classify_series(f) str
        +fetch_wikipedia_daily(article, lang) list
        +velocity_accel(snaps) tuple
    }
    class brief {
        +load_project(path) dict
        +validate_project(p) list
        +check_authenticity(p) list
        +brief_markdown(p) str
        +llm_prompt(p, niche, lang) str
        +draft_with_ollama(p, model, niche) dict
        +measure_prompts(p, model, host, niche) dict
    }
    class idiomas {
        +all_pairs(cfg, con) list
        +add_pair(con, en, es, source, confirmed)
        +translate(term, src, dst, cfg, con, online) dict
        +validate(term, lang, lookup, source_term, audience) dict
        +import_audience(path, con, cfg, online) int
        +cross_market(pairs, supply, summarize) list
    }
    class cache {
        +enable(con, fresh)
        +fetch(url, kind, getter) tuple
        +summary() str
    }
    class conocimiento {
        +load(path) dict
        +validate(kb) list
        +confianza(dato, fuente, hoy) tuple
        +filtrar(kb, tema, aplica, plataforma, tipo) list
        +seccion(kb, uso, hoy, titulo, tipo_video) list
        +revisar_fuentes(con, kb, getter, now) list
        +marcar_revisado(con, kb, fuente, now, nota) int
        +por_revisar(kb, hoy, revisadas) list
        +to_markdown(kb, hoy, revisadas, cambios) str
    }
    class media {
        +transcribe(media, model, lang) list
        +to_srt(segments) str
        +detect_silences(media) tuple
        +keep_segments(silences, duration) list
        +render_cut(media, keep, out)
        +chapters_from_transcript(segments, sections) list
        +validate_chapters(chapters) list
        +shorts_candidates(segments, hook_words) list
        +segments_between(segments, start, end) list
        +render_short(media, start, end, out)
        +load_segments(path) list
    }
    class publish {
        +LIMITS dict
        +ai_disclosure(video) tuple
        +build_description(p, chapters) str
        +validate(p, description) list
        +load_shorts(project_dir) list
        +shorts_section(shorts, title) tuple
        +build_pack(p, chapters, shorts) tuple
    }
    class analytics {
        +ALIASES dict
        +load_studio_csv(path) list
        +enrich(rows) dict
        +render_dashboard(data, experiments, title) str
        +load_experiments(path) list
        +to_metrics(rows, ref, fetched_at, period) list
    }
    class goal {
        +simulate(target, per_month, v) dict
        +table(target, per_month, v_options) str
        +parse_date(text) datetime
        +v_from_studio(rows) tuple
        +capacity(hours_week, hours_per_video) tuple
    }
    class db {
        +connect(path) Connection
        +record(con, rows) int
        +file_ref(path) str
        +snapshot(con, ideas)
        +history(con, url) list
        +upsert_ideas(con, ideas) int
    }
    class resolve {
        +tc(seconds, fps) str
        +remap(t, keep) float
        +timeline_edl(keep, clip, fps) str
        +markers_edl(markers, fps) str
        +remap_segments(segments, keep) list
        +build(project, segments, keep, clip, fps) dict
    }
    class Platform {
        +name str
        +status str
        +notes str
        +importer(path) list
        +limits dict
    }
    class config {
        +load_config(path) dict
        +validate_config(cfg) list
        +template_text(name) str
        +resolve_path(cfg, p) Path
    }
    class UserError {
        <<exception>>
    }
    ideas ..> signals : usa
    ideas ..> db : guarda ideas y lecturas
    analytics ..> db : guarda métricas
    goal ..> analytics : lee CSV
    goal ..> db : lee horas
    publish ..> brief : valida aporte propio
    Platform ..> analytics : YouTube usa load_studio_csv
    resolve ..> media : capítulos, Shorts y SRT
    config ..> UserError : config inválido
    idiomas ..> db : pares y búsquedas de tu audiencia
    cache ..> db : respuestas con su fecha real
    conocimiento ..> db : copias de páginas, cambios y revisiones
    conocimiento ..> cache : descargas de las fuentes
    brief ..> conocimiento : sección del brief
    publish ..> conocimiento : sección del paquete
    media ..> UserError : archivo o ffmpeg ausente
```

### 4.3 Plataformas como plug-ins

Cada plataforma es un `Platform` en `raxcs/platforms/__init__.py`:

| Plataforma | Estado | Qué hace o qué falta |
|---|---|---|
| YouTube | lista | Importa la exportación CSV de Studio; arma el paquete de videos largos y Shorts |
| TikTok | pendiente | Usará los mismos cortes verticales que los Shorts; falta un archivo real de métricas para mapear sus columnas |
| Instagram (Reels) | pendiente | Igual que TikTok |
| Twitch | pendiente | Directos, más adelante; falta un archivo real de métricas |
| Kick | pendiente | Directos, más adelante; falta un archivo real de métricas |

Una plataforma pendiente lanza `NotImplementedError` si se intenta importar. **No se adivinan nombres de columnas.** Para agregar una:

1. Consigue una exportación real de métricas de esa plataforma.
2. Escribe su importador, que devuelve filas con `None` en lo que falte.
3. Registra la plataforma en `REGISTRY` con `status="lista"`.
4. Agrega una prueba con un archivo de ejemplo en `tests/fixtures/`.

### 4.4 Pila tecnológica

Versiones: "probada" es la que corrió las pruebas de este repositorio; "PyPI" es la más reciente publicada en PyPI el 17 de diciembre de 2026. Donde no se pudo comprobar una versión, se dice.

**Núcleo (obligatorio):**

| Tecnología | Versión | Licencia | Costo | Para qué | Por qué se eligió |
|---|---|---|---|---|---|
| Python | 3.11 o más nuevo; probada 3.13.18 | PSF | Gratis | Todo el sistema | Trae `tomllib`, `sqlite3`, `csv`, `statistics` y `urllib`: el núcleo no necesita paquetes externos |
| SQLite (módulo `sqlite3`) | La que trae Python; probada 3.45.1 | Dominio público | Gratis | Ideas, lecturas y métricas con procedencia; caché de consultas y pares de términos | Un solo archivo, sin servidor, consultas SQL; fácil de respaldar |
| ffmpeg | probada 6.1.1 | LGPL/GPL | Gratis | Detectar silencios (`silencedetect`), renderizar cortes y Shorts, normalizar el volumen (`loudnorm`, EBU R128) y quemar subtítulos (`subtitles`, con libass) | El estándar para audio y video por línea de comandos. En Windows: `winget install --id Gyan.FFmpeg -e` |
| Mermaid | La que use GitHub | MIT | Gratis | Diagramas de este README | GitHub lo dibuja dentro del Markdown, sin imágenes aparte |

**Opcionales (gratis):**

| Tecnología | Versión | Licencia | Para qué | En qué se basa |
|---|---|---|---|---|
| faster-whisper | PyPI 1.2.1 | MIT | Transcripción y subtítulos | Whisper de OpenAI (Radford et al., 2022) sobre CTranslate2 (PyPI 4.9.3), que lo corre más rápido y con menos memoria en CPU usando `int8` |
| Modelo Whisper `small` | Se descarga solo la primera vez | MIT | Español | Modelo multilingüe; puedes subir a `medium` si tu PC lo aguanta |
| sentence-transformers | PyPI 6.3.0 | Apache-2.0 | Relevancia por significado | Sentence-BERT (Reimers y Gurevych, 2019) |
| Modelo `paraphrase-multilingual-MiniLM-L12-v2` | Se descarga solo | Apache-2.0 | Embeddings en español | Destilación multilingüe (Reimers y Gurevych, 2020) |
| Ollama | La más reciente; no comprobada aquí | MIT | Borrador de guion local | Corre modelos abiertos en tu PC; `brief --llm ollama` usa `llama3.1:8b` por defecto y `--model` lo cambia por el que quepa en tu memoria |
| Chatterbox (es-MX/LatAm) | No comprobada aquí | MIT | Voz sintética o clonada (de tu propia voz) | Síntesis de voz con clonación; mejor con GPU NVIDIA |
| DaVinci Resolve (gratis) | 21.2, noviembre de 2026 ([Digital Production](https://digitalproduction.com/2026/11/05/davinci-resolve-21-2-new-touches-more-fixes-and-one-tired-news-writer/)) | Propietaria, gratis | Edición final | Ver [5.8](#58-edición-en-davinci-resolve-resolvepy) |
| Argos Translate | PyPI 1.11.0; no instalada aquí | MIT | Traducción automática sin internet, como último recurso en `pares` e `investigar --idiomas es en` | Modelos de traducción OpenNMT; trae PyTorch, así que es pesada. Se instala con `pip install ".[traducir]"` |
| Canva (plan gratis) u otro editor | Web | Propietaria, gratis | Miniaturas | Cualquier editor de imágenes sirve |

**Fuentes de datos (sin clave, gratis):**

| Fuente | Qué da | Límite conocido |
|---|---|---|
| RSS de canales de YouTube (`youtube.com/feeds/videos.xml`) | Últimos ~15 videos por canal, con vistas | Solo unos 15 videos |
| Hacker News, API de Algolia (`hn.algolia.com/api/v1`) | Historias y puntos | Público tecnológico en inglés |
| GitHub Search API (`api.github.com/search/repositories`) | Repositorios nuevos y estrellas | Límite de peticiones por hora sin token |
| Wikimedia Pageviews API (`wikimedia.org/api/rest_v1/metrics/pageviews`) | Vistas diarias por artículo | Mide Wikipedia, no YouTube |
| Enlaces entre idiomas de Wikipedia (`<idioma>.wikipedia.org/w/api.php`, `prop=langlinks`) | El mismo artículo en el otro idioma, enlazado por personas | Da el nombre del concepto, no siempre cómo se busca |
| Blog oficial de YouTube (`blog.youtube/rss/`) y Centro de ayuda (`support.google.com/youtube`) | Lo que YouTube publica sobre su sistema de recomendaciones | Declaraciones de la empresa, no el sistema; las páginas de ayuda no tienen fecha |
| Autocompletar de YouTube (`suggestqueries.google.com`) | Lo que la gente escribe en el buscador | No es una API documentada; puede cambiar sin aviso. No da volumen |
| Exportación CSV de YouTube Studio | Tus métricas reales | Se exporta a mano |
| Exportación CSV de vidIQ | Palabras clave y volumen | Depende de tu plan de vidIQ |

**Con clave gratis (opcional):**

| Fuente | Qué da | Límite conocido |
|---|---|---|
| YouTube Data API v3 (`googleapis.com/youtube/v3`) | Biblioteca de cada canal (hasta 200 videos), suscriptores y búsqueda por tema | 10,000 unidades al día; una búsqueda cuesta 100. La clave va en la variable de entorno `YOUTUBE_API_KEY`, nunca en el config |

**De pago (nunca necesarios):** un servicio de voz como ElevenLabs, si quieres una voz sintética de mejor calidad; DaVinci Resolve Studio, solo si algún día necesitas scripts de Python dentro de Resolve u otra función de Studio. Los precios están en la web de cada empresa; no se copian aquí porque cambian.

---

## 5. Módulos: entradas, salidas y fórmulas

### 5.1 Ideas (`ideas.py`, `signals.py`)

**Entradas:**
- RSS de canales de YouTube: últimos ~15 videos por canal, con vistas.
- Hacker News: historias de los últimos 30 días, con puntos.
- GitHub: repositorios creados en los últimos 60 días, con estrellas.
- CSV propios, por ejemplo de vidIQ: `title,url,engagement[,competition,kind,published,metric]`. Los encabezados no distinguen mayúsculas; los números aceptan separador de miles (`12,345`), coma decimal (`4,5`) y `%`; la competencia puede venir de 0 a 1 o de 0 a 100. Una celda que no se puede leer queda "sin dato" y se avisa cuántas hubo.

**Salidas:** `output/ideas.md`, las tablas `ideas` y `snapshots`.

Cada idea guarda `metric` (qué mide su número), `source_ref` (canal, API o archivo con huella) y `fetched_at`.

**Fórmulas:**

| Señal | Cálculo | Por qué |
|---|---|---|
| Demanda | Percentil de `log(1 + interacción)` dentro de cada fuente | Puntos de HN, estrellas y vistas no se comparan entre sí; los percentiles sí |
| Video atípico | z robusto = (x − mediana) / (MAD × 1.4826), con x = log(1 + vistas/día), contra los demás videos del mismo canal | Detecta lo que rinde mucho más de lo normal en ese canal, sin que un solo valor extremo distorsione la escala |
| Velocidad | (vistas_t2 − vistas_t1) / (t2 − t1), entre las dos últimas lecturas guardadas | Cuántas vistas gana por día |
| Aceleración | (velocidad_actual − velocidad_anterior) / intervalo medio | Si ese ritmo sube o baja; necesita tres lecturas |
| Relevancia | 0.5 × encaje por palabras clave + 0.5 × similitud coseno TF-IDF normalizada | Mide cuánto se parece la idea a tu nicho (descripción, palabras clave y títulos propios) |
| Encaje por palabras clave | Peso de las palabras clave halladas en el título ÷ (25% del peso total), con tope en 1 | Sin acentos ni mayúsculas |
| TF-IDF | idf = ln((1+n)/(1+df)) + 1; tf = 1 + ln(conteo); vectores normalizados | El idf se aprende de tu perfil y de las ideas de la corrida |
| Embeddings (opcional) | Coseno con `paraphrase-multilingual-MiniLM-L12-v2` | Captura sinónimos; se activa con `use_embeddings = true` |
| Frescura | exp(−edad / vida media): 14 días para tendencia, 365 para evergreen | Sin fecha no hay frescura: sale "sin dato" |
| Puntaje | (0.40·demanda + 0.35·relevancia + 0.25·frescura) − 0.20·competencia | Si falta un término, sus pesos se reparten entre los demás y la idea queda incompleta. La competencia solo resta si existe |

**Tipo de idea (evergreen o tendencia), en este orden:**

1. La columna `kind` del CSV, o lo que fuerces por fuente en `mix.source_kind`.
2. Palabras del título:
   - De noticia ("nuevo", "lanza", "esta semana", el año actual o el siguiente…) → tendencia.
   - De tutorial ("cómo", "qué es", "paso a paso"…) → evergreen.
   - Se buscan palabras completas: "vs" no se activa dentro de "vscode".
3. Hacker News y GitHub → tendencia.
4. YouTube → tendencia si z ≥ 2 o si está en el 10% más rápido en vistas por día, y además tiene 14 días o menos. Si no, evergreen.

**Selección semanal:** las mejores `round(n × 0.8)` evergreen y el resto tendencia. Si falta un tipo, el otro llena el hueco y se reporta. Si hay menos ideas que lugares, también se dice, y cada idea incompleta indica qué dato le falta.

Una lista de palabras clave sin columna `published` no tiene fecha por naturaleza: ahí la frescura no cuenta como dato faltante, se deja fuera y los demás pesos se reescalan.

### 5.2 Temas: estable o pico (`raxcs topics`)

**Entrada:** un año de vistas diarias de Wikipedia por artículo (Wikimedia Pageviews API, sin clave), o un JSON propio con `--series`.

Con la serie agrupada por semanas:

| Rasgo | Cálculo |
|---|---|
| Nivel | Promedio diario del periodo |
| CV semanal | desviación / media de las vistas semanales |
| Crecimiento | Pendiente OLS de log(vistas semanales), últimas 12 semanas, en % por semana |
| Aceleración | Pendiente de las últimas 4 semanas − pendiente de las 8 anteriores |
| Pico | z robusto de la última semana contra los 90 días previos |

**Regla:**
- Si el pico es ≥ 3 o el crecimiento es ≥ 10% por semana → tendencia.
- Si no, y el CV es ≤ 0.35 → evergreen.
- Lo demás → mixto.

Una serie con menos de 28 días sale como "sin dato". La aceleración necesita 12 semanas y el pico 35 días (28 de base más la última semana): con menos, esa columna dice "sin dato" y no un cero. Con `--series` y `--offline`, solo se analizan los temas de tu archivo, sin internet. Wikipedia mide el interés público, no las búsquedas en YouTube, así que es una señal entre varias.

### 5.3 Guion (`brief.py`)

**Entrada:** `projects/<video>/project.toml`.

**Salidas:** `brief.md` (gancho, estructura por secciones, fuentes), `prompt.txt` para un modelo, y `draft.md` con `--llm ollama`.

Exige `video.demo`, `video.own_take` y al menos una sección. Antes de nada valida el archivo: título de trabajo, `voice` y `kind` válidos, listas bien escritas, secciones con `start` en orden creciente y fuentes con URL `http(s)`. El prompt usa `niche.description` de tu config y el idioma del video. Las instrucciones del prompt van en inglés por defecto (`--prompt-lang en`) y piden la respuesta en el idioma del video; `--prompt-lang es` las deja en español. `--medir-prompts` compara los dos: en el proyecto del tutorial el español tiene 1,160 caracteres y el inglés 1,152, menos de 1 % de diferencia. Los tokens solo se pueden medir con Ollama, en tu computadora (`--llm ollama --medir-prompts`). El borrador del modelo es un punto de partida: el guion final se dice con tus palabras.

### 5.4 Producción (`media.py`)

| Paso | Entrada | Salida | Detalle |
|---|---|---|---|
| Transcripción | video o audio | `.segments.json`, `.srt`, `.txt` | faster-whisper (modelo `small` por defecto, español) |
| Cortes | video | `.cuts.json`, `_cut.mp4` | ffmpeg `silencedetect` (−35 dB, 0.6 s por defecto); deja 0.15 s de margen para no cortar palabras |
| Capítulos | transcripción y secciones | `chapters.txt` | Busca las palabras `cues` de cada sección; valida las reglas de YouTube: empezar en 0:00, al menos 3 capítulos, cada uno de 10 s o más |
| Candidatos a Shorts | transcripción | `shorts.json` | Ventanas de 20 a 55 s, puntuadas por densidad de palabras, palabras gancho (más las de `[shorts] hook_words`) y cifras; las 3 mejores que no se solapen |
| Shorts verticales | `shorts.json`, transcripción, grabación | `shorts/shortN.srt`, `shorts/shortN.mp4`, `shorts/shortN.subs.mp4` | `raxcs shorts`: subtítulos con tiempos desde 0 y, con `--render`, recorte central 9:16 a 1080×1920 (H.264 + AAC). Con `--quemar`, además la versión con los subtítulos en la imagen. Si la persona no está al centro, reencuadra en tu editor |
| Volumen parejo | video o audio | `<nombre>.volumen.<ext>` | `raxcs volumen`: filtro `loudnorm` de ffmpeg en dos pasadas (medir, corregir con la medición, `linear=true`), meta −14 LUFS y pico −1.5 dBTP por defecto. La imagen se copia sin recomprimir; el audio sale en AAC 192 kb/s (PCM si la salida es `.wav`). Imprime el volumen antes y después tal como lo mide ffmpeg. −14 LUFS es una meta común para YouTube, no una cifra oficial publicada por YouTube |
| Subtítulos quemados | video y `.srt` | `<video>.subs.mp4` | `raxcs quemar`: filtro `subtitles` (libass), letra Arial blanca con borde negro, tamaño 11 en vertical y 16 en horizontal (`--tamano`). Copia el `.srt` a una carpeta temporal con un nombre simple para que las rutas de Windows (`C:\`, espacios) no rompan el filtro. H.264 CRF 20; el audio se copia |

La edición final se hace en DaVinci Resolve, con los archivos de la [sección 5.8](#58-edición-en-davinci-resolve-resolvepy).

### 5.5 Publicación (`publish.py`)

**Entrada:** `project.toml`, `chapters.txt` y `shorts.json` si existen.

**Salida:** `upload_pack.md` con títulos (y su largo), descripción (y su largo), etiquetas, atributos de Studio, la sección de Shorts y una lista de pasos para después de publicar.

**Validaciones:**
- Al menos un título, cada uno de 100 caracteres o menos y sin `<` ni `>`.
- Descripción de 5,000 caracteres o menos, sin `<` ni `>`.
- Etiquetas de 500 caracteres o menos en total.
- Voz válida.
- Aporte propio presente.
- Cada Short de 180 s o menos. El título de cada Short lo escribes tú: el paquete no lo inventa.

Con `--strict`, el comando termina con error (código 2) si queda algo por corregir; sirve para scripts.

**Nunca sube nada.**

### 5.6 Análisis (`analytics.py`)

**Entrada:** la exportación CSV de YouTube Studio (en inglés o en español). Las columnas se reconocen por alias en `ALIASES`.

**Salidas:**
- `output/dashboard.html`: un panel sin internet con gráficos SVG propios.
- Filas `measured` en `metrics`, con el archivo, su huella, el periodo y la fecha de lectura.

**Diagnóstico por video, relativo a la mediana del canal:**

| Aviso | Regla |
|---|---|
| CTR bajo | CTR de impresiones < 0.8 × la mediana: prueba otro título o miniatura |
| Retención baja | Porcentaje promedio visto < 0.8 × la mediana: revisa los primeros 30 segundos |
| Rinde el doble | Vistas > 2 × la mediana: considera una segunda parte |

También calcula suscriptores por cada 1,000 vistas, solo cuando existen ambos datos. El panel termina con una sección **"De dónde salen estos números"**.

### 5.7 Meta y tiempo (`goal.py`, `raxcs horas`)

Se explica en la [sección 9](#9-meta-de-vistas-mensuales).

### 5.8 Edición en DaVinci Resolve (`resolve.py`)

`raxcs resolve` pasa a Resolve lo que el sistema ya sabe del video, para que no empieces la edición desde cero.

**Por qué con archivos y no con scripts:** desde la versión 21.1, Blackmagic pasó los scripts de Python a la versión Studio, de pago ([Puget Systems](https://www.pugetsystems.com/?p=49790)). Por eso el sistema usa formatos que la versión gratis importa por menú.

**Entrada:** `project.toml`, la transcripción (`.segments.json`) y, si cortaste silencios, la lista de cortes (`.cuts.json`).

**Salida, en `projects/<video>/resolve/`:**

| Archivo | Formato | Cómo se importa en Resolve | Qué trae |
|---|---|---|---|
| `timeline.edl` | CMX3600, sin drop frame | File > Import > Timeline… (con la grabación en el Media Pool) | La línea de tiempo con los silencios ya quitados |
| `marcadores.edl` | El formato de marcadores que Resolve exporta: `\|C:ResolveColorX \|M:nombre \|D:fotogramas` ([foro de Blackmagic](https://forum.blackmagicdesign.com/viewtopic.php?p=752663)) | Clic derecho en la línea de tiempo del Media Pool > Timelines > Import > Timeline Markers from EDL… | Azul: capítulo. Rojo: capítulo sin confirmar. Verde: candidato a Short, con su duración. Amarillo: qué mostrar en pantalla, de `show` en el guion |
| `subtitulos.srt` | SRT | File > Import > Subtitle… y arrastrar a la línea de tiempo | Subtítulos movidos a los tiempos de la línea cortada |
| `LEEME.txt` | Texto | | Estos pasos, con el nombre del archivo y los fps |

**Cómo se calculan los tiempos:** la lista de cortes guarda las partes que se quedan, `[(a₁,b₁), (a₂,b₂), …]`. Un tiempo `t` de la grabación pasa a la línea cortada como `Σ(bⱼ − aⱼ)` de las partes anteriores más `(t − aᵢ)` dentro de su parte. Si `t` cae en un silencio quitado, va al inicio de la parte siguiente. La línea empieza en 01:00:00:00, como Resolve por defecto.

**Límites:**
- Los fps tienen que ser enteros (24, 25, 30, 50 o 60). Graba con frecuencia constante, por ejemplo en OBS. Con 29.97 el código redondea a 30 y se desfasa unos 3.6 s por hora.
- Si mueves partes en Resolve, los capítulos cambian. Antes de publicar, transcribe el video exportado y corre `chapters` sobre ese.
- El formato está probado con pruebas automáticas, no dentro de Resolve. Pruébalo con tu primera grabación.

**Animación y plugins (opcionales, gratis):**

| Herramienta | Para qué | Cómo entra en Resolve |
|---|---|---|
| Fusion (dentro de Resolve gratis) | Títulos, textos animados, gráficos simples | Ya está en la página Fusion |
| Manim Community (PyPI 0.22.1, MIT) | Animaciones matemáticas programadas en Python, como gráficas y fórmulas | Exportas MOV o MP4 y lo importas al Media Pool |
| Motion Canvas (MIT; versión no comprobada aquí) | Animaciones programadas en TypeScript, para diagramas y código | Exportas video y lo importas |
| Blender (GPL; versión no comprobada aquí) | 3D y gráficos más elaborados | Exportas video o secuencia de imágenes |

No se eligió ningún plugin de pago ni de terceros. Si agregas uno a tu flujo, documenta su versión y su licencia.

### 5.10 Investigación (`outliers.py`, `research.py`)

`raxcs outliers` y `raxcs investigar` imitan la pestaña Investigación de YouTube Studio con datos públicos. Paso a paso en el [capítulo 5 del tutorial](docs/tutorial/05-investigacion.md).

| Parte | Entrada | Cálculo | Salida |
|---|---|---|---|
| Videos atípicos | RSS de cada canal (15 videos) o la API (hasta `--biblioteca` videos) y los suscriptores (API o CSV `--subs`) | **Veces la mediana** = vistas ÷ mediana de los otros videos del canal con al menos `--min-age` días (7). **Veces los suscriptores** = vistas ÷ suscriptores. Atípico: 3x o más y 5,000 vistas o más | Dos tablas: recientes (menos de `--evergreen-dias`, 90) y evergreen (90 días o más, comparados solo con videos igual de viejos) |
| Vistas por día ahora | Dos lecturas guardadas en `snapshots` | (vistas₂ − vistas₁) ÷ días entre lecturas, con al menos 1 día | Columna de la tabla evergreen |
| Búsquedas | Autocompletar de YouTube o `--sugerencias`; vistas diarias de Wikipedia o `--series` | Las sugerencias en su orden (no es volumen). El interés usa la regla de `topics` (5.2) | Lista por término |
| Vacíos de contenido | `search.list` de la API (50 videos más vistos) o `--busqueda` | Dos ventanas: últimos `--dias` (90) y más de 365 días. Mediana de vistas y videos que rompen (3x sus suscriptores y 5,000 vistas). Señales: "poca oferta reciente" (menos de 50 videos), "canales pequeños rompen" o "demanda que dura" (`--min-rompen`, 3, o más) | Tabla por término; la oferta leída queda en `output/busqueda.json` |
| Copia de Investigación | Texto copiado de Studio > Investigación (`raxcs studio-import`) | Ancla en la línea de suscriptores: arriba el canal y el título, abajo el "19x" de Studio, las vistas y la antigüedad. Vistas y suscriptores como número aproximado (Studio redondea). **Vistas por suscriptor** = vistas ÷ suscriptores. Fecha aproximada = fecha de la copia − antigüedad (un mes = 30 días). El "19x" se guarda tal cual | `output/studio/investigacion-AAAA-MM-DD.csv` y su resumen |
| Tu audiencia | CSV copiado de Studio: `busqueda[,volumen,vacio,fecha]` | Coincidencia de palabras con `own_titles` (60 %) y con las sugerencias | Tabla con lo que dice Studio y los dos cruces |

**Por qué la mediana y no los suscriptores.** Studio muestra cifras como "19x" sin publicar la fórmula. Comparadas con capturas reales no son vistas ÷ suscriptores (402K vistas en un canal de 70.9K dan 5.7, no 19). Lo más probable es que compare con el rendimiento normal del canal, así que esa es la medida principal aquí. Los números no van a coincidir con los de Studio.

**Cuota de la API:** un canal con 200 videos gasta unas 9 unidades (`channels`, `playlistItems` y `videos`, de a 50); la oferta de un término, unas 204 (dos `search` de 100 más `videos` y `channels`).

### 5.11 Qué cuenta como evergreen (`evergreen.py`)

`raxcs evergreen` deja escritos los criterios, revisa cada video contra ellos y mide tu mezcla. Paso a paso en el [capítulo 5 del tutorial](docs/tutorial/05-investigacion.md#qué-cuenta-como-evergreen). Los umbrales viven en `[evergreen]` y son ajustes iniciales.

| Grupo | Criterio | Regla (valor por defecto) |
|---|---|---|
| Tipo de video | Formato evergreen | El título tiene una palabra de `EVERGREEN_MARKERS` de `ideas.py` («cómo», «qué es», «tutorial», «explicado», «desde cero»…) |
| Tipo de video | Sin palabras de noticia | Ninguna palabra de `TREND_MARKERS` («nuevo», «lanza», «esta semana»…) |
| Tipo de video | Sin año reciente | Ningún año de los últimos `recent_years` (5) ni futuro |
| Tipo de video | Sin número de versión | Nada como «v2», «versión 3» o «Python 3.13»; una cantidad («3.5 millones») no cuenta |
| Datos del video | Edad | `min_age_days` (90) o más |
| Datos del video | Rinde como un video viejo | Veces la mediana (5.10), comparado solo con videos de la misma edad mínima, ≥ `min_x_median` (1) |
| Datos del video | Sigue vivo | Vistas por día ahora ÷ (vistas ÷ edad en días) ≥ `min_rate_ratio` (0.3). Necesita dos lecturas |
| Datos del tema | Interés estable | Variación semanal ≤ `max_cv` (0.35), pico < `max_spike_z` (3), crecimiento < `max_growth_pct` (10 %/semana) |
| Datos del tema | Demanda que dura | `min_lasting` (3) o más videos de más de un año con 3x sus suscriptores y 5,000 vistas |

**Veredicto**, en este orden: tendencia (se apagó) si "Sigue vivo" no pasa; tendencia (el título caduca) si falla una regla de noticia, año o versión; evergreen comprobado con edad y "Sigue vivo"; evergreen probable con edad y "Rinde como un video viejo"; no evergreen con edad y por debajo de sus videos viejos; candidato con solo un formato evergreen; si no, sin dato.

**Tu mezcla:** medida por canal como evergreen (comprobado o probable) ÷ videos con la edad mínima; declarada como `kind = "evergreen"` ÷ proyectos con `kind`, sin contar `projects/ejemplo`. Las dos se comparan con `mix.evergreen_share`. Salida: `output/evergreen.md`.

### 5.12 Dos idiomas (`idiomas.py`, `cache.py`)

`raxcs investigar --idiomas es en` investiga cada tema en español y en inglés, uno al lado del otro, y `raxcs pares` guarda los pares de términos. Los reportes y los guiones siguen en español. Paso a paso en el [capítulo 5 del tutorial](docs/tutorial/05-investigacion.md#español-e-inglés-a-la-vez); con diagramas, en el [reporte de la 0.7.0](docs/reports/0.7.0.md).

| Parte | Entrada | Cálculo | Salida |
|---|---|---|---|
| Traducción | `--tema` (español) y `--tema-en` (inglés) | Lo primero que encuentra, en orden: par confirmado (`[idiomas.pares]` o `raxcs pares --agregar`), búsqueda de tu audiencia, enlace entre idiomas de Wikipedia, par sin confirmar, traducción automática (Argos, si está instalada), sin traducción | Columna "Traducción" con el método usado |
| Validación | El término en español | Se busca en el autocompletar en español tal cual, sin tildes, sin artículo y, si viene del inglés, también el original. **Validado** si alguna sugerencia contiene la frase; si sale otra forma, se investiga esa. Lo que buscó tu audiencia cuenta como validado | "validado" con la sugerencia, o "sin validar" con el motivo |
| Cada mercado | Autocompletar, oferta (API con `relevanceLanguage`) e interés de Wikipedia de cada idioma | Las mismas reglas de 5.10, por separado. El inglés usa `idiomas.region_en` | Términos en inglés con `[en]` en la página |
| Entre mercados | La oferta de los dos idiomas | **Fuerte en inglés:** "canales pequeños rompen" o "demanda que dura". **Poca oferta en español:** menos de 50 videos en `--dias`. **Oportunidad:** las dos. Falta un lado: "sin dato". Las cifras de los dos idiomas nunca se suman | Sección 5 de la página y `output/entre-mercados.md`, con una prueba con un Short para cada oportunidad |
| Caché | Cada consulta a una fuente pública | Se guarda en la tabla `cache` con su fecha real y se reusa 7 días (autocompletar), 3 (API de YouTube), 1 (vistas de Wikipedia) o 30 (enlaces entre idiomas). Cuenta las consultas reusadas y la cuota que habrían costado (`search` 100 unidades, `videos` y `channels` 1) | Una línea al final de `investigar`, `topics` y `pares`; `--sin-cache` descarga todo de nuevo |

**La advertencia.** La demanda en inglés no pasa igual al español, y una palabra clave traducida, sobre todo por una máquina, puede no coincidir con cómo la gente busca en español. Lo único que lo confirma es cómo rinde tu propio video.

**Cómo se reduce cada problema:**

| Problema | Qué hace el sistema | Lo que no resuelve |
|---|---|---|
| La demanda en inglés no pasa igual al español | Mide el español aparte (autocompletar, oferta e interés) y nunca suma los dos idiomas; el inglés solo dice qué mirar | Nadie publica el volumen de búsqueda en español, y el sistema no lo estima |
| Una traducción no coincide con cómo se busca | Valida cada término en el autocompletar en español con variantes, investiga la forma que sale y marca "sin validar" las dudosas | El autocompletar dice que una frase se busca, no cuánto |
| La traducción automática se equivoca | Va después de tus pares, tu audiencia y Wikipedia, y sale marcada | No se corrige sola: la confirmas tú con `pares --agregar` |
| Los datos públicos no muestran a tu audiencia | `raxcs pares --importar` guarda lo que buscó tu audiencia en Studio, que cuenta como validado | Studio solo muestra algunas búsquedas |
| Un video largo en un tema que solo es fuerte en inglés | Sugiere un Short primero | Un Short y un video largo no rinden igual |

**Qué tener en cuenta:** lee cada idioma por separado; "sin validar" quiere decir "no comprobado", no "malo"; usa la traducción automática para entender un tema, no para el título; Wikipedia da el nombre del concepto, que no siempre es lo que se escribe; y revisa a las 48 horas cómo rinde tu video en español (capítulo 11).

**Qué se ahorra, medido:** la caché cuenta lo que reusa en cada corrida, no lo supone. En la prueba automática (respuestas simuladas, un término con la API, corrido dos veces el mismo día) la segunda corrida reusó 6 de 6 consultas y no gastó 204 unidades de cuota. Las vistas de los videos atípicos y del RSS no se guardan, porque la velocidad necesita leerlas de nuevo. Un prompt en inglés casi no ahorra: menos de 1 % de caracteres en el proyecto del tutorial (5.3).

### 5.13 Lo que se sabe de cómo recomienda YouTube (`conocimiento.py`)

`raxcs conocimiento` guarda lo publicado sobre el sistema de recomendaciones de YouTube en `raxcs/saber/youtube.toml`: 32 datos de 14 fuentes (4 páginas oficiales de YouTube, 2 papers de investigadores de YouTube, 5 estudios independientes sobre YouTube y 3 de otras plataformas). Paso a paso en el [capítulo 15 del tutorial](docs/tutorial/15-conocimiento.md); con diagramas, en el [reporte de la 0.8.0](docs/reports/0.8.0.md).

**Por qué existe.** Se dicen muchas cosas sobre "el algoritmo" y casi ninguna trae fuente. Esta base separa lo que YouTube declaró, lo que se midió en estudios y lo que nadie ha mostrado, para que las decisiones del canal no se apoyen en mitos.

| Parte | Qué hace | Por qué así |
|---|---|---|
| Datos | Cada dato es un resumen propio con fuente, fecha, transferencia a YouTube, límites, comandos donde aplica y, si la hay, una tensión con otro dato | Un dato sin fuente no se puede revisar; un dato sin límites se lee como verdad general |
| Confianza | Empieza en alta (oficial o revisado por pares) o media (preprint o informe de empresa); baja un nivel si la transferencia es probable, queda en baja si es incierta, baja un nivel si la fuente tiene más de 5 años | Una regla fija, calculada por el programa, para que la confianza no dependa de qué tan convincente suena un dato |
| Tipos de fuente | Las oficiales son solo de YouTube. Los estudios de otras plataformas (TikTok, Netflix) llevan su plataforma y no pueden ser transferencia directa | Lo que pasa en TikTok no es un hecho de YouTube |
| Vigilancia | `--revisar-fuentes` compara el texto de cada página oficial (sin scripts ni menús) con la copia anterior y lee el RSS del blog; una entrada nueva cuenta si su título tiene palabras de la base | El sistema cambia; la base tiene que saber cuándo leer de nuevo |
| Nada automático | Un cambio queda "por revisar" con su diferencia; tú editas tu copia y lo cierras con `--marcar-revisado` | Reescribir datos sin leerlos sería inventarlos |
| Edad | Una fuente oficial sin leer en 180 días, o un estudio en 365, sale "para leer de nuevo" | Lo que se leyó hace un año puede no ser cierto hoy |
| Uso | `brief`, `publish` y `evergreen` muestran hasta 5 datos de transferencia directa y confianza alta o media. `publish` avisa de títulos casi todo en mayúsculas | Lo que el creador puede aplicar al guion y la subida, sin convertirlo en puntaje |
| Dónde no | `investigar`, `outliers`, `dashboard` y `goal` no cambian ningún número | Ninguna fuente publica pesos ni fórmulas; convertir estos datos en números sería inventarlos |

**Estudios y derechos de autor.** Cada dato es un resumen en palabras propias; las citas textuales son de 15 palabras o menos (el programa rechaza las más largas); no se guarda ningún PDF ni texto completo; cada fuente anota su licencia, su diseño y su muestra. De un artículo de pago solo se usa su resumen público.

### 5.14 Radar de tendencias (`radar.py`)

`raxcs radar` busca lo que **empieza** a moverse en tu nicho, no lo que funcionó la semana pasada. Lee varias fuentes gratis en una pasada, guarda lo leído en `data/raxcs.db` y compara cada revisión con las anteriores. Paso a paso en el [capítulo 16 del tutorial](docs/tutorial/16-radar.md); con diagramas, en el [reporte de la 0.9.0](docs/reports/0.9.0.md).

**Por qué existe.** `topics` mira el pico de la última semana y `outliers` solo puntúa videos de 7 días o más, así que una tendencia se veía cuando ya tenía una semana. Una tendencia vale más mientras es nueva.

| Fuente | Qué lee | Número | Límite |
|---|---|---|---|
| YouTube | RSS de `sources.youtube_channels` | Vistas (sin caché) | ~15 videos por canal |
| Hacker News | Búsqueda de Algolia por fecha, términos en inglés | Puntos | 10,000 consultas por hora por IP |
| arXiv | API de arXiv por fecha de envío, términos en inglés, `arxiv_categorias` opcional | Ninguno | Una consulta cada 3 s y una conexión: espera 3.1 s |
| Google Noticias | RSS de búsqueda `when:1d`, español con `temas` y `region`, inglés con `temas_en` | Ninguno | Uso personal en un lector de feeds |
| GitHub | Repositorios creados en 7 días, por estrellas | Estrellas | Sin cuenta: espera 6 s entre búsquedas |
| Wikipedia | Vistas diarias de `[topics]` | Vistas | API de Wikimedia |

Reddit no está: cerró sus RSS en noviembre de 2026 y cierra su API a las aplicaciones no registradas en enero de 2027. Google Trends tampoco: no tiene API oficial.

| Parte | Fórmula | Por qué así |
|---|---|---|
| Veces la mediana del canal | vistas ahora ÷ mediana de los videos del canal de 7 días o más (mínimo 3) | Funciona desde la primera revisión. Los videos viejos tuvieron más tiempo, así que subestima a un video joven y nunca lo infla: ≥ 1 es seguro |
| Veces su inicio normal | vistas ahora ÷ mediana de las vistas que tenían los videos anteriores del canal a la misma edad | La comparación justa. Esas vistas salen de interpolar entre dos lecturas reales del radar a 12 horas o menos una de otra; nunca se extrapola. "sin dato" hasta tener `min_historial` videos medidos |
| Vistas por hora | diferencia de vistas ÷ horas entre las dos últimas lecturas a 1 hora o más | Primera diferencia finita |
| Despega | ≥ `min_vistas` y (≥ `min_x_inicio` veces su inicio normal o ≥ 1 vez la mediana del canal) | Las dos condiciones están escritas; los números son ajustes iniciales |
| Tus temas | elementos por fuente que contienen todas las palabras del término o de su par en inglés; fuentes = cuántas tienen al menos uno (Wikipedia, si tuvo pico) | Un tema en varias fuentes a la vez es más que ruido de una sola |
| Ritmo | menciones de 24 h ÷ mediana por día de los 7 días anteriores, solo días revisados (una revisión en las 24 h siguientes); 3 días mínimo | Un día sin revisión no se lee como un día sin menciones |
| Temas emergentes | palabras y frases de dos palabras de los títulos que salen en ≥ `min_fuentes` fuentes, sin tus términos, sin palabras vacías y sin las que están en más de la mitad de los títulos; una frase que repite el 60 % de los elementos de otra más fuerte se junta con ella | Encuentra lo que no buscaste. Un nombre propio (un modelo, una librería) se junta solo en los dos idiomas |
| Pico de ayer | z robusto del último día publicado contra los 90 anteriores (mediana y MAD), 28 días mínimo; pico = z ≥ `min_z_dia` | El mismo z del capítulo 4, con un día en vez de una semana |
| Orden | Por fuentes, luego ritmo o frases, luego menciones | Reglas escritas: no hay un puntaje combinado inventado |

**Correrlo solo.** `raxcs radar --programar` imprime la línea de `schtasks` (Windows) y de `cron` (Linux, macOS) para correrlo cada `cada_horas`. No programa nada: lo haces tú, si quieres.

### 5.15 Relevancia para tu nicho (`relevancia.py`)

El radar busca por palabras, y una palabra puede tener varios sentidos: "python" es un lenguaje y una serpiente. Desde la 0.10, cada elemento recibe un puntaje de 0 a 1 y un estado (cuenta, dudoso o fuera) con su motivo, y solo lo que cuenta suma menciones, fuentes y temas emergentes. Paso a paso en el [capítulo 17 del tutorial](docs/tutorial/17-relevancia.md); con diagramas, en el [reporte de la 0.10.0](docs/reports/0.10.0.md).

| Paso | Regla | Por qué así |
|---|---|---|
| Excluidas y sentidos | `niche.exclude` deja fuera. En `[radar.sentidos]`, una palabra `no` sin ninguna `si` deja fuera; una `si` hace contar | Tú sabes qué otros sentidos tiene tu término; una palabra `si` solo actúa junto a su término |
| Fuentes de confianza | `confiar_en` (tus canales vigilados y GitHub) cuenta siempre y enseña palabras | Esos canales los elegiste tú; en GitHub todo es código |
| Pistas | Término claro, palabra declarada (`[niche] keywords`, `nicho_en`, `lexicos`), versión o sitio de tu nicho (de `lexicos` o de tu lista `dominios`, desde la 0.12.2): 0.6. El sitio viene en la descripción del enlace, así que en la práctica pesa 0.3. Palabra aprendida de 2 o más títulos de referencia: 0.3; de uno: 0.15. En la descripción o el resumen: la mitad. Puntaje = 1 − Π(1 − pista) | Indicios independientes (noisy-OR): las palabras neutras no restan. Un término ambiguo no es pista. Un título de referencia no vota por sí mismo |
| Tus marcas | Con 5 marcas `si` y 5 `no`: Bayes ingenuo con suavizado de Laplace y probabilidades previas iguales; puntaje = promedio de pistas y modelo | Aprende de tus decisiones, no de una regla fija |
| Estado | Cuenta ≥ `umbral` (0.4); dudoso ≥ umbral − `banda` (0.25); fuera, menos. Sin otras palabras: "sin contexto" | Una franja de dudosos en vez de un corte seco; nada se inventa |
| Nuevo y fuera de tu perfil | Temas emergentes calculados con lo dudoso o fuera (menos lo vetado por otro sentido) | Algo de verdad nuevo no se parece a tu perfil de hoy |
| Calibrar | `--calibrar [DIAS]` aplica umbrales de 0.2 a 0.7 a lo ya leído y compara con tus marcas, juzgadas sin el modelo de marcas | Elegir el umbral con datos, no adivinando |
| Avisos | Perfil escrito sin cambios en `perfil_viejo_dias` (90); más de `aviso_dudosos` (20 %) dudosos | Un perfil viejo filtra para el canal de antes |
| Embeddings (opcional) | Coseno entre título y descripción del nicho, con `umbral_embeddings` | Entiende frases; pesa cientos de MB; lo básico sigue sin librerías de fuera |

Lo que esto todavía no resuelve está en [Pendientes antes del lanzamiento](docs/PENDIENTES.md).

### 5.16 Formatos y series (`formatos.py`)

YouTube recomienda videos a cada espectador, no canales, y un canal puede cambiar de tema. Desde la 0.11, `raxcs formatos` busca frases de título que funcionan en varios canales a la vez, y `raxcs series` busca series dentro de un canal. Paso a paso en el [capítulo 18 del tutorial](docs/tutorial/18-formatos.md); con diagramas, en el [reporte de la 0.11.0](docs/reports/0.11.0.md); el plan con el porqué, en el [diseño](docs/diseno/0.11.0.md).

| Paso | Regla | Por qué así |
|---|---|---|
| Bolsa de videos | Tus `studio-import`, el RSS de tus canales, tus CSV; el mismo video cuenta una vez | Studio > Investigación agrupa videos de cualquier canal como tu nicho |
| Frases | 2 a 4 palabras seguidas, números como `{n}`; pares con 1 a 3 palabras en medio (`construi … minecraft`). No terminan en "de", "la"…; necesitan una palabra con contenido | Un esqueleto de título entero no encontró nada en una copia real de Studio: las palabras chicas hacen único cada título |
| Formato | 3 canales o más (`min_canales`), 3 videos o más, en 40 % de los títulos o menos (`max_comun`). Frases con los mismos videos: queda la que dice más | El canal es un testigo, no la unidad; lo que está en casi todo es el tema |
| Medidas | Canales, videos, veces lo habitual (Studio o la mediana del canal, cada una con su fuente), vistas por día, recientes (90 días), encaje con tu nicho | Nada se mezcla en un número |
| Listas | De tu nicho: encaje ≥ 0.5. De fuera para adaptar: encaje bajo, 4 canales o más, 2x o más. Orden: canales, veces, recientes | Sin pesos inventados |
| Series | Un canal, la misma marca (parte, ep., día, #) y títulos que comparten palabras; o una lista de reproducción. 3 episodios o más | YouTube dice que un episodio nuevo puede hacer subir a los viejos |

### 5.17 Actualizar (`actualizar.py`)

`pip install .` copia el código dentro de Python, así que un `git pull` solo no cambia el comando `raxcs`. `raxcs actualizar` compara tu versión con la de GitHub, revisa que el clon no tenga cambios tuyos, hace `git pull --ff-only`, `pip install .` con tus extras y `doctor`, y lista las opciones nuevas del config. Detalles en el [capítulo 1](docs/tutorial/01-instalar.md#actualizar-a-una-versión-nueva).

### 5.18 Tu audiencia (`audiencia.py`)

Desde la 0.12, `raxcs audiencia` guarda lo que midió Studio de tu audiencia, como partes de un total, cada una con su fuente y su fecha. No inventa una persona: lo medido es medido, lo copiado es copiado y tus suposiciones son supuestos. Paso a paso en el [capítulo 19 del tutorial](docs/tutorial/19-audiencia.md); con diagramas, en el [reporte de la 0.12.0](docs/reports/0.12.0.md).

| Paso | Regla | Por qué así |
|---|---|---|
| Exportaciones | El campo sale del nombre de la columna (español o inglés). Parte = % de visualizaciones tal cual, o vistas ÷ suma de filas; la fila Total no cuenta | La exportación del modo avanzado no necesita conectar tu cuenta |
| Tarjetas | `canales`, `contenido`, `formatos`, `horario`, escritas por ti | La pestaña Audiencia no las exporta |
| Lecturas | Cada campo y fecha se guarda en `audiencia_lecturas`; la misma fecha reemplaza a la anterior | Ver si tu audiencia cambia |
| Resumen | Solo campos medidos: lo más grande de países, edad, dispositivo y suscripción | Una frase que no mezcla datos con suposiciones |
| Supuestos | Coincide si uno contiene al otro; sin dato si el campo no se midió | Tus ideas sobre tu audiencia, puestas a prueba |
| Enlaces | `formatos` cuenta cuántos canales de cada formato ve tu audiencia y desempata con eso; `brief` agrega lo medido | El perfil sirve si cambia lo que haces |

### 5.19 Biblioteca de hechos (`hechos.py`)

Desde la 0.13, `raxcs hechos` guarda las páginas que leíste en tu PC y te deja buscar en ellas, para que cada dato de un video tenga su fuente. raxcs no descarga páginas: muchas wikis, la de Minecraft entre ellas, no permiten que un programa las lea. Paso a paso en el [capítulo 20 del tutorial](docs/tutorial/20-hechos.md); con diagramas, en el [reporte de la 0.13.0](docs/reports/0.13.0.md).

| Paso | Regla | Por qué así |
|---|---|---|
| Fuentes | Carpeta `hechos.carpeta` (`fuentes/`): `.html` guardado con Ctrl+S, `.md`/`.txt` con una línea `Fuente: https://…`, `.pdf` con `pypdf`. Fuera de git | Tu lectura, en tu PC; las copias de páginas ajenas no van al repositorio |
| Dirección y licencia | La dirección sale de lo que escribe el navegador al guardar (`saved from url`, `canonical`, `og:url`); la licencia, del texto de la página (`CC BY-NC-SA 3.0`…) | Un dato sin dirección no se puede citar; una licencia NC no permite usar el texto en un canal con ingresos |
| Pasajes | Párrafos, elementos de lista y filas de tabla ("Clics: 3 · Retardo: 4 ticks"), cada uno con su encabezado; menos de 40 caracteres se une al siguiente, más de 700 se corta en un punto | La fila de una tabla suele ser el dato exacto |
| Búsqueda | SQLite FTS5 sin tildes, orden BM25 (texto 1, sección 0.5, título 0.3); sin palabras vacías; si nada tiene todas las palabras, alguna. Sin FTS5, cuenta palabras | Gratis, sin internet y sin modelos |
| Usar | `[[facts]]` con tu frase, el pasaje, la fuente y la sección en `project.toml`, y la fuente en `[[sources]]`. Avisa si tu frase copia 12 palabras seguidas o más | El hecho se dice con tus palabras |
| Brief | Cada sección muestra sus hechos; las que no tienen salen en una lista | La estructura del video sale de lo que puedes respaldar |

### 5.20 Interés en YouTube (`interes.py`)

Desde la 0.13, la sección 2 de `investigar` muestra, además del interés en Wikipedia, uno medido en YouTube con la búsqueda reciente que ya hace la sección 3, sin gastar más cuota. Detalle en el [capítulo 5](docs/tutorial/05-investigacion.md).

| Paso | Regla | Por qué así |
|---|---|---|
| Vistas al día | Por video de los últimos 90 días: vistas ÷ días desde que salió (mínimo 1); la mediana | Lo que la gente ve ahora de ese tema |
| Frente a tus términos | Esa mediana ÷ la mediana de tus términos con dato (2 o más) | Ordena tus términos con la misma regla; no es un volumen |
| Sugerencias | Cuántas sugerencias del autocompletar tiene | Más formas de buscarlo |
| Tendencia | Una lectura por término y día en `interes_youtube`, solo de búsquedas hechas en YouTube (no de `--busqueda`). Con 2 lecturas anteriores en 14 días o más: hoy ÷ mediana de las anteriores; ≥ 1.25 sube, ≤ 0.8 baja | Una línea como la de Wikipedia, hecha con tus corridas |

### 5.9 En qué se basa cada cálculo

| Cálculo | Método | Referencia |
|---|---|---|
| Demanda por percentiles | Rango percentil dentro de cada fuente, sobre `log(1 + x)` | Estadística descriptiva estándar; el logaritmo comprime colas largas como las vistas |
| z robusto | (x − mediana) / (1.4826 × MAD) | Rousseeuw y Croux (1993), *Alternatives to the Median Absolute Deviation*, JASA; Leys et al. (2013), *Detecting outliers: Do not use standard deviation around the mean, use absolute deviation around the median*, JESP. 1.4826 hace que la MAD estime la desviación típica si los datos fueran normales |
| Umbrales z ≥ 2 y z ≥ 3 | Atípico moderado y fuerte | Leys et al. (2013) sugieren 2.5 como punto medio; aquí 2 para ideas (más sensible) y 3 para picos de temas (más estricto) |
| TF-IDF | tf = 1 + ln(conteo); idf = ln((1+n)/(1+df)) + 1; coseno | Salton y Buckley (1988), *Term-weighting approaches in automatic text retrieval*; Manning, Raghavan y Schütze (2008), *Introduction to Information Retrieval*, cap. 6. El idf suavizado es el mismo que usa scikit-learn |
| Embeddings | Coseno entre vectores de frases | Reimers y Gurevych (2019), *Sentence-BERT*, EMNLP |
| Frescura | exp(−edad / vida media) | Decaimiento exponencial; las vidas medias (14 y 365 días) son ajustes iniciales, no datos medidos. Cámbialas en `[scoring]` cuando tengas resultados propios |
| Velocidad y aceleración | Primera y segunda diferencia finita entre lecturas | Cálculo numérico básico |
| Crecimiento de un tema | Pendiente OLS de log(vistas semanales); e^pendiente − 1 = % por semana | Mínimos cuadrados ordinarios sobre el logaritmo: crecimiento exponencial |
| Estabilidad | Coeficiente de variación semanal (desviación / media) | Estadística descriptiva; el umbral 0.35 es un ajuste inicial |
| Pesos del puntaje (0.40, 0.35, 0.25, 0.20) | Suma ponderada | Ajustes iniciales, no datos medidos. Se recalibran con tus resultados (ver hoja de ruta) |
| Rampa de un video evergreen | v × (1 − e^(−edad/τ)), τ = 2 meses | Modelo de saturación exponencial; τ es un supuesto y sale declarado en cada proyección |
| `v` medido | Mediana de vistas por mes de edad | La mediana resiste a un video que se dispare |
| Silencios | `silencedetect` de ffmpeg: nivel por debajo de −35 dB durante 0.6 s o más | Documentación de filtros de ffmpeg |
| Veces la mediana | vistas ÷ mediana de los otros videos del canal | La mediana resiste a un video que se dispare; mismo criterio que la pestaña Investigación de Studio, que no publica su fórmula. El corte de 3x y el mínimo de 5 videos para comparar son ajustes iniciales |
| Sigue vivo (evergreen) | vistas por día ahora ÷ vistas por día de toda su vida | Un video evergreen mantiene su ritmo; uno de tendencia cae muy por debajo de su promedio. El corte de 0.3 y la edad de 90 días son ajustes iniciales |
| Inicio normal de un video | Interpolación lineal entre dos lecturas reales que encierran la edad, a 12 horas o menos | Cálculo numérico básico; con lecturas más separadas la curva de un video joven no es lineal, así que no se interpola |
| Temas en varias fuentes | Conteo de fuentes distintas con el mismo término o palabra en la misma ventana | Idea afín a la detección de temas nuevos en flujos de noticias (Allan, ed., 2002, *Topic Detection and Tracking: Event-based Information Organization*); aquí es un conteo simple, no un modelo de esa literatura. Los cortes (2 fuentes, más de la mitad de los títulos) son ajustes iniciales |
| Relevancia por pistas | 1 − Π(1 − pᵢ), pesos 0.6 / 0.3 / 0.15, mitad en la descripción | Combinación noisy-OR de indicios independientes (Pearl, 1988, *Probabilistic Reasoning in Intelligent Systems*). Los pesos y el umbral de 0.4 son ajustes iniciales, a recalibrar con `--calibrar` y tus marcas |
| Tus marcas | Bayes ingenuo multinomial, suavizado de Laplace, previas iguales | Manning, Raghavan y Schütze (2008), *Introduction to Information Retrieval*, cap. 13 |
| Formatos por frases | Frases de 2 a 4 palabras y pares con hueco, contadas por canales distintos | Minería de frases frecuentes, como las colocaciones de Manning y Schütze (1999), *Foundations of Statistical Natural Language Processing*, cap. 5; aquí es un conteo simple. Los cortes (3 canales, 40 %) son ajustes iniciales |
| Comparar versiones | Tupla de números (MAYOR, MENOR, PARCHE) | Versionado semántico (semver.org): se compara parte por parte como números |
| Shorts | densidad de palabras / 3 + 0.3 × palabras gancho + 0.05 × dígitos | Heurística inicial para ordenar candidatos; tú eliges. Las palabras gancho de tu nicho van en `[shorts] hook_words` |

Todo lo marcado como "ajuste inicial" es una decisión de diseño, no un dato. Cuando tengas 10 o más videos con resultados, se pueden recalibrar comparando el puntaje que tuvo cada idea con las vistas que logró.

---

## 6. Modelo de datos

Todo vive en un solo archivo SQLite: `data/raxcs.db`.

```mermaid
erDiagram
    IDEAS {
        int id PK
        text source "youtube:canal, hackernews, github, csv"
        text title
        text url UK
        text published "NULL si la fuente no la dio"
        real engagement "NULL = sin dato"
        real competition "NULL = sin dato"
        real score
        text status "new, picked, done, skipped"
        text first_seen
    }
    SNAPSHOTS {
        text url FK
        real taken "día juliano"
        real views
    }
    METRICS {
        int id PK
        text platform "youtube, wikipedia, raxcs"
        text entity "video, artículo o proyecto"
        text entity_title
        text metric "views, ctr, apv, pageviews_dia, horas_trabajo"
        real value "NULL = sin dato"
        text unit
        text kind "measured, derived, projection"
        text source "obligatorio"
        text source_ref "archivo + sha256, o URL"
        text period
        text fetched_at "obligatorio, UTC ISO"
        text inputs "JSON: fórmula o supuestos"
    }
    IDEAS ||--o{ SNAPSHOTS : "lecturas de vistas"
    CACHE {
        text key PK "URL de la consulta, sin la clave de la API"
        text kind "autocompletar, youtube_api, wikipedia, wikipedia_enlaces"
        blob body "la respuesta tal como llegó"
        text fetched_at "fecha real de descarga, UTC ISO"
    }
    PARES {
        text en PK "término en inglés"
        text es PK "término en español"
        text source "tú, tu config, tu audiencia, Wikipedia, traducción automática"
        int confirmed "1 = lo confirmaste tú"
        text added_at
    }
    AUDIENCIA_ES {
        text es PK "búsqueda de tu audiencia copiada de Studio"
        text source
        text added_at
    }
    CONOCIMIENTO_PAGINAS {
        text url PK "página oficial vigilada"
        text fuente "id en youtube.toml"
        text hash "sha256 del texto sin scripts ni menús"
        text texto "copia del texto para comparar"
        text primera_vez
        text ultima_vez
        text cambio_en
    }
    CONOCIMIENTO_FEED {
        text feed PK
        text guid PK "entrada del blog ya vista"
        text titulo
        text enlace
        text fecha
        text visto_en
    }
    CONOCIMIENTO_CAMBIOS {
        int id PK
        text fuente
        text tipo "página o entrada nueva"
        text detectado
        text detalle
        text diff "líneas nuevas y quitadas"
        text estado "por revisar o revisado"
        text revisado_en
        text nota
    }
    CONOCIMIENTO_REVISIONES {
        text fuente "id en youtube.toml"
        text fecha "día en que la leíste de nuevo"
        text nota
    }
    CONOCIMIENTO_PAGINAS ||--o{ CONOCIMIENTO_CAMBIOS : "cambios detectados"
    RADAR_RUNS {
        int id PK
        text hecho_en "UTC"
        text familias "fuentes que respondieron, JSON"
    }
    RADAR_ITEMS {
        text url PK
        text familia "youtube, hackernews, arxiv, noticias, github"
        text titulo
        text publicado "NULL si la fuente no la dio"
        text visto_primero
        text visto_ultimo
        text contexto "descripción, resumen o sitio"
    }
    RADAR_VIDEOS {
        text url PK
        text canal
        text titulo
        text publicado
    }
    RADAR_CLUSTERS {
        int run_id FK
        text clave "tema emergente de esa revisión"
    }
    RADAR_MARCAS {
        text url PK
        text titulo
        text marca "si o no"
        text fecha
    }
    RADAR_PERFIL {
        text huella PK "de tu perfil escrito"
        text desde
        text ultimo
    }
    RADAR_RUNS ||--o{ RADAR_CLUSTERS : "temas emergentes"
    RADAR_VIDEOS ||--o{ SNAPSHOTS : "vistas en cada revisión"
```

Consultas útiles:

```sql
-- ¿De dónde salió cada número del último panel?
SELECT entity_title, metric, value, source_ref, fetched_at FROM metrics
WHERE source = 'YouTube Studio, exportación CSV' ORDER BY fetched_at DESC;

-- Todas las proyecciones hechas, con sus supuestos
SELECT fetched_at, inputs FROM metrics WHERE kind = 'projection';

-- Horas reales por video
SELECT entity, SUM(value) FROM metrics WHERE metric = 'horas_trabajo' GROUP BY entity;
```

---

## 7. Ciclo de vida de un video

```mermaid
stateDiagram-v2
    [*] --> Idea : raxcs ideas / topics
    Idea --> Elegida : el creador la elige (mezcla evergreen/tendencia)
    Elegida --> Brief : raxcs brief
    Brief --> Brief : falta demo u opinión propia
    Brief --> Grabado : el creador graba
    Grabado --> EnResolve : transcribe, cut, raxcs resolve
    EnResolve --> Editado : el creador edita (y anima, opcional)
    Editado --> Editado : transcribe y chapters sobre el video final
    Editado --> PaqueteListo : raxcs publish
    PaqueteListo --> PaqueteListo : errores de validación
    PaqueteListo --> Publicado : el creador sube en Studio
    Publicado --> Medido48h : exporta CSV y corre dashboard
    Medido48h --> Maduro : 90 días
    Maduro --> [*] : entra al cálculo de v (raxcs goal --csv)
    Publicado --> Shorts : raxcs shorts (srt y 9:16)
    Shorts --> [*]
```

---

## 8. Flujo de trabajo semanal

Tú defines cuántas horas por semana le dedicas en `goal.hours_per_week`. El sistema no supone cuánto tarda cada etapa: lo mides con `raxcs horas`, y con eso `raxcs goal` calcula tu ritmo real.

| Etapa | Herramienta |
|---|---|
| Elegir la idea de la semana | `raxcs ideas`, `raxcs topics` |
| Guion | `raxcs brief` (+ Ollama opcional) |
| Grabación | Tu voz y tu pantalla (por ejemplo, OBS Studio) |
| Edición | `raxcs transcribe`, `raxcs cut`, `raxcs resolve` + DaVinci Resolve |
| Título y miniatura | Tu editor de imágenes |
| Publicación y 2 o 3 Shorts del mismo video | `raxcs shorts`, `raxcs publish` |
| Revisar números | `raxcs dashboard`, `raxcs goal` |

Un ritmo típico es un video largo por semana, más Shorts sacados del mismo material sin grabar aparte. Para crecer sin publicar más, la palanca más grande es el rendimiento de cada video evergreen (título, miniatura, retención). Por eso el panel pone el CTR y la retención al frente.

```mermaid
sequenceDiagram
    actor R as Creador
    participant S as raxcs
    participant F as Fuentes públicas
    participant DB as raxcs.db
    participant DR as DaVinci Resolve
    participant YS as YouTube Studio

    Note over R,YS: Inicio de semana
    S->>F: ideas y topics (puede correr solo, programado)
    F-->>S: vistas, puntos, estrellas, series diarias
    S->>DB: ideas, lecturas y métricas con fuente y fecha
    S-->>R: ideas.md (selección evergreen/tendencia) y topics.md
    R->>R: elige un tema

    Note over R,YS: Producción
    R->>S: brief project.toml
    S-->>R: brief.md y prompt.txt (rechaza si falta aporte propio)
    R->>R: escribe el guion y graba
    R->>S: transcribe, cut, resolve
    S-->>R: timeline.edl, marcadores.edl, subtitulos.srt
    R->>DR: importa y edita (animaciones opcionales)
    DR-->>R: video final exportado
    R->>S: transcribe y chapters sobre el video final
    S-->>R: chapters.txt validado, shorts.json
    R->>S: shorts --render
    S-->>R: shortN.mp4 (9:16) y shortN.srt
    R->>R: título y miniatura

    Note over R,YS: Publicación
    R->>S: publish
    S-->>R: upload_pack.md validado
    R->>YS: sube el video y los Shorts a mano
    R->>S: horas (registro real)

    Note over R,YS: 48 h después y cada semana
    R->>YS: exporta CSV
    R->>S: dashboard CSV --period
    S->>DB: métricas measured con huella del archivo
    S-->>R: panel con avisos de CTR y retención
    R->>S: goal --csv
    S-->>R: proyección declarada, o lo que falta para hacerla
```

## 9. Meta de vistas mensuales

Defines una meta en `goal.monthly_views_target`: las vistas mensuales que quieres que tu biblioteca evergreen dé de forma estable. Los videos de tendencia y los Shorts suman alcance, pero no cuentan para esa base.

**Modelo:**

- Cada video evergreen maduro da `v` vistas al mes.
- Llega a ese nivel con una rampa: `vistas(edad) = v × (1 − e^(−edad / 2 meses))`.
- Videos necesarios en estado estable: `N = meta / v`.
- El tiempo depende del ritmo de publicación y de la rampa. `goal.simulate` lo calcula mes a mes, con un crecimiento opcional por mes.

**De dónde salen las entradas (solo tus datos):**

| Entrada | Cómo se mide | Comando |
|---|---|---|
| `v` | Con `--period`: mediana de (vistas del periodo ÷ meses del periodo) de tus videos evergreen con 90 días o más al empezar el periodo. Sin `--period` (exportación de toda la vida): mediana de (vistas totales ÷ edad en meses) | `raxcs goal --csv evergreen.csv --period A..B` |
| Ritmo | (horas por semana × 52/12) ÷ mediana de horas por video terminado, × `evergreen_share` | `raxcs horas … --terminado` |

**Procedimiento:**

1. Publica tus primeros 10 videos evergreen.
2. Registra tus horas por video con `raxcs horas`.
3. Cuando los primeros cumplan 90 días, exporta de Studio solo los evergreen.
4. Corre `raxcs goal --csv` con `--period` y el rango que exportaste. La salida dice "PROYECCIÓN, no dato" y lista cada entrada: medida o supuesta.
5. Repite cada mes. Tu `v` real cambia con cada video, y el sistema guarda cada proyección con sus supuestos.

Sin estos datos, `raxcs goal` no proyecta: explica qué falta. Con `--escenarios` muestra los escenarios hipotéticos de `config.toml`, marcados como supuestos.

## 10. Estructura de carpetas

**El repositorio:**

```
rax-content-system/
├── README.md                    # este archivo
├── CHANGELOG.md                 # cambios de cada versión
├── LICENSE                      # PolyForm Noncommercial 1.0.0
├── pyproject.toml               # paquete instalable con pip; comando `raxcs`
├── .gitignore                   # deja fuera tus datos, grabaciones y voces
├── .github/workflows/tests.yml  # pruebas en Python 3.11, 3.12 y 3.13
├── docs/
│   ├── README.md                # índice de la documentación
│   ├── reports/                 # reporte visual de cada versión (0.7.0, 0.8.0), en inglés
│   └── tutorial/                # 15 capítulos y archivos de práctica INVENTADOS
├── raxcs/
│   ├── __main__.py              # CLI: raxcs <comando> (o python -m raxcs)
│   ├── config.py                # busca y valida config.toml, resuelve rutas
│   ├── errors.py                # UserError: errores claros, código de salida 2
│   ├── db.py                    # SQLite: ideas, snapshots, metrics, record(), file_ref()
│   ├── ideas.py                 # fuentes, puntaje, tipo, selección evergreen/tendencia
│   ├── signals.py               # TF-IDF, embeddings, z robusto, series de tiempo, velocidad
│   ├── brief.py                 # validación del proyecto, brief, prompt y borrador con Ollama
│   ├── media.py                 # transcripción, cortes, volumen, subtítulos quemados, capítulos y Shorts 9:16
│   ├── publish.py               # paquete de subida, límites y reglas de IA
│   ├── analytics.py             # importación de Studio y panel HTML
│   ├── goal.py                  # modelo de la meta y capacidad
│   ├── resolve.py               # EDL de cortes, marcadores y SRT para DaVinci Resolve
│   ├── outliers.py              # videos atípicos: RSS o API, veces la mediana y los suscriptores
│   ├── research.py              # autocompletar, interés, oferta por término, audiencia y página HTML
│   ├── evergreen.py             # criterios de evergreen, veredicto por video y mezcla medida
│   ├── studio.py                # lee la Investigación copiada de Studio y la guarda con fecha
│   ├── idiomas.py               # pares inglés-español, traducción, validación y lectura entre mercados
│   ├── cache.py                 # caché de consultas con su fecha real y el ahorro contado
│   ├── radar.py                 # radar de tendencias: seis fuentes, despegue temprano, temas en varias fuentes
│   ├── relevancia.py            # relevancia para tu nicho: pistas, sentidos, marcas, calibración y avisos
│   ├── conocimiento.py          # base de conocimiento: confianza, filtros, vigilancia de fuentes y secciones
│   ├── saber/youtube.toml       # los datos, con fuente, fecha, transferencia y límites
│   ├── saber/lexicos.toml       # vocabularios de inicio para la relevancia: programación y fintech
│   ├── platforms/
│   │   └── __init__.py          # Platform y REGISTRY (YouTube lista; otras pendientes)
│   └── templates/
│       ├── config.example.toml  # lo copia `raxcs init`
│       └── proyecto/project.toml  # lo copian `raxcs init` y `raxcs new`
└── tests/
    ├── test_raxcs.py            # 246 pruebas
    └── fixtures/                # CSV INVENTADOS, solo para pruebas
```

**Tu carpeta de trabajo** (la crea `raxcs init`, fuera o dentro del repositorio):

```
mi-canal/
├── config.toml                  # tu configuración
├── projects/
│   └── <video>/project.toml     # un proyecto por video
├── data/raxcs.db                # se crea al correr; también guarda la caché y tus pares
└── output/                      # ideas.md, topics.md, investigacion.html, entre-mercados.md, conocimiento.md, radar.md, dashboard.html
```

El repositorio trae su `.gitignore`. Deja fuera `config.toml`, `data/`, `output/`, `projects/`, las bases de datos, las grabaciones (mp4, mov, mkv, wav, mp3, m4a, flac, aac), las carpetas de voces y los `*.segments.json` y `*.cuts.json`. Así tus métricas, tus videos y tu voz no se suben por error.

---

## 11. Instalación y configuración

**Requisitos:**
- Python 3.11 o más nuevo (usa `tomllib`).
- ffmpeg en el PATH, para cortes, volumen, subtítulos quemados, Shorts verticales y algunas pruebas. En Windows: `winget install --id Gyan.FFmpeg -e` y abre una terminal nueva; sin winget, el zip "essentials" de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) con su carpeta `bin` en el PATH. Pasos completos en el [capítulo 1 del tutorial](docs/tutorial/01-instalar.md#instalar-ffmpeg). `raxcs doctor` dice si lo encuentra y si trae los filtros `loudnorm` y `subtitles`.

**Opcionales, todos gratis:**

| Paquete | Para qué | Instalación |
|---|---|---|
| faster-whisper | Transcribir | `pip install ".[transcribe]"` |
| sentence-transformers | Relevancia con embeddings | `pip install ".[embeddings]"` y `use_embeddings = true` |
| Ollama | Borrador de guion local | [ollama.com](https://ollama.com), luego `ollama pull llama3.1:8b` |

`pip install ".[all]"` instala los dos paquetes de Python a la vez.

**Pasos:**

```bash
git clone https://github.com/raxinlab/rax-content-system.git
cd rax-content-system
pip install .                                 # instala el comando raxcs
python -m unittest discover -s tests -t .     # comprueba que todo funciona

raxcs init mi-canal                           # crea config.toml y un proyecto de ejemplo
cd mi-canal
raxcs doctor                                  # revisa Python, config, base de datos y herramientas
```

`raxcs` busca la configuración en este orden: `--config ruta.toml`, la variable `RAXCS_CONFIG`, `./config.toml` y, si no hay ninguna, la plantilla de ejemplo. Las rutas del archivo se leen relativas a su carpeta.

**Qué editar en `config.toml`:**

| Sección | Qué poner |
|---|---|
| `[channel]` | `name`, el nombre que sale en el panel |
| `[niche]` | `description` y `own_titles` (tu perfil para TF-IDF), `keywords` con su peso, `exclude` |
| `[sources]` | Canales de YouTube de referencia (la lista empieza vacía), búsquedas de HN y GitHub, tus CSV |
| `[topics]` | Temas a vigilar: nombre = título exacto del artículo en Wikipedia en español |
| `[idiomas]` | `principal = "es"` y `otros = ["en"]` (por ahora, solo esa pareja); `investigar` = idiomas por defecto de `investigar`; `region_en` = país de la oferta en inglés (vacío = sin país); `[idiomas.pares]` = tus pares confirmados, `"inglés" = "español"` |
| `[conocimiento]` | `archivo` = tu copia de la base (`raxcs conocimiento --copiar`); vacío = la que trae raxcs |
| `[mix]` | `evergreen_share = 0.8`, `slate_size` |
| `[scoring]` | Pesos y vidas medias; `use_embeddings` |
| `[shorts]` | `hook_words`, palabras extra que hacen buen gancho en tu nicho |
| `[goal]` | `monthly_views_target` (tu meta), `hours_per_week` (tu presupuesto de tiempo), escenarios hipotéticos |

`raxcs doctor` avisa si algo falta o tiene un tipo equivocado.

**Programar la búsqueda semanal (opcional):**

```bash
# cron (Linux/macOS): lunes 7:00
0 7 * * 1 cd /ruta/mi-canal && raxcs ideas && raxcs topics
```

En Windows, usa el Programador de tareas con la misma línea.

---

## 12. Referencia de comandos

Todos los comandos se escriben como `raxcs <comando>` (o `python -m raxcs <comando>`). Opciones globales: `--config ruta.toml` usa otro archivo de configuración y `--version` muestra la versión.

Donde dice `<proyecto>` puedes poner el nombre de una carpeta en `projects/`, la ruta a esa carpeta o la ruta al `project.toml`.

| Comando | Argumentos | Qué hace |
|---|---|---|
| `init` | `[carpeta] [--force]` | Crea `config.toml` y un proyecto de ejemplo |
| `new` | `<nombre> [--title "..."]` | Crea `projects/<nombre>/project.toml` desde la plantilla |
| `doctor` | | Revisa Python, config, base de datos y herramientas opcionales |
| `ideas` | `[--offline] [--csv a.csv b.csv] [--top 25] [--out archivo]` | Junta, puntúa y selecciona ideas según la mezcla evergreen/tendencia → `output/ideas.md` |
| `topics` | `[--series serie.json] [--offline] [--sin-cache]` | Estable o pico por tema → `output/topics.md`. Con `--offline`, solo los temas de `--series`, sin internet. Reusa lo descargado (caché); `--sin-cache` descarga todo de nuevo |
| `outliers` | `[--channel @a @b] [--rss a.xml] [--subs s.csv] [--min-x 3] [--min-views 5000] [--min-age 7] [--evergreen-dias 90] [--biblioteca 200] [--orden mediana\|suscriptores] [--top 20] [--hoy AAAA-MM-DD] [--offline]` | Videos atípicos, recientes y evergreen → `output/outliers.md` y `outliers.csv` (para `ideas --csv`). Con `YOUTUBE_API_KEY`, lee la biblioteca y los suscriptores de cada canal |
| `investigar` | `[--channel …] [--rss …] [--subs …] [--min-x …] [--min-views …] [--min-age …] [--evergreen-dias …] [--biblioteca …] [--orden …] [--top …] [--hoy …] [--offline]`, como `outliers`, más `[--tema t1 t2] [--sugerencias s.json] [--expandir] [--series s.json] [--busqueda b.json] [--dias 90] [--min-rompen 3] [--audiencia a.csv] [--idiomas es en] [--tema-en t1 t2] [--sin-cache]` | Página de investigación: atípicos, búsquedas, vacíos y tu audiencia → `output/investigacion.html`. Con `--idiomas es en`, investiga en los dos idiomas y suma la sección Entre mercados y `output/entre-mercados.md` |
| `pares` | `[--agregar INGLES ESPANOL] [--quitar INGLES ESPANOL] [--importar audiencia.csv] [--probar TERMINO] [--de en\|es] [--offline] [--sin-cache]` | Sin opciones, lista los pares inglés-español y su origen. Agrega o quita uno, importa las búsquedas de tu audiencia o prueba cómo se traduce y valida un término |
| `evergreen` | `[--channel …] [--rss …] [--subs …] [--min-x …] [--min-views …] [--min-age …] [--evergreen-dias …] [--biblioteca …] [--orden …] [--top …] [--hoy …] [--offline]`, como `outliers` (aquí `--evergreen-dias` sale de `evergreen.min_age_days` y `--top` es 200), más `[--titulos ideas.csv] [--tema t1 t2] [--series s.json] [--busqueda b.json]` | Criterios de evergreen, veredicto de cada video y de cada tema, y tu mezcla medida y declarada frente a `mix.evergreen_share` → `output/evergreen.md` |
| `studio-import` | `<archivo.txt \| -> [--fecha AAAA-MM-DD] [--top 10]` | Guarda lo copiado de YouTube Studio > Investigación en `output/studio/investigacion-AAAA-MM-DD.csv` y un resumen `.md`; nunca pisa una copia anterior |
| `brief` | `<proyecto> [--llm ollama] [--model nombre] [--prompt-lang en\|es] [--medir-prompts]` | Brief, prompt y borrador. El prompt va en inglés por defecto y pide la respuesta en el idioma del video; `--medir-prompts` compara caracteres y, con Ollama, tokens |
| `transcribe` | `<video> [--model small] [--lang es\|en\|auto] [--out base]` | Transcripción y subtítulos; `--lang auto` deja que Whisper detecte el idioma |
| `cut` | `<video> [--noise -35] [--min-silence 0.6] [--render]` | Lista de cortes y video cortado |
| `chapters` | `<proyecto> <segments.json>` | Capítulos y candidatos a Shorts |
| `shorts` | `<proyecto> [grabación] [--n 1 2] [--segments s.json] [--render] [--quemar] [--tamano 11]` | Subtítulos de cada Short y, con `--render`, video vertical 1080×1920; con `--quemar`, también `shortN.subs.mp4` con el texto en la imagen |
| `volumen` | `<archivo> [archivo…] [--lufs -14] [--tp -1.5] [--out salida] [--solo-medir]` | Volumen parejo con `loudnorm` de ffmpeg en dos pasadas; muestra el volumen antes y después medido por ffmpeg; nunca escribe sobre el original |
| `quemar` | `<video> <subs.srt> [--out salida.mp4] [--tamano 16]` | Dibuja los subtítulos dentro de la imagen; deja `<video>.subs.mp4` |
| `resolve` | `<proyecto> <segments.json> [--cuts cuts.json] [--clip nombre.mp4] [--fps 30]` | Archivos para importar en DaVinci Resolve |
| `publish` | `<proyecto> [--strict]` | Paquete de subida revisado; con `--strict`, termina con error si hay algo por corregir |
| `dashboard` | `<csv> [--period A..B] [--experiments csv] [--out html]` | Importa métricas y genera el panel |
| `horas` | `[<proyecto> <etapa> <horas>] [--terminado]` | Registra horas reales; sin argumentos muestra el resumen. Etapas: `ideas, guion, grabacion, edicion, miniatura, publicacion, shorts, analisis` |
| `goal` | `[--csv studio.csv [--period A..B]] [--target n] [--v ...] [--per-month ...] [--growth %] [--hours-week n] [--escenarios]` | Proyección declarada hacia la meta. `--period` dice qué rango exportaste, para medir `v` bien |
| `conocimiento` | `[--tema texto] [--aplica brief\|publish\|evergreen\|…] [--plataforma youtube\|tiktok\|…] [--tipo oficial\|…] [--revisar-fuentes] [--marcar-revisado FUENTE] [--nota texto] [--guardadas paginas.json] [--offline] [--sin-cache] [--copiar archivo.toml] [--hoy AAAA-MM-DD]` | Lo que se sabe de cómo recomienda YouTube, con fuente, fecha y confianza → `output/conocimiento.md`. Filtra por tema, comando, plataforma o tipo. `--revisar-fuentes` compara las páginas oficiales y el blog con la copia anterior (con `--offline`, desde `--guardadas`); `--marcar-revisado` cierra los cambios de una fuente; `--copiar` hace tu copia editable |
| `radar` | `[--fuentes youtube hackernews arxiv noticias github wikipedia] [--tema t1 t2] [--tema-en t1 t2] [--horas 48] [--channel @a @b] [--rss a.xml] [--guardado radar-items.json] [--series s.json] [--offline] [--hoy AAAA-MM-DDTHH:MM] [--top 5] [--sin-cache] [--programar] [--cada 4] [--sin-relevancia] [--umbral 0.4] [--probar "título"] [--marcar URL si\|no] [--calibrar [DIAS]]` | Radar de tendencias → `output/radar.md`, `radar-resumen.txt` y `radar-items.json`: videos que despegan, tus temas en varias fuentes, temas emergentes y el pico de ayer en Wikipedia. Cada revisión se compara con las anteriores. `--programar` muestra la línea para correrlo cada `--cada` horas, sin programar nada. Solo cuenta lo de tu nicho (sección 5 y `output/radar-relevancia.csv`); `--sin-relevancia` cuenta todo. `--probar` da el puntaje de un título, `--marcar` enseña con tus decisiones y `--calibrar` compara umbrales con lo ya leído |
| `hechos` | `importar` · `buscar palabras… [-n 8]` · `usar NÚMERO --proyecto projects/… --texto "tu frase" [--seccion "título"]` · `lista` | Biblioteca de hechos de las páginas que guardaste en `fuentes/` (Ctrl+S, PDF o notas): `importar` lee la carpeta; `buscar` muestra los mejores pasajes con los números en negrita → `output/hechos.md`; `usar` escribe tu frase con su fuente en `[[facts]]` del proyecto; `lista` muestra las fuentes y lo que les falta |
| `audiencia` | `[--exportacion CSV] [--tarjetas tarjetas.csv] [--busquedas audiencia.csv] [--supuesto campo=valor] [--fecha AAAA-MM-DD]` | Perfil de tu audiencia con lo que midió Studio → `output/audiencia.md`: países, edad, género, dispositivo y más de las exportaciones del modo avanzado, las tarjetas de la pestaña Audiencia copiadas a mano y tus búsquedas. Cada lectura queda con su fecha; tus supuestos se comparan con lo medido. Sin opciones, rehace el reporte con lo guardado. `brief` y `formatos` usan lo guardado |
| `formatos` | `[--studio CSV] [--rss archivo.xml] [--channel @canal] [--csv archivo.csv] [--offline] [--hoy AAAA-MM-DD] [--min-canales 3] [--min-videos 3] [--max-comun 0.4] [--probar "título"] [--sin-relevancia] [--top 15]` | Formatos de título que usan 3 canales o más → `output/formatos.md` y `output/formatos.csv`. Sin fuentes, usa todos tus `studio-import` y el RSS de `sources.youtube_channels`. Dos listas: de tu nicho (encaje con la relevancia de la 0.10) y de fuera para adaptar. `--probar` muestra las frases y el esqueleto de un título |
| `series` | `[--studio CSV] [--rss archivo.xml] [--channel @canal] [--csv archivo.csv] [--playlist ID] [--playlist-rss archivo.xml] [--min-episodios 3] [--offline] [--hoy AAAA-MM-DD]` | Series de un canal: títulos numerados (parte, ep., día, #) o listas de reproducción → `output/series.md`, con ritmo, si sigue activa y último ÷ primero |
| `actualizar` | `[--revisar] [--completar-config] [--remoto dueño/repo] [--rama master] [--carpeta ruta] [--sin-pip]` | Trae la versión nueva de GitHub: compara versiones y muestra lo nuevo del CHANGELOG, revisa que el clon no tenga cambios tuyos, `git pull --ff-only`, `pip install .` con los extras que ya tienes y `doctor`. Lista las opciones nuevas del ejemplo que tu `config.toml` no tiene; `--completar-config` agrega las secciones que faltan, con una copia de tu archivo en `privado/`. `--revisar` no cambia nada |
| `platforms` | | Estado de cada plataforma |

**Códigos de salida:** `0` si todo salió bien, `2` si hay un error que puedes corregir (archivo que falta, TOML inválido, columna desconocida). El error sale en una sola línea, sin traza de Python.

**Exportar de YouTube Studio:**

1. Ve a Analytics y abre el Modo avanzado.
2. Elige la pestaña Contenido y el rango de fechas.
3. Pulsa Exportar y elige CSV.
4. El zip trae `Datos de la tabla.csv` (o `Table data.csv`). Pásalo a `dashboard` con `--period` y el rango que elegiste.

Si una columna no se reconoce, sale como "sin dato". Agrega su nombre en `ALIASES` de `raxcs/analytics.py`.

**CSV de ideas (por ejemplo, de vidIQ):**

```
title,url,engagement,competition,kind,published,metric
"cómo funciona un score de crédito",,<número de tu export>,<0-100>,evergreen,,búsquedas/mes vidIQ
```

- Solo `title` es obligatoria. Una celda vacía queda como "sin dato".
- Los números pueden venir como `5400`, `5,400`, `5.400`, `4,5` o `35%`.
- `competition` acepta 0–1 o 0–100.
- `published` es una fecha ISO. Si el CSV no tiene esa columna (una lista de palabras clave), la frescura no se cuenta como dato faltante.

---

## 13. Formato de un proyecto de video

`raxcs new <nombre>` crea `projects/<nombre>/project.toml` desde la plantilla. Sus campos:

```toml
[video]
working_title = "..."
kind = "evergreen"            # evergreen | trend
target_minutes = 10
voice = "real"                # real | clone_fixes | clone_main (ver sección 14)
finance_topic = false         # true agrega "Contenido educativo. No es asesoría financiera."
language = "Español"
promise = "Qué se lleva el espectador"
demo = "Qué se ve funcionando en pantalla"          # obligatorio para publicar
own_take = "Tu opinión o conclusión propia"         # obligatorio para publicar
hook = "Primeros 30 segundos"
title_options = ["...", "...", "..."]               # cada uno de 100 caracteres o menos
tags = ["...", "..."]
description_lead = "..."
disclaimer = "..."

[links]                       # los que tengan valor salen en la descripción
demo = "https://..."
repo = "https://github.com/..."
site = "https://..."
linkedin = "https://..."

[[sections]]                  # al menos una; la primera empieza en 0
start = 0                     # segundos, según tu plan
title = "..."
cues = ["palabra", "frase"]   # palabras que dirás al empezar la sección
notes = "..."
show = "Qué se ve en pantalla"

[[sources]]
label = "..."
url = "https://..."
```

**Reglas que se revisan al leer el proyecto:** `working_title` no puede estar vacío; `kind` y `voice` deben tener un valor permitido; `title_options` y `tags` son listas de textos; cada sección necesita `start` en segundos y `title`, y empieza después de la anterior; cada fuente necesita `label` y una url http(s). Si algo falla, el comando dice qué y termina con código 2.

---

## 14. Voz, IA y reglas de YouTube

Esto es lo que dicen las páginas de YouTube, leídas el 17 de diciembre de 2026. Revísalas, porque cambian:

- **Divulgación de IA:** clonar tu propia voz para voz en off o doblaje **no** obliga a marcar "Uso de IA". Tampoco usar IA para guiones, títulos, miniaturas, subtítulos o ideas. Sí hay que marcarlo con personas, hechos o escenas realistas alterados o sintéticos ([ayuda de YouTube](https://support.google.com/youtube/answer/14328491?hl=en)).
- **Contenido no auténtico:** no se monetizan los videos hechos con plantillas, los repetitivos ni los de IA sin perspectiva propia ([política del YPP](https://support.google.com/youtube/answer/1311392?hl=en)).
- **Finanzas, salud y temas legales:** en julio de 2026, YouTube aclaró que no monetiza "personas de IA" de gente real hablando de esos temas ([TechCrunch](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/)).

**Cómo lo aplica el sistema (`video.voice`):**

| Valor | Uso | Lo que hace `publish` |
|---|---|---|
| `real` | Tu voz grabada | Nada que marcar |
| `clone_fixes` | Una versión sintética de tu propia voz arregla frases sueltas | No hace falta marcar; es opcional |
| `clone_main` | Una versión sintética de tu propia voz narra buena parte del video | Agrega a la descripción: *"Parte de la narración usa una versión de mi voz generada con IA, con mi consentimiento."* Marcar "Uso de IA" es opcional; con `finance_topic = true` recomienda marcarlo |

Usa solo tu propia voz, o una voz con permiso escrito de su dueño.

**Opción gratis:** Chatterbox (licencia MIT, uso comercial permitido; conviene una GPU NVIDIA). Se evitaron XTTS-v2 y F5-TTS porque sus modelos tienen licencias no comerciales.

---

## 15. Pruebas

```bash
python -m unittest discover -s tests -t .
```

Hay 246 pruebas. No usan internet: trabajan con los datos inventados de `tests/fixtures/`. Las que usan ffmpeg se saltan si no está instalado. GitHub Actions las corre en Python 3.11, 3.12 y 3.13 en cada push.

**Qué cubren:**
- Puntaje y selección, con y sin fecha.
- Clasificación evergreen o tendencia, por palabras completas.
- Series estables frente a picos.
- z robusto, TF-IDF, velocidad y aceleración.
- Lectura de números (`parse_number`) y de fechas (`parse_date`) en inglés y en español.
- Validación de proyectos y de la configuración.
- Panel y paquete de subida, con `--strict`.
- Capítulos y Shorts.
- Detección de silencios y render vertical 1080×1920 con ffmpeg de punta a punta.
- Volumen: la meta se alcanza dentro de 1 LU y lo que se imprime es lo que mide ffmpeg; el silencio da "sin dato", no un número; nunca escribe sobre el original.
- Subtítulos quemados con rutas que tienen espacios, en videos y en Shorts verticales.
- Videos atípicos: mediana del canal, suscriptores, recientes y evergreen, "sin dato" con su motivo; oferta, señales y audiencia; la clave de la API nunca sale en pantalla.
- Dos idiomas: el orden de la traducción, un par tuyo que nunca se rebaja, la validación con variantes, "sin validar" cuando el autocompletar no responde, las búsquedas de tu audiencia aunque no tengan traducción, y la regla entre mercados con "sin dato" cuando falta un lado.
- Base de conocimiento: el archivo valida; cada dato tiene fuente con fecha; las oficiales son solo de YouTube; otra plataforma nunca es transferencia directa; citas de 15 palabras o menos; la regla de confianza en cada caso; filtros; fuentes viejas por fecha; un script que cambia no cuenta como cambio; detección de un párrafo nuevo y de una entrada relevante del blog; `--marcar-revisado`; tu copia con `--copiar`; las secciones del brief y el paquete; el aviso de mayúsculas.
- Radar: cada fuente se lee de su formato real (guardado); arXiv espera 3 segundos entre descargas reales; un término que falla no detiene la fuente; la interpolación nunca extrapola; veces la mediana del canal desde la primera revisión y veces el inicio normal desde el historial; "sin dato" con su motivo; el ritmo solo con días revisados; temas emergentes de varias fuentes, sin tus términos y sin palabras comunes; el pico de un día; `--programar` no ejecuta nada; dos revisiones de práctica de punta a punta y el capítulo 16 con sus salidas reales.
- Relevancia: el lenguaje y la serpiente; términos ambiguos y claros; palabras de sentido que solo actúan junto a su término; indicios combinados; aprendizaje sin votar por sí mismo; palabras comunes que no se aprenden; versiones y sitios; sin contexto; fuentes de confianza; tus marcas desde 5 de cada tipo; embeddings opcionales; la descripción a mitad de peso; la franja de dudosos; `--umbral`; `--calibrar` sin que una marca se califique sola; la huella del perfil y los avisos; lo nuevo fuera del perfil a la vista; una base de la 0.9 que gana su columna nueva; y que el capítulo 17 muestre las salidas reales.
- Caché: reusa dentro del plazo, descarga de nuevo al vencer o con `--sin-cache`, cuenta la cuota ahorrada y nunca guarda la clave de la API.
- Timecode, EDL de cortes, EDL de marcadores y subtítulos movidos para Resolve.
- Modelo de la meta.
- La CLI completa en una carpeta temporal: `init`, `doctor`, `new`, `ideas`, `outliers`, `investigar` (también en dos idiomas), `pares`, `conocimiento`, `radar`, `brief`, `publish`, `horas`, `goal`, `platforms`.
- Los errores: archivo que falta, TOML inválido o columna desconocida terminan con código 2 y un mensaje claro.
- La documentación: cada comando y cada opción aparecen en el tutorial y en la tabla de comandos, ningún enlace está roto, y los comandos del tutorial corren con los archivos de práctica y dan las salidas que muestra.

**Pruebas de la regla de datos:**
- Lo que falta queda "sin dato".
- Una métrica sin fuente o sin fecha se rechaza.
- Los totales dicen en cuántos videos falta el valor.
- `goal` no proyecta sin datos.
- Una plataforma pendiente no adivina columnas.

---

## 16. Límites conocidos

- **Fuentes de internet sin probar en vivo.** La lectura del RSS de YouTube, Hacker News, GitHub y Wikimedia está probada con respuestas guardadas; la conexión real todavía se está probando en uso.
- **Alias de columnas de Studio.** Están escritos para las exportaciones en inglés y en español, pero hay que confirmarlos con tu primera exportación real.
- **Wikipedia no es YouTube.** Mide el interés público, no las búsquedas en YouTube. Combínalo con los datos de vidIQ y con tus propios resultados.
- **El RSS de YouTube trae solo unos 15 videos por canal.** El z robusto por canal es más fiable con más lecturas semanales. Para la tabla evergreen de `outliers` hace falta la clave de la API.
- **El autocompletar no es una API oficial.** Google puede cambiarlo o cortarlo; si pasa, esa parte sale "sin dato".
- **No hay volumen de búsqueda.** Ni Google ni YouTube lo publican. La columna de volumen de tu audiencia es la que copias de Studio.
- **Los números de atípicos no coinciden con los de Studio**, porque Studio no publica su fórmula.
- **`studio-import` solo entiende Studio en español** y la página como se ve hoy. Si Studio cambia cómo se copia, puede dejar tarjetas sin leer; el comando avisa cuáles. Los números son los redondeados que muestra Studio.
- **Velocidad y aceleración** necesitan dos y tres corridas de `ideas`, respectivamente.
- **Los artículos de ejemplo en `[topics]` no se comprobaron en Wikipedia.** Revisa que el título exista antes de usarlos.
- **El recorte vertical de los Shorts es al centro.** Si lo importante está a un lado, ajústalo en Resolve.
- **Voz sintética local:** sin una GPU NVIDIA, Chatterbox es lento en CPU.
- **La API de YouTube solo se usa para investigar.** Tus propias métricas se importan desde los CSV que exportas de Studio.
- **Los archivos de Resolve no se han abierto en Resolve.** El formato sigue el foro de Blackmagic y está cubierto por pruebas, pero todavía se está confirmando en Resolve.
- **Sin scripts en Resolve gratis** desde la versión 21.1. Todo pasa por archivos importados a mano.
- **Las reglas del título son señales, no pruebas.** Un título sin palabras de la lista puede ser evergreen, y uno con "cómo" puede no serlo. Por eso los datos del video deciden cuando existen.
- **El porcentaje evergreen necesita videos de 90 días.** Con RSS solo llegan los últimos 15 videos de cada canal; para medir tu biblioteca hace falta la clave de la API.
- **La demanda en inglés no pasa igual al español.** `investigar --idiomas es en` mide cada idioma aparte y nunca suma sus cifras, pero un tema fuerte en inglés solo dice qué mirar. Lo confirma tu propio video ([5.12](#512-dos-idiomas-idiomaspy-cachepy)).
- **Una traducción puede no ser como se busca en español.** Por eso cada término se valida en el autocompletar, y lo dudoso sale "sin validar". El autocompletar dice que una frase se busca, no cuánto.
- **La traducción automática no se probó instalada.** Argos Translate es opcional y pesado; las pruebas la simulan. Por ahora solo se admite la pareja español (principal) e inglés.
- **La caché devuelve datos de hasta 7 días.** Cada fuente dice la fecha real de su descarga; si necesitas lo de hoy, usa `--sin-cache`.
- **La base de conocimiento no es el algoritmo.** El sistema de recomendaciones de YouTube no es público: la base guarda lo que YouTube declaró y lo que midieron estudios. Los papers de YouTube son de 2016 y 2019, y las páginas de ayuda no tienen fecha.
- **Una página puede salir como cambiada sin cambiar su contenido** si YouTube cambia su diseño. Lee el cambio antes de tocar la base.
- **La vigilancia es limitada.** Solo se vigilan cuatro páginas del Centro de ayuda en inglés y el RSS del blog. Las palabras que marcan una entrada del blog como relevante están en inglés. El canal Creator Insider no se vigila porque no tiene un feed verificado.
- **Algunos estudios son preprints** (sin revisión por pares todavía) y salen con confianza media o baja. Del artículo de Bärtl (2018), de pago, solo se usó su resumen público.
- **El radar detecta en horas, no en minutos.** Ninguna fuente gratis da tendencias en vivo, y Wikipedia publica cada día el día anterior. Corre cada pocas horas en tu computadora: si está apagada, esa revisión no ocurre.
- **El radar solo ve lo que vigila.** Tus canales y tus términos. Cada fuente devuelve como mucho 50 elementos por término (20 en GitHub), así que el ritmo de un término muy popular tiene techo. Noticias y arXiv no traen números de interés: cuentan como presencia.
- **"Veces su inicio normal" tarda semanas en salir.** Hacen falta 3 videos del canal medidos por el radar a la misma edad; depende de cuánto publique el canal. Mientras, sirve "veces la mediana del canal".
- **Los temas emergentes son palabras, no significados.** "IA" e "inteligencia artificial" son temas distintos salvo que los pongas como par.
- **Las fuentes del radar no se probaron en vivo.** Los formatos de Hacker News, arXiv, Google Noticias, GitHub y Wikimedia están probados con respuestas guardadas.
- **La relevancia lee palabras, no significados.** "Python found in a server room" cuenta por "server", y "the most popular language" queda fuera hasta que agregues "language" como palabra de su sentido. Los vocabularios de inicio y los pesos son ajustes iniciales, elegidos con datos inventados. Los embeddings, que entienden frases, son opcionales y no se probaron con el modelo real. La lista completa, con lo que se planea, está en [Pendientes antes del lanzamiento](docs/PENDIENTES.md).
- **Pesos y umbrales iniciales.** Los pesos del puntaje, las vidas medias y los umbrales son decisiones de diseño hasta que se recalibren con tus resultados.

---

## 17. Hoja de ruta

**Ahora (prototipo):**

- [x] Ideas con puntaje, temas estables o en pico, selección evergreen/tendencia
- [x] Brief, transcripción, cortes, capítulos, Shorts y paquete de subida
- [x] Shorts verticales: subtítulos por Short y render 9:16 con ffmpeg
- [x] Panel de métricas con procedencia y modelo de meta
- [x] Archivos para DaVinci Resolve (EDL, marcadores, SRT)
- [x] Instalación con pip, `raxcs init` y `raxcs doctor`
- [x] Errores claros y pruebas automáticas en GitHub Actions
- [x] Tutorial paso a paso con archivos de práctica
- [x] Investigación: videos atípicos recientes y evergreen, búsquedas, vacíos de contenido y audiencia
- [x] Importar lo que copias de la pestaña Investigación de Studio a un CSV local con fecha
- [x] Volumen parejo y subtítulos quemados con ffmpeg
- [x] Investigación en español e inglés a la vez, con pares de términos validados y caché de consultas
- [x] Base de conocimiento de YouTube con fuente, fecha y confianza, vigilancia de las fuentes oficiales y secciones en brief, publish y evergreen
- [x] Radar de tendencias cada pocas horas: seis fuentes, videos que despegan en su primer día, temas en varias fuentes y pico diario de Wikipedia
- [x] Relevancia para tu nicho en el radar: pistas del título y la descripción, sentidos, tus marcas, calibración del umbral y lo nuevo fuera del perfil
- [ ] Cerrar los [pendientes antes del lanzamiento](docs/PENDIENTES.md)
- [ ] Probar las fuentes de internet y la importación en Resolve con un video real
- [ ] Confirmar los alias de columnas con exportaciones reales de Studio
- [ ] Probar la traducción automática instalada y medir los tokens del prompt en inglés con Ollama

**Después:**

- [ ] API de YouTube Analytics para tus propias métricas (gratis; requiere un proyecto de Google Cloud)
- [ ] Importadores de TikTok, Reels, Twitch y Kick, a partir de exportaciones reales
- [ ] Corrida semanal automática con historial de lecturas (el radar ya muestra cómo programarlo)
- [ ] Aviso en el escritorio cuando el radar encuentra algo que despega
- [ ] Recalibrar los pesos del puntaje con resultados reales
- [ ] Panel con la evolución de la meta mes a mes, desde la tabla `metrics`
- [ ] Recorte vertical que siga a la persona en pantalla
- [ ] Plantillas de Fusion o Manim para títulos y gráficas
- [ ] Doblaje a otros idiomas, si los datos de la audiencia lo justifican
- [ ] Vigilar las páginas de ayuda en español y otras fuentes oficiales con un feed verificado

## 18. Privacidad y costos

- **Todo corre en tu computadora.** `raxcs` no sube, no publica y no se conecta a ninguna cuenta: tú decides qué subes. La clave opcional de la YouTube Data API solo lee datos públicos y vive en tu variable de entorno.
- **La caché y tus pares también son privados.** Viven en `data/raxcs.db`, en tu computadora. Lo mismo las copias de las páginas públicas de YouTube que guarda `raxcs conocimiento --revisar-fuentes` para comparar.
- **La base de conocimiento solo lee páginas públicas.** No usa tu cuenta ni manda nada tuyo; se identifica como una herramienta de investigación personal.
- **Tus datos no van al repositorio.** `config.toml`, `data/`, `output/`, `projects/`, tus grabaciones y tus voces están en el `.gitignore` que trae el repositorio.
- **Costo: US$0** con tu voz, las fuentes públicas y DaVinci Resolve gratis. Los servicios de pago (voz sintética comercial, Resolve Studio) son opcionales.

## 19. Licencia

Este proyecto se publica bajo la [PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/).

El texto completo está en [LICENSE](LICENSE).

```
Required Notice: Copyright (c) 2026 Raymond Paradell
```

Puedes usarlo, estudiarlo, modificarlo y compartirlo para fines **no comerciales**. Para cualquier uso comercial, escribe al autor para pedir permiso.

## 20. Contribuir

Los issues y pull requests son bienvenidos, bajo la misma licencia no comercial.

- Corre las pruebas antes de enviar un cambio: `python -m unittest discover -s tests -t .`
- Si cambias un comando, actualiza en el mismo cambio su capítulo del tutorial, la tabla de la [sección 12](#12-referencia-de-comandos) y el [registro de cambios](CHANGELOG.md). Las pruebas de `TestDocs` y `TestTutorialFlow` te avisan si algo quedó atrás.
- No subas datos reales de ningún canal. Los datos de prueba van en `tests/fixtures/` y se marcan como `[EJEMPLO]`.
- Una plataforma nueva necesita una exportación real de esa plataforma para escribir su importador. Sin ella, queda como pendiente y no adivina columnas.
