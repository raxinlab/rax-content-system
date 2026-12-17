# Registro de cambios

Los cambios de cada versión de `raxcs`, la más nueva primero. Las versiones siguen el formato MAYOR.MENOR.PARCHE.

## 0.3.0 (17 de diciembre de 2026)

**Documentación**

- Tutorial paso a paso en [`docs/tutorial/`](docs/tutorial/README.md): 13 capítulos, de la instalación a la rutina semanal, con archivos de práctica inventados y marcados con "[EJEMPLO]".
- Pruebas que fallan si un comando o una opción no aparece en la documentación, si un enlace está roto o si las salidas del tutorial dejan de coincidir con las reales.

**Nuevo**

- `raxcs topics --offline`: analiza solo los temas de `--series`, sin consultar Wikipedia.
- `raxcs goal --period A..B`: dice qué rango de fechas exportaste de Studio. Con él, `v` se mide con las vistas de ese periodo y no con las de toda la vida del video.

**Corregido**

- `topics`: la aceleración y el pico salían como 0 cuando la serie era corta. Ahora dicen "sin dato" y cuántas semanas o días hacen falta.
- La relevancia del nicho cuenta los plurales: la palabra clave "algoritmo" ya encuentra "algoritmos".
- `goal` marca como "supuesto" un ritmo escrito con `--per-month`, igual que un `v` escrito a mano.
- La descripción del paquete de subida ya no deja dos líneas en blanco seguidas.
- El panel muestra las vistas sin decimales.
- Mensajes: `LEEME.txt` de Resolve usa `raxcs` en vez de `python -m raxcs`, y el aviso de faster-whisper da el comando de instalación correcto.

## 0.2.0 (17 de diciembre de 2026)

Primera versión publicada.

- Comandos `init`, `new`, `doctor`, `ideas`, `topics`, `brief`, `transcribe`, `cut`, `chapters`, `shorts`, `resolve`, `publish`, `dashboard`, `goal`, `horas` y `platforms`.
- Base de datos SQLite donde cada métrica lleva su fuente y su fecha.
- Archivos para DaVinci Resolve: EDL de cortes, marcadores y subtítulos.
- Shorts verticales 1080×1920 con ffmpeg.
- Pruebas automáticas en GitHub Actions con Python 3.11, 3.12 y 3.13.
