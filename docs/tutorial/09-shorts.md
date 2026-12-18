# 9. Shorts del mismo material

[Tutorial](README.md) · Anterior: [Capítulos y DaVinci Resolve](08-capitulos-y-resolve.md) · Siguiente: [Preparar la publicación](10-publicar.md)

Los Shorts salen de la misma grabación del video largo, sin grabar aparte. `raxcs chapters` ya eligió los candidatos; `raxcs shorts` les hace los subtítulos, el video vertical y, si quieres, el video con los subtítulos dentro de la imagen.

## Cómo se eligen los candidatos

`chapters` busca tramos de frases completas de 20 a 55 segundos y les pone un puntaje por:

- **Densidad:** cuántas palabras dices por segundo. Más ritmo, mejor Short.
- **Palabras de gancho:** "por qué", "error", "nunca", "cómo", una pregunta… y las que pongas en `shorts.hook_words` del config.
- **Números:** un dato concreto engancha.

Se queda con los 3 mejores que no se pisan y los guarda en `shorts.json`, con su inicio, su fin y el texto.

## Práctica

```bash
raxcs shorts busqueda-binaria grabacion.mp4 --segments grabacion.segments.json --render --quemar --n 1
```

```
  Short 1: 341.0s a 366.0s (25 s)
En /ruta/mi-canal/projects/busqueda-binaria/shorts: subtítulos .srt, videos 9:16, videos 9:16 con subtítulos quemados (.subs.mp4)
```

En la carpeta `shorts/` del proyecto quedan:

- `short1.srt`: los subtítulos de ese tramo, con tiempos desde 0.
- `short1.mp4`: el video vertical de 1080×1920, recortado al centro, con su audio.
- `short1.subs.mp4`: el mismo video con los subtítulos dibujados en la imagen, en letra blanca con borde negro, en el tercio de abajo.

Las opciones:

- `--n 1 3`: solo los candidatos 1 y 3. Sin `--n`, todos.
- `--segments`: genera los `.srt`. Sin él, no hay subtítulos.
- `--render`: genera los `.mp4`. Necesita la grabación como segundo argumento.
- `--quemar`: además genera `shortN.subs.mp4` con los subtítulos en la imagen. Necesita `--render` y `--segments`.
- `--tamano 11`: el tamaño de la letra quemada. Súbelo si se ve pequeña en el teléfono.

Sin `--segments` ni `--render`, el comando solo lista los candidatos.

## ¿Por qué quemar los subtítulos?

Muchos ven los Shorts sin sonido, y los subtítulos automáticos de YouTube no siempre salen. Quemados, el texto se ve siempre. La contra: ya no se pueden corregir sin volver a renderizar, así que revisa el `.srt` antes. Si una palabra salió mal, corrígela en `short1.srt` y quema de nuevo con `raxcs quemar` (abajo).

## Quemar subtítulos en cualquier video

`raxcs quemar` dibuja un `.srt` dentro de cualquier video, vertical u horizontal:

```bash
raxcs quemar projects/busqueda-binaria/shorts/short1.mp4 projects/busqueda-binaria/shorts/short1.srt
```

```
Video con subtítulos quemados en projects/busqueda-binaria/shorts/short1.subs.mp4
```

- El tamaño de letra cambia solo: 11 en vertical, 16 en horizontal. Cámbialo con `--tamano`.
- El resultado queda como `<video>.subs.mp4`, o donde digas con `--out`. El original no se toca.
- Funciona con rutas con espacios y con `C:\` en Windows.

## Con tus datos

1. Mira los candidatos en `shorts.json` o en los marcadores verdes de Resolve. Quédate con los que se entienden solos, sin el resto del video.
2. Si lo importante está a un lado de la pantalla, el recorte al centro no sirve: haz ese Short en Resolve con un recorte a mano.
3. Revisa el `.srt` de cada Short antes de quemarlo: la transcripción puede equivocarse en nombres y términos técnicos.
4. Escribe tú el título de cada Short. El sistema no lo inventa.
5. YouTube acepta Shorts de hasta 3 minutos. Si un candidato pasa de ese límite, sale marcado con ⚠.
