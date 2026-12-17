# 3. Encontrar ideas

[Tutorial](README.md) · Anterior: [Configurar tu nicho](02-configurar.md) · Siguiente: [¿Demanda estable o pico?](04-temas.md)

`raxcs ideas` junta ideas de varias fuentes, les pone un puntaje y arma la selección de la semana con tu mezcla evergreen/tendencia.

## Práctica

```bash
raxcs ideas --offline --csv ../rax-content-system/docs/tutorial/practica/ideas.csv
```

```
10 ideas (10 nuevas). Lista en /ruta/mi-canal/output/ideas.md
```

`--offline` no consulta internet: usa solo el CSV. El archivo de práctica trae 11 ideas; una ("giveaway de teclados") queda fuera porque `giveaway` está en `niche.exclude`.

Abre `output/ideas.md`. Empieza con la selección de la semana:

```
## Selección de la semana (8 evergreen, 2 tendencia; objetivo 80/20)

1. [trend] [EJEMPLO] el modelo de machine learning del que todos hablan (ideas, puntaje 0.72)
2. [evergreen] [EJEMPLO] python desde cero para principiantes (ideas, puntaje 0.50)
3. [trend] [EJEMPLO] nueva versión de python lanzada esta semana (ideas, puntaje 0.47)
4. [evergreen] [EJEMPLO] sql para análisis de datos (ideas, puntaje 0.46)
...
```

Debajo está la tabla completa, con el dato y su fuente:

| # | Puntaje | Tipo | Idea | Dato medido | Fuente (leído) | Demanda | Encaje | Frescura | Falta |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.72 | trend | [EJEMPLO] el modelo de machine learning… | 14,000 búsquedas/mes (inventado) | ideas.csv (sha256 67968a60faeb, modificado 2026-12-17), leído 2026-12-17 | 1.00 | 0.71 | sin dato | — |

(Tu número de puntaje puede variar un poco si cambiaste las palabras clave.)

## Cómo leer el puntaje

```
puntaje = 0.40 × demanda + 0.35 × encaje + 0.25 × frescura − 0.20 × competencia
```

- **Demanda:** qué tan alto está el número de la idea frente a las demás de la misma fuente (percentil). 1.00 es la más buscada de su lista.
- **Encaje:** qué tanto se parece a tu nicho, por tus palabras clave y tu descripción.
- **Frescura:** qué tan reciente es. Una lista de palabras clave no tiene fecha, así que ese término se deja fuera y los otros pesos se reescalan. No cuenta como dato faltante.
- **Competencia:** si tu CSV la trae (de 0 a 1 o de 0 a 100), resta.
- **Falta:** qué datos no tenía la idea. Un dato que falta no se rellena con cero: se deja fuera y se dice.

El tipo (`evergreen` o `trend`) se decide en este orden:

1. La columna `kind` del CSV, o `mix.source_kind` si fuerzas el tipo de una fuente.
2. Palabras del título: "nuevo", "lanzado" o "esta semana" apuntan a tendencia; "cómo", "qué es", "tutorial" o "desde cero" apuntan a evergreen.
3. La fuente: Hacker News y GitHub cuentan como tendencia. Un video de YouTube es tendencia si va muy por encima de su propio canal y tiene menos de 14 días.

## Cómo elegir

El puntaje ordena; no decide por ti. Para cada candidata, pregúntate:

1. ¿Puedo mostrar algo propio: una demo, código, un experimento o mi opinión? Si no, descártala. YouTube no monetiza contenido sin aporte propio.
2. ¿Es evergreen de verdad? Revísalo en el capítulo 4.
3. ¿La puedo hacer con las horas que tengo esta semana?

## Con tus datos

**Fuentes públicas.** Sin `--offline`, el comando lee los canales de YouTube (su RSS), Hacker News y GitHub de `[sources]`:

```bash
raxcs ideas
```

Si una fuente no responde, avisa y sigue con las demás. Cada vez que corres `ideas`, guarda una lectura de las vistas de cada video de YouTube. Con dos lecturas calcula la velocidad (vistas por día) y con tres, la aceleración.

**Tu CSV de vidIQ u otra herramienta.** Exporta tu lista de palabras clave y deja estas columnas (solo `title` es obligatoria):

```
title,url,engagement,competition,kind,published,metric
"cómo funciona X",,5400,35,evergreen,,búsquedas/mes vidIQ
```

- `engagement`: el número que mide la demanda (búsquedas, vistas). Acepta `5400`, `5,400`, `5.400` o `35%`.
- `metric`: qué es ese número; sale en la tabla para que sepas qué estás comparando.
- `published`: fecha ISO, si la idea tiene fecha.

Pásalo con `--csv` o ponlo en `sources.csv_files` para que se lea siempre.

**Opciones útiles:** `--top 25` cambia cuántas filas salen en la tabla; `--out archivo.md` guarda la lista en otro lugar.
