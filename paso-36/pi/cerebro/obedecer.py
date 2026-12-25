"""De lo que se ha oído a lo que hace el robot (paso 36).

La Pi solo pide: la ESP32 decide. Las frases que no son para él se tiran
sin guardarlas ni escribirlas en el registro.
"""
import os
import time

from .narrador import sin_tildes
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
        if orden is None or orden == CHARLA:    # sin modelo hasta el paso 38
            return None
        print("Orden:", orden)
        self.cumplir(orden, t)
        return orden

    def cumplir(self, orden, t):
        c = self.cerebro
        if orden in MUEVEN or orden == PARAR:
            c.acompanante.terminar("orden de voz")
        if orden == PARAR:
            c.mandar({"o": "parar"})
        elif orden == "seguir":
            motivo = c.acompanante.pedir()
            if motivo:
                self.decir(motivo)
        elif orden == "ven":
            c.mandar({"o": "avanzar", "cm": VEN_CM})
        elif orden == "casa":
            c.mandar({"o": "casa"})
        elif orden in ("baila", "saluda"):
            c.mandar({"o": "gesto",
                      "v": "baile" if orden == "baila" else "saludo"})
        elif orden == "dormir":
            c.mandar({"o": "dormir"})
        elif orden in ("mas_alto", "mas_bajo"):
            paso = 1 if orden == "mas_alto" else -1
            n = min(10, max(0, t.get("vol", 5) + paso))
            c.mandar({"o": "volumen", "n": n})
            self.decir(f"Volumen {n}")
        elif orden == "hora":
            hora = hora_actual(t)
            self.decir(f"Son las {hora}" if hora else "No se la hora")
        elif orden == "temperatura":
            grados = t.get("temp")
            self.decir("Sin sensor" if grados is None
                       else f"Hace {grados:.0f} grados")
        elif orden == "nombre":
            self.decir(f"Soy {t.get('nombre', 'Robot')}")
        elif orden == "que_ves":
            self.decir(self.lo_que_ve())

    def lo_que_ve(self):
        c = self.cerebro
        if not c.vista.encendida:
            return "Camara apagada"
        nombres = dict.fromkeys(x["nombre"] for x in c.cosas)
        return "Veo: " + ", ".join(nombres) if nombres else "No veo nada"

    def decir(self, texto):
        """Sin voz hasta el paso 37: a la pantalla (20 letras)."""
        self.cerebro.mandar({"o": "texto", "s": sin_tildes(texto)[:20]})
