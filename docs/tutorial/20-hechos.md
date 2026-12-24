# 20. Biblioteca de hechos

[Tutorial](README.md) · Anterior: [Tu audiencia](19-audiencia.md)

Un video técnico vive de datos exactos: cuántos ticks tarda un repetidor, cuánto dura un tick. `raxcs hechos` guarda en tu computadora las páginas que leíste, te deja buscar en ellas y lleva cada dato a tu guion con su fuente.

raxcs no descarga páginas. Muchas wikis, la de Minecraft entre ellas, no permiten que un programa las lea, y raxcs respeta eso. Tú lees y guardas; raxcs recuerda y busca.

```mermaid
flowchart LR
  L[Lees una página] --> G[La guardas en fuentes/]
  G --> I[raxcs hechos importar]
  I --> B[raxcs hechos buscar]
  B --> U[raxcs hechos usar<br/>con tus palabras]
  U --> R[raxcs brief<br/>hechos por sección]
```

## Práctica

Crea la carpeta `fuentes` en `mi-canal` y copia los dos archivos de práctica: una página de wiki inventada, guardada como la guarda el navegador, y unas notas.

```bash
mkdir fuentes
cp ../rax-content-system/docs/tutorial/practica/hechos/* fuentes/
raxcs hechos importar
```

```
Biblioteca: 2 fuentes, 9 pasajes (2 nuevas, 0 cambiadas, 0 sin cambios, 0 quitadas).
```

Busca:

```bash
raxcs hechos buscar retardo repetidor
```

```
[7] (EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org) · Retardo
    Clics: **0** · Retardo: **1 tick** · Segundos: **0,1**
[8] (EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org) · Retardo
    Clics: **3** · Retardo: **4 ticks** · Segundos: **0,4**
[6] (EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org) · Retardo
    Cada clic cambia el retardo entre **1** y **4 ticks** de redstone. Un tick de redstone dura **0,1 segundos**, así que el máximo de un repetidor es **0,4 segundos**.
[9] (EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org) · Relojes
    Un reloj de redstone hecho con repetidores en círculo da un pulso cada vez que la señal termina la vuelta; con más repetidores, o con más retardo en cada uno, el pulso tarda más.
```

Las filas de la tabla salen primero porque sus dos palabras están en el pasaje y en su sección ("Retardo"). Cada fila lleva el nombre de su columna, así se entiende sola.

El número entre corchetes es el del pasaje. Los números y sus unidades van en negrita, porque casi siempre son el dato que buscas. La lista completa, con la dirección, la licencia y la fecha en que guardaste cada página, queda en `output/hechos.md`.

Lleva un dato a un video, con tus palabras:

```bash
raxcs hechos usar 8 --proyecto projects/ejemplo --texto "Al máximo, un repetidor espera 4 ticks: 0,4 segundos." --seccion "Por qué son 20 pasos"
```

```
Hecho agregado a projects/ejemplo/project.toml con su fuente en [[sources]].
```

Al final de `project.toml` quedó:

```toml
[[facts]]
texto = "Al máximo, un repetidor espera 4 ticks: 0,4 segundos."
pasaje = 8
fuente = "(EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org)"
url = "https://wiki.example.org/w/Repetidor_EJ"
seccion = "Por qué son 20 pasos"
licencia = "CC BY-NC-SA 3.0"

[[sources]]
label = "(EJEMPLO) Repetidor de redstone – Wiki de ejemplo (wiki.example.org)"
url = "https://wiki.example.org/w/Repetidor_EJ"
```

Y `raxcs brief projects/ejemplo` pone el hecho debajo de su sección y lista las que todavía no tienen ninguno:

```
> **Secciones sin hechos (4 de 5):** Adivino tu número; La idea: partir por la mitad; El código en Python; El error de los bordes. Busca con `raxcs hechos buscar` o di en pantalla que es tu opinión.
```

(El proyecto de ejemplo es de búsqueda binaria, así que el hecho de redstone no encaja con su tema: es solo para ver cómo funciona.)

## Por qué con tus palabras

Un dato no tiene dueño; las frases de una página, sí. La Minecraft Wiki usa la licencia CC BY-NC-SA 3.0: "NC" quiere decir no comercial, así que su texto no puede ir tal cual en un canal con ingresos. Por eso:

- `usar` no copia el texto del pasaje: sin `--texto` te lo muestra y se detiene.
- Si tu frase copia 12 palabras seguidas o más de la página, te avisa.
- La fuente queda en `[[sources]]`, y `raxcs publish` la pone en la descripción del video: así das el crédito.

## Con tus datos

**Guardar una página.** Ábrela en el navegador, léela y pulsa Ctrl+S. Elige "Página web, solo HTML" o "Página web completa"; raxcs lee el `.html`. Guárdala dentro de `fuentes/` (puedes usar subcarpetas, por ejemplo `fuentes/redstone/`).

**Tus notas.** Un `.md` o `.txt` con la dirección arriba:

```
Fuente: https://es.minecraft.wiki/w/...
Licencia: CC BY-NC-SA 3.0

# Notas: reloj de redstone

## Medición

Medí un reloj de 4 repetidores...
```

Los `#` son secciones y una línea en blanco separa pasajes. Tus propias mediciones en el juego también son fuente: pon la dirección de tu video o de tu mundo, o déjala sin dirección y raxcs te lo recordará.

**PDF.** Necesita `pip install ".[pdf]"` desde la carpeta del repositorio (o `pip install pypdf`). Cada página del PDF es una sección.

**Volver a importar.** Corre `raxcs hechos importar` cada vez que guardes páginas nuevas. Un archivo que no cambió se salta; uno que cambió se lee de nuevo (y sus pasajes cambian de número); uno que borraste sale de la biblioteca.

**Ver las fuentes.** `raxcs hechos lista` muestra cada fuente con su dirección, su licencia, sus pasajes y la fecha en que la guardaste. Una fuente "SIN DIRECCIÓN" no se puede citar todavía.

**La carpeta.** Se cambia en el `config.toml`:

```toml
[hechos]
carpeta = "fuentes"
resultados = 8
```

`fuentes/` está en el `.gitignore`: las copias de páginas ajenas nunca van a GitHub.

## Lo que no hace

- No descarga ni lee páginas por ti.
- No decide si un dato es verdad. Te dice de dónde salió para que lo abras otra vez.
- La búsqueda es por palabras, no por significado: "temporizador" no encuentra "reloj". Prueba sinónimos.
