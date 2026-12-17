# 8. Shorts del mismo material

[Tutorial](README.md) · Anterior: [Capítulos y DaVinci Resolve](07-capitulos-y-resolve.md) · Siguiente: [Preparar la publicación](09-publicar.md)

Los Shorts salen de la misma grabación del video largo, sin grabar aparte. `raxcs chapters` ya eligió los candidatos; `raxcs shorts` les hace los subtítulos y el video vertical.

## Cómo se eligen los candidatos

`chapters` busca tramos de frases completas de 20 a 55 segundos y les pone un puntaje por:

- **Densidad:** cuántas palabras dices por segundo. Más ritmo, mejor Short.
- **Palabras de gancho:** "por qué", "error", "nunca", "cómo", una pregunta… y las que pongas en `shorts.hook_words` del config.
- **Números:** un dato concreto engancha.

Se queda con los 3 mejores que no se pisan y los guarda en `shorts.json`, con su inicio, su fin y el texto.

## Práctica

```bash
raxcs shorts busqueda-binaria grabacion.mp4 --segments grabacion.segments.json --render --n 1
```

```
  Short 1: 341.0s a 366.0s (25 s)
En /ruta/mi-canal/projects/busqueda-binaria/shorts: subtítulos .srt, videos 9:16
```

En la carpeta `shorts/` del proyecto quedan:

- `short1.srt`: los subtítulos de ese tramo, con tiempos desde 0.
- `short1.mp4`: el video vertical de 1080×1920, recortado al centro, con su audio.

Las opciones:

- `--n 1 3`: solo los candidatos 1 y 3. Sin `--n`, todos.
- `--segments`: genera los `.srt`. Sin él, no hay subtítulos.
- `--render`: genera los `.mp4`. Necesita la grabación como segundo argumento.

Sin `--segments` ni `--render`, el comando solo lista los candidatos.

## Con tus datos

1. Mira los candidatos en `shorts.json` o en los marcadores verdes de Resolve. Quédate con los que se entienden solos, sin el resto del video.
2. Si lo importante está a un lado de la pantalla, el recorte al centro no sirve: haz ese Short en Resolve con un recorte a mano.
3. Escribe tú el título de cada Short. El sistema no lo inventa.
4. YouTube acepta Shorts de hasta 3 minutos. Si un candidato pasa de ese límite, sale marcado con ⚠.
