# 8. Capítulos y DaVinci Resolve

[Tutorial](README.md) · Anterior: [Grabar, transcribir y cortar silencios](07-grabar.md) · Siguiente: [Shorts del mismo material](09-shorts.md)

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

El mismo comando elige los mejores momentos para Shorts y los guarda en `shorts.json` (capítulo 9).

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

## Volumen parejo al exportar

Cuando exportes el video final de Resolve, deja el audio a un volumen parejo:

```bash
raxcs volumen final.mp4
```

Con la grabación de práctica:

```bash
raxcs volumen grabacion.mp4
```

```
Meta: -14 LUFS integrados, pico real máximo -1.5 dBTP (medido por ffmpeg, filtro loudnorm)
  grabacion.mp4: -14.3 → -14.0 LUFS, pico -10.0 → -9.7 dBTP → grabacion.volumen.mp4
```

El tono de práctica ya estaba cerca de la meta. Una voz grabada con micrófono suele salir bastante más baja, y ahí se nota el cambio.

Qué hace:

1. **Mide** el volumen del archivo con el filtro `loudnorm` de ffmpeg (norma EBU R128).
2. **Corrige** con esa medición, en una segunda pasada, para llegar a la meta sin cortar los picos.
3. **Vuelve a medir** el archivo nuevo. Los dos números que ves (antes y después) son lo que midió ffmpeg; el sistema no los estima.

La imagen se copia tal cual, sin volver a comprimirla, así que no pierde calidad. Solo se rehace el audio (AAC a 192 kb/s). Tu archivo original no se toca: el resultado queda como `<nombre>.volumen.mp4`.

Las opciones:

- `--lufs -14`: el volumen meta. −14 LUFS es una meta común para YouTube, pero YouTube no publica una cifra oficial: tómala como punto de partida.
- `--tp -1.5`: el pico máximo, para que el audio no se sature al comprimirse.
- `--solo-medir`: solo dice cuánto mide, sin escribir nada.
- `--out archivo.mp4`: otro nombre de salida (con un solo archivo).

Puedes pasar varios archivos a la vez: `raxcs volumen parte1.mp4 parte2.mp4`. También sirve con audio suelto (`.wav`, `.mp3`).

**¿Antes o después de Resolve?** Después. Si normalizas la grabación cruda y luego agregas música en Resolve, la mezcla final ya no mide lo mismo. Lo que importa es el volumen del archivo que subes.

