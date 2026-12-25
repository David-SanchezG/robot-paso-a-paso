"""Una ESP32 de mentira detrás de un pseudoterminal.

Imita lo justo: telemetría 10 veces por segundo, respuestas y parada tras
500 ms sin latido ni orden. No es el programa real de la placa.
"""
import json
import os
import select
import threading
import time
import tty

from cerebro.tramas import Analizador, montar

PARADA_S = 0.5


class EspSimulada:
    def __init__(self):
        self.amo, self.esclavo = os.openpty()
        tty.setraw(self.esclavo)
        self.puerto = os.ttyname(self.esclavo)
        self.latidos = []          # momentos de llegada
        self.ordenes = []
        self.info = 0
        self.camara = False        # el punto rojo de la pantalla
        self.escucha = False
        self.despierto = False
        self.piden_audio = False   # "oye" del último latido
        self.audio = []            # trozos pendientes de mandar
        self.extras = {"nombre": "Robot", "hora": "12:45", "temp": 21.6,
                       "vol": 5}
        self.eco = True            # False: como una placa del paso 32
        self.codigo = 4821
        self.sigue = False
        self.cabeza = 0.0
        self.dist = 2000           # lo que ven los tres sensores, en mm
        self.apagar = False
        self.latido = {}           # datos del último latido
        self.confirmado = False
        self.moviendo = False
        self.ultima = 0.0
        self.parada_en = None
        self.basura = b""          # se envía una vez, para estropear
        self._fin = threading.Event()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def _enviar(self, tipo, mensaje):
        os.write(self.amo, montar(tipo, json.dumps(mensaje).encode()))

    def _bucle(self):
        analizador = Analizador()
        siguiente = time.monotonic()
        while not self._fin.is_set():
            listos, _, _ = select.select([self.amo], [], [], 0.01)
            ahora = time.monotonic()
            if listos:
                for tipo, datos in analizador.meter(os.read(self.amo, 4096)):
                    if tipo == "L":
                        self.latidos.append(ahora)
                        self.latido = json.loads(datos)
                        self.confirmado |= self.latido["apagando"]
                        self.ultima = ahora
                        self.camara = self.latido.get("camara", False)
                        self.piden_audio = self.latido.get("oye", False)
                    elif tipo == "C":
                        self._orden(json.loads(datos), ahora)
            if self.moviendo and ahora - self.ultima >= PARADA_S:
                self.moviendo = False
                self.parada_en = ahora
            if self.audio and self.escucha and self.piden_audio:
                os.write(self.amo, montar("A", self.audio.pop(0)))
            if ahora >= siguiente:
                siguiente += 0.1
                if self.basura:
                    os.write(self.amo, self.basura)
                    self.basura = b""
                self._enviar("T", {
                    "bat": 7.4, "pc": 40, "estado": "Listo",
                    "mov": "marcha" if self.moviendo else "quieto",
                    "info": self.info, "apagar": self.apagar,
                    **self._extras()})

    def _extras(self):
        if not self.eco:
            return {}
        return {**self.extras, "escucha": self.escucha,
                "despierto": self.despierto,
                "codigo": self.codigo, "camara": self.camara,
                "sigue": self.sigue, "cabeza": self.cabeza,
                "dist": {"izq": self.dist, "der": self.dist, "bajo": 2000}}

    def _orden(self, o, ahora):
        self.ordenes.append(o)
        self.ultima = ahora
        fallo = ""
        if o["o"] == "escucha":
            self.escucha = o["v"]
        elif o["o"] == "volumen":
            self.extras["vol"] = o["n"]
        elif o["o"] in ("casa", "gesto", "dormir"):
            pass
        elif o["o"] == "avanzar":
            self.moviendo = True
        elif o["o"] == "parar":
            self.moviendo = self.sigue = False
        elif o["o"] == "seguir":
            self.sigue = o["v"]
        elif o["o"] == "marcha":
            if o.get("sigue") and not self.sigue:
                fallo = "Ya no estoy siguiendo"
            else:
                self.moviendo = bool(o["v"] or o["w"])
        elif o["o"] == "cabeza":
            self.cabeza = o["giro"]
        elif o["o"] not in ("texto", "cara"):
            fallo = "Orden desconocida"
        self._enviar("R", {"id": o["id"], "ok": not fallo, "msg": fallo})

    def cerrar(self):
        self._fin.set()
        self._hilo.join()
        os.close(self.amo)
        os.close(self.esclavo)
