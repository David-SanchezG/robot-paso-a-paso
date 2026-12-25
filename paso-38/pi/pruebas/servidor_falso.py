"""Un hailo-ollama de mentira: bien, lento, cortado o con error.

Imita la forma de la API de Ollama, que es la que dice seguir hailo-ollama.
No es el servidor real.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RESPUESTA = ("Soy un robot pequeño. **Me gusta** mirar lo que hay en la mesa. "
             "😊")


class Falso:
    def __init__(self):
        self.modo = "bien"        # bien, lento, cortado, error, charlatan
        self.peticiones = []
        self.modelos = ["llama3.2:3b", "qwen2.5-instruct:1.5b"]
        falso = self

        class Peticion(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                cuerpo = json.dumps({"models": falso.modelos}).encode()
                self.send_response(200 if self.path == "/hailo/v1/list"
                                   else 404)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def linea(self, texto, fin=False):
                self.wfile.write(json.dumps(
                    {"message": {"role": "assistant", "content": texto},
                     "done": fin}).encode() + b"\n")
                self.wfile.flush()

            def do_POST(self):
                largo = int(self.headers["Content-Length"])
                falso.peticiones.append(json.loads(self.rfile.read(largo)))
                modo = falso.modo
                if modo == "error":
                    self.send_response(500)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                texto = RESPUESTA if modo != "charlatan" else "bla. " * 200
                palabras = texto.split(" ")
                try:
                    for i, p in enumerate(palabras):
                        if modo == "cortado" and i == 6:
                            return          # se va a media frase
                        if modo == "lento" and i >= 6:
                            time.sleep(0.6)
                        self.linea(p + " ")
                    self.linea("", True)
                except OSError:
                    pass                    # el robot ha colgado

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Peticion)
        self.servidor.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        threading.Thread(target=self.servidor.serve_forever,
                         daemon=True).start()

    def cerrar(self):
        self.servidor.shutdown()
        self.servidor.server_close()
