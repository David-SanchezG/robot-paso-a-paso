"""Genera vectores.txt. El CRC sale de binascii (otra implementación).

Formato: nombre;trozos;tramas esperadas
  trozos: hexadecimal separado por |, y ! significa "ha caducado"
  tramas: TIPO:hexadecimal separadas por comas
"""
import binascii
import os


def trama(tipo, datos=b""):
    c = tipo.encode() + len(datos).to_bytes(2, "little") + datos
    return b"\xa5\x5a" + c + binascii.crc_hqx(c, 0xFFFF).to_bytes(2, "little")


def malo(t):
    return t[:-1] + bytes([t[-1] ^ 0x01])


latido = trama("L")
orden = trama("C", b'{"id":1,"o":"parar"}')
otra = trama("T", b'{"bat":7.4}')
larga = trama("A", bytes(range(256)) * 4)          # 1024, el máximo
con_cabecera = trama("A", b"\x00\xa5\x5a\x4c\x00\x00")
enorme = b"\xa5\x5aC\xff\xff"                      # longitud imposible
falsa = b"\xa5\x5aC\x00\x03"                       # dice 768 y no llegan

V = [
    ("latido", [latido], [latido]),
    ("orden", [orden], [orden]),
    ("maxima", [larga], [larga]),
    ("partida", [orden[:1], orden[1:2], orden[2:4], orden[4:9], orden[9:]],
     [orden]),
    ("byte_a_byte", [bytes([b]) for b in otra], [otra]),
    ("dos_seguidas", [latido + orden], [latido, orden]),
    ("basura_en_medio", [latido + b"\x00\xff\xa5\x11\x5a" + orden],
     [latido, orden]),
    ("basura_con_a5", [b"\xa5\xa5\xa5" + latido], [latido]),
    ("crc_malo", [malo(orden) + otra], [otra]),
    ("crc_malo_solo", [malo(latido)], []),
    ("longitud_imposible", [enorme + latido], [latido]),
    ("cabecera_en_datos", [con_cabecera], [con_cabecera]),
    ("cortada_y_caducada", [falsa + latido + orden, "!"], [latido, orden]),
    ("cortada_sin_caducar", [falsa + latido], []),
]

with open(os.path.join(os.path.dirname(__file__), "vectores.txt"), "w") as f:
    for nombre, trozos, esperadas in V:
        izq = "|".join(x if x == "!" else x.hex() for x in trozos)
        der = ",".join(f"{chr(t[2])}:{t[5:-2].hex()}" for t in esperadas)
        f.write(f"{nombre};{izq};{der}\n")
