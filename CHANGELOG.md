# Registro de cambios

Los cambios de cada versión de `raxcs`, la más nueva primero. Las versiones siguen el formato MAYOR.MENOR.PARCHE.

## 0.13.0 (24 de diciembre de 2026)

Lo nuevo, explicado parte por parte con diagramas: [reporte visual de la 0.13.0](docs/reports/0.13.0.md) (en inglés). El plan antes del código: [diseño de la 0.13](docs/diseno/0.13.0.md).

**Por qué.** Un video técnico de Minecraft vive de datos exactos, y la Minecraft Wiki no permite que un programa la lea. Hacía falta una forma de meter en el sistema lo que lees en tu PC y llevarlo al guion con su fuente. Y "Interés público" salía "sin dato" en tus términos, porque Wikipedia no tiene artículos de "reloj de redstone": hacía falta medir el interés donde está tu audiencia, en YouTube.

**Nuevo**

- `raxcs hechos importar`: lee la carpeta `fuentes/` (páginas guardadas con Ctrl+S, notas `.md`/`.txt`, PDF con `pypdf`) y guarda sus pasajes en un índice de búsqueda local (SQLite FTS5). *Por qué:* tú lees y guardas; raxcs recuerda y busca, sin descargar nada.
- **Dirección, título y licencia** de cada página, de lo que escribe el navegador al guardarla (`saved from url`, `canonical`, `og:url`) o de una línea `Fuente:` en tus notas. *Por qué:* un dato sin dirección no se puede citar, y una licencia NC no permite usar el texto en un canal con ingresos.
- **Pasajes con su encabezado**, y cada fila de tabla con el nombre de su columna ("Clics: 3 · Retardo: 4 ticks · Segundos: 0,4"). Se saltan scripts, menús, índice, enlaces de edición y cajas de navegación. *Por qué:* la fila de una tabla suele ser el dato exacto, y tiene que entenderse sola.
- `raxcs hechos buscar palabras`: los mejores pasajes (BM25), sin tildes, singular y plural juntos (relojes encuentra reloj), con los números y sus unidades en negrita → `output/hechos.md`. Si nada tiene todas las palabras, muestra los que tienen alguna.
- `raxcs hechos usar NÚMERO --proyecto … --texto "tu frase" --seccion "…"`: escribe tu frase con su fuente en `[[facts]]` del `project.toml`, y la fuente en `[[sources]]` si es nueva. Sin `--texto` no escribe nada; si tu frase copia 12 palabras seguidas de la página, avisa. *Por qué:* un dato no tiene dueño, las frases de una página sí.
- `raxcs hechos lista`: cada fuente con su dirección, su licencia, sus pasajes y su fecha.
- `raxcs brief` pone los hechos debajo de cada sección del guion y lista las secciones sin hechos. *Por qué:* la estructura del video sale de lo que puedes respaldar.
- **Interés en YouTube** en la sección 2 de `investigar`: vistas al día típicas de los videos recientes del término, frente a tus otros términos, cuántas sugerencias tiene y una tendencia hecha con tus corridas. Sin cuota extra: usa la búsqueda reciente que ya hace la sección 3. "Interés público" ahora se llama "Interés en Wikipedia".
- Sección `[hechos]` en `config.toml`, extra `pdf` (`pip install ".[pdf]"`), `fuentes/` en el `.gitignore` y `pypdf` en `raxcs doctor`.

**Corrección de lo dicho en el chat**

- Se dijo que el interés en YouTube costaría "unos 101 unidades por término". No cuesta nada extra: reusa la búsqueda reciente, que ya gasta 2 búsquedas (200 unidades) más 1 a 3.

**Lo que no hace, a propósito**

- No descarga ni lee páginas por ti, y no decide si un dato es verdad.
- El interés en YouTube no es un volumen de búsqueda: mide lo que se vio, y compara tus términos entre sí.

**Pendiente antes del lanzamiento**

En [docs/PENDIENTES.md](docs/PENDIENTES.md), puntos 19 a 22: probar con una página real de la Minecraft Wiki guardada en tu PC; la búsqueda por palabras y no por significado; los límites del interés en YouTube; y los pasos 4 y 5 del plan (revisar el guion contra los hechos y la lista de lo que hace falta), que quedan para la 0.14.

**Documentación y pruebas**

- Capítulo nuevo: [20. Biblioteca de hechos](docs/tutorial/20-hechos.md), con una página de wiki inventada y unas notas (`practica/hechos/`). Capítulo 5: interés en YouTube. Capítulo 1: el extra `pdf`. README: secciones 5.19 y 5.20 y la fila de `hechos`.
- Los archivos de práctica `busqueda.json` y `busqueda-bilingue.json` ahora dicen cuándo se "leyeron" (`fetched_at`), para que las vistas al día salgan iguales en cualquier computadora.
- 337 pruebas (antes 306).

**Revisión antes de subir**

Una revisión del código encontró diez detalles, todos corregidos y con su prueba:

- Una página de Wikipedia guardada salía vacía: la clase `vector-…` de su `<html>` hacía saltar todo. Ahora se comparan nombres de clase enteros.
- Los superíndices se perdían ("2<sup>31</sup>" quedaba "2"). Ahora quedan como `2^31`; las notas como [1] se siguen saltando.
- Un PDF dañado detenía toda la importación. Ahora se avisa y se sigue con los demás archivos.
- Las corridas de práctica (`--busqueda` de un archivo) guardaban lecturas de interés inventadas en tu base. Ahora solo se guardan las búsquedas hechas en YouTube.
- Un `seccion = 2` en un hecho hacía fallar `brief`. Ahora se avisa al leer el proyecto.
- Un número de pasaje podía volver a usarse después de importar de nuevo y apuntar a otro texto. Ahora un número nunca se repite (`AUTOINCREMENT`).
- Un índice creado sin FTS5 quedaba vacío para siempre. Ahora se rehace solo.
- Tablas dentro de tablas perdían celdas, y una tabla escondida (navbox) podía cambiar los nombres de columna de la siguiente.
- El aviso de copia en frases cortas comparaba letras sueltas. Ahora compara palabras enteras.
- "cómo", "más" y otras palabras vacías con tilde no se quitaban de la búsqueda.

## 0.12.2 (24 de diciembre de 2026)

Explicado con el porqué: [reporte de la 0.12.2](docs/reports/0.12.2.md) (en inglés).

**Agregado**

- **`dominios` en `[radar.relevancia]`:** tu lista de sitios que cuentan como pista de tu nicho, además de los que traen los vocabularios de `lexicos`. Ejemplo: `dominios = ["minecraft.wiki"]`. *Por qué:* los sitios de los vocabularios son de programación y fintech (`github.com`, `pypi.org`…), y tu nicho ahora es Minecraft técnico; no había forma de decirle al radar cuáles son tus sitios. Puedes pegar una dirección completa: raxcs se queda con el sitio. Un subdominio cuenta (`es.minecraft.wiki`), un sitio que solo se parece no.
- La huella de tu perfil incluye tus dominios, así que el aviso de "tu perfil no cambia desde hace 90 días" sabe cuando los cambias. Sin la opción, la huella queda igual que antes.

**Corregido en la documentación**

- El capítulo 17 y el README decían que un sitio de tu nicho vale 0.6. En el código vale 0.6, pero el sitio llega en la descripción del enlace, y la descripción pesa la mitad: en la práctica es 0.3. Un enlace solo deja el elemento como dudoso; con una pista más en el título, cuenta. No cambió el cálculo, solo lo que dice la documentación.

**Lo que no hace, a propósito**

- No lee las páginas de esos sitios. Solo usa el sitio del enlace que ya trae Hacker News.

**Pendiente antes del lanzamiento**

- Punto 18 de [docs/PENDIENTES.md](docs/PENDIENTES.md): hoy solo Hacker News trae el sitio de un enlace, así que esta pista aparece poco.

**Pruebas**

- 306 pruebas (antes 302): el sitio de una dirección pegada, que cuenten los subdominios y no los parecidos, que sin la opción nada cambie y que una entrada mala se avise.

## 0.12.1 (24 de diciembre de 2026)

Arreglo, explicado con el porqué: [reporte de la 0.12.1](docs/reports/0.12.1.md) (en inglés).

**Corregido**

- **La traducción automática fallaba en cada término** con un mensaje largo de PyTorch (`weights_only`) y `Cannot load model … stanza … combined.pt`. *Por qué pasaba:* Argos Translate parte el texto en frases antes de traducir, y para el español usa Stanza. Los modelos de Stanza que traen los paquetes de idioma son archivos viejos, y PyTorch 2.6 cambió `torch.load` para cargar solo pesos (`weights_only=True`) por seguridad, así que los rechaza. *Arreglo:* antes de cargar Argos, raxcs le pide otra forma de partir las frases, sin Stanza: MiniSBD en Argos 1.11 o más nuevo, spaCy en la 1.10. Si definiste la variable de entorno `ARGOS_CHUNK_TYPE`, raxcs no la toca (un valor en el `settings.json` de Argos sí queda debajo del de raxcs).
- **Un solo aviso, no uno por término.** Si Argos falla así, raxcs lo dice una vez con el arreglo (`pip install -U argostranslate`) y sigue la corrida sin traducción automática; los pares, tu audiencia y Wikipedia siguen funcionando. Otro error (falta un paquete de idioma, o la primera descarga de MiniSBD sin internet) también se avisa una vez por par de idiomas, y un `ARGOS_CHUNK_TYPE` que tu Argos no conoce ya no detiene la corrida.
- El extra `traducir` pide `argostranslate>=1.11`.

**Lo que no hace, a propósito**

- No apaga la revisión de PyTorch (`weights_only=False` o `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD`): cargar un archivo así puede ejecutar código escondido en él, y la variable afectaría a todo lo que use PyTorch en tu computadora.

**Pendiente antes del lanzamiento**

- Punto 17 de [docs/PENDIENTES.md](docs/PENDIENTES.md): no se probó con Argos y PyTorch reales, y Argos 1.9 o anterior no tiene cómo evitar Stanza.

**Pruebas**

- 302 pruebas (antes 294): la versión de Argos y su forma de partir frases, que tu `ARGOS_CHUNK_TYPE` gana, el aviso único, un aviso por par para otros errores, que un valor desconocido no detiene la corrida y que nunca se apaga la revisión de PyTorch.

**Revisión antes de subir**

- Se revisó el cambio contra el código real de Argos 1.10.0 y 1.11.0 (no instalado, leído): el nombre del ajuste, cuándo se lee, que `MINISBD` rompe la 1.10 y que nada de raxcs carga Argos antes. Encontró tres detalles, ya corregidos: el `settings.json` de Argos (documentado), un `ARGOS_CHUNK_TYPE` desconocido que detenía la corrida, y un error repetido por término sin internet.

## 0.12.0 (24 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.12.0](docs/reports/0.12.0.md) (en inglés). El plan, con el porqué: [diseño, parte B](docs/diseno/0.11.0.md).

**Por qué.** Para que tu canal encaje con quien de verdad lo ve, hace falta saber quién lo ve. Un "perfil de audiencia" suele ser una persona inventada; esta versión guarda solo lo que midió Studio, como partes de un total, y pone a prueba tus suposiciones con esos datos.

**Nuevo**

- `raxcs audiencia`: lee las exportaciones del modo avanzado de Studio (países, edad, género, dispositivo, suscritos o no, fuentes de tráfico, términos de búsqueda), en español o en inglés → `output/audiencia.md`, con una sección por campo, su fuente y su fecha. *Por qué:* la exportación no necesita conectar tu cuenta, y cada número queda con su origen.
- **Tarjetas copiadas** (`--tarjetas`): canales y contenido que ve tu audiencia, formatos que ve (largo, Shorts, en vivo) y cuándo está en YouTube. *Por qué:* la pestaña Audiencia no las exporta; quedan marcadas como copiadas, no como medidas.
- **Tus búsquedas** (`--busquedas`): las de Studio > Investigación, el mismo archivo de `investigar --audiencia`.
- **Lecturas con fecha** en `data/raxcs.db`: el reporte dice cuánto cambió la parte más grande desde la lectura anterior. *Por qué:* una audiencia cambia, y el perfil también se puede quedar viejo.
- **Tus supuestos contra los datos** (`--supuesto edad=18-24` o `[audiencia.supuestos]`): coincide, no coincide o sin dato. *Por qué:* lo que crees de tu audiencia es una hipótesis hasta que un dato la confirma.
- **Resumen solo con lo medido:** una frase con lo más grande de países, edad, dispositivo y suscripción. Lo copiado no entra.
- `raxcs formatos` suma la columna "Tu audiencia ve": cuántos canales de cada formato están en tu tarjeta de canales; desempata justo después de los canales. *Por qué:* un formato que usa un canal que tu audiencia ya ve está más cerca de ella.
- `raxcs brief` agrega "Tu audiencia" a `brief.md`: lo medido, un aviso si más de la mitad mira en el teléfono, tus búsquedas y el contenido que ve tu audiencia.

**Lo que no hace, a propósito**

- No inventa una persona con nombre ni historia, ni guarda nada de un espectador.
- No lee comentarios todavía: necesita una clave de la API y cuota (punto 16 de pendientes).

**Pendiente antes del lanzamiento**

En [docs/PENDIENTES.md](docs/PENDIENTES.md), puntos 13 a 16: confirmar los nombres de columna con una exportación real; los datos que Studio oculta en canales chicos; el supuesto que se compara como texto (rangos y sinónimos); los comentarios.

**Documentación y pruebas**

- Capítulo nuevo del tutorial: [19. Tu audiencia](docs/tutorial/19-audiencia.md), con tres exportaciones inventadas y un archivo de tarjetas (`practica/audiencia/`). README: sección 5.18 y la fila de `audiencia`. Capítulo 14: tres errores nuevos.
- 294 pruebas (antes 281).

## 0.11.0 (24 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.11.0](docs/reports/0.11.0.md) (en inglés). El plan antes del código, con el porqué de cada parte: [diseño de la 0.11 y la 0.12](docs/diseno/0.11.0.md).

**Por qué.** YouTube recomienda videos a cada espectador, no canales, y un canal puede cambiar de tema. Esta versión saca ideas de formatos que funcionan en varios canales a la vez y de series de videos, y trae cada versión nueva a tu computadora con un comando. El perfil de audiencia queda para la 0.12.

**Nuevo**

- `raxcs formatos`: frases de título que usan 3 canales o más, en 3 videos o más (`construi … minecraft`, `la matematica detras`, `{n} dias en minecraft`) → `output/formatos.md` y `output/formatos.csv`. *Por qué:* el canal es un testigo, no la unidad; un canal que cambia de tema no borra un formato que funcionó en otros cinco.
- **La bolsa de videos:** tus `studio-import` (con la cifra «Nx» de Studio tal cual), el RSS de tus canales (con la mediana del canal que calcula raxcs) y tus CSV, por ejemplo de vidIQ. El mismo video cuenta una vez. *Por qué:* Studio > Investigación agrupa videos de cualquier canal como tu nicho; es lo más cerca que se puede leer de lo que YouTube ve.
- **Dos listas, sin puntaje combinado:** de tu nicho (encaje con la relevancia de la 0.10 de 50 % o más) y de fuera para adaptar (encaje bajo, 4 canales o más, 2x o más). Orden: canales, veces lo habitual, recientes. *Por qué:* juntar todo en un número sería inventar pesos, como ya decía el radar.
- `raxcs formatos --probar "título"`: las frases de un título, su esqueleto y en qué formatos cae. *Por qué:* para escribir un título nuevo con un formato que ya funciona.
- `raxcs series`: títulos numerados (parte, ep., día, #) de un mismo canal o listas de reproducción (`--playlist`, `--playlist-rss`), con cada cuántos días sale un episodio, si sigue activa y último ÷ primero. *Por qué:* YouTube dice que un episodio nuevo puede hacer subir a los viejos.
- `raxcs actualizar`: compara tu versión con la de GitHub y muestra lo nuevo del CHANGELOG; revisa que el clon no tenga cambios tuyos; corre `git pull --ff-only`, `pip install .` con los extras que ya tienes y `raxcs doctor`; lista las opciones nuevas del ejemplo que tu `config.toml` no tiene. `--revisar` no cambia nada. `--completar-config` agrega las secciones que faltan, con una copia de tu archivo en `privado/`. *Por qué:* `pip install .` copia el código dentro de Python, así que un `git pull` solo deja el comando `raxcs` en la versión de antes.
- Sección `[formatos]` en `config.toml`, toda opcional.

**Cambio de plan, medido**

- El diseño agrupaba títulos por su esqueleto entero. En una copia real de Studio (96 videos de 93 canales) no encontró ningún formato, ni con 2 canales como mínimo: las palabras chicas ("a", "la", "el") quedaban fijas y cada esqueleto salía único. Por eso un formato es una frase compartida. El esqueleto sigue, en `--probar`.

**Ejercicios resueltos**

Raymond pidió que Claude los completara; cada paso tiene su porqué en un comentario, para estudiarlos.

- `es_mas_nueva()` en `raxcs/actualizar.py`: convierte cada versión en una tupla de números y compara las tuplas. *Por qué:* como texto, "0.10.0" va antes que "0.9.0". Un texto que no es versión da `ValueError`, para que una descarga rota nunca parezca una actualización.
- `esqueleto()` en `raxcs/formatos.py`: convierte un título en su patrón, como `construi {x} en minecraft`.

**Pendiente antes del lanzamiento**

En [docs/PENDIENTES.md](docs/PENDIENTES.md), puntos 6 a 12, todos abiertos:

6. **`actualizar` sin probar en Windows** (`raxcs.exe` en uso, git en el PATH).
7. **Las opciones sueltas del config** solo se listan; las secciones enteras sí se agregan.
8. **`actualizar` solo actúa cuando cambia el número de versión.**
9. **Con pocos videos salen pocos formatos:** una copia de Studio trae casi un video por canal.
10. **La misma idea con otras palabras** da dos frases.
11. **Una frase de tema** puede pasar por formato si está en menos del 40 % de los títulos.
12. **Último ÷ primero mezcla la edad** de los episodios.

**Documentación**

- Capítulo nuevo del tutorial: [18. Formatos y series](docs/tutorial/18-formatos.md), con 20 videos inventados de 16 canales y un canal con una serie de 5 episodios (`practica/formatos/`).
- Capítulo 1: sección "Actualizar a una versión nueva". Capítulo 14: errores de formatos, series y actualizar. README: secciones 5.16 y 5.17, filas en la referencia de comandos y en "En qué se basa cada cálculo".

**Pruebas**

- 281 pruebas (antes 246): frases, huecos, uniones, el corte de tema, las dos listas, `--probar`, números de serie, ritmo, activa, listas de reproducción, cada fuente de la bolsa, el config, los dos comandos con la práctica, cada pieza de `actualizar` y una vuelta real de `git pull` con un repositorio local que deja intacto un `config.toml`.

## 0.10.0 (20 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.10.0](docs/reports/0.10.0.md) (en inglés).

**Por qué.** El radar busca por palabras, y una palabra puede tener varios sentidos. Al buscar "python" también llegaban noticias de una pitón en Florida o de Monty Python, y esas noticias inflaban las menciones, los temas en varias fuentes y los temas emergentes. Esta versión le da a cada elemento un puntaje de relevancia para tu nicho, para que un término cuente solo en el sentido que tu canal le da, y deja a la vista lo que quedó fuera para que lo puedas revisar.

**Nuevo**

- **Puntaje de relevancia (0 a 1) para cada elemento del radar**, con su estado (cuenta, dudoso o fuera) y su motivo escrito. Solo lo que cuenta suma en las secciones 1 a 3 del reporte. *Por qué:* un número que mezcla dos sentidos de una palabra no dice nada de tu nicho.
- **Pistas del título.** Un término tuyo claro, una palabra declarada (tus palabras clave, `nicho_en` y los vocabularios de inicio), un número de versión o un sitio de tu nicho valen 0.6; una palabra aprendida de tus canales y de GitHub vale 0.3 (0.15 si salió una sola vez). Las pistas se combinan como indicios independientes, y las palabras neutras no restan. *Por qué:* así lo lees tú: no importa el término, importa el resto de la frase.
- **Sentidos de un término** (`[radar.sentidos]`): palabras que confirman el tuyo (`si`) y palabras de otro sentido (`no`). Un término de esa lista deja de contar como pista por sí solo. *Por qué:* todos los resultados de buscar "python" traen "python"; lo que dice cuál python es está alrededor.
- **Vocabularios de inicio** en `raxcs/saber/lexicos.toml`: `programacion` y `fintech`, en español y en inglés, con una lista de sitios. Se eligen con `lexicos`. *Por qué:* un perfil sin palabras no puede reconocer nada el primer día; son un punto de partida escrito a mano, no datos medidos.
- **Fuentes de confianza** (`confiar_en`): tus canales vigilados y GitHub cuentan siempre y enseñan palabras al perfil. *Por qué:* esos canales los elegiste tú, y en GitHub todo es código.
- **Tus marcas:** `raxcs radar --marcar URL si|no`. Con 5 de cada tipo, un modelo de Bayes ingenuo aprende de tus decisiones y su probabilidad se promedia con las pistas. *Por qué:* nadie sabe mejor que tú qué es de tu nicho.
- `raxcs radar --probar "título"`: el puntaje y el motivo de un título, sin revisar nada. *Por qué:* para entender una decisión y probar un cambio del config antes de la siguiente revisión.
- **Embeddings opcionales** (`usar_embeddings`, con `pip install ".[embeddings]"`): el puntaje pasa a ser el coseno entre el título y la descripción de tu nicho, con su propio umbral. Lo básico del sistema sigue sin librerías de fuera. *Por qué:* entienden frases, pero pesan cientos de MB; tú decides si los instalas.
- **Sección 5 del reporte y `output/radar-relevancia.csv`:** el puntaje de cada elemento de la ventana, lo que quedó fuera, los dudosos, lo que cuenta por poco y lo nuevo fuera de tu perfil. `--sin-relevancia` cuenta todo, como en la 0.9.

**Pendiente antes del lanzamiento**

Esta lista, en [docs/PENDIENTES.md](docs/PENDIENTES.md), se pone al día en cada versión. Ninguno de los cinco puntos está cerrado: la 0.10 los reduce y deja escrito lo que falta.

1. **Los títulos cortos** (reducido). *Problema:* con pocas palabras, algunos buenos quedan fuera y algunos malos cuentan. *Hecho:* se lee la descripción de YouTube, el resumen de arXiv, el sitio enlazado de Hacker News y la descripción de Google Noticias, a mitad de peso y solo si el título no alcanza; las versiones cuentan como pista; una franja de dudosos (`banda`, 0.15) entre lo que cuenta y lo que queda fuera. *Queda:* Google Noticias y Hacker News traen poco texto, y las palabras sueltas no ven el sentido de la frase. *Previsto:* medir los embeddings con datos reales.
2. **El umbral hay que afinarlo** (reducido). *Problema:* muy estricto esconde tendencias; muy suelto deja entrar ruido. *Hecho:* 0.4 por defecto; `raxcs radar --calibrar [DIAS]` muestra con lo ya leído cuántos contarían con cada umbral y cómo coinciden con tus marcas (juzgadas sin el modelo de marcas, para que no se califiquen solas); `--umbral` prueba otro valor sin tocar el config. *Queda:* el 0.4 salió de datos inventados. *Previsto:* ajustarlo con dos semanas de revisiones reales y 20 marcas.
3. **La versión buena pesa más** (reducido). *Problema:* los embeddings necesitan cientos de MB y son más lentos en una CPU. *Hecho:* son opcionales; si faltan, el radar avisa y usa las pistas, y el reporte dice qué método se usó. *Queda:* no se probaron con el modelo real. *Previsto:* probarlo en tu computadora y calibrar su umbral.
4. **El perfil se puede quedar viejo** (reducido). *Problema:* si el canal cambia y el perfil no, el radar filtra para el canal de antes. *Hecho:* el perfil se arma de nuevo en cada revisión con tu config y tus canales; avisa si la parte que escribes no cambia en 90 días (`perfil_viejo_dias`) o si más del 20 % queda dudoso (`aviso_dudosos`). *Queda:* el aviso de 90 días no sabe si tu canal cambió. *Previsto:* comparar el perfil con los títulos de tus videos recientes.
5. **El sesgo hacia lo conocido** (reducido). *Problema:* un perfil de lo que tu nicho es hoy puede esconder justo lo nuevo. *Hecho:* lo que queda fuera se lista con su motivo, y la sección "Nuevo y fuera de tu perfil" junta lo dudoso o fuera que aparece en varias fuentes a la vez; sale en el resumen. *Queda:* algo nuevo en una sola fuente no se ve. *Previsto:* avisar de las palabras nuevas que crecen de una revisión a otra.

**Cambios**

- La base de datos suma `radar_marcas`, `radar_perfil` y la columna `contexto` en `radar_items`. Una base de la 0.9 gana la columna sola, sin perder nada.
- El RSS de YouTube guarda la descripción de cada video, para la relevancia.
- En la tabla de temas, "Wikipedia ayer" dice "sin dato (sin serie de Wikipedia)" cuando no se leyó la serie, en vez de "no está en [topics]".

**Documentación**

- Capítulo nuevo del tutorial: [17. Relevancia para tu nicho](docs/tutorial/17-relevancia.md), con 19 resultados inventados de buscar "python", lo que cuenta, lo que queda fuera, los dudosos, lo nuevo, dónde se equivoca y cómo corregirlo, las marcas y la calibración. Archivo de práctica: `practica/radar/fuentes-python.json`.
- [Pendientes antes del lanzamiento](docs/PENDIENTES.md): lista nueva que se pone al día en cada versión.
- Los capítulos 1, 2, 13, 14 y 16 se pusieron al día. El README suma la sección [5.15](README.md#515-relevancia-para-tu-nicho-relevanciapy), el caso de uso UC25, las tablas nuevas del modelo de datos, las opciones nuevas en la referencia de comandos y los límites nuevos.

**Pruebas**

- 246 pruebas (antes 218): cada regla de la relevancia, cada arreglo de los cinco pendientes, la línea de comandos (`--probar`, `--marcar`, `--calibrar`, `--umbral`, `--sin-relevancia`), la base de la 0.9 que se actualiza sola y que el capítulo 17 muestre las salidas reales.
- Medido en la práctica del capítulo 17 (datos inventados): de 11 elementos de programación con contexto, 7 cuentan, 1 queda dudoso y 3 quedan fuera (2 de ellos salen como nuevos fuera del perfil); de 7 de otros temas, 6 quedan fuera y 1 cuenta. Con datos reales los números van a ser otros.

## 0.9.0 (19 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.9.0](docs/reports/0.9.0.md) (en inglés).

**Por qué.** El sistema ya detectaba tendencias, pero tarde: `topics` mira el pico de la última semana y `outliers` solo puntúa videos de 7 días o más. Una tendencia se veía cuando ya tenía una semana, y una tendencia vale más mientras es nueva. Esta versión busca lo que empieza a moverse, cada pocas horas, en varias fuentes a la vez, como las "tendencias" de Feedly pero con fuentes gratis y cada número explicado.

**Nuevo**

- `raxcs radar`: lee en una pasada el RSS de tus canales de YouTube, Hacker News, arXiv, Google Noticias (en español y en inglés), GitHub y Wikipedia, guarda lo leído en `data/raxcs.db` y compara cada revisión con las anteriores. Escribe `output/radar.md` con cuatro partes, `output/radar-resumen.txt` con lo más fuerte y `output/radar-items.json` con lo leído. *Por qué:* una sola revisión que junta las fuentes es lo que hace falta para ver una coincidencia entre ellas.
- **Videos que despegan.** Para cada video de menos de 48 horas: veces la mediana de los videos de 7 días o más de su canal (funciona desde la primera revisión y nunca infla a un video joven), veces su inicio normal (las vistas que tenían los videos anteriores del canal a la misma edad, interpoladas entre dos lecturas reales del radar) y vistas por hora. *Por qué:* comparar con su propio canal a la misma edad es lo que permite ver un despegue el primer día, no el séptimo.
- **Tus temas en varias fuentes.** Cuántos elementos de cada fuente hablan de cada término, con su par en inglés de `[idiomas.pares]`, y el ritmo: menciones de 24 horas ÷ mediana por día de los 7 días anteriores, contando solo los días que el radar revisó. *Por qué:* un tema que sale en varias fuentes a la vez es más que ruido de una sola, y un día con la computadora apagada no debe parecer un día sin menciones.
- **Temas emergentes.** Palabras y frases de dos palabras que aparecen en títulos de 2 fuentes o más sin que las hayas buscado; "Nuevo" dice si no estaban en la revisión anterior. *Por qué:* lo más valioso de un radar es lo que no sabías que tenías que buscar.
- **Pico de un día en Wikipedia.** El último día publicado contra los 90 anteriores, con el mismo z robusto de `topics`. *Por qué:* con un día en vez de una semana, un pico se ve al día siguiente.
- `raxcs radar --programar`: imprime la línea de `schtasks` (Windows) y de `cron` para correrlo cada `cada_horas`. No programa nada. *Por qué:* el ritmo y el inicio normal necesitan revisiones seguidas; programarlo en tu computadora es decisión tuya.
- Sección `[radar]` en `config.toml`: términos en español y en inglés, fuentes, categorías de arXiv, país de las noticias, ventana y umbrales. Todo opcional.
- Caché corta para las fuentes del radar: una hora para Hacker News, Google Noticias y GitHub; seis horas para arXiv y Wikipedia. Las vistas de YouTube nunca se guardan en caché, porque cada revisión es una medición.

**Corregido**

- Un `@handle` en `sources.youtube_channels` o en `--channel` podía leer los videos de otro canal. Para pasar del handle al id `UC...`, raxcs tomaba el primer `"channelId"` del HTML de la página del canal, y esa página también nombra otros canales (destacados, recomendados) antes que el suyo. Ahora usa primero el id propio de la página (`externalId`, el enlace canónico o `og:url`) y solo si no está usa la búsqueda anterior. *Por qué:* con `@Derivando` salían videos de un canal de curiosidades y con `@VisualEconomik` los de otro canal, y `outliers`, `investigar` y `evergreen` los medían como si fueran de esos canales. El radar lee los canales de la misma forma, así que también lo necesitaba. Los ids `UC...` escritos a mano no cambian. (Este arreglo ya estaba en el repositorio desde el 19 de diciembre, sin versión; ahora entra en la 0.9.0.)

**Respetando cada fuente**

- arXiv pide una consulta cada 3 segundos y una conexión a la vez: el radar espera 3.1 segundos entre descargas reales. GitHub sin cuenta permite unas 10 búsquedas por minuto: espera 6 segundos.
- Un término que falla (por ejemplo, por demasiadas consultas) se salta con un aviso y el resto de la fuente sigue. La sección Fuentes del reporte dice qué falló. Nada se rellena.

**Lo que no hace, a propósito**

- **Reddit no es una fuente.** Reddit cerró sus feeds RSS en noviembre de 2026 y cierra su API a las aplicaciones no registradas en enero de 2027 y al público en marzo de 2027. Leerlo de otra forma iría contra sus condiciones.
- **Google Trends tampoco.** No tiene API oficial.
- **No hay un puntaje combinado.** Cada lista se ordena con una regla escrita (fuentes, luego ritmo, luego menciones). Juntar todo en un número sería inventar pesos.
- **No es en vivo.** Las fuentes gratis se actualizan cada pocas horas y Wikipedia publica cada día el día anterior: el radar detecta en horas, no en minutos.

**Documentación**

- Capítulo nuevo del tutorial: [16. Radar de tendencias](docs/tutorial/16-radar.md), con una práctica de dos revisiones del mismo día (08:00 y 16:00) en la que un video despega entre una y otra, cómo leer cada parte, cómo configurarlo, cómo programarlo y cuánto tarda cada parte en servir. Archivos de práctica inventados en `practica/radar/`.
- Los capítulos 1, 2, 13 y 14 se pusieron al día. El README suma la sección [5.14](README.md#514-radar-de-tendencias-radarpy), el caso de uso UC24, las cuatro tablas nuevas en el modelo de datos, la fila de `radar` en la referencia de comandos y los límites nuevos.

**Pruebas**

- 218 pruebas (antes 186, 187 con el arreglo de los handles): el formato de cada fuente; la espera de arXiv; un término que falla no detiene la fuente; la caché en horas; la interpolación que nunca extrapola; veces la mediana del canal y veces el inicio normal, con "sin dato" y su motivo; vistas por hora; el ritmo solo con días revisados; los pares español-inglés; temas emergentes de varias fuentes, sin tus términos ni palabras comunes, y frases que se juntan; el pico de un día; la validación de `[radar]`; dos revisiones de práctica de punta a punta; `--programar` que no ejecuta nada; y que el capítulo 16 muestre las salidas reales.
- Las fuentes de internet del radar se probaron con respuestas guardadas, no en vivo.

## 0.8.0 (18 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.8.0](docs/reports/0.8.0.md) (en inglés).

**Por qué.** Se dicen muchas cosas sobre "el algoritmo de YouTube" y casi ninguna trae fuente. Esta versión guarda dentro del sistema lo que YouTube publicó sobre su sistema de recomendaciones y lo que midieron estudios serios, con su fuente, su fecha y qué tanto confiar en cada cosa, para que las decisiones del canal se apoyen en eso y no en mitos.

**Nuevo**

- `raxcs conocimiento`: lista lo que se sabe de cómo recomienda YouTube y escribe `output/conocimiento.md` con los datos, las tensiones entre fuentes, lo pendiente y las fuentes completas. Filtra con `--tema`, `--aplica`, `--plataforma` y `--tipo`. *Por qué:* para consultar un tema antes de decidir, con la fuente al lado.
- La base, `raxcs/saber/youtube.toml`: 32 datos de 14 fuentes, cada una leída y comprobada una por una el 18 de diciembre de 2026. Son 4 páginas oficiales de YouTube (su blog de 2021 y tres artículos del Centro de ayuda), 2 papers de investigadores de YouTube (2016 y 2019), 5 estudios independientes sobre YouTube (2012 a 2024) y 3 de otras plataformas (dos de TikTok y uno de Netflix). *Por qué estas:* son las fuentes públicas que describen el sistema o lo midieron con un método escrito; lo que circula sin fuente quedó fuera.
- Confianza calculada con una regla fija: empieza en alta (oficial o revisado por pares) o media (preprint o informe de empresa), baja un nivel si la transferencia a YouTube es probable, queda en baja si es incierta, y baja un nivel si la fuente tiene más de 5 años. *Por qué:* para que la confianza no dependa de qué tan convincente suena un dato, y para que los papers viejos de YouTube no se lean como el sistema de hoy.
- Las fuentes oficiales son solo de YouTube. Los estudios de otras plataformas llevan su plataforma y nunca pueden ser transferencia directa: el programa rechaza la base si alguno lo es. *Por qué:* lo que pasa en TikTok no es un hecho de YouTube.
- `raxcs conocimiento --revisar-fuentes`: compara el texto de las cuatro páginas oficiales (sin scripts ni menús) con la copia anterior y lee el RSS del blog de YouTube. Una entrada nueva cuenta si su título tiene palabras de la base. Cada cambio queda "por revisar" con su diferencia, y se cierra con `--marcar-revisado FUENTE --nota "…"`. Sin internet, `--offline --guardadas paginas.json`. *Por qué:* YouTube cambia su ayuda y publica en su blog; la base necesita saber cuándo leer de nuevo, sin reescribirse sola.
- Fuentes para leer de nuevo: una oficial sin leer en 180 días, o un estudio en 365, sale en la lista. *Por qué:* lo que se leyó hace un año puede no ser cierto hoy.
- `raxcs conocimiento --copiar archivo.toml` y `[conocimiento] archivo` en `config.toml`, para editar tu propia copia. *Por qué:* la base viene dentro del programa, y quien lo instala con pip no puede editarla ahí.
- `brief` suma la sección "Lo que se sabe de cómo recomienda YouTube"; `publish`, "Lo que se sabe antes de subir"; `evergreen`, "En qué se apoyan los criterios". Cada una muestra hasta 5 datos de transferencia directa y confianza alta o media, con su fuente. *Por qué:* es donde se decide el guion, el título y la biblioteca.
- `publish` avisa cuando un título está casi todo en mayúsculas (más del 60 % de sus letras). *Por qué:* YouTube pide evitarlo en su Centro de ayuda.

**Lo que no hace, a propósito**

- `investigar`, `outliers`, `dashboard` y `goal` no cambian ningún número por la base. Ninguna fuente publica pesos ni fórmulas; convertir estos datos en puntajes sería inventar números.
- No es el algoritmo de YouTube. El sistema vivo no es público, los papers de YouTube son de 2016 y 2019 y las páginas de ayuda no tienen fecha.

**Estudios y derechos de autor**

Cada dato es un resumen en palabras propias. Las citas textuales son de 15 palabras o menos y el programa rechaza las más largas. No se guarda ningún PDF ni texto completo. Cada fuente anota su licencia, su diseño y su muestra; de un artículo de pago (Bärtl, 2018) solo se usó su resumen público.

**Documentación**

- Capítulo nuevo del tutorial: [15. Lo que se sabe de cómo recomienda YouTube](docs/tutorial/15-conocimiento.md), con la regla de confianza, la práctica de detectar un cambio y cerrarlo, cómo editar tu copia y qué se puede guardar de un estudio. Archivos de práctica inventados: `fuentes-antes.json` y `fuentes-despues.json`.
- Los capítulos 1, 2, 5, 6, 10, 13 y 14 se pusieron al día. El README suma la sección [5.13](README.md#513-lo-que-se-sabe-de-cómo-recomienda-youtube-conocimientopy), el caso de uso UC23, las cuatro tablas nuevas en el modelo de datos y los límites nuevos.

**Pruebas**

- 186 pruebas (antes 166): la base valida; las reglas de fuentes, citas y transferencia; la regla de confianza en cada caso; los filtros; las fuentes viejas por fecha; un script que cambia no cuenta como cambio; la detección de un cambio y de una entrada relevante del blog; el cierre con `--marcar-revisado`; tu copia; las secciones del brief y el paquete; el aviso de mayúsculas; y que el capítulo 15 muestre las salidas reales.

## 0.7.0 (18 de diciembre de 2026)

Lo nuevo de esta versión, explicado parte por parte con diagramas: [reporte visual de la 0.7.0](docs/reports/0.7.0.md) (en inglés).

**Nuevo**

- `raxcs investigar --idiomas es en`: investiga cada tema en español y en inglés a la vez. Lee el autocompletar, la oferta de videos y el interés de Wikipedia de cada idioma por separado, y suma una quinta sección a la página, **Entre mercados**, que también queda en `output/entre-mercados.md`. Marca como oportunidad un tema fuerte en inglés ("canales pequeños rompen" o "demanda que dura") con poca oferta en español (menos de 50 videos recientes), y sugiere probarlo primero con un Short. Las cifras de los dos idiomas nunca se suman. `--tema-en` recibe términos en inglés.
- Traducción de términos en este orden: tus pares confirmados, las búsquedas de tu audiencia, el enlace entre idiomas de Wikipedia, pares sin confirmar y, si la instalas, la traducción automática de Argos Translate (gratis, sin internet). Cada traducción dice cómo se hizo. Si no hay ninguna, sale "sin traducción": no se inventa.
- Validación de cada término en el autocompletar en español, con variantes (sin tildes, sin artículo y el original en inglés). Lo que no aparece sale "sin validar" con el motivo; si sale otra forma, se investiga esa.
- `raxcs pares`: lista, agrega (`--agregar`), quita (`--quitar`), importa las búsquedas de tu audiencia (`--importar`) o prueba un término (`--probar`, `--de`). Sección `[idiomas]` en `config.toml`, con `[idiomas.pares]` para tus pares.
- Caché de consultas en `data/raxcs.db`: el autocompletar se reusa 7 días, la API de YouTube 3, las vistas de Wikipedia 1 y los enlaces entre idiomas 30. Cada dato sale con su fecha real de descarga. Al final de `investigar`, `topics` y `pares` dice cuántas consultas reusó y cuánta cuota de la API no gastó, contadas. `--sin-cache` descarga todo de nuevo. La clave de la API nunca se guarda.
- `raxcs brief --prompt-lang en|es` y `--medir-prompts`.
- `raxcs transcribe --lang auto`.

**La advertencia, y cómo se reduce**

La demanda en inglés no pasa igual al español, y una palabra clave traducida, sobre todo por una máquina, puede no coincidir con cómo se busca en español. Lo único que lo confirma es cómo rinde tu propio video. El sistema lo reduce así:

- Mide el español aparte y nunca suma los dos idiomas: la decisión se apoya en cifras del español, y el inglés solo dice qué mirar.
- Valida cada traducción en el autocompletar en español y marca "sin validar" las dudosas.
- Deja la traducción automática al final, marcada, para que la confirmes tú.
- Toma las búsquedas reales de tu audiencia de Studio, que cuentan como validadas.
- Sugiere un Short antes que un video largo, para que una mala lectura cueste poco.

Qué tener en cuenta: lee cada idioma por separado; "sin validar" es "no comprobado", no "malo"; la traducción automática sirve para entender un tema, no para el título; nadie publica el volumen de búsqueda en español, y el sistema no lo estima.

**Cambios**

- El prompt de `brief` va en inglés por defecto y pide la respuesta en el idioma del video. **Medido:** en el proyecto del tutorial, 1,160 caracteres en español contra 1,152 en inglés, menos de 1 %. Los tokens solo se pueden medir con Ollama en tu computadora. El ahorro que sí se mide es el de la caché.
- `topics` dice la fecha real de lectura de cada tema.
- Las búsquedas de oferta usan días completos, para que la caché sirva entre corridas del mismo día.
- `raxcs doctor` dice si Argos Translate está instalado; `pip install ".[traducir]"` lo instala.

**Documentación**

- El capítulo 5 explica los dos idiomas con archivos de práctica inventados: la regla, el orden de traducción, la validación, la advertencia, cómo se reduce cada problema, qué tener en cuenta y la caché. Los capítulos 1, 2, 4, 6, 7, 13 y 14 se pusieron al día. El README suma la sección [5.12](README.md#512-dos-idiomas-idiomaspy-cachepy).

## 0.6.0 (18 de diciembre de 2026)

**Nuevo**

- `raxcs volumen`: deja el audio de uno o varios archivos a un volumen parejo con el filtro `loudnorm` de ffmpeg, en dos pasadas (mide y luego corrige con esa medición). Meta de −14 LUFS y pico de −1.5 dBTP por defecto, cambiables con `--lufs` y `--tp`. Vuelve a medir el resultado y muestra el antes y el después tal como los mide ffmpeg. La imagen se copia sin recomprimir. `--solo-medir` solo mide. Nunca escribe sobre el original.
- `raxcs quemar`: dibuja un `.srt` dentro de la imagen de cualquier video, con letra blanca y borde negro, tamaño según el video sea vertical u horizontal.
- `raxcs shorts --quemar`: con `--render` y `--segments`, deja también `shortN.subs.mp4` con los subtítulos en la imagen.

**Cambios**

- `raxcs doctor` muestra la versión de ffmpeg y si trae los filtros `loudnorm` y `subtitles`.
- Si falta ffmpeg, el mensaje dice cómo instalarlo en Windows (`winget install --id Gyan.FFmpeg -e`), macOS y Linux.

**Documentación**

- El capítulo 1 explica cómo instalar ffmpeg en Windows, con winget o a mano, y cómo comprobarlo. El capítulo 7 muestra qué hace el sistema y qué haces tú en la edición; el 8 explica el volumen y el 9 los subtítulos quemados. La rutina semanal y [Solución de problemas](docs/tutorial/14-problemas.md) se pusieron al día.

## 0.5.0 (18 de diciembre de 2026)

**Nuevo**

- `raxcs studio-import`: lee lo que copias de YouTube Studio > Investigación (vídeos y Shorts con más visualizaciones de lo habitual, y subidos recientemente en tu nicho) y lo guarda en `output/studio/investigacion-AAAA-MM-DD.csv`, una fila por tarjeta, con un resumen `.md`. Guarda el texto de Studio junto a su número aproximado, porque Studio redondea; el "19x" de Studio queda tal cual, y vistas ÷ suscriptores se calcula aparte. Lo que Studio no muestra queda vacío. Nunca pisa una copia anterior. El CSV sirve para `raxcs ideas --csv` y `raxcs evergreen --titulos`.

**Documentación**

- El capítulo 5 explica cómo copiar la página de Investigación y guardarla, con un archivo de práctica inventado. La rutina semanal lo incluye, y hay errores nuevos en [Solución de problemas](docs/tutorial/14-problemas.md).

## 0.4.0 (18 de diciembre de 2026)

**Nuevo**

- `raxcs outliers`: videos que sacan muchas más vistas que el resto de su canal, en dos tablas: recientes (menos de 90 días) y evergreen (90 días o más, comparados solo con videos igual de viejos). Mide veces la mediana del canal y veces los suscriptores, cada una con su fórmula. Lo que no se puede calcular sale "sin dato" con el motivo. Deja `output/outliers.csv` listo para `raxcs ideas --csv`.
- `raxcs investigar`: una página local, `output/investigacion.html`, parecida a la pestaña Investigación de YouTube Studio: videos atípicos, búsquedas del autocompletar con su interés, vacíos de contenido por término y las búsquedas de tu audiencia copiadas de Studio.
- Clave opcional de la YouTube Data API en la variable `YOUTUBE_API_KEY`: lee hasta 200 videos por canal con sus suscriptores y busca la oferta por tema. Nunca se imprime ni se guarda. La oferta leída queda en `output/busqueda.json` para no gastar cuota otra vez.
- Sección `[research]` en `config.toml`: términos, idioma y país.
- `raxcs evergreen`: los criterios de qué cuenta como evergreen escritos en un solo lugar, en tres grupos (tipo de video, datos del video y datos del tema). Revisa cada video y cada tema, da un veredicto en el que los datos pesan más que el título, y mide qué parte de tu biblioteca es evergreen por canal, junto a lo que declaraste en tus proyectos, frente a `mix.evergreen_share`. Escribe `output/evergreen.md`.
- Sección `[evergreen]` en `config.toml` con los umbrales de los criterios, que son ajustes iniciales.

**Documentación**

- Capítulo nuevo del tutorial: [Investigación y evergreen](docs/tutorial/05-investigacion.md), con archivos de práctica. Los capítulos siguientes se corrieron un número.
- El capítulo 5 explica los criterios de evergreen y cómo encontrar temas que duran. La rutina mensual mide tu mezcla con `raxcs evergreen`.
- Errores nuevos en [Solución de problemas](docs/tutorial/14-problemas.md).

**Corregido**

- Una prueba del tutorial dependía de la fecha del día (`goal` sin `--period`) y iba a fallar en GitHub Actions. El capítulo 12 ya no da un número fijo para ese caso, porque cambia cada día.

## 0.3.0 (17 de diciembre de 2026)

**Documentación**

- Tutorial paso a paso en [`docs/tutorial/`](docs/tutorial/README.md): 13 capítulos, de la instalación a la rutina semanal, con archivos de práctica inventados y marcados con "[EJEMPLO]".
- Pruebas que fallan si un comando o una opción no aparece en la documentación, si un enlace está roto o si las salidas del tutorial dejan de coincidir con las reales.

**Nuevo**

- `raxcs topics --offline`: analiza solo los temas de `--series`, sin consultar Wikipedia.
- `raxcs goal --period A..B`: dice qué rango de fechas exportaste de Studio. Con él, `v` se mide con las vistas de ese periodo y no con las de toda la vida del video.

**Corregido**

- `topics`: la aceleración y el pico salían como 0 cuando la serie era corta. Ahora dicen "sin dato" y cuántas semanas o días hacen falta.
- La relevancia del nicho cuenta los plurales: la palabra clave "algoritmo" ya encuentra "algoritmos".
- `goal` marca como "supuesto" un ritmo escrito con `--per-month`, igual que un `v` escrito a mano.
- La descripción del paquete de subida ya no deja dos líneas en blanco seguidas.
- El panel muestra las vistas sin decimales.
- Mensajes: `LEEME.txt` de Resolve usa `raxcs` en vez de `python -m raxcs`, y el aviso de faster-whisper da el comando de instalación correcto.

## 0.2.0 (17 de diciembre de 2026)

Primera versión publicada.

- Comandos `init`, `new`, `doctor`, `ideas`, `topics`, `brief`, `transcribe`, `cut`, `chapters`, `shorts`, `resolve`, `publish`, `dashboard`, `goal`, `horas` y `platforms`.
- Base de datos SQLite donde cada métrica lleva su fuente y su fecha.
- Archivos para DaVinci Resolve: EDL de cortes, marcadores y subtítulos.
- Shorts verticales 1080×1920 con ffmpeg.
- Pruebas automáticas en GitHub Actions con Python 3.11, 3.12 y 3.13.
