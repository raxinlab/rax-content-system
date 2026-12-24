# Documentación de raxcs

| Documento | Para qué |
|---|---|
| [Tutorial](tutorial/README.md) | Aprender a usar el sistema paso a paso, de la instalación a la rutina de cada semana |
| [README del proyecto](../README.md) | Referencia completa: arquitectura, diagramas UML, fórmulas, modelo de datos y comandos |
| [Registro de cambios](../CHANGELOG.md) | Qué cambió en cada versión |
| [Reporte de la 0.13.0](reports/0.13.0.md) | La biblioteca de hechos desde tu PC y el interés medido en YouTube, con el porqué. En inglés |
| [Diseño de la 0.13](diseno/0.13.0.md) | El plan de la 0.13 antes del código. En inglés |
| [Reporte de la 0.12.2](reports/0.12.2.md) | La opción `dominios`: tus propios sitios como pista de nicho en el radar. En inglés |
| [Reporte de la 0.12.1](reports/0.12.1.md) | El arreglo de la traducción automática con PyTorch 2.6, con el porqué. En inglés |
| [Reporte de la 0.12.0](reports/0.12.0.md) | Lo nuevo de la 0.12 (el perfil de tu audiencia), parte por parte, con diagramas. En inglés |
| [Reporte de la 0.11.0](reports/0.11.0.md) | Lo nuevo de la 0.11 (formatos, series y actualizar), parte por parte, con diagramas. En inglés |
| [Diseño de la 0.11 y la 0.12](diseno/0.11.0.md) | El plan antes del código: formatos, series, actualizar y perfil de audiencia, con el porqué. En inglés |
| [Reporte de la 0.10.0](reports/0.10.0.md) | Lo nuevo de la 0.10 (la relevancia para tu nicho en el radar), parte por parte, con diagramas. En inglés |
| [Pendientes antes del lanzamiento](PENDIENTES.md) | Lo que hay que arreglar antes de dar el sistema por terminado, con lo que ya hizo cada versión y lo que queda |
| [Reporte de la 0.9.0](reports/0.9.0.md) | Lo nuevo de la 0.9 (el radar de tendencias), parte por parte, con diagramas y el porqué de cada decisión. En inglés |
| [Reporte de la 0.8.0](reports/0.8.0.md) | Lo nuevo de la 0.8 (la base de conocimiento de YouTube), parte por parte, con diagramas y el porqué de cada decisión. En inglés |
| [Reporte de la 0.7.0](reports/0.7.0.md) | Lo nuevo de la 0.7 (español e inglés a la vez y caché), parte por parte, con diagramas. En inglés |
| [Archivos de práctica](tutorial/practica/README.md) | Datos inventados para seguir el tutorial sin datos propios |

## Cómo se mantiene esta documentación

La documentación crece con el código:

- Cada comando nuevo o cambiado actualiza su capítulo del tutorial, la tabla de comandos del README y el [registro de cambios](../CHANGELOG.md), en el mismo cambio.
- Las pruebas automáticas fallan si un comando no aparece en el tutorial o en el README, si un enlace entre documentos está roto, o si los comandos del tutorial dejan de funcionar con los archivos de práctica.
- Las salidas que se muestran en el tutorial son reales: salen de correr esos comandos con los archivos de práctica. Las fechas y las rutas cambian en tu computadora.
