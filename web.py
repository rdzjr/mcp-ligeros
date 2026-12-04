# -*- coding: utf-8 -*-
"""mcp-ligeros · web: búsqueda en internet y lectura de páginas para un modelo local.
Mini servidor MCP por stdio para llama-server. Dos herramientas:
  buscar       -> Tavily (si hay clave en TAVILY_API_KEY o en «clave tavily.txt»); si no hay, se acabó el mes o falla, DuckDuckGo.
  leer_pagina  -> baja una página pública y devuelve su texto.
No abre direcciones de la red local ni de esta PC. Solo biblioteca estándar.
Prueba a mano:  python web_mcp.py --prueba "clima en Huejutla"
"""
import json, sys, os, re, socket, ipaddress, urllib.request, urllib.parse, urllib.error
from html.parser import HTMLParser
from html import unescape

CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_CLAVE = os.environ.get("TAVILY_KEY_FILE") or os.path.join(CARPETA, "clave tavily.txt")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MAX_TEXTO = 12000

HERRAMIENTAS = [
    {"name": "buscar",
     "description": "Busca en internet. Úsala para cualquier dato actual o que pueda haber cambiado (noticias, precios, horarios, clima, versiones, personas en un cargo) o que no sepas con certeza. Devuelve títulos, direcciones y extractos.",
     "inputSchema": {"type": "object", "properties": {
         "consulta": {"type": "string", "description": "Lo que hay que buscar, con palabras clave."},
         "cuantos": {"type": "integer", "description": "Número de resultados (1 a 10, normalmente 5)."},
         "noticias": {"type": "boolean", "description": "true para buscar solo noticias recientes."}},
         "required": ["consulta"]}},
    {"name": "leer_pagina",
     "description": "Lee el texto de una página web pública (por ejemplo, un resultado de buscar) para dar detalles y citarla.",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
]


def _clave():
    if os.environ.get("TAVILY_API_KEY", "").startswith("tvly-"):
        return os.environ["TAVILY_API_KEY"].strip()
    try:
        with open(ARCHIVO_CLAVE, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln.startswith("tvly-"):
                    return ln
    except OSError:
        pass
    return None


def _tavily(consulta, n, noticias):
    clave = _clave()
    if not clave:
        raise RuntimeError("sin clave de Tavily")
    cuerpo = {"query": consulta, "max_results": n, "search_depth": "basic",
              "topic": "news" if noticias else "general", "include_answer": False}
    req = urllib.request.Request("https://api.tavily.com/search", data=json.dumps(cuerpo).encode("utf-8"),
                                 headers={"Authorization": "Bearer " + clave, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode("utf-8"))
    return [{"titulo": x.get("title", ""), "url": x.get("url", ""),
             "extracto": (x.get("content") or "")[:600], "fecha": x.get("published_date") or ""}
            for x in d.get("results", [])]


class _DDG(HTMLParser):
    def __init__(self):
        super().__init__()
        self.res, self._en = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "a" and "result__a" in cls:
            href = a.get("href") or ""
            q = urllib.parse.urlparse(href if "://" in href else "https:" + href)
            real = urllib.parse.parse_qs(q.query).get("uddg", [href])[0]
            self.res.append({"titulo": "", "url": real, "extracto": "", "fecha": ""})
            self._en = "titulo"
        elif tag in ("a", "div", "td") and "result__snippet" in cls and self.res:
            self._en = "extracto"

    def handle_endtag(self, tag):
        if tag in ("a", "div", "td"):
            self._en = None

    def handle_data(self, data):
        if self._en and self.res:
            self.res[-1][self._en] += data


def _ddg(consulta, n, noticias):
    datos = urllib.parse.urlencode({"q": consulta, "kl": os.environ.get("DDG_REGION", "mx-es")}).encode()
    req = urllib.request.Request("https://html.duckduckgo.com/html/", data=datos, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", "replace")
    p = _DDG()
    p.feed(html)
    res = [x for x in p.res if x["url"].startswith("http") and "duckduckgo.com/y.js" not in x["url"]]
    for x in res:
        x["titulo"] = " ".join(x["titulo"].split())
        x["extracto"] = " ".join(x["extracto"].split())[:600]
    if not res:
        raise RuntimeError("DuckDuckGo no devolvió resultados (puede estar bloqueando)")
    return res[:n]


def buscar(args):
    consulta = str(args.get("consulta") or "").strip()
    if not consulta:
        return "Falta la consulta."
    n = max(1, min(10, int(args.get("cuantos") or 5)))
    noticias = bool(args.get("noticias"))
    errores = []
    for nombre, f in (("Tavily", _tavily), ("DuckDuckGo", _ddg)):
        try:
            res = f(consulta, n, noticias)
            if res:
                lineas = [f"Resultados ({nombre}) para «{consulta}»:"]
                for i, x in enumerate(res, 1):
                    fecha = f" [{x['fecha']}]" if x.get("fecha") else ""
                    lineas.append(f"{i}. {x['titulo']}{fecha}\n   {x['url']}\n   {x['extracto']}")
                return "\n".join(lineas)
        except urllib.error.HTTPError as e:
            motivo = {401: "clave inválida", 432: "se acabaron las búsquedas del mes", 433: "límite de pago",
                      429: "demasiadas búsquedas seguidas"}.get(e.code, f"error {e.code}")
            errores.append(f"{nombre}: {motivo}")
        except Exception as e:
            errores.append(f"{nombre}: {e}")
    return "No pude buscar. " + "; ".join(errores)


def _es_publica(url):
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        for info in socket.getaddrinfo(u.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
    except Exception:
        return False
    return True


class _Texto(HTMLParser):
    SALTA = {"script", "style", "noscript", "svg", "head", "nav", "footer", "form", "iframe"}
    BLOQUE = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article"}

    def __init__(self):
        super().__init__()
        self.partes, self._salta, self.titulo, self._en_titulo = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._en_titulo = True
        if tag in self.SALTA:
            self._salta += 1
        elif tag in self.BLOQUE:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._en_titulo = False
        if tag in self.SALTA and self._salta:
            self._salta -= 1

    def handle_data(self, data):
        if self._en_titulo:
            self.titulo += data
        elif not self._salta:
            self.partes.append(data)


def leer_pagina(args):
    url = str(args.get("url") or "").strip()
    if not _es_publica(url):
        return "No abro esa dirección (solo páginas públicas de internet, http o https)."
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es-MX,es;q=0.9,en;q=0.7"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            if not _es_publica(r.geturl()):
                return "La página redirigió a una dirección local; no la abro."
            tipo = r.headers.get("Content-Type", "")
            crudo = r.read(3_000_000)
            enc = r.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as e:
        return f"La página respondió con error {e.code}."
    except Exception as e:
        return f"No pude abrir la página: {e}"
    texto = crudo.decode(enc, "replace")
    if "html" in tipo or texto.lstrip().startswith("<"):
        p = _Texto()
        p.feed(texto)
        titulo = " ".join(p.titulo.split())
        texto = unescape("".join(p.partes))
    else:
        titulo = ""
    texto = re.sub(r"[ \t\r\f\v]+", " ", texto)
    texto = re.sub(r"\n\s*\n+", "\n\n", texto).strip()
    corte = len(texto) > MAX_TEXTO
    return (f"{titulo}\n{url}\n\n" if titulo else f"{url}\n\n") + texto[:MAX_TEXTO] + ("\n[…recortado]" if corte else "")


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
    if len(sys.argv) > 2 and sys.argv[1] == "--prueba":
        print("Tavily:", "hay clave" if _clave() else "sin clave")
        print(buscar({"consulta": sys.argv[2], "cuantos": 3}))
        return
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
                                "serverInfo": {"name": "web", "version": "1.0"}})
            elif metodo == "tools/list":
                responder(id_, {"tools": HERRAMIENTAS})
            elif metodo == "tools/call":
                p = msg.get("params") or {}
                nombre, args = p.get("name"), p.get("arguments") or {}
                if nombre == "buscar":
                    t = buscar(args)
                elif nombre == "leer_pagina":
                    t = leer_pagina(args)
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
