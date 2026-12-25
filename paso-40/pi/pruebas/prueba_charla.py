"""El modelo contra un servidor falso, y la conversación entera:
texto -> reglas -> modelo (falso) -> voz -> búfer de la placa (C++).

Con CEREBRO_VOZ apuntando a la voz de Piper, la voz es la de verdad.
"""
import os
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(AQUI)
sys.path[:0] = [PI, AQUI]
from cerebro.charla import Charla, Pensador, limpiar  # noqa: E402
from cerebro.frases import frase  # noqa: E402
from cerebro.obedecer import Obediencia  # noqa: E402
from cerebro.voz import Piper, VozFalsa  # noqa: E402
from prueba_voz import biblioteca, igual, pasar  # noqa: E402
from servidor_falso import Falso  # noqa: E402

fallos = 0
DATOS = {"hora": "12:45", "temperatura": "22 grados",
         "bateria": "40 por ciento", "ves": "taza"}


def comprobar(bien, que):
    global fallos
    print("  OK " if bien else "  MAL", que)
    fallos += not bien


def modelo(falso):
    c = Charla(falso.url, limite=1.5)
    t = c.responder("Pepito", DATOS, "¿Qué haces?")
    comprobar(t == "Soy un robot pequeño. Me gusta mirar lo que hay en la "
              "mesa.", "bien: sin asteriscos ni dibujos")
    p = falso.peticiones[-1]
    comprobar(p["model"] == "qwen2.5-instruct:1.5b", "modelo de la lista")
    s = p["messages"][0]["content"]
    comprobar(all(x in s for x in ("Pepito", "12:45", "22 grados",
                                   "40 por ciento", "taza")), "datos reales")
    for i in range(5):
        c.responder("Pepito", DATOS, f"pregunta {i}")
    comprobar(len(falso.peticiones[-1]["messages"]) == 8
              and len(c.memoria) == 6, "memoria: 6 frases")
    for modo in ("lento", "cortado"):
        falso.modo, antes = modo, time.monotonic()
        t = c.responder("Pepito", DATOS, "¿Y ahora?")
        s = time.monotonic() - antes
        comprobar(t == "Soy un robot pequeño." and s < 2.0,
                  f"{modo}: vale la frase acabada ({s:.1f} s, plazo 1.5)")
    falso.modo = "error"
    n = len(c.memoria)
    ultima = list(c.memoria)
    comprobar(c.responder("Pepito", DATOS, "¿Hola?") is None
              and list(c.memoria) == ultima and n == 6, "error: nada")
    falso.modo = "charlatan"
    t = c.responder("Pepito", DATOS, "Habla mucho")
    comprobar(len(t.split()) <= 60 and t.endswith("."), "60 palabras")
    comprobar(limpiar("a medias y sin punto", False) == "", "a medias: nada")
    comprobar(Charla("http://127.0.0.1:1", 1).responder("P", DATOS, "?")
              is None, "sin servidor: nada")


class Robot:
    """El cerebro justo para la conversación."""

    class Quieto:
        activo = encendida = False

        def terminar(self, porque):
            pass

        def parar(self, motivo=""):
            pass

        def ha_oido(self, frase):
            pass

        def orden_dueno(self, orden):
            return False

    def __init__(self, falso):
        self.telemetria = {"nombre": "Pepito", "hora": "12:45", "temp": 21.6,
                           "pc": 40, "bat": 7.4, "vol": 5, "mov": "quieto"}
        self.apagando = False
        self.cosas = []
        self.ordenes = []
        self.dicho = []
        self.acompanante = self.vista = self.Quieto()
        self.cartografo = self.autonomo = self.Quieto()
        self.pensador = Pensador(Charla(falso.url, limite=1.5))
        self.obediencia = Obediencia(self)

    def mandar(self, orden, quien=None):
        self.ordenes.append(orden)

    def decir(self, texto):
        self.dicho.append(texto)

    def esperar(self):
        for _ in range(300):
            hay, texto = self.pensador.recoger()
            if hay:
                self.decir(texto or frase("sin_respuesta"))
                return
            if not self.pensador.ocupado:
                return
            time.sleep(0.01)


def conversacion(falso):
    r = Robot(falso)
    motor = (Piper() if os.environ.get("CEREBRO_VOZ", "falsa") != "falsa"
             else VozFalsa())
    falso.modo = "bien"
    antes = len(falso.peticiones)
    for f in ("Pepito, ¿qué hora es?", "Pepito, baila", "Para",
              "Charla de la tele"):
        r.obediencia.frase(f)
    comprobar(len(falso.peticiones) == antes,
              "las órdenes y lo ajeno no pasan por el modelo")
    r.dicho.clear()
    r.ordenes.clear()
    preguntas = ["¿quién eres tú?", "¿qué tienes delante?", "cuéntame algo",
                 "¿te gusta bailar el tango?", "¿cuánto es dos y dos?"]
    for p in preguntas:
        r.obediencia.frase("Pepito, " + p)
        r.esperar()
    comprobar(len(r.dicho) == 5 and len(falso.peticiones) == antes + 5,
              "5 preguntas seguidas, 5 respuestas")
    comprobar(all(o == {"o": "texto", "s": "Pensando..."} for o in r.ordenes),
              "conversando no se mueve nada")
    falso.modo = "error"
    r.obediencia.frase("Pepito, ¿sigues ahí?")
    r.esperar()
    comprobar(r.dicho[-1] in ("Ahora no se me ocurre nada.",
                              "No he podido pensarlo. Prueba otra vez."),
              "con error, frase de reserva")
    falso.modo, n = "lento", len(r.dicho)
    r.obediencia.frase("Pepito, piensa despacio")
    r.obediencia.frase("Para")
    time.sleep(1.8)
    r.esperar()
    comprobar(len(r.dicho) == n and {"o": "parar"} in r.ordenes,
              "'para' mientras piensa: obedece y calla")
    with tempfile.TemporaryDirectory() as d:
        lib = biblioteca(d)
        bien = segundos = 0
        for i, texto in enumerate(r.dicho):
            pcm = motor.pcm(texto)
            x = pasar(lib, pcm, 50, i)
            bien += igual(x, pcm) and not x["huecos"]
            segundos += pcm.size / 16000
        comprobar(bien == len(r.dicho), f"{bien}/{len(r.dicho)} respuestas "
                  f"llegan enteras a la placa ({segundos:.0f} s de voz)")


def vision():
    """Mientras piensa se suelta el chip; si luego no puede, reintenta."""
    os.environ.update(CEREBRO_OJOS="falsos", CEREBRO_CAMARA="falsa",
                      CEREBRO_OIDO="falso")
    from cerebro.__main__ import Cerebro
    c = Cerebro(None)
    pasos = []

    class Ojos:
        falla = False

        def soltar(self):
            pasos.append("suelta")

        def mirar(self, imagen):
            if self.falla:
                raise RuntimeError("ocupado")
            pasos.append("mira")
            return []

    c.ojos = Ojos()
    c.vista.encendida = True
    c.mandar = lambda orden, quien=None: None
    c.mirar(1.0)
    c.pensador.ocupado = True
    c.mirar(2.0)
    c.mirar(3.0)
    comprobar(pasos == ["mira", "suelta"], "pensando: suelta y no mira")
    c.pensador.ocupado, c.ojos.falla = False, True
    c.mirar(4.0)
    comprobar(c.ojos is not None, "chip aún ocupado: no se rinde")
    c.ojos.falla = False
    c.mirar(5.0)
    c.mirar(35.0)
    comprobar(pasos == ["mira", "suelta", "mira"], "vuelve a ver a los 30 s")


falso = Falso()
try:
    vision()
    modelo(falso)
    conversacion(falso)
finally:
    falso.cerrar()
sys.exit(1 if fallos else 0)
