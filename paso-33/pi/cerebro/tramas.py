"""Tramas del protocolo (ver PROTOCOLO.md). Igual que tramas.h."""

CABECERA = b"\xa5\x5a"
TRAMA_MAX = 1024
SOBRA = 7


def crc16(datos):
    """CRC-16/CCITT-FALSE."""
    crc = 0xFFFF
    for byte in datos:
        crc ^= byte << 8
        for _ in range(8):
            crc = (crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def montar(tipo, datos=b""):
    if len(datos) > TRAMA_MAX:
        raise ValueError("datos demasiado largos")
    cuerpo = tipo.encode("ascii") + len(datos).to_bytes(2, "little") + datos
    return CABECERA + cuerpo + crc16(cuerpo).to_bytes(2, "little")


class Analizador:
    """Recibe trozos y devuelve tramas enteras como (tipo, datos)."""

    def __init__(self):
        self.bufer = bytearray()
        self.tiradas = 0      # bytes descartados
        self.avance = 0       # cambia cada vez que se vacía algo

    def _quitar(self, n):
        del self.bufer[:n]
        self.avance += 1

    def _procesar(self, salida):
        b = self.bufer
        while True:
            if (len(b) >= 1 and b[0] != CABECERA[0]) or (
                    len(b) >= 2 and b[1] != CABECERA[1]):
                self.tiradas += 1
                self._quitar(1)
                continue
            if len(b) < 5:
                return
            largo = b[3] | b[4] << 8
            if largo > TRAMA_MAX:
                self.tiradas += 1
                self._quitar(1)
                continue
            if len(b) < largo + SOBRA:
                return
            crc = b[5 + largo] | b[6 + largo] << 8
            if crc != crc16(b[2:5 + largo]):
                self.tiradas += 1
                self._quitar(1)
                continue
            salida.append((chr(b[2]), bytes(b[5:5 + largo])))
            self._quitar(largo + SOBRA)

    def meter(self, datos):
        salida = []
        for byte in datos:
            self.bufer.append(byte)
            self._procesar(salida)
        return salida

    def caducar(self):
        """Lo pendiente no llega: tira un byte y mira el resto."""
        salida = []
        if self.bufer:
            self.tiradas += 1
            self._quitar(1)
            self._procesar(salida)
        return salida
