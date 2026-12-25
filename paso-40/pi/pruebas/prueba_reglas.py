"""Las reglas contra frases escritas. Sin micrófono ni modelos."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from cerebro.reglas import interpretar  # noqa: E402

fallos = total = 0
with open(os.path.join(AQUI, "frases.txt"), encoding="utf-8") as f:
    for linea in f:
        if not linea.strip() or linea.startswith("#"):
            continue
        campos = [c.strip() for c in linea.split(";")]
        frase, esperado, marcha = campos[0], campos[1], len(campos) > 2
        orden = interpretar(frase, "Robot", en_marcha=marcha)[0] or "nada"
        total += 1
        vale = (("charla", "nada") if esperado == "charla_o_nada"
                else (esperado,))
        if orden not in vale:
            print(f"  MAL {frase!r}: {orden}, se esperaba {esperado}")
            fallos += 1

# Después de "Hi ESP" no hace falta el nombre
for frase, esperado in (("Ven", "ven"), ("¿Qué hora es?", "hora")):
    total += 1
    if interpretar(frase, "Robot", despierto=True)[0] != esperado:
        print("  MAL despierto:", frase)
        fallos += 1
# Nombres de tres letras o menos: ni un fallo
for frase, nombre, esperado in (("Leo, baila", "Leo", "baila"),
                                ("Leo baila", "Teo", None),
                                ("Señor Pepe, ven", "Señor Pepe", "ven")):
    total += 1
    if interpretar(frase, nombre)[0] != esperado:
        print("  MAL nombre:", frase, nombre)
        fallos += 1
print(f"Reglas: {total} frases, {fallos} fallos")
sys.exit(1 if fallos else 0)
