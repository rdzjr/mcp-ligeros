# Cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/); versiones con [SemVer](https://semver.org/lang/es/).

## [Sin publicar]

## [0.1.0] - 2026-12-04
Primera versión pública.
### Agregado
- `memoria.py`: `leer`, `anotar`, `corregir`, `borrar` sobre un solo archivo Markdown editable a mano; rechaza notas que parecen contraseñas, tokens o números de tarjeta.
- `web.py`: `buscar` con Tavily (si hay clave) y respaldo en DuckDuckGo; `leer_pagina` con bloqueo de direcciones locales y privadas (protección SSRF), también tras redirecciones.
- `buzon.py`: `chats`, `dejar_mensaje` (con adjuntos largos y renglón en `Tablero.md`), `leer_respuestas`; solo agrega al final, nunca reescribe; rechaza secretos.
- Configuración por variables de entorno y ejemplo `mcp.ejemplo.json` para `llama-server --mcp-servers-config`.
- Pruebas automáticas (`tests/`, solo biblioteca estándar) y GitHub Actions en Linux y Windows con Python 3.10, 3.12 y 3.13.
