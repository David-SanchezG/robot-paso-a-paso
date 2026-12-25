"""Empezar y terminar de seguir. La ESP32 manda: si dice que no, se acabó."""
from .seguir import INCLINA, Seguidor

MAXIMO_S = 300        # cinco minutos
PLAZO_S = 3.0         # para encender la cámara y que la ESP32 acepte


class Acompanante:
    def __init__(self, cerebro):
        self.cerebro = cerebro
        self.fase = None          # None, "camara", "placa" o "sigue"
        self.seguidor = None
        self.desde = 0.0
        self.camara_antes = False
        self.ahora = 0.0

    @property
    def activo(self):
        return self.fase == "sigue"

    def pedir(self):
        """Devuelve por qué no, o None si se pone a ello."""
        c = self.cerebro
        if self.fase:
            return None
        if c.ojos is None:
            return "No puedo reconocer personas"
        if c.apagando or c.telemetria is None or "sigue" not in c.telemetria:
            return "La ESP32 no está lista"
        self.camara_antes = c.vista.pedida
        c.vista.pedir(True)
        self.fase, self.desde = "camara", None

    def terminar(self, porque):
        if not self.fase:
            return None
        print("Dejo de seguir:", porque)
        fase, self.fase, self.seguidor = self.fase, None, None
        if fase != "camara":
            self.cerebro.mandar({"o": "seguir", "v": False})
        if not self.camara_antes:          # la cámara, como estaba
            self.cerebro.vista.pedir(False)
        return None

    def atender(self, ahora):
        if not self.fase:
            return
        c = self.cerebro
        if self.desde is None:
            self.desde = ahora
        acepta = c.telemetria.get("sigue") is True
        if not c.vista.pedida:
            self.terminar("cámara apagada")
        elif self.fase == "camara":
            if c.vista.encendida:
                c.mandar({"o": "seguir", "v": True})
                self.fase, self.desde = "placa", ahora
        elif self.fase == "placa":
            if acepta:
                self.fase, self.desde = "sigue", ahora
                self.seguidor = Seguidor(ahora)
                print("Siguiendo")
            elif ahora - self.desde > PLAZO_S:
                self.terminar("la ESP32 no puede ahora")
        elif not acepta:
            self.terminar("la han parado en el robot")
        elif ahora - self.desde >= MAXIMO_S:
            self.terminar("cinco minutos")

    def ver(self, ahora, cosas):
        """Con cada mirada: una orden de cabeza y otra de marcha."""
        t = self.cerebro.telemetria
        if ahora - self.cerebro.telemetria_en > 0.5:
            return                 # sin noticias: la ESP32 se para sola
        orden = self.seguidor.paso(ahora, cosas, t)
        if orden is None:
            return self.terminar("no encuentro a nadie")
        v, w, giro = orden
        self.cerebro.mandar({"o": "cabeza", "giro": giro, "inclina": INCLINA})
        self.cerebro.mandar({"o": "marcha", "v": v, "w": w, "sigue": True})
