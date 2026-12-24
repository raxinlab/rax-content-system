# 18. Formatos y series

[Tutorial](README.md) · Anterior: [Relevancia para tu nicho](17-relevancia.md) · Siguiente: [Tu audiencia](19-audiencia.md)

YouTube recomienda videos a cada espectador, no canales: elige candidatos según lo que esa persona ya vio y luego los ordena por el tiempo de visualización que espera (capítulo 15, datos `dos-etapas` y `objetivo-2016`). Por eso lo que puedes copiar de otros creadores no es un canal, que puede cambiar de tema, sino un **formato**: un tipo de video que funciona en varios canales a la vez.

Ojo: el canal también cuenta. En el mismo estudio, la señal más fuerte para ordenar era lo que el espectador ya había visto de ese canal o de ese tema (`historial-con-el-canal`). Usa los formatos como fuente de ideas, no como razón para cambiar de tema cada semana.

## Qué es un formato

Una **frase de título** que usan **3 canales o más**, en 3 videos o más:

- Frases seguidas de 2 a 4 palabras: `la matematica detras`, `como funciona`, `{n} dias en minecraft`. `{n}` es cualquier número.
- Pares de palabras con 1 a 3 palabras que cambian en medio: `construi … minecraft` junta "Construí una computadora en Minecraft" y "Construí un procesador de 8 bits en Minecraft".

Una frase no puede terminar en "de", "la", "en" y parecidas, porque así empieza una frase más larga, y necesita al menos una palabra con contenido: "lo que" no es un formato.

Una frase que está en más del 40 % de los títulos (`max_comun`) es el tema de tu bolsa de videos, no un formato. En una bolsa de Minecraft, "en minecraft" está en casi todo.

## Práctica

La práctica trae 20 videos inventados de 16 canales, como los que copiarías de Studio > Investigación con `raxcs studio-import`.

```bash
raxcs formatos --studio ../rax-content-system/docs/tutorial/practica/formatos/studio-formatos.csv --hoy 2026-12-24 --sin-relevancia
```

```text
20 videos de 16 canales. Formatos: 6 de tu nicho, 0 de fuera para adaptar (6 nuevos desde la última revisión).
  · en minecraft: 6 canales, 7 videos
  · la matematica detras: 4 canales, 4 videos
  · como funciona: 4 canales, 4 videos
```

`output/formatos.md` tiene la tabla. Para cada formato:

| Columna | Qué es | De dónde sale |
|---|---|---|
| Canales, Videos | cuántos canales distintos y cuántos videos usan la frase | contado |
| Veces lo habitual (mediana) | cuánto rindió cada video frente a lo normal de su canal | la cifra «Nx» de Studio, guardada tal cual, o la mediana del canal que calcula raxcs con su RSS |
| Vistas por día (mediana) | vistas ÷ días desde que se publicó | vistas y fecha |
| Recientes | parte de sus videos de los últimos 90 días | fecha |
| Encaje | parte de sus títulos que la relevancia del capítulo 17 cuenta para tu nicho | `[radar.relevancia]` |

En la práctica, "en minecraft" sale primero porque está en 7 de 20 títulos (35 %): por debajo del 40 %, así que cuenta como formato. Con tus datos reales, con más videos de Minecraft, va a pasar el 40 % y saldrá como tema. Si te molesta antes, baja `max_comun`.

### Dos listas, sin puntaje combinado

1. **Formatos de tu nicho:** encaje de 50 % o más (`encaje_min`).
2. **Formatos de fuera que podrías adaptar:** encaje bajo, pero 4 canales o más (`fuera_min_canales`) y 2 veces lo habitual o más (`fuera_min_veces`). Un formato de otro nicho se puede llevar al tuyo.

Cada lista se ordena por canales, luego por cuántos de esos canales ve tu audiencia (si guardaste tus tarjetas, capítulo 19), luego por veces lo habitual y luego por recientes. No se juntan en un solo número, porque eso sería inventar pesos (como en el radar, capítulo 16).

Sin `--sin-relevancia`, el config de ejemplo es de programación y finanzas, así que los formatos de Minecraft no encajan:

```bash
raxcs formatos --studio ../rax-content-system/docs/tutorial/practica/formatos/studio-formatos.csv --hoy 2026-12-24
```

```text
20 videos de 16 canales. Formatos: 0 de tu nicho, 4 de fuera para adaptar (0 nuevos desde la última revisión).
```

Con tu config de RaxLab, los de Minecraft caen en la primera lista.

### Probar un título

```bash
raxcs formatos --studio ../rax-content-system/docs/tutorial/practica/formatos/studio-formatos.csv --probar "Construí una impresora en Minecraft"
```

```text
Frases del título: construi una impresora, construi … impresora, construi … minecraft, en minecraft, impresora en minecraft, impresora … minecraft, una impresora, una impresora en minecraft
Esqueleto: construi {x} en minecraft
Cae en «construi … minecraft»: 3 canales, 3 videos
Cae en «en minecraft»: 6 canales, 7 videos
```

El esqueleto deja fijas las palabras de los formatos en los que cae y cambia el resto por `{x}`. Sirve para escribir un título nuevo con un formato que ya funciona.

## Series

Una serie son videos de **un mismo canal** que van juntos: títulos numerados ("Parte 2", "Ep. 3", "Día 12", "#4") o una lista de reproducción. YouTube dice que un video viejo puede volver a subir cuando sale un episodio nuevo de su serie (`videos-viejos-suben`).

```bash
raxcs series --rss ../rax-content-system/docs/tutorial/practica/formatos/canal-nueve.xml --hoy 2026-12-24
```

```text
1 series con 3 episodios o más.
  · canal-nueve: ejemplo minecraft hardcore pero soy ingeniero (5 episodios)
```

`output/series.md` dice cada cuántos días sale un episodio, si la serie sigue activa (el último episodio es más nuevo que el doble de su ritmo) y **último ÷ primero**: las vistas del último episodio entre las del primero.

Ese número castiga a las series jóvenes, porque el primer episodio tuvo más tiempo para juntar vistas. Sirve para comparar series de edad parecida, no para decir cuánta gente volvió: eso solo lo sabe el dueño del canal.

Para una lista de reproducción, `--playlist ID` lee su RSS (los últimos 15 videos) y `--playlist-rss archivo.xml` lee uno guardado.

## Con tus datos

```bash
raxcs studio-import investigacion.txt       # capítulo 5: copia la página de Studio > Investigación
raxcs formatos                              # todos tus studio-import + el RSS de sources.youtube_channels
raxcs series
```

Sin `--studio`, `--rss`, `--csv` ni `--channel`, `formatos` usa todos los CSV de `output/studio/` y el RSS de tus canales vigilados. Con `--offline` no lee internet. Un CSV tuyo, por ejemplo de vidIQ, entra con `--csv`: necesita las columnas `title` (o `titulo`) y `channel` (o `canal`), y puede traer `views`, `published`, `url` y `veces`.

Cada revisión guarda en `data/raxcs.db` desde cuándo existe cada formato, y el resumen dice cuántos son nuevos.

**Qué tener en cuenta:**

- Con pocos videos salen pocos formatos. Una sola copia de Studio trae casi un video por canal; junta varias semanas de `studio-import` antes de sacar conclusiones.
- La misma idea dicha con otras palabras ("construí" y "hice") son dos frases distintas.
- Una frase de tema ("la ia", "el juego") puede pasar por formato si está en menos del 40 % de los títulos.
- No se puede medir la retención, el CTR ni el tiempo de visualización de otros canales, ni quién los ve.

Todo esto está en [Pendientes antes del lanzamiento](../PENDIENTES.md).
