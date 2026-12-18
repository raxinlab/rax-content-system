# 7. Grabar, transcribir y cortar silencios

[Tutorial](README.md) · Anterior: [Del tema al guion](06-guion.md) · Siguiente: [Capítulos y DaVinci Resolve](08-capitulos-y-resolve.md)

## Qué hace el sistema y qué haces tú en la edición

ffmpeg hace lo repetitivo: cortar silencios (este capítulo), dejar el volumen parejo (capítulo 8), sacar los Shorts verticales y quemar sus subtítulos (capítulo 9). Tú abres en DaVinci Resolve la línea de tiempo ya cortada y pules: animaciones, gráficas, música y el ritmo.

```
grabación → transcribe → cut → resolve → (tú en DaVinci) → exportar → volumen → publicar
                                └→ shorts --render --quemar
```

## Grabar

Graba con la herramienta que ya uses (por ejemplo, OBS Studio), siguiendo tu `brief.md`. Dos consejos que ayudan al sistema:

- **Di las palabras de `cues` al empezar cada sección.** Así los capítulos se marcan solos.
- **Deja una pausa breve entre partes.** `cut` usa los silencios para quitar los tiempos muertos.

## Práctica: una grabación de prueba

Si todavía no tienes una grabación, ffmpeg puede crear una de 6 minutos y 20 segundos, con imagen de prueba y un tono que se calla 1.5 segundos cada 10:

```bash
ffmpeg -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i "aevalsrc=0.3*sin(440*2*PI*t)*gt(mod(t\,10)\,1.5):s=44100" -t 380 -c:v libx264 -c:a aac -shortest grabacion.mp4
cp ../rax-content-system/docs/tutorial/practica/grabacion.segments.json .
```

El segundo comando copia una transcripción de práctica (en Windows, usa `copy` con la ruta con `\`). Con ella puedes seguir sin instalar faster-whisper.

## Transcribir

```bash
raxcs transcribe grabacion.mp4
```

Usa faster-whisper en tu computadora (modelo `small` por defecto, idioma `es`). Crea tres archivos junto a la grabación:

- `grabacion.segments.json`: cada frase con su inicio y su fin en segundos. Los demás comandos usan este.
- `grabacion.srt`: subtítulos para revisar y subir.
- `grabacion.txt`: el texto plano.

Así se ve un segmento:

```json
{"start": 41.0, "end": 52.0, "text": "La idea es partir la lista por la mitad en cada pregunta."}
```

Opciones: `--model medium` es más preciso y más lento; `--lang en` para otro idioma; `--lang auto` para que Whisper detecte el idioma (útil si mezclas español con términos en inglés y una toma sale en inglés); `--out ruta` cambia dónde se guardan.

La primera vez, faster-whisper descarga el modelo. Si no está instalado, el comando dice cómo instalarlo.

## Cortar silencios

```bash
raxcs cut grabacion.mp4
```

```
Duración 380.0s → 334.2s sin silencios (12% menos). Lista en grabacion.cuts.json
```

`grabacion.cuts.json` guarda los silencios encontrados y las partes que se conservan. No toca tu video. Para obtener además el video cortado:

```bash
raxcs cut grabacion.mp4 --render
```

```
Video cortado en grabacion_cut.mp4
```

Ajustes:

- `--noise -35`: qué tan bajo tiene que ser el sonido para contar como silencio, en dB. Si corta partes donde hablas bajo, prueba `-45`.
- `--min-silence 0.6`: cuántos segundos debe durar un silencio para cortarlo. Súbelo si corta pausas naturales.

**¿`--render` o DaVinci Resolve?** `--render` sirve para un corte rápido. Si vas a editar en Resolve, no lo necesitas: el capítulo 8 le pasa los cortes a Resolve sin perder calidad.
