"""Cuándo se enciende la cámara. Regla: primero el punto rojo, luego ver.

La cámara solo se enciende si la ESP32 confirma en su telemetría que ya
enseña el punto, y se apaga si deja de confirmarlo.
"""
FRESCA_S = 1.0        # telemetría reciente
ECO_S = 2.0           # plazo para que la ESP32 confirme


class Vista:
    def __init__(self, cerebro, camara):
        self.cerebro = cerebro
        self.camara = camara
        self.pedida = False       # lo que se quiere
        self.indicador = False    # lo que se le dice a la ESP32
        self.encendida = False    # la cámara de verdad
        self._desde = 0.0
        self._vista_ok = 0.0

    def pedir(self, encender):
        """Se puede llamar desde la página: solo anota el deseo."""
        self.pedida = encender

    def _negar(self, motivo):
        print("No enciendo la cámara:", motivo)
        self.pedida = False
        self._apagar_punto()

    def _apagar_punto(self):
        if self.indicador:
            self.indicador = False
            self.cerebro.latir()

    def parar(self):
        self.pedida = False
        if self.encendida:
            try:
                self.camara.apagar()
            except Exception as e:
                print("Al apagar la cámara:", e)
                return                  # el punto se queda encendido
            self.encendida = False
            print("Cámara apagada")
        self._apagar_punto()

    def atender(self, ahora):
        t = self.cerebro.telemetria
        fresca = t is not None and ahora - self.cerebro.telemetria_en < FRESCA_S
        confirmada = fresca and t.get("camara") is True
        if self.encendida:
            if confirmada:
                self._vista_ok = ahora
            if (not self.pedida or self.cerebro.apagando
                    or ahora - self._vista_ok > ECO_S):
                self.parar()
        elif not self.pedida or self.cerebro.apagando:
            self.pedida = False
            self._apagar_punto()
        elif not self.indicador:
            if not fresca or "camara" not in t:
                self._negar("la ESP32 no puede enseñar el punto rojo")
                return
            self.indicador = True
            self._desde = ahora
            self.cerebro.latir()
        elif confirmada:
            try:
                self.camara.encender()
            except Exception as e:     # sin cámara o mal conectada
                self._negar(str(e))
                return
            self.encendida = True
            self._vista_ok = ahora
            print("Cámara encendida")
        elif ahora - self._desde > ECO_S:
            self._negar("la ESP32 no confirma el punto rojo")
