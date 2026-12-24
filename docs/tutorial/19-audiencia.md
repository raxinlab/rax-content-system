# 19. Tu audiencia

[Tutorial](README.md) · Anterior: [Formatos y series](18-formatos.md) · Siguiente: [Biblioteca de hechos](20-hechos.md)

Un "perfil de audiencia" suele ser una persona inventada, con nombre y edad. raxcs no inventa a nadie: guarda lo que **midió YouTube Studio**, como partes de un total (de qué países, qué edades, qué dispositivos), cada una con su fuente y su fecha. Tus suposiciones quedan como suposiciones, y el reporte dice si los datos las confirman.

Para qué sirve:

- **Para tus guiones.** `raxcs brief` agrega una sección "Tu audiencia" con lo medido. Si más de la mitad mira en el teléfono, te recuerda que el texto y la redstone se tienen que leer en una pantalla chica.
- **Para tus formatos.** Si copias la tarjeta de los canales que ve tu audiencia, `raxcs formatos` dice cuántos canales de cada formato ve tu audiencia, y lo usa para desempatar (capítulo 18).
- **Para ver si cambias.** Cada lectura queda con su fecha, y el reporte dice cuánto cambió la parte más grande desde la lectura anterior.

## De dónde salen los datos

| Parte | Dónde en Studio | Cómo llega a raxcs | Tipo |
|---|---|---|---|
| Países, edad, género, dispositivo, suscritos o no, fuentes de tráfico, búsquedas en YouTube | Analytics > Modo avanzado: elige la dimensión > Exportar > CSV | `--exportacion archivo.csv` (una por dimensión) | medido |
| Canales y contenido que ve tu audiencia, formatos que ve, cuándo está en YouTube | Analytics > pestaña Audiencia: sus tarjetas no se exportan | `--tarjetas tarjetas.csv`, escrito por ti | copiado |
| Lo que busca tu audiencia | Investigación > búsquedas de tus espectadores | `--busquedas audiencia.csv` (el mismo de `investigar --audiencia`, capítulo 5) | copiado |
| Tus suposiciones | tú | `--supuesto edad=18-24` o `[audiencia.supuestos]` en el config | supuesto |

Studio cambia el nombre de las columnas con el idioma. raxcs reconoce el español y el inglés; si una exportación tuya no la reconoce, el error dice sus columnas.

## Práctica

```bash
raxcs audiencia --exportacion ../rax-content-system/docs/tutorial/practica/audiencia/paises.csv --exportacion ../rax-content-system/docs/tutorial/practica/audiencia/edad.csv --exportacion ../rax-content-system/docs/tutorial/practica/audiencia/dispositivo.csv --tarjetas ../rax-content-system/docs/tutorial/practica/audiencia/tarjetas.csv --busquedas ../rax-content-system/docs/tutorial/practica/audiencia.csv --supuesto edad=18-24 --supuesto "paises=República Dominicana" --fecha 2026-12-20
```

```text
Guardé 28 filas de 8 campos: Países, Edad, Dispositivo, Canales que ve tu audiencia, Contenido que ve tu audiencia, Formatos que ve tu audiencia (largo, Shorts, en vivo), Cuándo está en YouTube, Lo que busca tu audiencia (Studio > Investigación)
Medido: la parte más grande de tus vistas viene desde República Dominicana (31%), de 13-17 años (42%), en Mobile phone (62%).
  · supuesto edad = 18-24: no coincide
  · supuesto paises = República Dominicana: coincide
```

`output/audiencia.md` tiene una sección por campo, con su tabla, su fuente y su fecha, y la tabla de tus supuestos.

Lo que enseña la práctica: el supuesto de edad no coincide. La parte más grande de las vistas es de 13 a 17 años, no de 18 a 24. Eso puede cambiar el guion: palabras más simples, ejemplos de juegos en vez de trabajo.

### Cómo se calcula cada parte

- Si la exportación trae **% de visualizaciones** (como la de edad), raxcs usa ese porcentaje tal cual.
- Si trae **visualizaciones** (como la de países), cada parte es sus vistas ÷ la suma de las filas. La fila "Total" de Studio no cuenta.
- La frase de resumen usa solo lo **medido**. Las tarjetas copiadas y las búsquedas no entran en ella.

### Un supuesto contra los datos

raxcs compara tu supuesto con lo más grande medido en ese campo: "coincide" si uno contiene al otro ("13-17" y "13-17 años"), "no coincide" si no, y "sin dato" si ese campo no se midió. Los nombres de campo son `paises`, `edad`, `genero`, `dispositivo`, `suscripcion`, `trafico` y `busquedas_youtube`.

En tu config:

```toml
[audiencia.supuestos]
edad = "18-24"
paises = "República Dominicana"
dispositivo = "teléfono"
```

### Las tarjetas

Escribe un CSV con las columnas `tarjeta`, `elemento` y, si quieres, `valor` y `fecha`. `tarjeta` es una de `canales`, `contenido`, `formatos` u `horario`:

```text
tarjeta,elemento,valor,fecha
canales,Canal Dos,,2026-12-20
formatos,Videos largos,58,2026-12-20
formatos,Shorts,40,2026-12-20
```

## Con tus datos

1. En Studio, abre Analytics > Modo avanzado, elige "Ubicación geográfica", los últimos 90 días y exporta a CSV. Repite con edad, dispositivo y, si Studio te lo muestra, los términos de búsqueda de YouTube (en las fuentes de tráfico, entrando a Búsqueda de YouTube). Del .zip, usa el archivo de la tabla.
2. Copia a un CSV las tarjetas de la pestaña Audiencia que te sirvan.
3. Corre `raxcs audiencia` con todo eso y tus supuestos. Sin opciones, vuelve a escribir el reporte con lo último guardado.
4. Repite una vez al mes: así ves si tu audiencia cambia.

**Qué tener en cuenta:**

- Con unos 600 suscriptores, Studio puede ocultar la edad, el género o algunas tarjetas hasta tener más espectadores. Lo que falta sale como "sin dato".
- La edad y el género salen solo de espectadores con sesión iniciada; nadie menor de 13 años entra en esos datos.
- raxcs no guarda nada de un espectador: Studio solo da totales.
- No se puede ver la audiencia de otro canal.

Todo esto está en [Pendientes antes del lanzamiento](../PENDIENTES.md).
