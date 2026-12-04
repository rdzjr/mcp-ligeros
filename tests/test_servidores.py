# -*- coding: utf-8 -*-
"""Pruebas de mcp-ligeros: hablan con cada servidor por stdio (JSON-RPC), como lo haría llama-server.
Solo biblioteca estándar. Correr con:  python -m unittest discover -s tests -v
Las pruebas no usan internet: las de web solo revisan lo que el servidor debe rechazar."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def llamar(script, mensajes, env=None):
    """Manda mensajes JSON-RPC a un servidor y devuelve las respuestas (dict por id)."""
    entorno = dict(os.environ, PYTHONUTF8="1", **(env or {}))
    entrada = "".join(json.dumps(m, ensure_ascii=False) + "\n" for m in mensajes)
    r = subprocess.run([sys.executable, "-I", os.path.join(RAIZ, script)], input=entrada,
                       capture_output=True, text=True, encoding="utf-8", env=entorno, timeout=30)
    resp = {}
    for linea in r.stdout.splitlines():
        if linea.strip():
            m = json.loads(linea)
            resp[m.get("id")] = m
    return resp


def herramienta(id_, nombre, **args):
    return {"jsonrpc": "2.0", "id": id_, "method": "tools/call", "params": {"name": nombre, "arguments": args}}


def texto(resp, id_):
    return resp[id_]["result"]["content"][0]["text"]


INICIO = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
          {"jsonrpc": "2.0", "method": "notifications/initialized"},
          {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}]


class Protocolo(unittest.TestCase):
    def test_cada_servidor_responde_initialize_y_lista_herramientas(self):
        esperadas = {"memoria.py": {"leer", "anotar", "corregir", "borrar"},
                     "web.py": {"buscar", "leer_pagina"},
                     "buzon.py": {"chats", "dejar_mensaje", "leer_respuestas"}}
        with tempfile.TemporaryDirectory() as d:
            env = {"MEMORIA_ARCHIVO": os.path.join(d, "m.md"), "BUZON_DIR": d}
            for script, nombres in esperadas.items():
                with self.subTest(script=script):
                    r = llamar(script, INICIO + [{"jsonrpc": "2.0", "id": 2, "method": "ping"}], env)
                    self.assertIn("protocolVersion", r[0]["result"])
                    self.assertEqual({t["name"] for t in r[1]["result"]["tools"]}, nombres)
                    self.assertEqual(r[2]["result"], {})

    def test_metodo_desconocido_da_error(self):
        r = llamar("memoria.py", [{"jsonrpc": "2.0", "id": 5, "method": "nada"}],
                   {"MEMORIA_ARCHIVO": os.path.join(tempfile.gettempdir(), "x.md")})
        self.assertIn("error", r[5])


class Memoria(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = {"MEMORIA_ARCHIVO": os.path.join(self.dir.name, "memoria.md")}

    def tearDown(self):
        self.dir.cleanup()

    def test_anotar_leer_corregir_borrar(self):
        r = llamar("memoria.py", [herramienta(1, "anotar", nota="Le gusta el café de olla"),
                                  herramienta(2, "anotar", nota="Vive en Mérida"),
                                  herramienta(3, "corregir", numero=2, nota="Vive en Oaxaca"),
                                  herramienta(4, "borrar", numero=1),
                                  herramienta(5, "leer")], self.env)
        self.assertIn("nota 1", texto(r, 1))
        final = texto(r, 5)
        self.assertIn("Oaxaca", final)
        self.assertNotIn("café", final)
        with open(self.env["MEMORIA_ARCHIVO"], encoding="utf-8") as f:
            self.assertEqual(sum(1 for l in f if l.startswith("- ")), 1)

    def test_rechaza_secretos(self):
        r = llamar("memoria.py", [herramienta(1, "anotar", nota="mi contraseña es hunter2"),
                                  herramienta(2, "anotar", nota="tarjeta 4111 1111 1111 1111"),
                                  herramienta(3, "leer")], self.env)
        self.assertIn("No la anoté", texto(r, 1))
        self.assertIn("No la anoté", texto(r, 2))
        self.assertIn("vacía", texto(r, 3))

    def test_numero_inexistente(self):
        r = llamar("memoria.py", [herramienta(1, "borrar", numero=7)], self.env)
        self.assertIn("No existe", texto(r, 1))

    def test_respeta_notas_editadas_a_mano(self):
        with open(self.env["MEMORIA_ARCHIVO"], "w", encoding="utf-8") as f:
            f.write("# Mis notas\n\n- escrita a mano\n")
        r = llamar("memoria.py", [herramienta(1, "anotar", nota="nueva"), herramienta(2, "leer")], self.env)
        self.assertIn("escrita a mano", texto(r, 2))
        with open(self.env["MEMORIA_ARCHIVO"], encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("# Mis notas"))


class Web(unittest.TestCase):
    def test_no_abre_direcciones_locales_ni_privadas(self):
        urls = ["http://127.0.0.1:8080/", "http://localhost/", "http://192.168.1.1/", "http://10.0.0.5/",
                "http://[::1]/", "file:///etc/passwd", "ftp://example.com/", "javascript:alert(1)"]
        r = llamar("web.py", [herramienta(i, "leer_pagina", url=u) for i, u in enumerate(urls, 1)])
        for i, u in enumerate(urls, 1):
            with self.subTest(url=u):
                self.assertIn("No abro", texto(r, i))

    def test_consulta_vacia(self):
        r = llamar("web.py", [herramienta(1, "buscar", consulta="  ")])
        self.assertIn("Falta", texto(r, 1))


class Buzon(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.b = self.dir.name
        for n in ("Escritor", "Investigador"):
            open(os.path.join(self.b, f"para {n}.md"), "w", encoding="utf-8").close()
        with open(os.path.join(self.b, "Tablero.md"), "w", encoding="utf-8") as f:
            f.write("# Tablero\n\n| Pendiente | Lo tiene | Estado | Nota |\n|---|---|---|---|\n")
        self.env = {"BUZON_DIR": self.b, "BUZON_YO": "Qwen"}

    def tearDown(self):
        self.dir.cleanup()

    def test_lista_chats_sin_incluirse(self):
        open(os.path.join(self.b, "para Qwen.md"), "w").close()
        r = llamar("buzon.py", [herramienta(1, "chats")], self.env)
        self.assertIn("Escritor", texto(r, 1))
        self.assertNotIn("Qwen", texto(r, 1))

    def test_deja_mensaje_con_adjunto_y_renglon_en_tablero(self):
        r = llamar("buzon.py", [herramienta(1, "dejar_mensaje", chat="escritor", asunto="Texto nuevo",
                                            mensaje="Revísalo", adjunto="Hola, este es el texto completo.", titulo_adjunto="Borrador")],
                   self.env)
        self.assertIn("Escritor", texto(r, 1))
        with open(os.path.join(self.b, "para Escritor.md"), encoding="utf-8") as f:
            msg = f.read()
        self.assertIn("De: Qwen · ⏳", msg)
        self.assertIn("**Asunto:** Texto nuevo", msg)
        adjuntos = os.listdir(os.path.join(self.b, "adjuntos", "Escritor"))
        self.assertEqual(len(adjuntos), 1)
        self.assertTrue(adjuntos[0].endswith("Borrador.md"))
        with open(os.path.join(self.b, "Tablero.md"), encoding="utf-8") as f:
            self.assertIn("| Texto nuevo | Escritor | ⏳ |", f.read())

    def test_solo_agrega_nunca_reescribe(self):
        ruta = os.path.join(self.b, "para Investigador.md")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("## mensaje viejo\n")
        llamar("buzon.py", [herramienta(1, "dejar_mensaje", chat="Investigador", asunto="a", mensaje="b")], self.env)
        with open(ruta, encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("## mensaje viejo\n"))

    def test_rechaza_secretos_y_chats_inexistentes(self):
        r = llamar("buzon.py", [herramienta(1, "dejar_mensaje", chat="Escritor", asunto="x",
                                            mensaje="el token es 123456789:AAbbccddeeffgghhiijjkkllmm"),
                                herramienta(2, "dejar_mensaje", chat="Nadie", asunto="x", mensaje="y")], self.env)
        self.assertIn("No lo dejé", texto(r, 1))
        self.assertIn("No existe", texto(r, 2))
        with open(os.path.join(self.b, "para Escritor.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "")

    def test_lee_respuestas(self):
        with open(os.path.join(self.b, "para Qwen.md"), "w", encoding="utf-8") as f:
            f.write("# Buzón\n\n## 1 · De: Escritor\nprimera\n\n## 2 · De: Escritor\nsegunda\n")
        r = llamar("buzon.py", [herramienta(1, "leer_respuestas", cuantos=1)], self.env)
        self.assertIn("segunda", texto(r, 1))
        self.assertNotIn("primera", texto(r, 1))


if __name__ == "__main__":
    unittest.main()
