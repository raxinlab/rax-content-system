# 10. Medir con YouTube Studio

[Tutorial](README.md) · Anterior: [Preparar la publicación](09-publicar.md) · Siguiente: [Horas y meta de vistas](11-meta-y-horas.md)

`raxcs dashboard` lee la exportación CSV de YouTube Studio y arma un panel HTML que abres en el navegador. No se conecta a tu cuenta: tú exportas el archivo y el sistema lo lee.

## Práctica

```bash
raxcs dashboard ../rax-content-system/docs/tutorial/practica/studio.csv --period 2026-11-01..2026-11-30 --experiments ../rax-content-system/docs/tutorial/practica/experimentos.csv
```

```
Panel en /ruta/mi-canal/output/dashboard.html (5 videos). Ábrelo en el navegador.
```

## Qué trae el panel

1. **Resumen:** videos, vistas, horas vistas, suscriptores ganados, CTR mediano y % visto mediano. Con la práctica: 5 videos, 19,400 vistas, CTR mediano 4.6% y % visto mediano 43.7%.
2. **Vistas por video.**
3. **CTR de impresiones:** mide si el título y la miniatura convencen. La línea roja es la mediana de tu canal.
4. **Porcentaje promedio visto:** mide si el video cumple lo que promete el título.
5. **Diagnóstico por video**, comparado con la mediana de tu canal:

   | Aviso | Cuándo sale | Qué revisar |
   |---|---|---|
   | CTR bajo | CTR menor que el 80% de la mediana | Prueba otro título o miniatura |
   | Retención baja | % visto menor que el 80% de la mediana | Los primeros 30 segundos |
   | Rinde el doble de la mediana | Más del doble de vistas que la mediana | Una segunda parte del tema |

   En la práctica, "La nueva versión de Python en 5 minutos" tiene 6,900 vistas contra una mediana de 3,100, y sale con "Rinde el doble de la mediana".
6. **Pruebas A/B de miniaturas**, si pasas `--experiments`.
7. **De dónde salen estos números:** el archivo con su huella (sha256), el periodo, cuándo lo leyó el sistema y qué columnas no traía la exportación.

El sistema también guarda cada métrica en `data/raxcs.db`, con su fuente y su fecha.

## Exportar de YouTube Studio

1. Entra a YouTube Studio > Estadísticas > Modo avanzado.
2. Quédate en la pestaña **Contenido**, que da una fila por video.
3. Elige el rango de fechas. Anótalo: es tu `--period`.
4. Exporta la vista actual como CSV. Studio te da un zip.
5. Descomprime el zip y usa `Table data.csv` (en español, `Datos de la tabla.csv`).

Los nombres de los menús pueden cambiar cuando YouTube actualiza Studio. Lo que importa es una fila por video.

El sistema reconoce las columnas en inglés y en español. Necesita al menos el título y las vistas. CTR, % visto, impresiones, suscriptores y duración son opcionales: si faltan, el panel dice "sin dato" en esas columnas y no los estima.

## El periodo

`--period` dice qué rango de fechas exportaste, con el formato `AAAA-MM-DD..AAAA-MM-DD`. Sin él, el panel funciona, pero la procedencia dice "Periodo: sin dato (pásalo con --period)" y las métricas se guardan sin periodo. Pásalo siempre: dentro de tres meses no vas a recordar qué rango era.

## Pruebas A/B

YouTube Studio tiene una función para probar títulos y miniaturas entre sí ("Test & compare" en inglés). Studio no exporta esos resultados en el CSV, así que los copias a mano en un archivo como `experimentos.csv`:

```
video,variant,watch_time_share,note
"[EJEMPLO] Búsqueda binaria en 20 pasos",A: número grande en la miniatura,61%,ganadora
"[EJEMPLO] Búsqueda binaria en 20 pasos",B: solo código,39%,
```

`watch_time_share` es la parte del tiempo de reproducción que se llevó cada variante, como la muestra Studio. `note` es opcional.

## Con tus datos

1. Exporta a las 48 horas de publicar y después cada semana, siempre de la pestaña Contenido.
2. Corre `raxcs dashboard` con el rango exacto en `--period`.
3. Revisa primero los avisos de CTR y retención: son las dos palancas que dependen de ti.
4. Si un video rinde el doble de la mediana, anótalo como idea en tu CSV de ideas (capítulo 3).

Siguiente: [Horas y meta de vistas](11-meta-y-horas.md).
