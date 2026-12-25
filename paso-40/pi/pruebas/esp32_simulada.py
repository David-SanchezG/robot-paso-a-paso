"""Una ESP32 de mentira detrás de un pseudoterminal.

Imita lo justo: telemetría 10 veces por segundo, respuestas y parada tras
500 ms sin latido ni orden. No es el programa real de la placa.
"""
import json
import os
import select
import struct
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
        self.voz = bytearray()     # la última frase recibida
        self.voz_fin = None
        self.frases_oidas = 0
        self.eco = True            # False: como una placa del paso 32
        self.codigo = 4821
        self.sigue = False
        self.guia = False
        self.rumbo = 0.0
        self.odo = [0.0, 0.0]
        self.cabeza = 0.0
        self.solo = False
        self.rechazadas = []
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
                    elif tipo == "S":
                        self._voz(datos, ahora)
                    elif tipo == "C":
                        self._orden(json.loads(datos), ahora)
            if self.moviendo and ahora - self.ultima >= PARADA_S:
                self.moviendo = False
                self.parada_en = ahora
            if self.voz_fin and ahora >= self.voz_fin[1]:
                turno, _, muestras = self.voz_fin
                os.write(self.amo, montar("P", struct.pack("<BBI", turno, 1,
                                                           muestras)))
                self.voz_fin = None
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

    def _voz(self, datos, ahora):
        """Gasta la voz al momento; avisa del fin cuando tocaría."""
        turno, banderas = datos[0], datos[1]
        if banderas & 2:
            self.voz.clear()
        self.voz += datos[2:]
        muestras = len(self.voz) // 2
        os.write(self.amo, montar("P", struct.pack("<BBI", turno, 0,
                                                   muestras)))
        if banderas & 1:
            self.frases_oidas += 1
            self.voz_fin = (turno, ahora + 0.2, muestras)

    def _extras(self):
        if not self.eco:
            return {}
        return {**self.extras, "escucha": self.escucha,
                "despierto": self.despierto,
                "codigo": self.codigo, "camara": self.camara,
                "sigue": self.sigue, "cabeza": self.cabeza,
                "solo": self.solo, "alguien": True, "lux": 200,
                "base": False, "caricias": 0, "cogido": 0,
                "guia": self.guia, "odo": self.odo, "rumbo": self.rumbo,
                "suelo": {"ok": True, "falta": 0},
                "dist": {"izq": self.dist, "der": self.dist, "bajo": 2000}}

    def _orden(self, o, ahora):
        self.ordenes.append(o)
        self.ultima = ahora
        fallo = ""
        if o.get("auto") and not self.solo:
            self.rechazadas.append(o)
            fallo = "Decide solo está apagado"
        elif o["o"] == "solo":
            self.solo = o["v"]
        elif o["o"] == "escucha":
            self.escucha = o["v"]
        elif o["o"] == "volumen":
            self.extras["vol"] = o["n"]
        elif o["o"] in ("casa", "gesto", "dormir"):
            pass
        elif o["o"] == "avanzar":
            self.moviendo = True
        elif o["o"] == "parar":
            self.moviendo = self.sigue = self.guia = False
        elif o["o"] == "explorar":
            self.guia = o["v"]
            self.moviendo = self.moviendo and self.guia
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
