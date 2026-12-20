# 2. Configurar tu nicho

[Tutorial](README.md) · Anterior: [Instalar](01-instalar.md) · Siguiente: [Encontrar ideas](03-ideas.md)

`config.toml` le dice al sistema de qué trata tu canal, dónde buscar ideas y cuál es tu meta. Todo lo que trae al principio es un ejemplo de un canal de programación y matemáticas: cámbialo por lo tuyo.

## Lo mínimo para empezar

Abre `config.toml` en tu editor y cambia estas cuatro partes:

```toml
[channel]
name = "Mi canal"                        # sale en el título del panel

[niche]
description = "De qué trata tu canal, en una o dos frases."
own_titles = []                          # títulos de tus videos, cuando los tengas
keywords = { python = 2, algoritmo = 2, datos = 1 }
exclude = ["giveaway", "casino"]

[mix]
evergreen_share = 0.8                    # 80% evergreen, 20% tendencia
slate_size = 10                          # ideas en la selección de cada semana

[goal]
monthly_views_target = 100000            # vistas al mes que quieres de tu biblioteca evergreen
hours_per_week = 10                      # horas a la semana que le dedicas
```

## Qué hace cada parte

**`[niche]`** decide qué ideas encajan con tu canal (el "encaje" del puntaje):

- `keywords`: palabras de tu nicho con un peso. Un peso de 2 cuenta el doble que uno de 1. Las tildes no importan, y el plural cuenta (`algoritmo` encaja con "algoritmos").
- `description` y `own_titles`: el sistema compara cada idea con este texto (TF-IDF). Mientras más títulos tuyos pongas, mejor reconoce tu estilo.
- `exclude`: una idea con cualquiera de estas palabras queda fuera.

**`[mix]`** decide la proporción de la selección semanal. Con `0.8` y 10 ideas, salen 8 evergreen y 2 de tendencia, si las hay.

**`[sources]`** dice dónde buscar ideas (capítulos 3 y 5):

```toml
[sources]
youtube_channels = ["@uncanalquesigues"]     # @handles o ids UC... de canales que existan; también para el capítulo 5
hn_queries = ["python", "algorithms"]         # búsquedas en Hacker News
github_queries = ["python tutorial"]          # búsquedas en GitHub
csv_files = []                                # tus exportaciones de vidIQ u otras
```

**`[topics]`** lista temas para ver si su demanda es estable o un pico (capítulo 4). El valor es el título exacto del artículo en Wikipedia:

```toml
[topics]
_lang = "es"
"búsqueda binaria" = "Búsqueda binaria"
```

**`[research]`** lista los términos para la página de investigación (capítulo 5). Los canales a vigilar son los mismos `youtube_channels` de `[sources]`:

```toml
[research]
terms = ["búsqueda binaria"]
lang = "es"
region = ""          # por ejemplo "DO"; vacío = sin país
```

**`[idiomas]`** sirve para investigar en español e inglés a la vez (capítulo 5). Los reportes y los guiones siguen en español:

```toml
[idiomas]
principal = "es"
otros = ["en"]
investigar = ["es"]                     # ["es", "en"] = investigar compara siempre los dos mercados
region_en = ""                          # país para la búsqueda en inglés, por ejemplo "US"

[idiomas.pares]
"binary search" = "búsqueda binaria"    # "como se dice en inglés" = "como se busca en español"
```

Por ahora solo admite español como idioma principal e inglés como segundo. Los pares que pones aquí cuentan como confirmados por ti.

**`[radar]`** dice qué vigila el radar de tendencias (capítulo 16): tus términos en español y en inglés, qué fuentes leer y cada cuántas horas correrlo. Todo es opcional; sin esta sección usa los términos de `[research]` y tus pares:

```toml
[radar]
temas = ["búsqueda binaria"]
temas_en = ["binary search"]
cada_horas = 4
```

**`[radar.relevancia]` y `[radar.sentidos]`** deciden qué cuenta como de tu nicho en el radar (capítulo 17): el umbral, los vocabularios de inicio y, para cada término con más de un sentido, las palabras que confirman el tuyo y las de otro sentido:

```toml
[radar.sentidos]
python = { si = ["code", "library"], no = ["serpiente", "snake"] }
```

**`[conocimiento]`** dice qué base de conocimiento usar. Vacío = la que trae raxcs. Si haces tu propia copia (capítulo 15), pon aquí su ruta:

```toml
[conocimiento]
archivo = "mi-conocimiento.toml"
```

**`[evergreen]`** dice cuándo un video cuenta como evergreen: edad mínima, cuánto debe rendir y qué tan estable debe ser su tema. Los valores son ajustes iniciales (capítulo 5).

**`[shorts]`**: `hook_words` son palabras que hacen buen gancho en tu nicho; ayudan a elegir los candidatos a Shorts (capítulo 9).

**`[scoring]`**: los pesos del puntaje y las vidas medias. Déjalos como están hasta tener resultados propios para recalibrarlos.

**`[goal]`**: tu meta y tus horas. Los `scenario_...` son escenarios hipotéticos: solo salen con `raxcs goal --escenarios`, marcados como supuestos (capítulo 12).

## Comprobar el archivo

Después de editar, corre `raxcs doctor`. Si algo tiene un tipo equivocado, lo dice:

```
  ✗ config: mix.evergreen_share debe ser un número entre 0 y 1
Error: Hay problemas que corregir arriba
```

Los demás comandos se niegan a correr con una configuración así, y dicen qué revisar:

```
Error: Revisa /ruta/mi-canal/config.toml: mix.evergreen_share debe ser un número entre 0 y 1
```

Un error de sintaxis TOML también sale en una línea, con el número de línea donde está.

## Usar otra configuración

`raxcs` busca la configuración en este orden:

1. `--config ruta.toml`, en cualquier comando: `raxcs --config otro.toml ideas`.
2. La variable de entorno `RAXCS_CONFIG`.
3. `config.toml` en la carpeta donde estás.
4. Si no encuentra ninguna, usa la plantilla de ejemplo y te avisa.

Las rutas dentro del archivo (`data_dir`, `output_dir`, `csv_files`) se leen relativas a la carpeta del archivo. Así puedes tener un `config.toml` por canal.
