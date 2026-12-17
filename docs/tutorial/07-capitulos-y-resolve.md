# 7. Capítulos y DaVinci Resolve

[Tutorial](README.md) · Anterior: [Grabar, transcribir y cortar silencios](06-grabar.md) · Siguiente: [Shorts del mismo material](08-shorts.md)

## Capítulos

```bash
raxcs chapters busqueda-binaria grabacion.segments.json
```

```
  0:00 Adivino tu número   (inicio)
  0:41 La idea: partir por la mitad   (transcripción)
  2:01 Por qué son 20 pasos   (transcripción)
  3:41 El código en Python   (transcripción)
  5:41 El error de los bordes   (transcripción)
Capítulos en /ruta/mi-canal/projects/busqueda-binaria/chapters.txt; 3 candidatos a Shorts en /ruta/mi-canal/projects/busqueda-binaria/shorts.json
```

El primer capítulo siempre empieza en 0:00. Para cada sección siguiente, el sistema busca en la transcripción, después del capítulo anterior, la primera frase donde dices una de sus `cues`. Entre paréntesis dice de dónde salió cada tiempo:

- **transcripción:** se oyó la palabra clave. Es el tiempo real.
- **plan, sin confirmar:** no se oyó, así que usa el tiempo del plan. Revísalo antes de publicar.

También revisa las reglas de YouTube para capítulos: el primero en 0:00, al menos tres y cada uno de 10 segundos o más. Si algo no cumple, sale con ⚠.

El mismo comando elige los mejores momentos para Shorts y los guarda en `shorts.json` (capítulo 8).

**Importante:** los capítulos deben salir del video final. Si editas y cambias la duración, transcribe el video final y vuelve a correr `chapters` sobre él antes de publicar.

## DaVinci Resolve

La versión gratis de DaVinci Resolve no acepta scripts desde la versión 21.1, así que raxcs le pasa todo con archivos que importas a mano.

```bash
raxcs resolve busqueda-binaria grabacion.segments.json --cuts grabacion.cuts.json
```

```
Archivos para DaVinci Resolve en /ruta/mi-canal/projects/busqueda-binaria/resolve: timeline.edl, marcadores.edl, subtitulos.srt, LEEME.txt. Pasos en LEEME.txt
```

- **`timeline.edl`:** la línea de tiempo con los silencios ya quitados, apuntando a tu grabación original.
- **`marcadores.edl`:** marcadores de colores. Azul = capítulo, rojo = capítulo sin confirmar, verde = candidato a Short, amarillo = qué mostrar en pantalla.
- **`subtitulos.srt`:** los subtítulos movidos a los tiempos de la línea de tiempo cortada.
- **`LEEME.txt`:** los pasos para importar.

Los pasos en Resolve:

1. Crea un proyecto con la misma frecuencia de cuadros (30 fps por defecto; cámbiala con `--fps`).
2. Importa la grabación original al Media Pool, con el mismo nombre de archivo.
3. File > Import > Timeline... y elige `timeline.edl`.
4. En el Media Pool, clic derecho sobre esa línea de tiempo > Timelines > Import > Timeline Markers from EDL... y elige `marcadores.edl`.
5. File > Import > Subtitle... y elige `subtitulos.srt`; arrástralo a la línea de tiempo.
6. Edita: animaciones, gráficas, música.

Sin `--cuts`, la línea de tiempo usa la grabación completa. Si tu archivo en el Media Pool tiene otro nombre, pásalo con `--clip nombre.mp4`.

**Nota:** el formato sigue la documentación del foro de Blackmagic y está cubierto por pruebas, pero todavía se está confirmando con videos reales en Resolve. Si un paso falla, anota la versión de Resolve y el mensaje de error.
