# -*- coding: utf-8 -*-
"""mcp-ligeros · memoria: notas que un modelo local recuerda entre chats.
Servidor MCP por stdio (p. ej. para llama-server --mcp-servers-config). Solo lee y escribe UN archivo Markdown:
MEMORIA_ARCHIVO (por omisión «memoria.md» junto a este script). No toca nada más.
Herramientas (en el chat se llaman memoria_leer, memoria_anotar, memoria_corregir, memoria_borrar).
Solo usa la biblioteca estándar de Python.
"""
import json, sys, os, datetime, re

CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO = os.environ.get("MEMORIA_ARCHIVO") or os.path.join(CARPETA, "memoria.md")
ENCABEZADO = "# Memoria\n\nNotas que el modelo recuerda entre chats. Puedes editarlas aquí a mano: una nota por renglón, empezando con «- ».\n\n"
MAX_NOTA = 600

HERRAMIENTAS = [
    {"name": "leer",
     "description": "Lee todas las notas guardadas en tu memoria entre chats (datos importantes del usuario). Llámala al empezar cada conversación, antes de responder.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "anotar",
     "description": "Guarda una nota nueva en tu memoria entre chats. Úsala cuando el usuario pida anotar, recordar o guardar algo. Una nota breve, clara y completa por llamada.",
     "inputSchema": {"type": "object", "properties": {"nota": {"type": "string", "description": "El dato a recordar, en una o dos frases."}}, "required": ["nota"]}},
    {"name": "corregir",
     "description": "Reemplaza una nota existente (por su número, el que muestra leer) cuando un dato cambió.",
     "inputSchema": {"type": "object", "properties": {"numero": {"type": "integer"}, "nota": {"type": "string"}}, "required": ["numero", "nota"]}},
    {"name": "borrar",
     "description": "Borra una nota (por su número, el que muestra leer) cuando el usuario pida olvidarla.",
     "inputSchema": {"type": "object", "properties": {"numero": {"type": "integer"}}, "required": ["numero"]}},
]


def _leer_lineas():
    if not os.path.exists(ARCHIVO):
        return ENCABEZADO, []
    with open(ARCHIVO, encoding="utf-8") as f:
        texto = f.read()
    cab, notas = [], []
    for ln in texto.splitlines():
        if ln.startswith("- "):
            notas.append(ln[2:].strip())
        elif not notas:
            cab.append(ln)
    encabezado = "\n".join(cab).rstrip() + "\n\n" if cab else ENCABEZADO
    return encabezado, notas


def _guardar(encabezado, notas):
    tmp = ARCHIVO + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(encabezado + "".join("- " + n + "\n" for n in notas))
    os.replace(tmp, ARCHIVO)


def _parece_secreto(t):
    # No guardar contraseñas, claves ni números de tarjeta o cuenta.
    if re.search(r"(contrase|password|clave api|api key|token|cvv|nip\b|pin\b)", t, re.I):
        return True
    return bool(re.search(r"\d(?:[ -]?\d){11,}", t))


def _limpia(t):
    t = " ".join(str(t or "").split())
    return t[:MAX_NOTA]


def ejecutar(nombre, args):
    cab, notas = _leer_lineas()
    hoy = datetime.date.today().strftime("%d-%m-%Y")
    if nombre == "leer":
        if not notas:
            return "La memoria está vacía."
        return "Notas guardadas:\n" + "\n".join(f"{i}. {n}" for i, n in enumerate(notas, 1))
    if nombre in ("anotar", "corregir"):
        nota = _limpia(args.get("nota"))
        if not nota:
            return "No anoté nada: la nota venía vacía."
        if _parece_secreto(nota):
            return "No la anoté: parece una contraseña, clave o número de tarjeta/cuenta, y eso no se guarda en la memoria."
        nota = f"({hoy}) {nota}"
        if nombre == "anotar":
            notas.append(nota)
            _guardar(cab, notas)
            return f"Anotado como nota {len(notas)}."
        n = int(args.get("numero") or 0)
        if not 1 <= n <= len(notas):
            return f"No existe la nota {n} (hay {len(notas)})."
        notas[n - 1] = nota
        _guardar(cab, notas)
        return f"Nota {n} corregida."
    if nombre == "borrar":
        n = int(args.get("numero") or 0)
        if not 1 <= n <= len(notas):
            return f"No existe la nota {n} (hay {len(notas)})."
        quitada = notas.pop(n - 1)
        _guardar(cab, notas)
        return f"Borrada la nota {n}: {quitada}"
    raise ValueError("herramienta desconocida: " + str(nombre))


def responder(id_, result=None, error=None):
    m = {"jsonrpc": "2.0", "id": id_}
    if error is not None:
        m["error"] = error
    else:
        m["result"] = result
    sys.stdout.write(json.dumps(m, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    for linea in sys.stdin:
        linea = linea.strip()
        if not linea:
            continue
        try:
            msg = json.loads(linea)
        except Exception:
            continue
        metodo, id_ = msg.get("method"), msg.get("id")
        if id_ is None:
            continue  # notificaciones (p. ej. notifications/initialized)
        try:
            if metodo == "initialize":
                pv = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
                responder(id_, {"protocolVersion": pv, "capabilities": {"tools": {}},
                                "serverInfo": {"name": "memoria", "version": "1.0"}})
            elif metodo == "tools/list":
                responder(id_, {"tools": HERRAMIENTAS})
            elif metodo == "tools/call":
                p = msg.get("params") or {}
                try:
                    texto = ejecutar(p.get("name"), p.get("arguments") or {})
                    responder(id_, {"content": [{"type": "text", "text": texto}], "isError": False})
                except Exception as e:
                    responder(id_, {"content": [{"type": "text", "text": "Error: " + str(e)}], "isError": True})
            elif metodo == "ping":
                responder(id_, {})
            else:
                responder(id_, error={"code": -32601, "message": "método no soportado: " + str(metodo)})
        except Exception as e:
            responder(id_, error={"code": -32603, "message": str(e)})


if __name__ == "__main__":
    main()
