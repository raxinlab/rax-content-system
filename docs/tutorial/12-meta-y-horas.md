# 12. Horas y meta de vistas

[Tutorial](README.md) · Anterior: [Medir con YouTube Studio](11-metricas.md) · Siguiente: [Tu rutina semanal](13-rutina-semanal.md)

Dos comandos responden juntos a "¿cuánto me falta?":

- `raxcs horas` mide cuánto tardas de verdad por video.
- `raxcs goal` calcula cuántos videos evergreen necesitas y cuántos meses te toma, con tus datos.

## Práctica: registrar horas

Registra lo que tardaste en cada etapa, en horas, al terminarla:

```bash
raxcs horas busqueda-binaria guion 2
raxcs horas busqueda-binaria grabacion 1.5
raxcs horas busqueda-binaria edicion 3 --terminado
```

```
2 h en guion. Total de busqueda-binaria: 2 h
1.5 h en grabacion. Total de busqueda-binaria: 3.5 h
3 h en edicion. Total de busqueda-binaria: 6.5 h (terminado)
```

Sin argumentos, muestra el resumen:

```bash
raxcs horas
```

```
- busqueda-binaria: 6.5 h (terminado)  edicion 3, grabacion 1.5, guion 2
```

Las etapas válidas son `ideas`, `guion`, `grabacion`, `edicion`, `miniatura`, `publicacion`, `shorts` y `analisis`. Cada registro va de más de 0 a 24 horas.

`--terminado` marca el video como terminado. Solo los videos terminados cuentan para tu ritmo, porque un video a medias no dice cuánto tarda uno completo.

## Práctica: la meta

La meta y tus horas a la semana van en `config.toml`:

```toml
[goal]
monthly_views_target = 100000
hours_per_week = 10
```

Los valores de la plantilla son de ejemplo: pon los tuyos.

### Sin datos

En un canal recién creado, sin horas ni exportación:

```bash
raxcs goal
```

```
No hay datos suficientes para proyectar, y el sistema no los inventa. Falta:
  - v: exporta de YouTube Studio tus videos evergreen y corre `raxcs goal --csv archivo.csv`
  - ritmo: registra horas por video con `raxcs horas`, o escribe un ritmo con --per-month
Para ver escenarios hipotéticos (no datos) usa --escenarios.
```

### Con tu exportación y tus horas

```bash
raxcs goal --csv ../rax-content-system/docs/tutorial/practica/studio.csv --period 2026-11-01..2026-11-30
```

```
PROYECCIÓN, no dato. Entradas:
  meta: 100,000 vistas al mes solo de la biblioteca evergreen (80% de lo que publicas)
  medido: v = 2,787 vistas al mes por video: mediana de 4 videos tuyos (vistas del periodo 2026-11-01..2026-11-30 entre su duración, videos con 90 días o más al empezar el periodo; studio.csv (sha256 4d5d31116562, modificado 2026-12-17))
  medido: capacidad = 6.7 videos largos al mes con 10 h/semana (mediana de horas de 1 video terminado, de tu registro `raxcs horas`)
  supuesto: cada video llega a su nivel con rampa de 2 meses; crecimiento 0% al mes
  ritmo evergreen al mes: 5.3 (medido)

| Vistas por video al mes | Videos necesarios | 5.3 evergreen/mes |
|---|---|---|
| 2,787 | 36 | 9 meses (0.8 años) |
```

La huella sha256 y la fecha de tu archivo serán otras.

## Cómo leer la salida

- **"PROYECCIÓN, no dato":** el resultado es un cálculo, no una medición. Cada entrada dice si es medida o supuesta.
- **v:** las vistas al mes que da un video tuyo ya maduro. Es la mediana de tus videos con 90 días o más, así que un video viral no la infla.
- **Capacidad:** cuántos videos largos al mes caben en tus horas: (horas a la semana × 52 ÷ 12) ÷ mediana de horas por video terminado. Con 10 h y 6.5 h por video, da 6.7.
- **Ritmo evergreen:** la capacidad por tu parte evergreen (`mix.evergreen_share`, 0.8 en la plantilla): 6.7 × 0.8 = 5.3.
- **Videos necesarios:** meta ÷ v, redondeado hacia arriba: 100,000 ÷ 2,787 = 36.
- **Meses:** cuánto tardas en llegar publicando a ese ritmo, contando que cada video nuevo tarda unos 2 meses en llegar a su nivel.

## El periodo cambia v

Studio exporta el rango de fechas que elijas, y `v` se calcula distinto según el caso:

| Exportaste | Comando | Cómo se calcula v |
|---|---|---|
| Un periodo, como noviembre | `--period 2026-11-01..2026-11-30` | Vistas del periodo ÷ meses del periodo, de los videos que ya tenían 90 días al empezar |
| Toda la vida del canal | sin `--period` | Vistas totales ÷ edad del video en meses |

Si exportaste un periodo y no pasas `--period`, el sistema lo trata como toda la vida y `v` sale mucho más bajo. Con el mismo archivo de práctica, sin `--period`, `v` sale en unos cientos en vez de 2,787, y cambia de un día a otro porque se divide entre la edad de cada video. La salida te avisa del método que usó, para que lo notes.

Una fecha mal escrita o al revés termina con error:

```
Error: --period debe ser AAAA-MM-DD..AAAA-MM-DD, el rango que elegiste en Studio
```

## Escenarios

Para ver qué pasaría con otros valores, sin tener datos:

```bash
raxcs goal --escenarios
```

Usa los valores de `scenario_views_per_video` y `scenario_evergreen_per_month` del config, y los marca como supuestos:

```
  supuesto: v = 1,000, 2,500, 5,000, 10,000 (escenarios que escribiste o del config, no medidos)
  ...
  ritmo evergreen al mes: 2 (supuesto), 4 (supuesto), 5.3 (medido)
```

También puedes escribir tus propios valores con `--v` y `--per-month`. Salen como supuestos.

Otras opciones:

- `--target 50000`: otra meta, sin cambiar el config.
- `--hours-week 8`: otras horas a la semana.
- `--growth 2`: cada video nuevo rinde un 2% más que el del mes anterior. Por defecto es 0, el caso prudente.

## Con tus datos

1. Registra horas en cada video desde el primero. Con 3 a 5 videos terminados, tu capacidad ya es confiable.
2. Cuando tus primeros videos evergreen cumplan 90 días, exporta de Studio solo esos, con su rango de fechas.
3. Corre `raxcs goal --csv` con `--period` una vez al mes. Cada proyección queda guardada con sus entradas.
4. Si los meses salen demasiados, las palancas son dos: subir `v` (mejor título, miniatura y retención, capítulo 11) o bajar tus horas por video.

Siguiente: [Tu rutina semanal](13-rutina-semanal.md).
