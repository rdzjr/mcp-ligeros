# -*- coding: utf-8 -*-
r"""mcp-ligeros · buzón: un modelo local deja mensajes a otros chats o agentes en una carpeta compartida.
Cada destinatario tiene su archivo «para <nombre>.md» en BUZON_DIR; el modelo agrega mensajes al final (nunca borra
ni reescribe), guarda textos largos como adjuntos en ENTRADA_DIR\<nombre>\ y lee las respuestas que le dejen en
«para <BUZON_YO>.md». Si existe «Tablero.md» con una tabla al final, agrega un renglón por pendiente.
Variables: BUZON_DIR (obligatoria), ENTRADA_DIR, BUZON_YO (nombre del modelo), BUZON_FIRMA.
Solo escribe en esas carpetas. Solo biblioteca estándar.
"""
import json, sys, os, re, datetime

BUZON = os.environ.get("BUZON_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "buzon")
YO = os.environ.get("BUZON_YO") or "Modelo local"
ENTRADA = os.environ.get("ENTRADA_DIR") or os.path.join(BUZON, "adjuntos")
MIO = os.path.join(BUZON, f"para {YO}.md")
FIRMA = os.environ.get("BUZON_FIRMA") or YO


def chats():
    try:
        return sorted(n[5:-3] for n in os.listdir(BUZON) if n.startswith("para ") and n.endswith(".md") and n != f"para {YO}.md")
    except OSError:
        return []


HERRAMIENTAS = [
    {"name": "chats",
     "description": "Lista los chats o agentes a los que puedes dejar mensaje en el buzón.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "dejar_mensaje",
     "description": ("Deja un mensaje en el buzón de otro chat o agente, solo cuando el usuario lo pida. "
                     "Si hay un texto largo (un guion, una lista de ideas), mándalo en «adjunto»: se guarda como archivo y el "
                     "mensaje dice dónde está."),
     "inputSchema": {"type": "object", "properties": {
         "chat": {"type": "string", "description": "Nombre exacto del chat (usa la herramienta chats si dudas)."},
         "asunto": {"type": "string", "description": "Una línea."},
         "mensaje": {"type": "string", "description": "Qué necesita el usuario de ese chat, corto y claro."},
         "adjunto": {"type": "string", "description": "Opcional: texto largo completo (guion, ideas) para guardar como archivo."},
         "titulo_adjunto": {"type": "string", "description": "Opcional: nombre corto del archivo adjunto."}},
         "required": ["chat", "asunto", "mensaje"]}},
    {"name": "leer_respuestas",
     "description": "Lee los mensajes que otros chats o agentes te dejaron en el buzón (los más recientes al final).",
     "inputSchema": {"type": "object", "properties": {"cuantos": {"type": "integer", "description": "Cuántos mensajes (por omisión 5)."}}}},
]


def _secreto(t):
    return bool(re.search(r"(contrase|password|api[ _-]?key|\btoken\b|\bcvv\b)", t, re.I)
                or re.search(r"\d(?:[ -]?\d){11,}", t) or re.search(r"\d{6,}:[A-Za-z0-9_-]{20,}", t)
                or re.search(r"eyJ[A-Za-z0-9_-]{40,}", t))


def _nombre_archivo(t):
    t = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", t or "").strip()
    return (t[:60] or "texto").strip(". ")


def _agregar_tablero(asunto, chat, ahora):
    tab = os.path.join(BUZON, "Tablero.md")
    try:
        with open(tab, encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return
    lineas = texto.rstrip("\n").split("\n")
    if not lineas or not lineas[-1].startswith("|"):
        return
    asunto = asunto.replace("|", "/")
    lineas.append(f"| {asunto} | {chat} | ⏳ | {ahora.day}-{['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'][ahora.month-1]} "
                  f"{ahora:%H:%M}: mensaje de {FIRMA} en su buzón |")
    with open(tab, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")


def dejar_mensaje(a):
    chat = str(a.get("chat") or "").strip()
    disponibles = chats()
    if chat not in disponibles:
        parecidos = [c for c in disponibles if chat.lower() in c.lower() or c.lower() in chat.lower()]
        if len(parecidos) == 1:
            chat = parecidos[0]
        else:
            return "No existe ese chat. Disponibles: " + ", ".join(disponibles)
    asunto = " ".join(str(a.get("asunto") or "").split())[:160]
    mensaje = str(a.get("mensaje") or "").strip()
    adjunto = str(a.get("adjunto") or "").strip()
    if not asunto or not mensaje:
        return "Faltan el asunto o el mensaje."
    if _secreto(asunto + "\n" + mensaje + "\n" + adjunto):
        return "No lo dejé: parece llevar una contraseña, clave, token o número de cuenta, y eso nunca va en el buzón."
    ahora = datetime.datetime.now()
    nota = ""
    if adjunto:
        carpeta = os.path.join(ENTRADA, chat)
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, f"{ahora:%Y-%m-%d %H%M} {_nombre_archivo(a.get('titulo_adjunto') or asunto)}.md")
        with open(ruta, "w", encoding="utf-8", newline="\n") as f:
            f.write(adjunto + "\n")
        nota = f"\nAdjunto: `{ruta}`"
    bloque = f"\n## {ahora:%Y-%m-%d %H:%M} · De: {FIRMA} · ⏳\n**Asunto:** {asunto}\n{mensaje}{nota}\n(Para responder, agrega un mensaje en `para {YO}.md` de este mismo buzón.)\n"
    destino = os.path.join(BUZON, f"para {chat}.md")
    with open(destino, "a", encoding="utf-8", newline="\n") as f:
        f.write(bloque)
    try:
        _agregar_tablero(asunto, chat, ahora)
    except Exception:
        pass
    return f"Dejé el mensaje en el buzón de {chat}" + (" con el adjunto." if adjunto else ".") + \
        " Avísale a ese chat que revise su buzón."


def leer_respuestas(a):
    n = max(1, min(20, int(a.get("cuantos") or 5)))
    try:
        with open(MIO, encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return "Todavía no hay respuestas."
    partes = re.split(r"(?m)^(?=## )", texto)
    msgs = [p.strip() for p in partes if p.startswith("## ")]
    if not msgs:
        return "Todavía no hay respuestas."
    return "\n\n".join(msgs[-n:])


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
            continue
        try:
            if metodo == "initialize":
                pv = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
                responder(id_, {"protocolVersion": pv, "capabilities": {"tools": {}},
                                "serverInfo": {"name": "buzon", "version": "1.0"}})
            elif metodo == "tools/list":
                responder(id_, {"tools": HERRAMIENTAS})
            elif metodo == "tools/call":
                p = msg.get("params") or {}
                nombre, args = p.get("name"), p.get("arguments") or {}
                if nombre == "chats":
                    t = "Chats con buzón: " + ", ".join(chats())
                elif nombre == "dejar_mensaje":
                    t = dejar_mensaje(args)
                elif nombre == "leer_respuestas":
                    t = leer_respuestas(args)
                else:
                    t = "Herramienta desconocida."
                responder(id_, {"content": [{"type": "text", "text": t}], "isError": False})
            elif metodo == "ping":
                responder(id_, {})
            else:
                responder(id_, error={"code": -32601, "message": "método no soportado"})
        except Exception as e:
            responder(id_, error={"code": -32603, "message": str(e)})


if __name__ == "__main__":
    main()
