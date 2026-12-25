"""El analizador de la Pi contra vectores.txt."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from cerebro.tramas import Analizador, crc16, montar  # noqa: E402

fallos = total = 0
if crc16(b"123456789") != 0x29B1:
    print("  MAL crc de referencia")
    fallos += 1
with open(os.path.join(AQUI, "vectores.txt")) as f:
    for linea in f.read().splitlines():
        nombre, trozos, esperado = linea.split(";")
        a, salida = Analizador(), []
        for t in trozos.split("|"):
            salida += a.caducar() if t == "!" else a.meter(bytes.fromhex(t))
        total += 1
        texto = ",".join(f"{t}:{d.hex()}" for t, d in salida)
        if texto != esperado:
            print("  MAL", nombre)
            fallos += 1
        for t, d in salida:
            if Analizador().meter(montar(t, d)) != [(t, d)]:
                print("  MAL", nombre, "montar")
                fallos += 1
print(f"Python: {total} vectores, {fallos} fallos")
sys.exit(1 if fallos or not total else 0)
