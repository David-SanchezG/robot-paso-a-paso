"""De lo que se ha oído a lo que hace el robot (paso 36).

La Pi solo pide: la ESP32 decide. Las frases que no son para él se tiran
sin guardarlas ni escribirlas en el registro.
"""
import os
import time

from .frases import frase, hora, lista
from .reglas import CHARLA, PARAR, interpretar

SINCRONIZADO = "/run/systemd/timesync/synchronized"
VEN_CM = 30
# Antes de estas hay que dejar de seguir
MUEVEN = ("ven", "casa", "baila", "saluda", "dormir")


def hora_actual(t):
    """La de la ESP32 (de internet) o la de la Pi si está en hora."""
    if t.get("hora"):
        return t["hora"]
    if os.path.exists(os.environ.get("CEREBRO_SINCRONIZADO", SINCRONIZADO)):
        return time.strftime("%H:%M")
    return None


class Obediencia:
    def __init__(self, cerebro):
        self.cerebro = cerebro

    @property
    def en_marcha(self):
        t = self.cerebro.telemetria or {}
        return t.get("mov") == "marcha" or self.cerebro.acompanante.activo

    def frase(self, texto, despierto=False):
        """Devuelve la orden cumplida, o None si se ha tirado."""
        t = self.cerebro.telemetria
        if t is None or self.cerebro.apagando:
            return None
        orden, resto = interpretar(texto, t.get("nombre", "Robot"),
                                   despierto, self.en_marcha)
        if orden is None:
            return None
        self.cerebro.autonomo.ha_oido(resto)
        if orden == CHARLA:                     # al modelo, que solo habla
            self.conversar(texto, t)
            return orden
        print("Orden:", orden)
        self.cerebro.pensador.olvidar()         # la orden manda
        if self.cerebro.autonomo.orden_dueno(orden):
            return orden
        self.cumplir(orden, t)
        return orden

    def datos(self, t):
        """Lo único cierto que se le cuenta al modelo."""
        grados, pc = t.get("temp"), t.get("pc")
        nombres = dict.fromkeys(x["nombre"] for x in self.cerebro.cosas)
        if not self.cerebro.vista.encendida:
            ves = "nada, la cámara está apagada"
        else:
            ves = ", ".join(nombres) or "nada que reconozcas"
        return {"hora": hora_actual(t) or "desconocida",
                "temperatura": "desconocida" if grados is None
                else f"{grados:.0f} grados",
                "bateria": f"{pc} por ciento" if t.get("bat") and pc is not None
                else "desconocida",
                "ves": ves}

    def conversar(self, texto, t):
        c = self.cerebro
        datos = self.datos(t)          # antes de parar nada
        c.acompanante.terminar("conversación")
        if c.pensador.preguntar(t.get("nombre", "Robot"), datos, texto):
            c.mandar({"o": "texto", "s": "Pensando..."})

    def mover(self, orden, al_hacerlo=None):
        """Lo que mueve no se anuncia (hablando no oiría "para"), pero si
        la ESP32 dice que no, se explica."""
        def respuesta(r):
            if not r.get("ok"):
                self.decir(frase("no_puedo", r.get("msg", "")))
            elif al_hacerlo:
                self.decir(frase(al_hacerlo))
        self.cerebro.mandar(orden, respuesta)

    def cumplir(self, orden, t):
        c = self.cerebro
        if orden in MUEVEN or orden in (PARAR, "seguir"):
            c.cartografo.parar("orden de voz")
        if orden in MUEVEN or orden == PARAR:
            c.acompanante.terminar("orden de voz")
        if orden == PARAR:
            c.mandar({"o": "parar"})      # sin hablar: que siga oyendo
        elif orden == "seguir":
            motivo = c.acompanante.pedir()
            if motivo:
                self.decir(frase("no_puedo", motivo))
        elif orden == "ven":
            self.mover({"o": "avanzar", "cm": VEN_CM})
        elif orden == "casa":
            self.mover({"o": "casa"})
        elif orden in ("baila", "saluda"):
            self.mover({"o": "gesto",
                        "v": "baile" if orden == "baila" else "saludo"}, orden)
        elif orden == "dormir":
            c.mandar({"o": "dormir"})
            self.decir(frase("dormir"))
        elif orden in ("mas_alto", "mas_bajo"):
            paso = 1 if orden == "mas_alto" else -1
            antes = t.get("vol", 5)
            n = min(10, max(1, antes + paso))   # de voz no se queda mudo
            c.mandar({"o": "volumen", "n": n})
            self.decir(frase("volumen", n) if n != antes else
                       frase("maximo" if paso > 0 else "minimo"))
        elif orden == "hora":
            hhmm = hora_actual(t)
            self.decir(hora(hhmm) if hhmm else frase("sin_hora"))
        elif orden == "temperatura":
            grados = t.get("temp")
            self.decir(frase("sin_temperatura") if grados is None
                       else frase("temperatura", round(grados)))
        elif orden == "nombre":
            self.decir(frase("nombre", t.get("nombre", "Robot")))
        elif orden == "que_ves":
            self.decir(self.lo_que_ve())

    def lo_que_ve(self):
        c = self.cerebro
        if not c.vista.encendida:
            return frase("a_oscuras")
        nombres = list(dict.fromkeys(x["nombre"] for x in c.cosas))
        return frase("veo", lista(nombres[:4])) if nombres else frase("nada")

    def decir(self, texto):
        self.cerebro.decir(texto)
