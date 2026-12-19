# 15. Lo que se sabe de cómo recomienda YouTube

[Tutorial](README.md) · Anterior: [Solución de problemas](14-problemas.md) · Siguiente: [Radar de tendencias](16-radar.md)

`raxcs conocimiento` guarda lo que YouTube ha publicado sobre su sistema de recomendaciones y lo que han medido estudios serios, cada cosa con su fuente, su fecha y qué tanto confiar en ella. El brief, el paquete de subida y la lista de evergreen muestran lo que aplica a cada uno.

## Antes de leer: lo que esto no es

- **No es el algoritmo de YouTube.** El sistema que corre hoy no es público. Lo que hay aquí son principios que YouTube declaró (su blog y su Centro de ayuda) y resultados de estudios publicados.
- **Los papers de YouTube tienen años.** El de 2016 describe cómo era el sistema en 2016. Por eso cada dato lleva su año y la confianza baja con la edad.
- **Lo de otras plataformas no es de YouTube.** Hay estudios de TikTok y un informe de Netflix. Llevan su plataforma y salen con confianza baja: sirven para hacerse preguntas, no para decidir.
- **Nada aquí es un puntaje.** Ninguna fuente publica pesos ni fórmulas. Convertir estos datos en números sería inventarlos, así que raxcs no lo hace.

## Práctica: ver la base

```bash
raxcs conocimiento --hoy 2026-12-18
```

```
Base de conocimiento 2026-12-18: 32 datos de 14 fuentes (youtube 29, tiktok 2, netflix 1).
Confianza: alta 15 · media 12 · baja 5.
Cambios por revisar: 0.
Fuentes para leer de nuevo: ninguna.
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

`--hoy` fija la fecha para que la práctica salga igual cualquier día; con tus datos no lo pongas.

Abre `output/conocimiento.md`. Tiene cinco partes:

1. **Pendiente:** cambios en las fuentes que todavía no leíste, y fuentes que toca leer de nuevo.
2. **Datos:** una fila por dato, con plataforma, transferencia, confianza (y por qué), fuente con enlace, dónde se usa en raxcs y sus límites.
3. **Tensiones entre fuentes:** datos que no dicen lo mismo, puestos juntos. No se elige un lado.
4. **Dónde se usa y dónde no:** qué comandos leen la base.
5. **Fuentes:** la cita completa de cada una: autores, título, revista, fecha, DOI, diseño del estudio, muestra, licencia y el día en que se leyó.

### Buscar un tema

```bash
raxcs conocimiento --tema mayusculas --hoy 2026-12-18
```

```
2 datos:
- [alta · directa] lo-que-controla-el-creador: Lo que YouTube dice que el creador puede influir: calidad constante, títulos y miniaturas que describen bien el video, la pestaña de público de Analytics, listas de reproducción y pantallas finales. (Centro de ayuda de YouTube, sin fecha)
- [alta · directa] titulos-y-mayusculas: YouTube pide evitar el clickbait y los títulos en mayúsculas, y dice que cambiar el título o la miniatura puede cambiar los resultados. (Centro de ayuda de YouTube, sin fecha)
Cambios por revisar: 0.
Fuentes para leer de nuevo: ninguna.
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

`--tema` busca en el texto, sin importar tildes ni mayúsculas. También puedes filtrar por:

- `--aplica publish`: lo que usa un comando (`brief`, `publish`, `evergreen`, `investigar`, `outliers`, `dashboard`, `goal`).
- `--plataforma tiktok`: lo que viene de otra plataforma.
- `--tipo oficial`: solo lo que publicó YouTube (`oficial`, `investigación de YouTube`, `estudio`).

## Cómo se calcula la confianza

La confianza no se escribe a mano: la calcula el programa con una regla fija, para que no dependa de qué tan convincente suena un dato.

| Paso | Regla |
|---|---|
| 1. Tipo de evidencia | Empieza en **alta** si la fuente es oficial de YouTube o un estudio revisado por pares; en **media** si es un preprint (todavía sin revisión) o un informe de una empresa sobre sí misma. |
| 2. Transferencia a YouTube | **directa** (es de YouTube): no cambia. **probable** (YouTube, pero con datos de otra época o un caso parcial): baja un nivel. **incierta** (otra plataforma): queda en baja. |
| 3. Edad | Si la fuente tiene más de 5 años, baja un nivel. Una página sin fecha no baja, pero se dice. |

Ejemplos de la base: el blog de YouTube de 2021 es oficial pero tiene más de 5 años, así que queda en **media**. El paper de YouTube de 2016 es revisado por pares y viejo: **media**. Un estudio de TikTok queda en **baja** aunque esté bien hecho, porque TikTok no es YouTube.

Solo los datos de transferencia directa y confianza alta o media salen en el brief, el paquete de subida y evergreen. Lo demás se queda en `output/conocimiento.md`.

## Mantenerla al día

YouTube cambia sus páginas de ayuda y publica en su blog. El sistema vigila esas fuentes, te avisa de lo que cambió y no toca la base por su cuenta: tú lees el cambio y decides.

### Práctica: detectar un cambio

Los archivos de práctica `fuentes-antes.json` y `fuentes-despues.json` son copias inventadas de las páginas vigiladas, para practicar sin internet. La primera vez se guarda una copia para comparar:

```bash
raxcs conocimiento --revisar-fuentes --offline --guardadas ../rax-content-system/docs/tutorial/practica/fuentes-antes.json --hoy 2026-12-18
```

```
Fuentes oficiales vigiladas:
  yt-blog-2021: primera vez. copia guardada para comparar la próxima vez (5 párrafos)
  yt-ayuda-sistema: primera vez. copia guardada para comparar la próxima vez (5 párrafos)
  yt-ayuda-rendimiento: primera vez. copia guardada para comparar la próxima vez (5 párrafos)
  yt-ayuda-saber: primera vez. copia guardada para comparar la próxima vez (5 párrafos)
  yt-blog-feed: primera vez. 2 entradas guardadas; desde la próxima vez se avisa de las nuevas
Cambios por revisar: 0.
Fuentes para leer de nuevo: ninguna.
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

Un día después, una página de ayuda tiene un párrafo nuevo y el blog publicó dos entradas:

```bash
raxcs conocimiento --revisar-fuentes --offline --guardadas ../rax-content-system/docs/tutorial/practica/fuentes-despues.json --hoy 2026-12-19
```

```
Fuentes oficiales vigiladas:
  yt-blog-2021: sin cambios. igual que la copia del 2026-12-18
  yt-ayuda-sistema: sin cambios. igual que la copia del 2026-12-18
  yt-ayuda-rendimiento: sin cambios. igual que la copia del 2026-12-18
  yt-ayuda-saber: CAMBIÓ. 1 párrafo nuevo o cambiado y 0 quitados desde la copia del 2026-12-18
  yt-blog-feed: CAMBIÓ. 2 entradas nuevas, 1 sobre temas de la base
Cambios por revisar: 2. Léelos en output/conocimiento.md.
Fuentes para leer de nuevo: ninguna.
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

Qué pasó:

- **Páginas:** el sistema quita scripts, estilos y menús, se queda con el texto por párrafos y lo compara con la copia anterior. En la práctica, un script de la página cambió entre una copia y otra y no cuenta como cambio. El párrafo nuevo sí, y `output/conocimiento.md` lo muestra marcado con `+`.
- **Blog:** de las dos entradas nuevas, solo una habla de temas de la base (recomendaciones), así que solo esa queda por revisar. La otra, sobre conciertos, se ignora. Las palabras que cuentan están en el archivo de la base, en la sección del feed.

### Cerrar un cambio

Lee el cambio. Si cambia algo de un dato, edita tu copia de la base (abajo). Luego márcalo como leído:

```bash
raxcs conocimiento --marcar-revisado yt-ayuda-saber --nota "agregué el párrafo nuevo" --hoy 2026-12-19
```

```
yt-ayuda-saber: leída de nuevo el 2026-12-19. 1 cambio cerrado.
Cambios por revisar: 1. Léelos en output/conocimiento.md.
Fuentes para leer de nuevo: ninguna.
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

Queda 1: la entrada del blog. Se cierra igual, con `--marcar-revisado yt-blog-feed`.

### Fuentes que toca leer de nuevo

Aunque nada cambie, una fuente oficial que no lees en 180 días, o un estudio que no lees en 365, sale en la lista para leer de nuevo. Medio año después:

```bash
raxcs conocimiento --hoy 2027-07-01
```

```
Base de conocimiento 2026-12-18: 32 datos de 14 fuentes (youtube 29, tiktok 2, netflix 1).
Confianza: alta 15 · media 12 · baja 5.
Cambios por revisar: 1. Léelos en output/conocimiento.md.
Fuentes para leer de nuevo: yt-blog-2021 (195 días), yt-ayuda-sistema (195 días), yt-ayuda-rendimiento (195 días), yt-ayuda-saber (194 días), yt-blog-feed (195 días).
Todo, con fuentes y tensiones, en …/output/conocimiento.md
```

`yt-ayuda-saber` tiene un día menos porque la marcaste como leída el 19.

### Con tus datos

Sin `--offline`, `raxcs conocimiento --revisar-fuentes` descarga las cuatro páginas oficiales y el blog de YouTube. Lo descargado se guarda un día en la caché (capítulo 5), así que repetirlo el mismo día no descarga nada; `--sin-cache` fuerza la descarga. Una vez a la semana basta: ponlo en tu rutina (capítulo 13).

Si una página no responde, sale "sin dato" con el motivo y las demás siguen.

## Editar la base

La base viene dentro del programa. Para editarla, haz una copia en tu carpeta de trabajo:

```bash
raxcs conocimiento --copiar mi-conocimiento.toml
```

El comando te dice qué poner en `config.toml` para que raxcs use tu copia:

```toml
[conocimiento]
archivo = "mi-conocimiento.toml"
```

Si tu copia tiene un error (una fuente sin dirección https, una cita de más de 15 palabras, un estudio de TikTok marcado como transferencia directa), el comando lo dice y no corre.

Cada dato tiene estos campos:

| Campo | Qué es |
|---|---|
| `afirmacion` | Lo que dice la fuente, resumido por ti en tus palabras. |
| `cita` | Opcional. Una frase corta copiada tal cual, de 15 palabras o menos. |
| `transferencia` | `directa`, `probable` o `incierta`. |
| `aplica` | Los comandos donde se muestra. Vacío = solo contexto. |
| `uso` | Qué cambia en raxcs por este dato, o por qué no cambia nada. |
| `limites` | Lo que la fuente no permite concluir. |
| `tension` | Opcional. Otro dato que dice algo distinto, y por qué. |

## Estudios: qué se puede guardar

Los estudios tienen derechos de autor. Para no meterte en problemas, la base sigue estas reglas, y te conviene seguirlas en tu copia:

- **Resumen propio, no copia.** Cada dato es un resumen en tus palabras. Los hechos y los resultados no tienen derechos de autor; el texto sí.
- **Citas cortas.** Como mucho una frase de 15 palabras, entre comillas y con su fuente. El programa rechaza citas más largas.
- **Nada de PDFs.** La base guarda el enlace, el DOI y la cita completa, no el artículo. Si un artículo es de pago (como el de Bärtl, 2018), solo se usa lo que dice su resumen público, y se dice.
- **Licencia anotada.** Cada fuente dice su licencia. Por ejemplo, CC BY-NC-ND (Hosseinmardi, 2024) permite citarlo pero no publicar versiones modificadas del texto: por eso aquí solo hay un resumen.
- **Diseño y muestra.** Cada estudio dice cómo se hizo (bots, cuentas simuladas, datos de la empresa) y con qué datos, para que sepas hasta dónde llega.

## Dónde se usa y dónde no

| Comando | Qué hace con la base |
|---|---|
| `brief` | Agrega a `brief.md` la sección "Lo que se sabe de cómo recomienda YouTube", con lo que aplica al guion (capítulo 6). |
| `publish` | Agrega al paquete "Lo que se sabe antes de subir" y avisa si un título está casi todo en mayúsculas (capítulo 10). |
| `evergreen` | Agrega a `evergreen.md` "En qué se apoyan los criterios" (capítulo 5). |
| `investigar`, `outliers`, `dashboard`, `goal` | Nada. Algunos datos explican por qué esos cálculos son como son, pero ningún número cambia. |

Cada sección muestra como mucho 5 datos, primero los de confianza alta, y dice cuántos más hay.

## Los límites de esto

- YouTube puede cambiar su sistema sin publicar nada. La base sabe lo que se publicó, no lo que pasa hoy.
- Una página que cambia de diseño puede salir como "CAMBIÓ" sin cambiar su contenido. Lee el cambio antes de tocar la base.
- Las palabras del blog que marcan una entrada como relevante están en inglés, porque el blog vigilado está en inglés.
- Solo se vigilan las cuatro páginas oficiales y el blog. El canal Creator Insider no se vigila porque no tiene un feed verificado.
