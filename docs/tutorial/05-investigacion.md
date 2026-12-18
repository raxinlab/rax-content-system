# 5. Investigación y evergreen

[Tutorial](README.md) · Anterior: [¿Demanda estable o pico?](04-temas.md) · Siguiente: [Del tema al guion](06-guion.md)

YouTube Studio tiene una pestaña **Investigación** con videos que rinden más de lo normal, lo que busca tu audiencia y los vacíos de contenido. `raxcs` arma algo parecido en tu computadora, con cuatro partes:

1. **Videos atípicos:** videos que sacan muchas más vistas que el resto de su canal, en una tabla reciente y otra evergreen.
2. **Búsquedas:** lo que la gente escribe en el buscador de YouTube y si el interés es estable o un pico.
3. **Vacíos de contenido:** cuántos videos hay de un tema y si los canales pequeños rompen con él.
4. **Tu audiencia:** la lista de búsquedas que Studio te muestra, cruzada con lo anterior.

Todo queda en una página local, `output/investigacion.html`, que no se sube a ningún lado. Y lo que veas en la Investigación de Studio lo puedes guardar con fecha con `raxcs studio-import`.

## Práctica: videos atípicos

```bash
raxcs outliers --rss ../rax-content-system/docs/tutorial/practica/canal-ciencia.xml ../rax-content-system/docs/tutorial/practica/canal-chico.xml --subs ../rax-content-system/docs/tutorial/practica/suscriptores.csv --hoy 2026-12-15 --offline
```

```
19 videos de 2 canales. Atípicos (3x o más): 1 recientes, 1 evergreen.
Tabla en …/output/outliers.md; para ideas: raxcs ideas --csv …/output/outliers.csv
```

`--hoy 2026-12-15` calcula la edad de los videos como si hoy fuera esa fecha, para que la práctica salga igual cualquier día. Con tus datos no lo pongas.

`output/outliers.md` trae dos tablas. Las primeras filas:

**Atípicos recientes** (menos de 90 días, para el 20 % de tendencia):

| Veces la mediana | Veces los suscriptores | Video | Canal | Vistas | Mediana del canal | Suscriptores | Publicado |
|---|---|---|---|---|---|---|---|
| **5.9x** | **3.1x** | [EJEMPLO] Programé un robot que juega ajedrez en 100 líneas | canal-ciencia | 62,000 | 10,500 | 20,000 | 2026-12-01 |
| 0.7x | 0.4x | [EJEMPLO] El error de redondeo que tumbó un cohete | canal-ciencia | 8,000 | 11,000 | 20,000 | 2026-11-15 |
| sin dato (tiene 4 días; hacen falta 7) | 0.1x | [EJEMPLO] Qué es un número primo y por qué importa en internet | canal-ciencia | 3,000 | sin dato | 20,000 | 2026-12-10 |
| sin dato (2 videos para comparar; hacen falta 5) | sin dato (faltan los suscriptores) | [EJEMPLO] Instalo Linux por primera vez | canal-chico | 7,400 | sin dato | sin dato | 2026-11-20 |

**Atípicos evergreen** (90 días o más, comparados solo con videos igual de viejos, para el 80 % evergreen):

| Veces la mediana | Veces los suscriptores | Video | Canal | Vistas | Mediana del canal | Suscriptores | Publicado | Vistas por día ahora |
|---|---|---|---|---|---|---|---|---|
| **8.2x** | **4.9x** | [EJEMPLO] Búsqueda binaria: encuentra un número en 20 pasos | canal-ciencia | 98,000 | 12,000 | 20,000 | 2026-07-15 | sin dato (hace falta una revisión anterior) |
| 1.2x | 0.8x | [EJEMPLO] Hojas de cálculo que se calculan solas | canal-ciencia | 15,000 | 12,000 | 20,000 | 2026-06-15 | sin dato (hace falta una revisión anterior) |

Al final van las fuentes: de qué archivo o servicio salió cada número y cuándo se leyó.

### Cómo leer las columnas

- **Veces la mediana:** vistas del video ÷ mediana de los otros videos de su canal. Es la medida principal. 5.9x quiere decir que ese video sacó casi 6 veces lo que saca un video normal del canal.
- **Veces los suscriptores:** vistas ÷ suscriptores del canal. Sirve para ver si un canal pequeño rompió con un tema.
- **En negrita:** 3 veces o más y al menos 5,000 vistas. Los cambias con `--min-x` y `--min-views`.
- **Vistas por día ahora:** cuántas vistas al día gana el video entre dos revisiones. Es lo que dice si un video viejo sigue vivo. Sale cuando corres el comando dos veces con al menos un día de diferencia, porque el sistema guarda las vistas de cada revisión.

Un video sale "sin dato" en vez de un número cuando:

- tiene menos de 7 días (todavía está subiendo; cámbialo con `--min-age`);
- su canal no tiene al menos 5 videos para comparar (en la tabla evergreen, 5 videos de 90 días o más);
- faltan los suscriptores del canal;
- el RSS no trae sus vistas.

**¿Por qué dos tablas?** Un video de 10 días con muchas vistas puede ser un pico. Un video de 8 meses que todavía rinde 8 veces más que los otros videos viejos de su canal es un tema que dura. La tabla evergreen solo compara videos viejos con videos viejos, así un video nuevo no infla ni baja la mediana. Cambias el corte de 90 días con `--evergreen-dias`.

### Sobre el "19x" de YouTube Studio

Studio muestra números como "19x" en sus videos atípicos, y es fácil pensar que son vistas ÷ suscriptores. Con capturas reales no cuadra: un video de 402K vistas en un canal de 70.9K suscriptores da 5.7, y Studio decía 19x. Así que Studio compara con otra cosa, muy probablemente el rendimiento normal del propio canal, y no publica la fórmula. Por eso `raxcs` usa la mediana del canal como medida principal y te muestra también la de suscriptores, cada una con su fórmula escrita. Sus números no van a ser iguales a los de Studio.

### Del atípico a la idea

El comando deja los atípicos en negrita en `output/outliers.csv`, listo para el capítulo 3:

```bash
raxcs ideas --csv output/outliers.csv
```

Los de la tabla evergreen entran como evergreen y los recientes como tendencia, así respetan tu mezcla 80/20. Un atípico te da un tema, no un título para copiar: tu video necesita tu demo y tu aporte propio (capítulo 6).

## Práctica: la página completa

```bash
raxcs investigar --rss ../rax-content-system/docs/tutorial/practica/canal-ciencia.xml ../rax-content-system/docs/tutorial/practica/canal-chico.xml --subs ../rax-content-system/docs/tutorial/practica/suscriptores.csv --tema "búsqueda binaria" "recursión" --sugerencias ../rax-content-system/docs/tutorial/practica/sugerencias.json --series ../rax-content-system/docs/tutorial/practica/interes.json --busqueda ../rax-content-system/docs/tutorial/practica/busqueda.json --audiencia ../rax-content-system/docs/tutorial/practica/audiencia.csv --hoy 2026-12-15 --offline
```

```
Investigación: 19 videos; 2 de 2 términos con sugerencias; 1 con oferta; 3 búsquedas de tu audiencia.
Página en …/output/investigacion.html. Ábrela en el navegador.
```

Abre `output/investigacion.html` en tu navegador. Tiene las cuatro partes, con lo más fuerte en rojo y las fuentes al final.

### 1. Videos atípicos

Las mismas dos tablas de `raxcs outliers`.

### 2. Búsquedas

Para cada término salen dos cosas:

- **Interés público**, con la misma regla del capítulo 4. En la práctica, "búsqueda binaria" sale con 1,202 vistas al día, estable (evergreen), y "recursión" con 647 vistas al día, pico o crecimiento (tendencia).
- **Lo que la gente escribe**, en el orden del autocompletar de YouTube. El orden no es volumen de búsqueda: Google no publica cuántas veces se busca cada frase, y el sistema no lo estima.

### 3. Vacíos de contenido

Para cada término, los 50 videos más vistos en dos ventanas:

| Término | Videos de | Videos leídos (máx. 50) | Mediana de vistas | Rompen | Señal |
|---|---|---|---|---|---|
| búsqueda binaria | últimos 90 días | 6 | 20,500 | 3 (1 sin suscriptores públicos) | poca oferta reciente (6 videos en 90 días), canales pequeños rompen |
| búsqueda binaria | más de 365 días | 5 | 150,000 | 4 | demanda que dura |

- **Rompen:** videos con 3 veces o más vistas que suscriptores y al menos 5,000 vistas. Si un canal oculta sus suscriptores, el video no cuenta y se avisa.
- **Las señales son reglas escritas, no veredictos:** "poca oferta reciente" es menos de 50 videos en la ventana; "canales pequeños rompen" (recientes) y "demanda que dura" (de más de un año) son 3 o más videos que rompen. Cambias el 3 con `--min-rompen` y la ventana reciente con `--dias`.

La mejor señal para un video evergreen es "demanda que dura" con poca oferta reciente: el tema sigue dando vistas y casi nadie lo ha hecho de nuevo.

### 4. Tu audiencia

| Búsqueda | Volumen (según Studio) | Vacío (según Studio) | ¿Ya tienes un video parecido? | ¿Sale en el autocompletar? |
|---|---|---|---|---|
| búsqueda binaria python | Alto | no | no | sí |
| cómo funciona un compilador | Medio | sí | no | no |
| recursión explicación fácil | Bajo | sí | no | sí |

"Volumen" y "Vacío" son lo que Studio te muestra; el sistema no los calcula. "¿Ya tienes un video parecido?" compara con los títulos de `own_titles` en tu config (capítulo 2).

## Con tus datos

### Los canales a vigilar

Pon en `config.toml` los canales de tu nicho y los términos que te interesan:

```toml
[sources]
youtube_channels = ["@canal1", "@canal2"]

[research]
terms = ["búsqueda binaria", "recursión"]
lang = "es"
region = ""          # por ejemplo "DO" o "MX"; vacío = sin país
```

Sin `[research] terms`, el sistema usa los temas de `[topics]`. Luego:

```bash
raxcs outliers
raxcs investigar
```

### Sin clave: el RSS de YouTube

Sin más configuración, el sistema lee el RSS público de cada canal. Es gratis y no necesita cuenta, pero tiene dos límites:

- **Trae solo los últimos 15 videos** de cada canal. Para la tabla evergreen eso casi nunca alcanza.
- **No trae suscriptores.** Puedes escribirlos tú en un CSV con las columnas `canal,suscriptores,fecha`, copiando el número de la página del canal, y pasarlo con `--subs`. El canal es el mismo `@handle` que pusiste en el config.

Sin clave tampoco hay vacíos de contenido, porque esa parte necesita el buscador de YouTube.

### Con clave: la YouTube Data API (gratis)

Con una clave de la YouTube Data API v3, el sistema lee hasta 200 videos por canal (cámbialo con `--biblioteca`), con sus suscriptores, y busca la oferta de cada término. La clave es gratis y no pide tarjeta. Crearla es un paso tuyo, en tu cuenta de Google:

1. Entra a [Google Cloud Console](https://console.cloud.google.com/) y crea un proyecto.
2. En **APIs y servicios → Biblioteca**, busca **YouTube Data API v3** y pulsa **Habilitar**.
3. En **APIs y servicios → Credenciales**, pulsa **Crear credenciales → Clave de API**.
4. Abre la clave y, en **Restricciones de API**, deja solo **YouTube Data API v3**.

La clave va en una variable de entorno, nunca en `config.toml`, para que no termine en un repositorio:

```bash
# macOS / Linux
export YOUTUBE_API_KEY="tu-clave"
```

```powershell
# Windows (PowerShell), solo para esta ventana
$env:YOUTUBE_API_KEY = "tu-clave"
```

El sistema nunca imprime la clave ni la guarda en un archivo.

**La cuota.** La API da 10,000 unidades al día. Lo que gasta cada parte:

| Qué | Unidades |
|---|---|
| Un canal con 200 videos | unas 9 |
| La oferta de un término (dos búsquedas) | unas 204 |

Con eso caben unos 45 términos al día, además de tus canales. La oferta leída queda en `output/busqueda.json`; para volver a ver la página sin gastar cuota, pásala con `--busqueda output/busqueda.json`.

### El autocompletar

Las sugerencias salen de la misma dirección que usa la caja de búsqueda de YouTube (`suggestqueries.google.com`). No es una API documentada: Google puede cambiarla o cortarla sin aviso. Si deja de responder, la parte de búsquedas sale "sin dato" y lo demás sigue. Con `--expandir` también pregunta por "término a", "término b"… hasta la z, para sacar más frases (27 consultas por término).

Si guardaste sugerencias en un JSON `{"término": ["sugerencia 1", "sugerencia 2"]}`, pásalo con `--sugerencias` y no se consulta nada.

### Tu audiencia, desde Studio

Studio no deja exportar su lista de búsquedas de la audiencia, así que se copia a mano. En YouTube Studio, abre **Investigación → Búsquedas de tu audiencia** y pásala a un CSV:

```csv
busqueda,volumen,vacio,fecha
búsqueda binaria python,Alto,no,2026-12-15
cómo funciona un compilador,Medio,sí,2026-12-15
```

Solo `busqueda` es obligatoria; `volumen` y `vacio` son lo que diga Studio, y `fecha` es el día que lo copiaste. Las columnas que sobren se ignoran. Luego:

```bash
raxcs investigar --audiencia audiencia.csv
```

Guarda estos CSV en tu carpeta de trabajo, que es privada; no los subas a un repositorio público.

### Opciones

| Opción | Qué hace |
|---|---|
| `--channel @a @b` | canales a leer, en vez de los del config |
| `--rss archivo.xml` | un feed RSS guardado; el nombre del archivo es el canal |
| `--subs suscriptores.csv` | suscriptores escritos a mano |
| `--min-x 3` y `--min-views 5000` | desde cuándo un video va en negrita |
| `--min-age 7` | días mínimos para comparar un video con la mediana |
| `--evergreen-dias 90` | desde cuántos días un video va a la tabla evergreen |
| `--biblioteca 200` | videos por canal con la clave |
| `--orden mediana` o `suscriptores` | por cuál medida ordenar |
| `--top 20` | filas por tabla |
| `--hoy AAAA-MM-DD` | calcula edades como si hoy fuera esa fecha |
| `--offline` | solo archivos, sin internet |

`raxcs investigar` además acepta `--tema`, `--sugerencias`, `--expandir`, `--series`, `--busqueda`, `--dias`, `--min-rompen` y `--audiencia`.

### Guardar lo que copias de Investigación

Studio no tiene botón para exportar la página de **Investigación**, y lo que muestra cambia cada día. Para no perderlo, cópialo y guárdalo con fecha:

1. En YouTube Studio, abre **Investigación** y deja a la vista las cuatro secciones: vídeos y Shorts con más visualizaciones de lo habitual, y vídeos y Shorts subidos recientemente en tu nicho. Usa **Ver todo** si quieres más tarjetas.
2. Selecciona la página con el ratón (o Ctrl+A) y cópiala.
3. Pégala en un archivo de texto, por ejemplo `privado/studio-2026-12-17.txt`, y guárdalo como UTF-8.
4. Impórtala:

```bash
raxcs studio-import privado/studio-2026-12-17.txt --fecha 2026-12-17
```

`--fecha` es el día en que copiaste la página; si no la pones, se usa hoy. También puedes pegarlo directo con `raxcs studio-import -` y terminar con Ctrl+D (Ctrl+Z y Enter en Windows). `--top 10` cambia cuántas filas lleva cada tabla del resumen.

Con el archivo de práctica:

```bash
raxcs studio-import docs/tutorial/practica/studio-investigacion.txt --fecha 2026-12-17
```

```text
8 videos de 4 secciones de Investigación, copia del 2026-12-17:
  Vídeos con más visualizaciones de lo habitual: 3
  Shorts con más visualizaciones de lo habitual: 2
  Vídeos subidos recientemente en tu nicho: 2
  Shorts subidos recientemente en tu nicho: 1
Guardado en output/studio/investigacion-2026-12-17.csv y resumen en investigacion-2026-12-17.md. Es local y privado: output/ no va al repositorio.
```

Cada copia queda en `output/studio/investigacion-AAAA-MM-DD.csv`, una fila por tarjeta, y nunca pisa una anterior: la segunda del mismo día se llama `-2`. Así puedes comparar semanas. Al lado queda un resumen `.md`; esta es una parte de su tabla "Más vistas por suscriptor":

| # | Video | Canal | Sección | Vistas | Suscriptores | Veces lo habitual (Studio) | Vistas por suscriptor | Antigüedad | Tipo por el título |
|---:|---|---|---|---:|---:|---:|---:|---|---|
| 1 | [EJEMPLO] Qué es la notación big O en 30 segundos | Canal Demo Código | Shorts con más visualizaciones de lo habitual | 410 K | 6,1 K | 31x | 67.21 | sin dato | candidato evergreen (solo por el tipo) |
| 2 | [EJEMPLO] Cómo funciona la búsqueda binaria, explicado con cartas | Canal Demo Ciencia | Vídeos con más visualizaciones de lo habitual y Vídeos subidos recientemente en tu nicho | 1,2 M | 18,4 K | >100x | 65.22 | hace 2 meses | candidato evergreen (solo por el tipo) |
| 3 | [EJEMPLO] Matemáticas para programar: curso completo | Canal Demo Código y 2 más | Vídeos con más visualizaciones de lo habitual | 95 K | 6,1 K | 22x | 15.57 | hace 1 mes | sin dato |
| 4 | [EJEMPLO] Por qué el cielo es azul: la física en 9 minutos | Canal Demo Física | Vídeos con más visualizaciones de lo habitual | 880 K | 240 K | 14x | 3.67 | hace 3 semanas | candidato evergreen (solo por el tipo) |

Lo que guarda y de dónde sale cada columna:

| Columna | Qué es |
|---|---|
| `fecha_copia`, `seccion`, `formato`, `posicion` | el día que copiaste, la sección (`atipicos` o `recientes`), `video` o `short`, y el puesto en la sección |
| `title`, `channel`, `duracion` | tal como los muestra Studio; los Shorts no traen duración |
| `suscriptores_texto`, `vistas_texto` | el texto de Studio, por ejemplo "18,4 K suscriptores" |
| `suscriptores_aprox`, `vistas_aprox` | el mismo número en cifras. Studio los redondea, así que son aproximados |
| `veces_habitual_studio` | el "19x" de Studio, tal cual. Compara con lo normal del canal y su fórmula no es pública, así que no se recalcula |
| `vistas_por_suscriptor` | cuenta propia: vistas ÷ suscriptores |
| `antiguedad_texto`, `publicado_aprox` | "hace 2 meses" y la fecha que resulta de restarlo a la copia (un mes cuenta 30 días). Muchos Shorts no traen antigüedad: queda vacía |
| `tipo_por_titulo`, `kind` | el veredicto del título con los criterios de evergreen de más abajo; solo el título, no los datos |

Lo que Studio no muestra queda vacío: nada se rellena. Si una tarjeta llega rota, el comando la salta y lo avisa.

El CSV tiene columna `title`, así que sirve para los otros comandos:

```bash
raxcs ideas --offline --csv output/studio/investigacion-2026-12-17.csv
raxcs evergreen --titulos output/studio/investigacion-2026-12-17.csv --offline
```

Tu copia trae títulos y canales de otras personas: guárdala en `privado/` o en `output/`, que no van al repositorio. Por ahora solo entiende Studio en español.

## Qué cuenta como evergreen

La meta es que el 80 % de tu biblioteca sea evergreen. Para medirlo, el sistema escribe los criterios en un solo lugar y revisa cada video contra ellos con `raxcs evergreen`.

### Los criterios

Son tres grupos. El primero mira el título y sirve antes de grabar; los otros dos necesitan datos.

| Grupo | Criterio | Regla |
|---|---|---|
| Tipo de video | Formato evergreen | el título tiene un formato que no caduca: «cómo», «qué es», «tutorial», «explicado», «desde cero», «paso a paso»… |
| Tipo de video | Sin palabras de noticia | no dice «nuevo», «lanza», «anuncia», «esta semana», «hoy»… |
| Tipo de video | Sin año reciente | no nombra un año de los últimos 5 ni uno futuro («la crisis de 2008» sí pasa) |
| Tipo de video | Sin número de versión | no dice «v2», «versión 3» ni «Python 3.13» |
| Datos del video | Edad | 90 días o más |
| Datos del video | Rinde como un video viejo | 1x o más la mediana de los otros videos de 90 días o más de su canal |
| Datos del video | Sigue vivo | vistas por día ahora ÷ vistas por día de toda su vida ≥ 0.3 |
| Datos del tema | Interés estable | variación semanal ≤ 0.35, pico < 3 y crecimiento < 10 %/semana (la regla del capítulo 4) |
| Datos del tema | Demanda que dura | 3 o más videos de más de un año rinden 3x sus suscriptores |

El veredicto sale en este orden, porque los datos pesan más que el título:

1. Si un video viejo ya casi no recibe vistas, es **tendencia (se apagó)**, diga lo que diga su título.
2. Si el título lleva una noticia, un año reciente o una versión, es **tendencia (el título caduca)**.
3. Con 90 días y su ritmo de vistas se mantiene: **evergreen comprobado**.
4. Con 90 días y rinde como los videos viejos de su canal: **evergreen probable**, hasta que una segunda revisión diga si sigue vivo.
5. Con 90 días pero por debajo de sus videos viejos: **no evergreen**.
6. Con solo un formato evergreen en el título: **candidato**. Es una buena apuesta, todavía no un evergreen.

Los números son ajustes iniciales, no verdades. Viven en `[evergreen]` de tu `config.toml` y los cambias cuando tus propios datos muestren otra cosa:

```toml
[evergreen]
min_age_days = 90        # edad mínima para juzgar a un video por sus datos
min_x_median = 1.0       # veces la mediana de los videos viejos de su canal
min_rate_ratio = 0.3     # vistas por día ahora ÷ vistas por día de toda su vida
recent_years = 5         # un año de los últimos 5 en el título lo hace caducar
max_cv = 0.35            # variación semanal máxima del interés del tema
max_spike_z = 3.0        # pico máximo del interés del tema
max_growth_pct = 10.0    # crecimiento semanal máximo
min_lasting = 3          # videos de más de un año que rinden 3x sus suscriptores
```

### Práctica

```bash
raxcs evergreen --rss ../rax-content-system/docs/tutorial/practica/canal-ciencia.xml ../rax-content-system/docs/tutorial/practica/canal-chico.xml --titulos ../rax-content-system/docs/tutorial/practica/ideas.csv --series ../rax-content-system/docs/tutorial/practica/interes.json --busqueda ../rax-content-system/docs/tutorial/practica/busqueda.json --tema "búsqueda binaria" "recursión" --hoy 2026-12-15 --offline
```

```
Evergreen medido en canal-ciencia: 4 de 8 videos de 90 días o más (50 %; 0 comprobados). Meta: 80 %.
Criterios y revisión de cada video en …/output/evergreen.md
```

`output/evergreen.md` trae los criterios, tu mezcla, una fila por video y una por tema. Algunas filas:

| Veredicto | Video | Canal | Formato | Noticia | Año | Versión | Edad | Rinde como viejo | Sigue vivo |
|---|---|---|---|---|---|---|---|---|---|
| evergreen probable (falta ver si sigue vivo) | [EJEMPLO] Búsqueda binaria: encuentra un número en 20 pasos | canal-ciencia | ✗ ningún formato de la lista | ✓ | ✓ | ✓ | ✓ 152 días | ✓ 8.2x | sin dato (hace falta una revisión anterior) |
| candidato evergreen (solo por el tipo) | [EJEMPLO] Cómo ordena Python una lista | canal-ciencia | ✓ «como» | ✓ | ✓ | ✓ | ✗ 47 días | sin dato (todavía es reciente) | sin dato (todavía es reciente) |
| no evergreen (rinde menos que sus videos viejos) | [EJEMPLO] Qué es una API | canal-ciencia | ✓ «que es» | ✓ | ✓ | ✓ | ✓ 196 días | ✗ 0.7x | sin dato (hace falta una revisión anterior) |
| tendencia (el título caduca) | [EJEMPLO] nueva versión de python lanzada esta semana | idea sin publicar | ✗ ningún formato de la lista | ✗ dice «nueva» | ✓ | ✓ |  |  |  |

| Tema | Interés estable | Demanda que dura | ¿Tema evergreen? |
|---|---|---|---|
| búsqueda binaria | ✓ variación 0.016, crecimiento +0.1 %/semana | ✓ 4 videos | sí |
| recursión | ✗ variación 0.395, crece +15 %/semana | sin dato (sin búsqueda de oferta) | no |

Fíjate en "Qué es una API": tiene un título evergreen, pero después de 196 días rinde menos que los otros videos viejos de su canal. Por eso los datos van primero.

**Tu mezcla** sale de dos lados:

- **Medido:** de los videos de 90 días o más de cada canal, cuántos son evergreen comprobados o probables. Se mide por canal, porque tu canal y el de otro no son la misma biblioteca. Los videos más jóvenes no cuentan todavía.
- **Declarado:** lo que pusiste en `kind` en el `project.toml` de cada video (capítulo 6). El proyecto de ejemplo no cuenta.

### Con tus datos

Una vez al mes, sobre tu propio canal:

```bash
raxcs evergreen --channel @tucanal
```

Con la clave de la API lee hasta 200 videos; sin ella, el RSS trae solo los últimos 15, que casi nunca tienen 90 días. "Sigue vivo" sale cuando corres el comando dos veces con al menos un día de diferencia, igual que "Vistas por día ahora" en `raxcs outliers`.

Para revisar ideas antes de grabarlas, pásalas en un CSV con columna `title`: `raxcs evergreen --titulos ideas.csv`. Para los criterios del tema, agrega `--tema`, `--series` (o deja que lea Wikipedia de `[topics]`) y `--busqueda output/busqueda.json`.

### Cómo encontrar evergreen

1. **Busca la demanda que dura:** en la sección de vacíos de `raxcs investigar`, los términos con "demanda que dura".
2. **Confirma que el interés es estable:** la columna "Interés estable" de `raxcs evergreen` o la tabla de `raxcs topics`.
3. **Mira qué rinde en canales de tu nicho:** la tabla de atípicos evergreen. Un video viejo que sigue en 3x o más es un tema probado.
4. **Escribe el título sin fecha:** sin noticia, sin año reciente y sin versión, con un formato evergreen.
5. **Mídelo a los 90 días** con `raxcs evergreen --channel @tucanal`.

## Qué no hace

- No da volumen de búsqueda. Ni Google ni YouTube lo publican, y el sistema no lo inventa.
- No copia la fórmula de Studio, porque no es pública.
- No lee Studio por ti: la página de Investigación la copias tú y `raxcs studio-import` la guarda.
- Las reglas del título son señales, no pruebas: un título sin palabras de la lista puede ser evergreen, y los datos deciden.
- No te dice qué video hacer. Te muestra dónde hay demanda y poca oferta; la decisión y el aporte propio son tuyos.

Siguiente: [Del tema al guion](06-guion.md).
