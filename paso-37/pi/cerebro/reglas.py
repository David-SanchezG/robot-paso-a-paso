"""Órdenes en español por reglas, sin modelo de lenguaje.

Sin nada de audio ni de puertos: entra texto, sale qué hacer. Así se
prueba en cualquier ordenador (pruebas/prueba_reglas.py).

- "Para" vale sin decir el nombre, y ante la duda se para.
- Todo lo demás exige el nombre al principio (o haber dicho antes "Hi ESP").
- Lo que mueve el robot tiene que ser la frase entera: ante la duda, quieto.
"""
import re
import unicodedata

PARAR = "parar"
CHARLA = "charla"      # con nombre y sin orden conocida (paso 38)

PALABRAS_PARAR = {"para", "parate", "parad", "detente", "quieto", "quieta",
                  "stop"}
RELLENO_ANTES = {"oye", "eh", "venga", "vale", "no", "ya", "por", "favor"}
COLETILLAS = r"( (por favor|porfa|ya|ahora|anda|venga|gracias))*"


def normalizar(texto):
    """Minúsculas, sin tildes ni signos."""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", t))


def distancia(a, b):
    """Letras que hay que cambiar, poner o quitar (Levenshtein)."""
    fila = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        antes, fila[0] = fila[0], i
        for j, y in enumerate(b, 1):
            antes, fila[j] = fila[j], min(fila[j] + 1, fila[j - 1] + 1,
                                          antes + (x != y))
    return fila[-1]


def margen(nombre):
    """Fallos que se perdonan: con un nombre corto, casi ninguno."""
    n = len(nombre)
    return 0 if n <= 3 else 1 if n <= 6 else 2


def quitar_nombre(frase, nombre):
    """Si la frase (normalizada) empieza por el nombre, devuelve el resto;
    si no, None. Whisper a veces parte o junta el nombre."""
    nombre = normalizar(nombre).replace(" ", "")
    palabras = frase.split()
    if not nombre:
        return None
    mejor = None
    for k in (1, 2, 3):
        if k > len(palabras):
            break
        d = distancia("".join(palabras[:k]), nombre)
        if d <= margen(nombre) and (mejor is None or d < mejor[0]):
            mejor = (d, k)
    return None if mejor is None else " ".join(palabras[mejor[1]:])


def es_parar(frase, con_nombre, en_marcha):
    """¿Pide que pare? Quieto, solo cuenta al principio, al final o en una
    frase corta; si se está moviendo, cualquier "para" vale."""
    # "ven para acá" o "vete para casa" no son un alto
    frase = re.sub(r"\b(ven|vente|vete|ve|vuelve) para (aca|aqui|alla|casa)\b",
                   r"\1 a \2", frase)
    p = frase.split()
    if re.search(r"\bno (te muevas|sigas|me sigas|vengas|bailes)\b", frase):
        return con_nombre or en_marcha
    if frase == "alto":
        return True
    if not PALABRAS_PARAR & set(p):
        return False
    if en_marcha or len(p) <= 4 or "para para" in frase:
        return True
    while p and p[0] in RELLENO_ANTES:
        p = p[1:]
    # "¿Para qué sirve…?" es una pregunta, no un alto
    if p[:1] == ["para"] and p[1:2] in (["que"], ["quien"]):
        return False
    return bool(p) and (p[0] in PALABRAS_PARAR or p[-1] in PALABRAS_PARAR)


# Orden -> expresiones. Las de la primera tabla mueven o cambian algo:
# tienen que ser la frase entera. El orden de la tabla importa
ENTERAS = [
    ("seguir", r"sigueme|sigue me|ven conmigo|acompaname"),
    ("casa", r"(vete|ve|vuelve|regresa|vente) (a|para) "
             r"(casa|la base|tu base|cargar)|a casa"),
    ("dormir", r"duermete|duerme|vete a dormir|a dormir"),
    ("ven", r"(ven|vente)( (aqui|aca|a mi|hacia mi|(a|para) (aqui|aca)))?"
            r"|acercate( a mi| un poco)?"),
    ("baila", r"baila( un poco| para mi)?|ponte a bailar"),
    ("saluda", r"saluda(me)?( a [a-z]+( [a-z]+)?)?|di hola"),
    ("mas_alto", r"(habla )?(un poco )?mas (alto|fuerte)|sube (el volumen|la voz)"),
    ("mas_bajo", r"(habla )?(un poco )?mas (bajo|flojo|bajito)|baja "
                 r"(el volumen|la voz)"),
]
# Estas solo informan: basta con que aparezcan en una frase corta
SUELTAS = [
    ("hora", r"\bque hora (es|tienes)\b|\b(dime|sabes) (la|que) hora\b"),
    ("que_ves", r"\bque (ves|estas viendo)\b|\bdime lo que ves\b"),
    ("temperatura", r"\bque temperatura (hace|hay|tenemos)\b|"
                    r"\bcuantos grados (hace|hay|tenemos)\b"),
    ("nombre", r"\bcomo te llamas\b|\bcual es tu nombre\b"),
]
PALABRAS_DE_MAS = 4       # lo que puede sobrar en una frase de las sueltas


def orden_de(resto):
    for orden, patron in ENTERAS:
        if re.fullmatch(f"(?:{patron}){COLETILLAS}", resto):
            return orden
    for orden, patron in SUELTAS:
        m = re.search(patron, resto)
        if m and len(resto.split()) - len(m.group().split()) <= PALABRAS_DE_MAS:
            return orden
    return None


def interpretar(texto, nombre, despierto=False, en_marcha=False):
    """Devuelve (orden, frase). orden es None si la frase no es para él:
    quien llama la tira sin guardarla."""
    frase = normalizar(texto)
    resto = quitar_nombre(frase, nombre)
    con_nombre = resto is not None or despierto
    if resto is None:
        resto = frase
    resto = re.sub(r"^(por favor|oye) ", "", resto)
    if es_parar(resto, con_nombre, en_marcha):
        return PARAR, resto
    if not con_nombre or not resto:
        return None, ""
    return orden_de(resto) or CHARLA, resto
