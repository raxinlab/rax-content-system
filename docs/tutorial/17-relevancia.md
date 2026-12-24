# 17. Relevancia para tu nicho

[Tutorial](README.md) · Anterior: [Radar de tendencias](16-radar.md) · Siguiente: [Formatos y series](18-formatos.md)

El radar busca por palabras. Si buscas "python", también te llegan noticias de una pitón que se tragó un venado en Florida, y esas noticias inflaban tus menciones, tus temas en varias fuentes y tus temas emergentes. Desde la 0.10, cada elemento del radar recibe un **puntaje de relevancia para tu nicho**, de 0 a 1, con el motivo escrito. Solo cuenta lo que es de tu nicho, y lo demás queda a la vista para que lo revises.

## Cómo decide

Lee el título como lo leerías tú: el término solo no basta, importa el resto de la frase. Lo hace en este orden:

1. **Palabras excluidas y sentidos.** `niche.exclude` deja fuera cualquier elemento. Para cada término con más de un sentido, `[radar.sentidos]` lista palabras que confirman el tuyo (`si`) y palabras de otro sentido (`no`). Una palabra `no` sin ninguna `si` deja el elemento fuera; una palabra `si` lo hace contar.
2. **Fuentes de confianza.** Lo de tus canales vigilados y de GitHub cuenta siempre (`confiar_en`): esos canales los elegiste tú, y en GitHub todo es código. Además, sus títulos le enseñan palabras nuevas al perfil.
3. **Pistas del título.** Cada palabra que apunta a tu nicho suma una pista:

   | Pista | Vale | De dónde sale |
   |---|---|---|
   | Un término tuyo claro | 0.6 | Tus términos que no están en `[radar.sentidos]` |
   | Una palabra declarada | 0.6 | Tus palabras clave de `[niche]`, `nicho_en` y los vocabularios de `lexicos` |
   | Un número de versión, como 3.15 | 0.6 | Una serpiente no tiene versiones |
   | Un sitio de tu nicho | 0.6 en la regla, 0.3 en la práctica | El enlace que da Hacker News, si es de un sitio de `lexicos` (`github.com`, `pypi.org`…) o de tu lista `dominios`. Ese enlace va en la descripción, así que pesa la mitad: solo, deja el elemento como dudoso; con una pista más en el título, cuenta |
   | Una palabra aprendida | 0.3 | Sale en 2 o más títulos de tus canales y fuentes de confianza |
   | Una palabra aprendida una vez | 0.15 | Sale en 1 de esos títulos |
   | Cualquiera de arriba, pero en la descripción | la mitad | La descripción de un video, el resumen de un paper de arXiv |

   Las pistas se combinan como indicios independientes: puntaje = 1 − (1 − p1) × (1 − p2) × … Una pista de 0.6 da 0.6; dos dan 0.84. Las palabras que no apuntan a nada ("llega", "today") no suman ni restan.

   Un término ambiguo, como "python", **no** cuenta como pista: todos los resultados de buscar "python" lo traen, así que no dice cuál python es.
4. **Tus marcas.** Cuando marcas elementos como de tu nicho o no, el radar aprende de tus decisiones (más abajo).

Con el puntaje, cada elemento queda en uno de tres grupos:

- **Cuenta:** 0.4 o más (`umbral`).
- **Dudoso:** de 0.25 a 0.4 (el umbral menos la `banda`, 0.15). No cuenta, pero sale aparte para que lo revises.
- **Fuera:** menos de 0.25.

Un título que es solo el término ("Python") no tiene contexto: sale "sin contexto" y cuenta (`sin_contexto = "contar"`), sin un puntaje inventado.

## Práctica

El archivo de práctica imita 19 resultados de buscar "python": del lenguaje, de la serpiente, de Monty Python y unos difíciles a propósito. Todo es inventado.

```bash
raxcs radar --offline --guardado ../rax-content-system/docs/tutorial/practica/radar/fuentes-python.json --tema python --hoy 2026-12-15T08:00
```

```
Radar 2026-12-15 08:00 UTC, últimas 48 horas, 19 elementos de 4 fuentes.
1 de tus temas en 2 fuentes o más:
- python (3 fuentes, 9 menciones)
1 tema en varias fuentes fuera de tu perfil (revísalo, puede ser nuevo):
- qiskit (2 fuentes, 2 menciones)
Reporte en …/output/radar.md
Relevancia (pistas del título, umbral 0.4): 9 de 19 elementos de la ventana cuentan para tu nicho, 1 dudoso y 9 fuera. Lista en …/output/radar-relevancia.csv
```

Sin relevancia (`--sin-relevancia`), "python" saldría con 19 menciones en 4 fuentes. Ahora son 9 en 3. La sección 5 de `output/radar.md` muestra el porqué de cada uno.

### Lo que quedó fuera

| Puntaje | Título | Fuente | Por qué |
|---|---|---|---|
| 0.00 | [(EJEMPLO) Python swallows a deer whole in Florida](https://example.com/news/python-deer) | Google Noticias | ninguna pista de tu nicho |
| 0.00 | [(EJEMPLO) Una serpiente python de cinco metros aparece en un garaje](https://example.com/noticias/serpiente-garaje) | Google Noticias | otro sentido del término: serpiente |
| 0.00 | [(EJEMPLO) Monty Python reunion tickets sell out](https://example.com/news/monty-python) | Google Noticias | otro sentido del término: monty |
| 0.00 | [(EJEMPLO) Python in the wild: a field study](http://arxiv.org/abs/2612.00101v1) | arXiv | ninguna pista de tu nicho |
| 0.00 | [(EJEMPLO) Python: the most popular language of 2026](https://example.com/news/python-popular) | Google Noticias | ninguna pista de tu nicho |

El paper de arXiv tiene un resumen sobre pitones con collares GPS: el resumen se lee, pero no trae ninguna pista de programación, así que no lo rescata.

### Lo que cuenta

| Puntaje | Título | Fuente | Por qué |
|---|---|---|---|
| 0.94 | [(EJEMPLO) Python 3.14 ships an experimental JIT compiler](https://news.ycombinator.com/item?id=900000101) | Hacker News | compiler (declarada), jit (declarada), 3.14 (versión) |
| 0.84 | [(EJEMPLO) Cómo instalar Python en Windows paso a paso](https://example.com/noticias/instalar-python) | Google Noticias | windows (declarada), instalar (declarada) |
| 0.83 | [(EJEMPLO) Python is everywhere now](https://news.ycombinator.com/item?id=900000104) | Hacker News | developer (declarada, en la descripción), notebook (declarada, en la descripción), backend (declarada, en la descripción), web (declarada, en la descripción), data science (declarada, en la descripción) |
| 0.60 | [(EJEMPLO) Python developers report faster builds with uv](https://news.ycombinator.com/item?id=900000102) | Hacker News | developer (declarada) |

"Python is everywhere now" no dice nada por sí solo. Su descripción sí: cada pista de la descripción vale la mitad (0.3), y cinco juntas dan 0.83. Un título corto se rescata así cuando la fuente da más texto.

### Dudosos

| Puntaje | Título | Fuente | Por qué |
|---|---|---|---|
| 0.30 | [(EJEMPLO) Python credit model for small shops](https://example.com/news/python-credit) | Google Noticias | credit (aprendida) |

"credit" no es una palabra declarada en el vocabulario de programación, pero el radar la aprendió de dos repositorios de GitHub. Una pista aprendida da 0.3: no basta para contar, pero tampoco es nada. Por eso queda dudoso, a la vista, y no fuera.

### Nuevo y fuera de tu perfil

| Tema | Fuentes | Menciones | Nuevo | Ejemplos |
|---|---|---|---|---|
| qiskit | 2 (hackernews, noticias) | 2 | sin dato (primera revisión) | [(EJEMPLO) Python meets quantum: Qiskit runs on new chips](https://news.ycombinator.com/item?id=900000105)<br>[(EJEMPLO) Qiskit trae la computación cuántica a Python](https://example.com/noticias/qiskit) |

Los dos elementos de Qiskit quedaron fuera: "quantum" y "cuántica" no están en tu perfil. Pero Qiskit sale en dos fuentes a la vez, y eso es justo lo que un radar tiene que ver. Tu perfil describe tu nicho de hoy, así que algo de verdad nuevo puede no parecerse a él. Esta lista junta lo que quedó dudoso o fuera y aparece en varias fuentes, menos lo descartado por otro sentido o por `niche.exclude`, para que no se pierda.

### Dónde se equivoca

En este archivo hay 18 elementos con contexto:

- **De programación (11):** 7 cuentan, 1 queda dudoso y 3 quedan fuera. Dos de esos tres son los de Qiskit, que salen en la lista de lo nuevo. El tercero es "Python: the most popular language of 2026".
- **De otra cosa (7):** 6 quedan fuera y 1 cuenta: "Python found inside a server room in Texas".

Prueba los dos errores con `--probar`, que da el puntaje de un título sin revisar nada:

```bash
raxcs radar --probar "Python: the most popular language of 2026" "Python found inside a server room in Texas"
```

```
Fuera (0.00, umbral 0.4): Python: the most popular language of 2026
  ninguna pista de tu nicho
Cuenta (0.60, umbral 0.4): Python found inside a server room in Texas
  server (declarada)
```

- **"Language" no es una pista** porque sola es ambigua (también es idioma). Junto a "python" sí apunta al lenguaje. Arréglalo con una palabra `si` del sentido: así solo actúa al lado de "python".

  ```toml
  [radar.sentidos]
  python = { si = ["language", "code", "codigo", ...], no = [...] }
  ```

  Con eso, `--probar` da `Cuenta (1.00, umbral 0.4)` y el motivo `palabra de tu sentido: language`.
- **"Server" sí es una pista**, y aquí la pitón estaba en un cuarto de servidores. Es el límite de leer palabras y no significados: una frase con una palabra de tu nicho puede hablar de otra cosa. Lo corrigen tus marcas, con el tiempo.

## Tus marcas: el radar aprende de ti

Cuando un elemento está mal juzgado, márcalo con su dirección (la del reporte o la de `radar-relevancia.csv`):

```bash
raxcs radar --marcar https://example.com/news/python-credit si
```

```
Marcado de tu nicho: [EJEMPLO] Python credit model for small shops
Tus marcas: 1 sí y 0 no. Se usan desde 5 de cada tipo.
```

Con 5 marcas `si` y 5 marcas `no` (`min_marcas`), el radar entrena un modelo de Bayes ingenuo con tus títulos marcados: aprende qué palabras aparecen en lo que tú dices que es de tu nicho y qué palabras en lo que no. Desde ahí, el puntaje es el promedio de las pistas y la probabilidad de ese modelo, y el motivo dice las dos cifras. Mientras no haya marcas suficientes, sale "sin dato" con cuántas hay.

## Elegir el umbral sin adivinar

`--calibrar` aplica varios umbrales a lo que el radar ya leyó (por defecto, los últimos 7 días; `--calibrar 14` para 14) y no descarga nada:

```bash
raxcs radar --calibrar --hoy 2026-12-15T09:00
```

```
| Umbral | Cuentan | Dudosos | Fuera | Marcados sí que cuentan | Marcados no que quedan fuera |
|---|---|---|---|---|---|
| 0.2 | 10 | 0 | 9 | 1 de 1 | sin marcas |
| 0.3 | 10 | 0 | 9 | 1 de 1 | sin marcas |
| 0.4 ← | 9 | 1 | 9 | 0 de 1 | sin marcas |
| 0.5 | 9 | 0 | 10 | 0 de 1 | sin marcas |
| 0.6 | 9 | 0 | 10 | 0 de 1 | sin marcas |
| 0.7 | 7 | 2 | 10 | 0 de 1 | sin marcas |
```

La flecha marca tu umbral. Las dos últimas columnas usan tus marcas como respuesta correcta: con un umbral de 0.3, el elemento de crédito que marcaste como `si` contaría. Para que una marca no se califique a sí misma, aquí se juzga sin el modelo que aprende de las marcas. Mientras más marcas tengas, más dice esta tabla.

Para probar un umbral en una revisión sin tocar el config: `raxcs radar --umbral 0.3`. `--umbral` también sirve con `--probar`.

## Con tus datos

### Configurar

```toml
[radar.relevancia]
activar = true
umbral = 0.4
banda = 0.15                      # dudosos: de umbral − banda a umbral
dudosos = "aparte"                # "contar" para que los dudosos cuenten
lexicos = ["programacion", "fintech"]
nicho_en = "programming, software, developer, credit scoring"   # palabras o frases tuyas, separadas por comas
confiar_en = ["youtube", "github"]
dominios = ["minecraft.wiki"]     # tus sitios; también cuenta es.minecraft.wiki
sin_contexto = "contar"
min_marcas = 5
perfil_viejo_dias = 90            # avisa si tu perfil no cambia en tanto tiempo
aviso_dudosos = 0.2               # avisa si más del 20 % queda dudoso

[radar.sentidos]
python = { si = ["code", "programming", "pip", "django", "pandas", "library", "language"], no = ["serpiente", "snake", "boa", "piton", "zoo", "monty"] }
```

- **`lexicos`** son vocabularios de inicio que trae raxcs, en español y en inglés: `programacion` (programación, datos, IA y matemáticas) y `fintech` (crédito, pagos, banca). Están en `raxcs/saber/lexicos.toml`. Son un punto de partida escrito a mano, no datos medidos.
- **`dominios`** suma tus propios sitios a los de `lexicos`. Puedes escribir el sitio (`minecraft.wiki`) o pegar una dirección completa: raxcs se queda con el sitio y quita `https://`, `www.` y la ruta. Un subdominio cuenta (`es.minecraft.wiki`), un sitio que solo se parece no (`notminecraft.wiki`). Hoy solo los enlaces de Hacker News traen un sitio, así que esta pista aparece poco.
- **Un término con más de un sentido va en `[radar.sentidos]`,** aunque sea con listas vacías: así deja de contar como pista por sí solo.
- **El perfil se arma de nuevo en cada revisión** con tu config y con lo que publican tus canales. No hay un perfil guardado que se ponga viejo solo.

### Los avisos

La sección 5 del reporte, y la pantalla, avisan en dos casos:

- **Tu perfil no cambia desde hace 90 días o más.** Tu descripción, tus palabras clave, tus sentidos y tus vocabularios son los mismos desde esa fecha. Si tu canal cambió de enfoque, el perfil también tiene que cambiar.
- **Más del 20 % de los elementos quedó dudoso.** El perfil no distingue bien lo de esta revisión: marca algunos o agrega palabras.

### Con embeddings (opcional)

Las pistas del título solo entienden palabras. Un modelo de embeddings entiende frases: sabe que "the most popular language" habla de programación. Es opcional y pesado:

```bash
pip install ".[embeddings]"
```

```toml
[radar.relevancia]
usar_embeddings = true
umbral_embeddings = 0.35
```

La primera vez descarga un modelo de unos cientos de MB, y en una CPU cada revisión tarda más. El puntaje pasa a ser el coseno entre el título (con su descripción) y la descripción de tu nicho; su escala es otra, por eso tiene su propio umbral. Si no está instalado, el radar avisa y sigue con las pistas del título. El reporte siempre dice qué método se usó. Esta parte no se probó con el modelo real (la computadora donde se hizo no lo podía descargar): calibra `umbral_embeddings` con `--calibrar` antes de confiar en él.

### Tu rutina

- **Al leer el reporte:** mira "Dudosos" y "Nuevo y fuera de tu perfil". Ahí están los errores y las sorpresas.
- **Cuando algo esté mal juzgado:** `--marcar`, o una palabra en `[radar.sentidos]` si el error es de un término ambiguo.
- **Una vez a la semana:** `raxcs radar --calibrar`, para ver si tu umbral sigue bien con lo que se leyó.

## Lo que falta antes del lanzamiento

Esta versión reduce cinco problemas, pero no los resuelve del todo. La lista, con lo que hizo la 0.10 y lo que queda, está en [Pendientes antes del lanzamiento](../PENDIENTES.md).
