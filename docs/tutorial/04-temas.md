# 4. ¿Demanda estable o pico?

[Tutorial](README.md) · Anterior: [Encontrar ideas](03-ideas.md) · Siguiente: [Investigación, evergreen y dos idiomas](05-investigacion.md)

Un video evergreen necesita un tema con demanda estable. `raxcs topics` mira las vistas diarias de cada tema y lo clasifica como **evergreen** (estable), **trend** (pico o crecimiento fuerte) o **mixed** (ni lo uno ni lo otro).

## Práctica

```bash
raxcs topics --series ../rax-content-system/docs/tutorial/practica/temas.json --offline
```

| Tema | Tipo | Vistas/día | Variación semanal (CV) | Crecimiento %/semana | Aceleración | Pico (z) | Fuente |
|---|---|---|---|---|---|---|---|
| [EJEMPLO] tema estable | evergreen | 914 | 0.00 | +0.0 | sin dato (hacen falta 12 semanas) | +0.1 | archivo temas.json (…) |
| [EJEMPLO] tema en pico | trend | 447 | 0.84 | +11.9 | sin dato (hacen falta 12 semanas) | +70.4 | archivo temas.json (…) |
| [EJEMPLO] tema en crecimiento | trend | 477 | 0.35 | +13.9 | sin dato (hacen falta 12 semanas) | +1.6 | archivo temas.json (…) |

La tabla también queda en `output/topics.md`.

## Cómo leer cada columna

- **Variación semanal (CV):** cuánto cambian las vistas de una semana a otra. 0.35 o menos es estable.
- **Crecimiento %/semana:** la tendencia de las últimas semanas. 10% o más por semana cuenta como tendencia.
- **Aceleración:** si el crecimiento se está acelerando. Necesita 12 semanas de datos; con menos sale "sin dato", no cero.
- **Pico (z):** qué tan fuera de lo normal está la última semana frente a los 90 días anteriores. 3 o más es un pico. Necesita al menos 35 días.

La regla: pico ≥ 3 o crecimiento ≥ 10%/semana es tendencia; si no, variación ≤ 0.35 es evergreen; si no, mixto.

En la práctica, "tema en pico" es tendencia por el salto de la última semana (z = +70.4). "Tema en crecimiento" no tiene pico, pero crece 13.9% por semana. "Tema estable" casi no varía.

## Con tus datos

Pon tus temas en `[topics]` del `config.toml`, con el título exacto del artículo de Wikipedia, y corre:

```bash
raxcs topics
```

El comando lee un año de vistas diarias de cada artículo desde la API pública de Wikimedia. Si un artículo no existe o no responde, su fila sale "sin dato" con el motivo.

Lo leído se guarda un día en la caché (capítulo 5): si corres `topics` otra vez el mismo día, no vuelve a descargarlo, y la columna Fuente dice la fecha en que se leyó de verdad. `--sin-cache` descarga todo de nuevo.

**Ojo:** Wikipedia mide el interés del público en general, no las búsquedas en YouTube. Úsalo para confirmar si un tema es estable, junto con tus datos de vidIQ y tus propios resultados.

Si tienes otra serie diaria (por ejemplo, de Google Trends o de tu propio canal), guárdala como JSON `{"tema": [vistas del día 1, día 2, ...]}`, del más viejo al más nuevo, y pásala con `--series`. Sin `--offline`, se suma a los temas del config.
