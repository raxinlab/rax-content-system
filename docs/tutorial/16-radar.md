# 16. Radar de tendencias

[Tutorial](README.md) · Anterior: [Lo que se sabe de cómo recomienda YouTube](15-conocimiento.md) · Siguiente: [Relevancia para tu nicho](17-relevancia.md)

`raxcs topics` y `raxcs outliers` te dicen qué funcionó la semana pasada. `raxcs radar` busca lo que **empieza** a moverse: lee varias fuentes en una pasada, cada pocas horas, y compara cada revisión con las anteriores. Es lo que hace Feedly con sus "tendencias", hecho con fuentes gratis y con cada número explicado.

Escribe `output/radar.md` con cuatro partes:

1. **Videos que despegan:** videos de menos de 48 horas de los canales que vigilas, comparados con lo normal de su canal.
2. **Tus temas en varias fuentes:** cuántas fuentes hablan de cada término tuyo y si hablan más que en los días anteriores.
3. **Temas emergentes:** palabras que aparecen en varias fuentes a la vez sin que las hayas buscado.
4. **Wikipedia, pico de ayer:** el interés del último día publicado frente a los 90 anteriores.

## Antes de empezar: horas, no minutos

Las fuentes gratis no tienen un "en vivo". El RSS de YouTube y las búsquedas se actualizan cada pocas horas, y Wikipedia publica cada día el día anterior. Por eso el radar detecta un tema en horas, no en minutos. Comparado con `topics`, que mira la última semana, ya es un salto: un video que despega se ve el primer día, no el séptimo.

## Las fuentes

| Fuente | Qué lee | Qué número trae | Límite que respeta |
|---|---|---|---|
| YouTube | El RSS de cada canal de `sources.youtube_channels`: sus ~15 videos más nuevos | Vistas | Una lectura por canal en cada revisión; las vistas no se guardan en caché |
| Hacker News | Las historias más nuevas de cada término en inglés (búsqueda de Algolia) | Puntos | Algolia permite 10,000 consultas por hora; el radar hace una por término |
| arXiv | Los papers más nuevos de cada término en inglés | Ninguno: arXiv no publica lecturas | arXiv pide una consulta cada 3 segundos y una conexión a la vez: el radar espera 3.1 segundos |
| Google Noticias | El RSS de búsqueda del último día, en español con tus términos y en inglés con los pares | Ninguno | Para uso personal en un lector de feeds, que es lo que es esto |
| GitHub | Repositorios creados en los últimos 7 días, por estrellas | Estrellas | Sin cuenta, unas 10 búsquedas por minuto: el radar espera 6 segundos |
| Wikipedia | Las vistas diarias de los artículos de `[topics]` | Vistas | La API pública de Wikimedia |

**¿Y Reddit?** No está, a propósito. Reddit cerró sus feeds RSS en noviembre de 2026 y cierra el acceso a su API a las aplicaciones no registradas (enero de 2027) y al público (marzo de 2027). Leerlo de otra forma iría contra sus condiciones.

**¿Y Google Trends?** Tampoco. No tiene una API oficial; las herramientas que lo leen copian la página, y Google puede cortarlas sin aviso.

## Práctica: la mañana

Los archivos de práctica imitan un día: un canal de IA leído a las 08:00 y a las 16:00 del 15 de diciembre, más noticias, Hacker News, arXiv, GitHub y Wikipedia guardados. Todo es inventado.

```bash
raxcs radar --offline --guardado ../rax-content-system/docs/tutorial/practica/radar/fuentes.json --rss ../rax-content-system/docs/tutorial/practica/radar/manana/canal-ia.xml --series ../rax-content-system/docs/tutorial/practica/radar/wikipedia.json --tema "búsqueda binaria" python --hoy 2026-12-15T08:00
```

```
Radar 2026-12-15 08:00 UTC, últimas 48 horas, 20 elementos de 6 fuentes.
2 de tus temas en 2 fuentes o más:
- python (5 fuentes, 6 menciones)
- búsqueda binaria (3 fuentes, 3 menciones)
2 temas emergentes:
- gemma (4 fuentes, 5 menciones)
- python 3.15 (3 fuentes, 3 menciones)
1 pico en Wikipedia:
- python (2026-12-14: 2,650 vistas, 2.21x su mediana)
```

`--offline` no lee internet: usa solo los archivos. `--hoy` hace la revisión como si fuera esa fecha y hora (UTC), para que la práctica salga igual cualquier día. Con tus datos no lo pongas.

### 1. Videos que despegan

| Despega | Video | Canal | Edad | Vistas | Vistas por hora | Veces su inicio normal | Veces la mediana del canal |
|---|---|---|---|---|---|---|---|
| no | [(EJEMPLO) Gemma 4 corre en tu laptop: lo probé con Python](https://www.youtube.com/watch?v=EJEMPLOrad0006) | canal-ia | 12 h | 3,100 | sin dato (hace falta una revisión anterior) | sin dato (0 videos del canal medidos a las 12 h; hacen falta 3) | 0.53x |

Dos comparaciones, porque cada una sirve en un momento distinto:

- **Veces la mediana del canal** = vistas ahora ÷ mediana de los videos del canal que tienen 7 días o más. Funciona desde la primera revisión. Esos videos viejos tuvieron más tiempo para juntar vistas, así que esta medida **subestima** a un video joven, nunca lo infla. Si ya pasa de 1x, es seguro que despegó.
- **Veces su inicio normal** = vistas ahora ÷ mediana de las vistas que tenían los videos anteriores del canal **a la misma edad**. Es la comparación justa, pero necesita que el radar haya medido videos anteriores del canal durante sus primeras horas. Por eso sale "sin dato" las primeras semanas.
- **Vistas por hora** necesita dos revisiones con al menos una hora de diferencia.

Un video **despega** con 500 vistas o más y, además, 2 veces su inicio normal o más, o ya más que la mediana del canal. A las 08:00 el video de Gemma tiene 12 horas y la mitad de lo que saca un video normal del canal: todavía no.

### 2. Tus temas en varias fuentes

| Tema | YouTube | Hacker News | arXiv | Google Noticias | GitHub | Wikipedia ayer | Fuentes | Ritmo | Ejemplo |
|---|---|---|---|---|---|---|---|---|---|
| python | 1 | 2 | 0 | 1 | 2 | z +25.1 (pico) | **5** | sin dato (0 días anteriores revisados; hacen falta 3) | [(EJEMPLO) Python 3.15 llega sin el candado global](https://example.com/noticias/python-315) |
| búsqueda binaria / binary search | 0 | 1 | 1 | 1 | 0 | z +1.7 | **3** | sin dato (0 días anteriores revisados; hacen falta 3) | [(EJEMPLO) Learned indexes beat binary search on sorted arrays](http://arxiv.org/abs/2612.00001v1) |

- Cada término en español va con su par en inglés de `[idiomas.pares]` (capítulo 5): "búsqueda binaria" busca también "binary search". Las fuentes en inglés (Hacker News, arXiv, GitHub) solo se consultan con términos en inglés.
- **Fuentes** cuenta las fuentes con al menos un elemento. Wikipedia cuenta si ayer tuvo un pico.
- **Ritmo** = menciones de las últimas 24 horas ÷ mediana por día de los 7 días anteriores. Solo cuenta los días que el radar revisó (una revisión dentro de las 24 horas siguientes al día). Hacen falta 3 de esos días. Así, un día en que tu computadora estuvo apagada no parece un día sin menciones.

### 3. Temas emergentes

| Tema | Fuentes | Menciones | Nuevo | Ejemplos |
|---|---|---|---|---|
| gemma | 4 (YouTube, Hacker News, Google Noticias, GitHub) | 5 | sin dato (primera revisión) | … |
| python 3.15 | 3 (Hacker News, Google Noticias, GitHub) | 3 | sin dato (primera revisión) | … |

Nadie buscó "gemma", pero sale en un video, dos historias de Hacker News, una noticia y un repositorio a la vez. Esa coincidencia es la señal. Cómo se encuentra:

1. Toma las palabras y las frases de dos palabras de cada título, sin tildes ni palabras vacías ("de", "the", "nuevo", "video").
2. Quita tus términos de búsqueda: "python" sale en casi todo porque lo buscaste, y eso no dice nada.
3. Quita las palabras que están en más de la mitad de los títulos.
4. Se queda con las que salen en 2 fuentes o más (`min_fuentes`).
5. Si una frase repite casi los mismos elementos que otra más fuerte, se juntan.

El orden es por fuentes, luego frases antes que palabras sueltas, luego menciones. No hay un puntaje combinado.

### 4. Wikipedia: pico de ayer

| Tema | Día | Vistas | Mediana de 90 días | Veces la mediana | z | Pico |
|---|---|---|---|---|---|---|
| python | 2026-12-14 | 2,650 | 1,200 | 2.21 | +25.1 | **sí** |
| búsqueda binaria | 2026-12-14 | 339 | 297 | 1.14 | +1.7 | no |

El mismo z robusto del capítulo 4, pero con **un día** en vez de una semana: el último día publicado contra los 90 anteriores. Un pico de un día se ve al día siguiente. `topics` sigue usando la semana, porque allí la pregunta es otra: si la demanda es estable.

## Práctica: la tarde

Corre de nuevo, con el mismo canal leído a las 16:00:

```bash
raxcs radar --offline --guardado ../rax-content-system/docs/tutorial/practica/radar/fuentes.json --rss ../rax-content-system/docs/tutorial/practica/radar/tarde/canal-ia.xml --series ../rax-content-system/docs/tutorial/practica/radar/wikipedia.json --tema "búsqueda binaria" python --hoy 2026-12-15T16:00
```

```
Radar 2026-12-15 16:00 UTC, últimas 48 horas, 20 elementos de 6 fuentes.
1 video despega:
- [EJEMPLO] Gemma 4 corre en tu laptop: lo probé con Python (canal-ia, 20 h, 1.25x la mediana de su canal)
```

| Despega | Video | Canal | Edad | Vistas | Vistas por hora | Veces su inicio normal | Veces la mediana del canal |
|---|---|---|---|---|---|---|---|
| **sí** | [(EJEMPLO) Gemma 4 corre en tu laptop: lo probé con Python](https://www.youtube.com/watch?v=EJEMPLOrad0006) | canal-ia | 20 h | 7,400 | 538 | sin dato (0 videos del canal medidos a las 20 h; hacen falta 3) | 1.25x |
| no | [(EJEMPLO) Big O sin miedo: la notación que todos preguntan](https://www.youtube.com/watch?v=EJEMPLOrad0007) | canal-ia | 14 h | 900 | 63 | sin dato (1 video del canal medido a las 14 h; hacen falta 3) | 0.15x |

Qué cambió:

- **Vistas por hora:** (7,400 − 3,100) ÷ 8 horas = 538. Hacía falta la revisión de la mañana.
- **El video de Gemma despega:** con 20 horas ya pasó lo que saca un video normal del canal en una semana o más (1.25x).
- **El inicio normal empieza a llenarse:** el radar midió el video de Gemma a las 12 y a las 20 horas, así que sabe cuántas vistas tenía a las 14 horas (interpolando entre esas dos lecturas reales). Por eso el video de Big O dice "1 video del canal medido a las 14 h". Con 3 videos, sale el número.
- **Temas emergentes:** la columna Nuevo ya dice "no" para gemma, porque salió en la revisión anterior. Un tema que aparece por primera vez sale "sí".

Juntando las cuatro partes: un video de tu nicho sobre Gemma despega en su primer día, el mismo tema sale en Hacker News, en una noticia y en GitHub, y la gente busca más sobre Python en Wikipedia. Eso es lo que el radar te pone delante. Si vale un video tuyo lo decides tú: una tendencia es el 20 % de tu mezcla, y el video necesita tu demo y tu opinión (capítulo 6).

## Solo lo de tu nicho

Desde la 0.10, cada elemento recibe además un puntaje de relevancia para tu nicho, y solo cuenta lo que es de tu nicho: una noticia de una pitón en Florida ya no suma menciones a "python". En la práctica de este capítulo todo es de programación, así que las tablas no cambian; la sección 5 del reporte muestra el puntaje de cada elemento. Cómo funciona y cómo afinarlo está en el [capítulo 17](17-relevancia.md).

## Lo que deja cada revisión

| Archivo | Qué es |
|---|---|
| `output/radar.md` | El reporte completo, con las fuentes y su fecha al final |
| `output/radar-resumen.txt` | El resumen corto, el mismo que sale en pantalla |
| `output/radar-items.json` | Lo que se leyó, menos YouTube. Para repetir la revisión sin internet: `raxcs radar --offline --guardado output/radar-items.json` |
| `data/raxcs.db` | Las revisiones, los elementos y las vistas de cada video, para comparar la siguiente vez |

## Con tus datos

### Configurar

Agrega una sección `[radar]` a tu `config.toml`. Todo es opcional: sin ella, el radar usa los términos de `[research]` (o de `[topics]`) y los pares de `[idiomas.pares]`.

```toml
[radar]
temas = ["inteligencia artificial", "python", "fintech"]     # en español: Google Noticias en español
temas_en = ["artificial intelligence", "python", "fintech"] # en inglés: Hacker News, arXiv, GitHub y noticias en inglés
fuentes = ["youtube", "hackernews", "arxiv", "noticias", "github", "wikipedia"]
arxiv_categorias = ["cs.LG", "q-fin.ST"]  # opcional: solo papers de estas categorías
region = "DO"                              # país de Google Noticias en español
ventana_horas = 48
cada_horas = 4                             # para --programar
min_fuentes = 2                            # un tema cuenta si sale en 2 fuentes o más
min_vistas = 500                           # un video necesita esto para despegar
min_x_inicio = 2.0                         # veces su inicio normal para despegar
min_historial = 3                          # videos del canal medidos a la misma edad
min_z_dia = 3.0                            # pico de Wikipedia
```

Los canales son los mismos de `[sources] youtube_channels`, y los artículos de Wikipedia, los de `[topics]`. Para que un término en inglés y uno en español cuenten como el mismo tema, ponlos como par en `[idiomas.pares]`.

### Revisar

```bash
raxcs radar
```

Si una fuente no responde, o responde para unos términos y no para otros, avisa y sigue. En la sección Fuentes del reporte dice cuántos elementos trajo cada una, cuándo se leyó y qué términos fallaron. Nada se rellena. Lo descargado se reusa por poco tiempo (una hora para Hacker News, Google Noticias y GitHub; seis horas para arXiv y Wikipedia); `--sin-cache` descarga todo de nuevo.

Para probar unos términos sin tocar el config: `--tema` (español) y `--tema-en` (inglés). Para leer solo algunas fuentes: `--fuentes youtube wikipedia`. Para otra ventana: `--horas 24`.

### Que corra solo cada pocas horas

El radar sirve si corre seguido: el ritmo y el inicio normal se construyen con revisiones de días anteriores. `--programar` te muestra la línea para hacerlo, y **no programa nada**:

```bash
raxcs radar --programar
```

```
Windows (Programador de tareas), en una terminal:

schtasks /Create /SC HOURLY /MO 4 /TN "raxcs radar" /TR "cmd /c cd /d \"C:\ruta\mi-canal\" && \"C:\ruta\python.exe\" -m raxcs radar --config \"C:\ruta\mi-canal\config.toml\" >> output\radar.log 2>&1"

Para quitarla: schtasks /Delete /TN "raxcs radar" /F
...
No se programó nada: copia la línea si quieres que corra sola. Tu computadora tiene que estar prendida.
```

Las rutas que veas serán las tuyas. Copia la línea de Windows en una terminal y la tarea corre cada 4 horas (`--cada 3` para cada 3). Necesitas haber instalado raxcs con `pip install .` (capítulo 1), porque la tarea corre desde tu carpeta de trabajo. Cada revisión deja el resumen en `output/radar.log` y `output/radar-resumen.txt`.

Si la computadora está apagada, esa revisión no ocurre, y el ritmo cuenta ese día como no revisado en vez de como un día sin menciones.

### Cada cuánto, y cuánto tarda en servir

| Desde | Qué ya funciona |
|---|---|
| La primera revisión | Veces la mediana del canal, tus temas por fuente, temas emergentes y el pico de Wikipedia |
| La segunda | Vistas por hora y "Nuevo" en los temas emergentes |
| 3 días con revisiones | El ritmo de tus temas |
| Unas semanas cada 4 horas | Veces el inicio normal: hacen falta 3 videos del canal medidos a la misma edad, y depende de cuánto publique cada canal |

## Los límites de esto

- **Horas, no minutos.** Ninguna fuente gratis da tendencias en vivo.
- **Lo que no se busca no se ve.** El radar solo lee tus canales y tus términos. Un tema emergente tiene que salir en títulos de esas búsquedas o de esos canales.
- **Los conteos tienen techo.** Cada fuente devuelve como mucho 50 elementos por término (20 en GitHub). Un término muy popular llena ese techo y su ritmo deja de crecer.
- **Palabras, no significados.** "IA" y "inteligencia artificial" son temas distintos para la parte emergente, salvo que los pongas como par. Un nombre propio, como el de un modelo, se junta solo en los dos idiomas.
- **Noticias y arXiv no tienen números de interés.** Solo cuentan como presencia.
- **El RSS de YouTube trae unos 15 videos por canal.** Un canal que publica muy seguido puede tener pocos videos de 7 días o más en el feed, y entonces la mediana del canal sale "sin dato".
- **Los umbrales son ajustes iniciales:** 2 fuentes, 500 vistas, 2x, z de 3. Cámbialos en `[radar]` cuando veas qué te sirve.
