# Pendientes antes del lanzamiento

Lo que hay que arreglar o agregar antes de dar el sistema por terminado. Cada versión que toca uno de estos puntos lo pone al día aquí: qué hizo y qué queda. Un punto se cierra solo cuando está resuelto y probado con datos reales, no cuando se reduce.

**Estado:** abierto · reducido (hay un arreglo parcial, falta algo) · cerrado.

Última revisión: 0.12.1, 24 de diciembre de 2026.

## Relevancia para tu nicho (radar)

### 1. Los títulos cortos

- **Estado:** reducido en 0.10.0.
- **El problema:** "Python 3.14 is out" o "Python is everywhere now" traen muy pocas palabras. Con pocas palabras, algunos elementos buenos quedan fuera y algunos malos cuentan.
- **Por qué importa:** si lo bueno queda fuera, el radar no ve una tendencia real; si lo malo cuenta, la infla.
- **Lo que hizo 0.10.0:**
  - Lee el texto extra que da cada fuente: la descripción de los videos de YouTube, el resumen de arXiv, el sitio enlazado en Hacker News y la descripción de Google Noticias. Una pista ahí vale la mitad, y solo se usa cuando el título no alcanza.
  - Un número de versión junto al término cuenta como pista.
  - Agrega una franja de dudosos entre lo que cuenta y lo que queda fuera, a la vista en el reporte, en vez de un corte seco.
- **Lo que queda:**
  - Google Noticias casi no trae descripción, y Hacker News solo trae el enlace: los títulos cortos de esas fuentes siguen dependiendo del título.
  - Las palabras sueltas no ven el sentido de la frase ("a python in a server room" cuenta por "server").
  - **Arreglo previsto:** probar los embeddings con datos reales y medir si corrigen esos casos; si sirven, recomendarlos en la instalación.

### 2. El umbral hay que afinarlo

- **Estado:** reducido en 0.10.0.
- **El problema:** muy estricto esconde tendencias reales; muy suelto deja entrar ruido.
- **Por qué importa:** con un umbral mal puesto, todos los números del radar mienten un poco.
- **Lo que hizo 0.10.0:**
  - Pone 0.4 por defecto, que con las pistas del título equivale a una palabra declarada o a dos aprendidas.
  - `raxcs radar --calibrar` muestra, con lo ya leído, cuántos elementos contarían con cada umbral y cómo coinciden con tus marcas.
  - `--umbral` prueba otro umbral sin tocar el config.
- **Lo que queda:**
  - El 0.4 se eligió con los datos de práctica, que son inventados.
  - **Arreglo previsto:** con dos semanas de revisiones reales y al menos 20 marcas, medir la precisión y la cobertura de cada umbral, y ajustar el valor por defecto con esa medición.

### 3. La versión buena pesa más

- **Estado:** reducido en 0.10.0.
- **El problema:** los embeddings entienden frases, pero necesitan `sentence-transformers` y un modelo de unos cientos de MB, y en una CPU cada revisión tarda más.
- **Por qué importa:** si la versión buena es difícil de instalar, casi nadie la usa, y la versión liviana entiende menos.
- **Lo que hizo 0.10.0:**
  - Los embeddings son opcionales (`pip install ".[embeddings]"`, `usar_embeddings = true`), igual que la transcripción.
  - Lo básico del sistema sigue sin librerías de fuera.
  - Si los embeddings no están, el radar avisa y usa las pistas del título; el reporte siempre dice qué método se usó.
- **Lo que queda:**
  - Los embeddings no se probaron con el modelo real: la computadora donde se hizo la 0.10 no lo podía descargar.
  - `umbral_embeddings` (0.35) es una suposición.
  - **Arreglo previsto:** probarlo en la computadora del creador, medir el tiempo por revisión y calibrar su umbral con `--calibrar`.

### 4. El perfil se puede quedar viejo

- **Estado:** reducido en 0.10.0.
- **El problema:** si el canal cambia de enfoque y la descripción del nicho no, el radar sigue filtrando para el canal de antes.
- **Por qué importa:** el radar dejaría fuera justo lo nuevo de tu canal.
- **Lo que hizo 0.10.0:**
  - El perfil se arma de nuevo en cada revisión, con tu config y con lo que publican tus canales vigilados y GitHub.
  - Avisa cuando la parte que escribes tú (descripción, palabras clave, sentidos, vocabularios) no cambia en `perfil_viejo_dias` (90).
  - Avisa cuando más del 20 % de los elementos queda dudoso.
- **Lo que queda:**
  - El aviso de 90 días es solo un recordatorio: no sabe si tu canal cambió.
  - **Arreglo previsto:** comparar el perfil con los títulos de tus propios videos recientes (con la API o tu exportación de Studio) y avisar cuando tus videos dejan de parecerse a él.

### 5. El sesgo hacia lo conocido

- **Estado:** reducido en 0.10.0.
- **El problema:** un perfil hecho con lo que tu nicho es hoy puede bajarle el puntaje a algo de verdad nuevo, y eso es justo lo que un radar tiene que encontrar.
- **Por qué importa:** el radar dejaría fuera la próxima tendencia por no parecerse a las anteriores.
- **Lo que hizo 0.10.0:**
  - Lo que queda fuera no desaparece: se lista con su motivo.
  - La sección "Nuevo y fuera de tu perfil" junta lo dudoso o fuera que aparece en varias fuentes a la vez, menos lo descartado por otro sentido. Sale en el resumen.
  - Las palabras de tus canales vigilados se aprenden solas, así que un tema nuevo que tus canales empiezan a tocar entra al perfil.
- **Lo que queda:**
  - Algo nuevo que sale en una sola fuente sigue sin verse.
  - **Arreglo previsto:** guardar cuántas veces aparece cada palabra nueva y avisar de las que crecen de una revisión a otra, aunque estén en una sola fuente.

## Actualizar (`raxcs actualizar`, 0.11.0)

### 6. Probarlo en Windows

- **Estado:** abierto.
- **El problema:** se probó en Linux con un repositorio local, no en la computadora del creador. En Windows, `raxcs.exe` puede estar en uso mientras pip intenta reemplazarlo, y git tiene que estar en el PATH.
- **Por qué importa:** si pip falla a mitad, el código de la carpeta queda nuevo y el comando instalado queda viejo.
- **Lo que hay:** si pip falla, el mensaje lo dice y propone `python -m raxcs actualizar` desde la carpeta del clon; `--sin-pip` hace solo el `git pull`.
- **Arreglo previsto:** correrlo en Windows con la próxima versión publicada y anotar lo que pase.

### 7. Las opciones sueltas del config no se agregan solas

- **Estado:** abierto.
- **El problema:** `--completar-config` agrega secciones enteras que faltan, pero una opción nueva dentro de una sección que ya tienes solo se lista. Escribir dentro de un archivo TOML sin una librería que lo edite podría romper tus comentarios.
- **Por qué importa:** una opción nueva sin escribir usa su valor por defecto sin que lo veas en tu archivo.
- **Arreglo previsto:** medir si hace falta; si sí, usar `tomlkit`, opcional, que edita TOML sin perder comentarios.

### 8. Solo actualiza cuando cambia el número de versión

- **Estado:** abierto.
- **El problema:** `raxcs actualizar` compara números de versión. Un cambio subido sin versión nueva (como el trabajo "sin publicar" de la 0.11) no lo ve: dice que ya tienes la última.
- **Por qué importa:** quien quiera probar lo que está en curso tiene que hacer `git pull` y `pip install .` a mano.
- **Lo que hay:** cada versión publicada sube su número, así que `actualizar` la ve.
- **Arreglo previsto:** decidir entre comparar también el commit de GitHub con el tuyo (`--en-curso`) o subir versiones de prueba como 0.12.0.dev1.

## Formatos y series (0.11.0)

### 9. Con pocos videos salen pocos formatos

- **Estado:** abierto.
- **El problema:** una copia de Studio > Investigación trae casi un video por canal. En una copia real (96 videos de 93 canales) salieron 3 formatos, y los tres eran más tema que formato.
- **Por qué importa:** con una bolsa chica, la lista dice poco o nada.
- **Lo que hizo 0.11.0:** usa todos tus `studio-import` juntos y el RSS de tus canales; el resumen dice cuántos videos y canales leyó.
- **Arreglo previsto:** juntar varias semanas de copias de Studio de RaxLab y medir cuántos formatos salen; si siguen siendo pocos, sumar la búsqueda de la API (`search.list`, 100 unidades cada una).

### 10. La misma idea con otras palabras

- **Estado:** reducido en 0.11.0.
- **El problema:** "Construí una computadora" y "Hice una computadora" son el mismo formato con dos frases distintas.
- **Lo que hizo 0.11.0:** los pares con hueco (`construi … minecraft`) juntan títulos con el sujeto distinto en medio.
- **Lo que queda:** los sinónimos siguen separados.
- **Arreglo previsto:** una lista corta de sinónimos escrita a mano (construí, hice, armé), o los embeddings opcionales de la 0.10.

### 11. Una frase de tema puede pasar por formato

- **Estado:** abierto.
- **El problema:** "la ia" o "el juego" son temas, no formatos, pero cuentan si están en menos del 40 % de los títulos (`max_comun`).
- **Arreglo previsto:** medir el corte con tu bolsa real; probar a descartar las frases que solo tienen sustantivos de tu nicho.

### 12. Último ÷ primero mezcla la edad

- **Estado:** abierto.
- **El problema:** el primer episodio tuvo más tiempo para juntar vistas, así que una serie joven parece retener menos.
- **Lo que hizo 0.11.0:** cada fila dice "edades distintas", y el reporte explica cómo leerlo.
- **Arreglo previsto:** usar las lecturas del radar para comparar episodios a la misma edad, como ya hace el inicio normal de la 0.9.

## Tu audiencia (0.12.0)

### 13. Los nombres de columna de Studio sin confirmar

- **Estado:** abierto.
- **El problema:** los nombres que reconoce `audiencia` salen de lo que muestra Studio en español y en inglés, no de una exportación tuya.
- **Lo que hizo 0.12.0:** varios nombres por campo; si uno no se reconoce, el error lista las columnas del archivo.
- **Arreglo previsto:** probar con tu primera exportación real y agregar los nombres que falten.

### 14. Studio oculta datos en canales chicos

- **Estado:** abierto.
- **El problema:** con pocos espectadores, Studio no muestra la edad, el género o algunas tarjetas.
- **Lo que hizo 0.12.0:** lo que falta sale como "sin dato", y el error de una exportación vacía lo explica.
- **Arreglo previsto:** usar periodos más largos (90 días o más) y volver a leer cada mes.

### 15. El supuesto se compara como texto

- **Estado:** abierto.
- **El problema:** "18-34" no coincide con "18-24 años" aunque lo incluye, y "móvil" no coincide con "Mobile phone".
- **Arreglo previsto:** leer rangos de edad como números y una lista corta de sinónimos en español e inglés.

### 16. Los comentarios no se leen

- **Estado:** abierto.
- **El problema:** el diseño pedía contar pedidos en los comentarios ("haz un video de", "parte 2"); no está.
- **Arreglo previsto:** con la API de YouTube (`commentThreads`, 1 unidad por página), contar solo frases y palabras, sin guardar nombres.

## Traducción automática (0.12.1)

### 17. El arreglo de Argos sin probar con el modelo real

- **Estado:** reducido en 0.12.1.
- **El problema:** con PyTorch 2.6 o más nuevo, Argos no carga los modelos de Stanza de sus paquetes de idioma, y la traducción automática fallaba.
- **Lo que hizo 0.12.1:** pide a Argos partir frases sin Stanza (MiniSBD en la 1.11, spaCy en la 1.10) y avisa una sola vez con el arreglo.
- **Lo que queda:** se probó con un Argos simulado, no con el real (pesa varios cientos de MB). MiniSBD y spaCy descargan un modelo chico la primera vez, así que esa primera corrida necesita internet. Argos 1.9 o anterior no tiene esta opción: hay que actualizarlo.
- **Arreglo previsto:** correr `raxcs investigar --idiomas es en` en tu computadora con Argos 1.11 y anotar lo que pase.

## Sitios de tu nicho (0.12.2)

### 18. Solo Hacker News trae el sitio de un enlace

- **Estado:** abierto.
- **El problema:** `dominios` solo actúa cuando un elemento del radar trae el sitio al que enlaza, y hoy solo Hacker News lo trae. Los videos de YouTube, GitHub y arXiv no enlazan afuera. Además el sitio llega en la descripción, así que pesa la mitad (0.3) y solo no basta para que un elemento cuente.
- **Arreglo previsto:** leer los enlaces de la descripción de los videos de YouTube (ya vienen en la API, sin costo extra) y decidir con tus marcas si un sitio propio debe pesar como una pista del título.

## Biblioteca de hechos e interés en YouTube (0.13)

### 19. Sin probar con una página real de la Minecraft Wiki

- **Estado:** abierto.
- **El problema:** el sitio no se pudo abrir desde donde se hizo la 0.13, así que el lector de HTML se probó con una página inventada con la forma de MediaWiki. Una página real puede traer otras cajas (infobox, notas, menús) que se cuelen como pasajes.
- **Arreglo previsto:** guardar con Ctrl+S dos o tres páginas reales, correr `raxcs hechos importar` y `raxcs hechos buscar`, y ajustar lo que se salta.

### 20. La búsqueda es por palabras, no por significado

- **Estado:** abierto.
- **El problema:** "temporizador" no encuentra "reloj". El corte de plurales es simple (relojes → reloj) y puede juntar palabras distintas que empiezan igual.
- **Arreglo previsto:** una lista corta de sinónimos de tu nicho en el config, y embeddings opcionales como en la relevancia.

### 21. El interés en YouTube compara, no mide volumen

- **Estado:** abierto.
- **El problema:** mide lo que la gente vio, no lo que buscó; la búsqueda trae primero los más vistos; un video de pocos días tiene un ritmo que va a bajar; y la tendencia necesita semanas de corridas.
- **Arreglo previsto:** con unas semanas de lecturas, comparar el orden de tus términos con las búsquedas de tu audiencia en Studio y con vidIQ, y decir cuánto coinciden.

### 22. Faltan los pasos 4 y 5 del plan

- **Estado:** abierto, para la 0.14.
- **El problema:** el plan tenía cinco pasos. La 0.13 hace los tres primeros (traer, buscar, estructurar). Faltan revisar el guion contra los hechos (avisar de un número sin fuente) y la lista de lo que hace falta para grabar (mundos, piezas, grabaciones de pantalla).
- **Arreglo previsto:** 0.14.

## Otros pendientes conocidos

- **Probar las fuentes de internet en vivo.** El radar (0.9) y la relevancia (0.10) se probaron con respuestas guardadas. La primera revisión real es la prueba.
- **Confirmar los alias de columnas de Studio** con una exportación real.
- **Abrir en DaVinci Resolve** los archivos que genera `raxcs resolve`.
