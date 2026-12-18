# 10. Preparar la publicación

[Tutorial](README.md) · Anterior: [Shorts del mismo material](09-shorts.md) · Siguiente: [Medir con YouTube Studio](11-metricas.md)

`raxcs publish` arma todo lo que vas a pegar en YouTube Studio y lo revisa contra las reglas de YouTube. No sube nada: subir es tu paso.

## Práctica

```bash
raxcs publish busqueda-binaria
```

```
Paquete en /ruta/mi-canal/projects/busqueda-binaria/upload_pack.md (no se sube nada).
```

`upload_pack.md` trae:

- **Títulos:** tus opciones, con cuántos caracteres tiene cada una (máximo 100).
- **Descripción:** tu entrada, tus enlaces (`[links]` del proyecto), los capítulos de `chapters.txt` y las fuentes, lista para copiar.
- **Etiquetas.**
- **Atributos de Studio:** si debes marcar "Uso de IA", contenido para niños, idioma y subtítulos.
- **Shorts:** cada candidato con su tramo y cómo empieza.
- **Lo que se sabe antes de subir:** hasta 5 datos de la base de conocimiento que aplican a la subida, con su fuente (capítulo 15).
- **Después de publicar:** qué hacer a las 48 horas.

Si un título está casi todo en mayúsculas, sale en **Corrige antes de subir**: YouTube pide evitarlo (`raxcs conocimiento --tema mayusculas`).

Un trozo de la práctica:

```
## Atributos en YouTube Studio

- **Uso de IA (contenido alterado o sintético):** No. Tu voz real: no hace falta marcar nada.
- **Contenido para niños:** No
- **Idioma del video:** Español
```

## Lo que se revisa

Si algo no cumple, sale con ⚠ debajo del mensaje:

- Que haya al menos un título, de 100 caracteres o menos, sin `<` ni `>`.
- Que la descripción no pase de 5,000 caracteres.
- Que las etiquetas no pasen de 500 caracteres en total.
- Que el proyecto tenga tu aporte propio (`demo` y `own_take`).
- Que `voice` sea un valor válido.

Con `--strict`, el comando termina con error (código 2) si hay algo por corregir. Sirve para usarlo en un script:

```bash
raxcs publish busqueda-binaria --strict
```

## Voz e IA

`video.voice` dice cómo se hizo la narración, y `publish` aplica la regla de YouTube:

| Valor | Cuándo | Qué hace `publish` |
|---|---|---|
| `real` | Tu voz grabada | Nada que marcar |
| `clone_fixes` | Una versión sintética de tu propia voz arregla frases sueltas | Marcarlo es opcional |
| `clone_main` | Una versión sintética de tu propia voz narra buena parte | Agrega a la descripción una nota de que parte de la narración usa tu voz generada con IA. Marcarlo es opcional; en un video de finanzas (`finance_topic = true`) recomienda marcarlo |

Usa solo tu propia voz, o una con permiso escrito de su dueño. Las reglas de YouTube cambian: la sección 14 del [README](../../README.md#14-voz-ia-y-reglas-de-youtube) dice cuándo se leyeron y enlaza las páginas.

## Subir

1. Sube el video en YouTube Studio y pega título, descripción y etiquetas desde `upload_pack.md`.
2. Sube el `.srt` revisado como subtítulos.
3. Marca los atributos como dice el paquete.
4. Sube cada Short y enlaza el video largo como "video relacionado".
