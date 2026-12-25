"""Conversar sin internet (paso 38): un modelo de lenguaje pequeño en la
AI HAT+ 2, servido por hailo-ollama (API al estilo de Ollama).

El modelo solo habla: nada de lo que diga mueve el robot. La memoria son
las últimas 6 frases y solo vive en la RAM.
"""
import json
import os
import queue
import re
import socket
import threading
import time
import urllib.parse
from collections import deque
from http.client import HTTPConnection, HTTPException

URL = "http://127.0.0.1:8000"
LIMITE_S = 15.0
PALABRAS = 60
MEMORIA = 6


def instrucciones(nombre, datos):
    return (
        f"Eres {nombre}, un robot pequeño de mesa. Responde en español de "
        "España, en una o dos frases cortas. Si no sabes algo, di que no lo "
        "sabes; no inventes. No puedes moverte ni hacer cosas: solo hablas. "
        "No des consejos de salud ni de nada serio. "
        f"Datos reales de ahora: hora {datos['hora']}; temperatura "
        f"{datos['temperatura']}; batería {datos['bateria']}; ves "
        f"{datos['ves']}.")


def limpiar(texto, entero=True):
    """Para leerlo en voz alta: sin adornos y 60 palabras como mucho.
    entero=False: se ha cortado; solo valen las frases acabadas."""
    texto = re.sub(r"<think>.*?(</think>|$)", " ", texto, flags=re.S)
    texto = re.sub(r"[^\w\s.,;:¿?¡!()%°/'\"-]|_", " ", texto)
    texto = " ".join(texto.split())
    palabras = texto.split()
    if len(palabras) > PALABRAS:
        texto, entero = " ".join(palabras[:PALABRAS]), False
    if not entero:
        fines = list(re.finditer(r"[.!?](?=\s|$)", texto))
        if fines:
            texto = texto[:fines[-1].end()]
        elif len(palabras) > PALABRAS:
            texto += "."              # una sola frase larguísima
        else:
            return ""
    return texto


class Charla:
    def __init__(self, url=None, limite=LIMITE_S):
        url = urllib.parse.urlsplit(
            url or os.environ.get("CEREBRO_OLLAMA", URL))
        self.servidor = (url.hostname, url.port or 8000)
        self.limite = limite
        self.modelo = os.environ.get("CEREBRO_LLM")
        self.memoria = deque(maxlen=MEMORIA)

    def _pedir(self, metodo, ruta, cuerpo, plazo):
        """Devuelve (respuesta, vigilante). El vigilante corta la conexión
        al cumplirse el plazo, aunque el servidor vaya a cuentagotas."""
        c = HTTPConnection(*self.servidor, timeout=plazo)
        c.connect()
        enchufe = c.sock

        def cortar():
            try:
                enchufe.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        vigilante = threading.Timer(plazo, cortar)
        vigilante.daemon = True
        vigilante.start()
        try:
            c.request(metodo, ruta,
                      None if cuerpo is None else json.dumps(cuerpo),
                      {"Content-Type": "application/json"})
            r = c.getresponse()
            if r.status != 200:
                raise OSError(f"el servidor contesta {r.status}")
        except BaseException:
            vigilante.cancel()
            c.close()
            raise
        return r, vigilante

    def elegir_modelo(self, plazo):
        """El nombre exacto, de la lista que da el servidor."""
        r, vigilante = self._pedir("GET", "/hailo/v1/list", None, plazo)
        try:
            lista = json.loads(r.read()).get("models", [])
        finally:
            vigilante.cancel()
            r.close()
        nombres = [m if isinstance(m, str) else m.get("name", "")
                   for m in lista]
        valen = [n for n in nombres if "qwen2.5" in n and "1.5b" in n]
        valen.sort(key=lambda n: "instruct" not in n)
        if not valen:
            raise ValueError(f"no hay qwen2.5 de 1.5b en la lista: {nombres}")
        print("Modelo de lenguaje:", valen[0])
        return valen[0]

    def completar(self, mensajes, limite):
        """Una respuesta corta tal cual, o None si tarda o falla (paso 40)."""
        fin = time.monotonic() + limite
        texto = ""
        try:
            if not self.modelo:
                self.modelo = self.elegir_modelo(limite)
            r, vigilante = self._pedir(
                "POST", "/api/chat",
                {"model": self.modelo, "messages": mensajes, "stream": True},
                max(0.1, fin - time.monotonic()))
            try:
                for linea in r:
                    trozo = json.loads(linea)
                    if "error" in trozo:
                        raise ValueError(trozo["error"])
                    texto += trozo.get("message", {}).get("content", "")
                    if trozo.get("done"):
                        return texto
                    if len(texto) > 400 or time.monotonic() > fin:
                        break
            finally:
                vigilante.cancel()
                r.close()
        except (OSError, HTTPException, ValueError, AttributeError) as e:
            print("El modelo no contesta:", type(e).__name__, e)
        return None

    def responder(self, nombre, datos, pregunta):
        """El texto que hay que decir, o None si no ha podido."""
        fin = time.monotonic() + self.limite
        texto, entero = "", False
        mensajes = [{"role": "system",
                     "content": instrucciones(nombre, datos)},
                    *self.memoria, {"role": "user", "content": pregunta}]
        try:
            if not self.modelo:
                self.modelo = self.elegir_modelo(
                    max(0.1, fin - time.monotonic()))
            r, vigilante = self._pedir(
                "POST", "/api/chat",
                {"model": self.modelo, "messages": mensajes, "stream": True},
                max(0.1, fin - time.monotonic()))
            try:
                for linea in r:
                    trozo = json.loads(linea)
                    if "error" in trozo:
                        raise ValueError(trozo["error"])
                    texto += trozo.get("message", {}).get("content", "")
                    if trozo.get("done"):
                        entero = True
                        break
                    if len(texto.split()) > PALABRAS or time.monotonic() > fin:
                        break         # al cerrar, el servidor deja de generar
            finally:
                vigilante.cancel()
                r.close()
        except (OSError, HTTPException, ValueError, AttributeError) as e:
            print("El modelo no contesta:", type(e).__name__, e)
        texto = limpiar(texto, entero)
        if not texto:
            return None
        self.memoria.append({"role": "user", "content": pregunta})
        self.memoria.append({"role": "assistant", "content": texto})
        return texto


class Pensador:
    """Pregunta en un hilo aparte: el robot sigue latiendo y oyendo."""

    def __init__(self, charla):
        self.charla = charla
        self.hechas = queue.Queue()
        self.numero = 0
        self.ocupado = False     # hay una petición en el servidor
        self.esperando = False   # y su respuesta aún interesa

    def preguntar(self, nombre, datos, pregunta):
        if self.ocupado:
            return False
        self.ocupado = self.esperando = True
        self.numero += 1
        threading.Thread(target=self._trabajar, daemon=True,
                         args=(self.numero, nombre, datos, pregunta)).start()
        return True

    def olvidar(self):
        """Ha llegado una orden: la respuesta pendiente ya no se dice."""
        self.esperando = False

    def _trabajar(self, numero, *peticion):
        texto = None
        try:
            texto = self.charla.responder(*peticion)
        finally:
            self.hechas.put((numero, texto))

    def recoger(self):
        """(True, texto o None) si hay respuesta que decir."""
        while not self.hechas.empty():
            numero, texto = self.hechas.get()
            self.ocupado = False
            if numero == self.numero and self.esperando:
                self.esperando = False
                return True, texto
        return False, None
