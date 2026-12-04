# mcp-ligeros

[![pruebas](https://github.com/rdzjr/mcp-ligeros/actions/workflows/pruebas.yml/badge.svg)](https://github.com/rdzjr/mcp-ligeros/actions/workflows/pruebas.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![sin dependencias](https://img.shields.io/badge/dependencias-0-brightgreen) ![licencia MIT](https://img.shields.io/badge/licencia-MIT-lightgrey)

Tres servidores MCP pequeños, en **Python puro (sin dependencias)**, para darle a un modelo local
(por ejemplo con `llama-server` de llama.cpp) **memoria entre chats**, **internet** y un **buzón**
para dejar mensajes a otros chats o agentes.

*English below.*

| Servidor | Herramientas | Qué hace |
|---|---|---|
| `memoria.py` | `leer`, `anotar`, `corregir`, `borrar` | Notas que el modelo recuerda entre conversaciones, en un solo archivo Markdown que tú también puedes editar. |
| `web.py` | `buscar`, `leer_pagina` | Busca con [Tavily](https://tavily.com) (si hay clave) y, si no, con DuckDuckGo; lee el texto de páginas públicas. |
| `buzon.py` | `chats`, `dejar_mensaje`, `leer_respuestas` | Deja mensajes (con adjuntos largos) en archivos `para <nombre>.md` de una carpeta compartida y lee las respuestas. |

## Por qué

- **Sin pip, sin venv:** un archivo por servidor, solo biblioteca estándar (Python 3.9+).
- **Hechos para estar expuestos con cuidado:** cada uno toca solo lo suyo.
  - `memoria` escribe un único archivo; rechaza notas que parezcan contraseñas, tokens o números de tarjeta.
  - `web` no abre direcciones locales ni de la red privada (evita SSRF si tu chat está en internet).
  - `buzon` solo agrega al final de los archivos; nunca borra ni reescribe; rechaza mensajes con secretos.
- **En español** (descripciones de herramientas y mensajes), pensado para modelos que conversan en español.

## Uso con llama.cpp

`llama-server` (versiones con MCP por stdio) acepta `--mcp-servers-config mcp.json`. Ejemplo:

```json
{
  "mcpServers": {
    "memoria": { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/memoria.py"],
                 "env": { "MEMORIA_ARCHIVO": "/ruta/memoria.md" } },
    "web":     { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/web.py"], "timeout_ms": 45000 },
    "buzon":   { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/buzon.py"],
                 "env": { "BUZON_DIR": "/ruta/buzon", "BUZON_YO": "Qwen" } }
  }
}
```

Las herramientas aparecen como `memoria_leer`, `web_buscar`, `buzon_dejar_mensaje`, etc.
También funcionan con cualquier cliente MCP que hable stdio.

**Instrucción de sistema sugerida** (ajústala):

> Tienes memoria entre chats (memoria_*): al empezar, llama a memoria_leer; cuando el usuario pida anotar algo, usa memoria_anotar.
> Para datos actuales, busca con web_buscar y cita las fuentes. Nunca digas que usaste una herramienta si no la llamaste.

### Variables de entorno

| Variable | Servidor | Por omisión |
|---|---|---|
| `MEMORIA_ARCHIVO` | memoria | `memoria.md` junto al script |
| `TAVILY_API_KEY` o `TAVILY_KEY_FILE` | web | `clave tavily.txt` junto al script; sin clave usa DuckDuckGo |
| `DDG_REGION` | web | `mx-es` |
| `BUZON_DIR` | buzon | carpeta `buzon` junto al script |
| `BUZON_YO`, `BUZON_FIRMA` | buzon | `Modelo local` |
| `ENTRADA_DIR` | buzon | `BUZON_DIR/adjuntos` |

### Pruebas

```bash
python -m unittest discover -s tests -v
```

No necesitan internet ni instalar nada. Corren solas en GitHub Actions (Linux y Windows, Python 3.9 a 3.13) con cada cambio.

### Probar a mano

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python memoria.py
python web.py --prueba "clima en Monterrey"
```

## Avisos

- Si expones tu `llama-server` a internet, ponle `--api-key`. Con servidores MCP activos, llama.cpp limita CORS a
  `localhost`; si lo usas desde otra dirección, revisa `--cors-origins`.
- DuckDuckGo no ofrece API oficial; el respaldo puede fallar si cambia su página.
- Estado: versión 0.1 (ver [CHANGELOG](CHANGELOG.md)). Reportes y mejoras son bienvenidos.

---

## English

Three tiny **pure-Python (no dependencies)** MCP servers that give a local model (e.g. llama.cpp's `llama-server`)
**cross-chat memory**, **web search/page reading**, and a **mailbox** to leave messages for other chats or agents.
Tool descriptions and messages are in Spanish. Each server only touches its own files: memory writes a single
Markdown file, web refuses local/private addresses (SSRF-safe), and the mailbox only appends and refuses secrets.
See the JSON example above for `llama-server --mcp-servers-config`. License: MIT.
# mcp-ligeros

Tres servidores MCP pequeños, en **Python puro (sin dependencias)**, para darle a un modelo local
(por ejemplo con `llama-server` de llama.cpp) **memoria entre chats**, **internet** y un **buzón**
para dejar mensajes a otros chats o agentes.

*English below.*

| Servidor | Herramientas | Qué hace |
|---|---|---|
| `memoria.py` | `leer`, `anotar`, `corregir`, `borrar` | Notas que el modelo recuerda entre conversaciones, en un solo archivo Markdown que tú también puedes editar. |
| `web.py` | `buscar`, `leer_pagina` | Busca con [Tavily](https://tavily.com) (si hay clave) y, si no, con DuckDuckGo; lee el texto de páginas públicas. |
| `buzon.py` | `chats`, `dejar_mensaje`, `leer_respuestas` | Deja mensajes (con adjuntos largos) en archivos `para <nombre>.md` de una carpeta compartida y lee las respuestas. |

## Por qué

- **Sin pip, sin venv:** un archivo por servidor, solo biblioteca estándar (Python 3.9+).
- **Hechos para estar expuestos con cuidado:** cada uno toca solo lo suyo.
  - `memoria` escribe un único archivo; rechaza notas que parezcan contraseñas, tokens o números de tarjeta.
  - `web` no abre direcciones locales ni de la red privada (evita SSRF si tu chat está en internet).
  - `buzon` solo agrega al final de los archivos; nunca borra ni reescribe; rechaza mensajes con secretos.
- **En español** (descripciones de herramientas y mensajes), pensado para modelos que conversan en español.

## Uso con llama.cpp

`llama-server` (versiones con MCP por stdio) acepta `--mcp-servers-config mcp.json`. Ejemplo:

```json
{
  "mcpServers": {
    "memoria": { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/memoria.py"],
                 "env": { "MEMORIA_ARCHIVO": "/ruta/memoria.md" } },
    "web":     { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/web.py"], "timeout_ms": 45000 },
    "buzon":   { "command": "python", "args": ["-I", "/ruta/mcp-ligeros/buzon.py"],
                 "env": { "BUZON_DIR": "/ruta/buzon", "BUZON_YO": "Qwen" } }
  }
}
```

Las herramientas aparecen como `memoria_leer`, `web_buscar`, `buzon_dejar_mensaje`, etc.
También funcionan con cualquier cliente MCP que hable stdio.

**Instrucción de sistema sugerida** (ajústala):

> Tienes memoria entre chats (memoria_*): al empezar, llama a memoria_leer; cuando el usuario pida anotar algo, usa memoria_anotar.
> Para datos actuales, busca con web_buscar y cita las fuentes. Nunca digas que usaste una herramienta si no la llamaste.

### Variables de entorno

| Variable | Servidor | Por omisión |
|---|---|---|
| `MEMORIA_ARCHIVO` | memoria | `memoria.md` junto al script |
| `TAVILY_API_KEY` o `TAVILY_KEY_FILE` | web | `clave tavily.txt` junto al script; sin clave usa DuckDuckGo |
| `DDG_REGION` | web | `mx-es` |
| `BUZON_DIR` | buzon | carpeta `buzon` junto al script |
| `BUZON_YO`, `BUZON_FIRMA` | buzon | `Modelo local` |
| `ENTRADA_DIR` | buzon | `BUZON_DIR/adjuntos` |

### Probar a mano

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python memoria.py
python web.py --prueba "clima en Monterrey"
```

## Avisos

- Si expones tu `llama-server` a internet, ponle `--api-key`. Con servidores MCP activos, llama.cpp limita CORS a
  `localhost`; si lo usas desde otra dirección, revisa `--cors-origins`.
- DuckDuckGo no ofrece API oficial; el respaldo puede fallar si cambia su página.
- Estado: versión inicial (0.1). Reportes y mejoras son bienvenidos.

---

## English

Three tiny **pure-Python (no dependencies)** MCP servers that give a local model (e.g. llama.cpp's `llama-server`)
**cross-chat memory**, **web search/page reading**, and a **mailbox** to leave messages for other chats or agents.
Tool descriptions and messages are in Spanish. Each server only touches its own files: memory writes a single
Markdown file, web refuses local/private addresses (SSRF-safe), and the mailbox only appends and refuses secrets.
See the JSON example above for `llama-server --mcp-servers-config`. License: MIT.
