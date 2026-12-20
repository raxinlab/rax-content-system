# 13. Tu rutina semanal

[Tutorial](README.md) · Anterior: [Horas y meta de vistas](12-meta-y-horas.md) · Siguiente: [Solución de problemas](14-problemas.md)

Este capítulo junta todo en una semana de trabajo, para un video largo por semana y sus Shorts. Es una guía, no una regla: el sistema no supone cuánto tardas en cada etapa. Eso lo mides con `raxcs horas`.

## Cada pocas horas, solo: el radar

Si programaste `raxcs radar` (capítulo 16), cada revisión deja `output/radar-resumen.txt`. Cuando abras el reporte, mira también "Dudosos" y "Nuevo y fuera de tu perfil", y marca lo que esté mal juzgado con `raxcs radar --marcar` (capítulo 17). Míralo una o dos veces al día. Un video que despega en tu nicho y un tema que sale en varias fuentes a la vez son candidatos para el 20 % de tendencia, y una tendencia rinde más mientras es nueva: si te sirve, adelántala a esta semana.

## La semana

### 1. Elegir el tema

```bash
raxcs investigar
raxcs ideas --csv output/outliers.csv
raxcs topics
```

Si trabajas en los dos idiomas, `raxcs investigar --idiomas es en` suma la tabla **Entre mercados**. Un tema fuerte en inglés con poca oferta en español va primero como Short (capítulo 5).

Si abriste la Investigación de YouTube Studio, cópiala y guárdala con `raxcs studio-import` (capítulo 5): así queda con fecha y puedes comparar semanas.

Abre `output/investigacion.html` y mira primero la tabla de atípicos evergreen y los vacíos con "demanda que dura". Luego abre `output/ideas.md`. La selección respeta tu mezcla: con `slate_size = 10` y `evergreen_share = 0.8`, trae 8 ideas evergreen y 2 de tendencia cuando hay suficientes de cada tipo; si faltan de uno, completa con el otro. Revisa en `output/topics.md` si el tema tiene demanda estable o es un pico (capítulos 3, 4 y 5).

Elige una idea y crea su proyecto:

```bash
raxcs new mi-tema --title "Título de trabajo"
```

### 2. Guion

Llena en `projects/mi-tema/project.toml` tu demo y tu aporte propio, y genera el brief:

```bash
raxcs brief mi-tema
raxcs horas mi-tema guion 1.5
```

El brief no sale si falta tu aporte propio (capítulo 6). Registra las horas al terminar cada etapa.

### 3. Grabar y editar

```bash
raxcs transcribe grabacion.mp4
raxcs cut grabacion.mp4
raxcs resolve mi-tema grabacion.segments.json --cuts grabacion.cuts.json --clip grabacion.mp4
```

Importa los archivos en DaVinci Resolve y edita (capítulos 7 y 8). Al terminar, exporta el video final y deja su volumen parejo:

```bash
raxcs volumen final.mp4
```

### 4. Capítulos y Shorts del video final

Si la edición cambió la duración, vuelve a transcribir el video final antes de los capítulos:

```bash
raxcs transcribe final.mp4
raxcs chapters mi-tema final.segments.json
raxcs shorts mi-tema final.mp4 --segments final.segments.json --render --quemar
```

Elige 2 o 3 Shorts que se entiendan solos (capítulo 9).

### 5. Publicar

```bash
raxcs publish mi-tema --strict
```

Copia de `upload_pack.md` a YouTube Studio y sube el video y los Shorts tú mismo (capítulo 10). Registra las últimas horas con `--terminado`:

```bash
raxcs horas mi-tema publicacion 0.5 --terminado
```

### 6. A las 48 horas

Exporta el CSV de Studio con su rango de fechas y revisa el panel:

```bash
raxcs dashboard "Table data.csv" --period 2026-12-01..2026-12-07
```

Si sale "CTR bajo", prueba otro título o miniatura. Si sale "Retención baja", anota qué cambiar en los primeros 30 segundos del próximo video (capítulo 11).

## Una vez a la semana: lo que publicó YouTube

```bash
raxcs conocimiento --revisar-fuentes
```

Si dice "CAMBIÓ", lee el cambio en `output/conocimiento.md`, ajusta tu copia de la base si hace falta y ciérralo con `--marcar-revisado` (capítulo 15).

## Una vez a la semana: el umbral del radar

```bash
raxcs radar --calibrar
```

Mira cuántos elementos contarían con cada umbral y cómo coincide con tus marcas. Si otro umbral acierta más, cámbialo en `[radar.relevancia]` (capítulo 17).

## Una vez al mes

```bash
raxcs goal --csv "Table data.csv" --period 2026-11-01..2026-11-30
```

Compara la proyección con la del mes anterior. Si `v` sube, tus videos rinden más. Si tu capacidad sube, estás tardando menos por video (capítulo 12).

```bash
raxcs evergreen --channel @tucanal
```

Mira el porcentaje evergreen medido frente a tu meta. Si baja, la próxima selección necesita más temas con demanda que dura. Los videos que dicen "tendencia (se apagó)" te muestran qué temas no duraron (capítulo 5).

## Qué hace la diferencia

- **Un video evergreen bien hecho vale más que dos apurados.** La meta depende de `v`, y `v` depende del título, la miniatura y la retención.
- **Los Shorts salen del mismo material.** No grabes aparte para ellos.
- **La tendencia suma alcance, no base.** Los videos de tendencia no cuentan para la meta evergreen, porque sus vistas caen en semanas.
- **Registra las horas siempre.** Sin ese registro, el sistema no puede decirte tu ritmo real.

Siguiente: [Solución de problemas](14-problemas.md).
