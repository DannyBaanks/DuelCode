"""Capa de invariantes de DuelCode.

    fuente -> parser -> motor de eventos/cadena -> CHECKER -> ALLOW/DENY -> resolucion

La idea viene de la banlist, pero **la banlist oficial es solo referencia
tematica**. Estas son reglas de nuestro lenguaje, numeradas y propias; ninguna
pretende reproducir una regla real del juego ni convertirla en teorema.

Lo que esta capa ensena, y es su unico motivo de existir:

    una carta puede ser sintacticamente valida
    y aun asi ser ilegal en ESTE estado.

Es la distincion entre lo que el parser acepta y lo que la maquina permite.
En computacion es la diferencia entre semantica estatica y dinamica, y aqui se
descubre chocando contra ella, no leyendo una definicion.
"""

from __future__ import annotations

from duelcode import Duel, Estado, Familia, Violacion


#: Registro legible. La Escuela puede preguntar por el, no solo dispararlo.
INVARIANTES = {
    "INV-001": "Ninguna carta puede activarse mas veces de las que su estado "
               "permite (FORBIDDEN 0 / LIMITED 1 / SEMI_LIMITED 2 / UNLIMITED).",
    "INV-002": "Una carta no puede encadenarse dos veces en la misma cadena; "
               "puede rearmarse para eventos posteriores en la cola.",
    "INV-003": "Una cadena no puede superar 64 eslabones.",
    "INV-004": "Un efecto no puede apuntar a algo que no esta en el campo.",
    "INV-005": "Una carta FORBIDDEN nunca se activa, aunque el programa la escriba.",
    "INV-006": "No puede haber dos cartas de campo activas a la vez.",
}

#: Codigos de error. Cada uno nombra una forma distinta de estar mal.
CODIGOS = {
    "STATE_INVARIANT_VIOLATION": "el estado prohibe esta activacion",
    "CHAIN_VIOLATION": "la cadena viola una regla de composicion",
    "ILLEGAL_TARGET": "el objetivo no existe o no es valido",
    "ILLEGAL_EFFECT": "la carta o sus argumentos no son validos",
    "RESOLUTION_CONFLICT": "dos efectos persistentes se contradicen",
}


def comprobar_activacion(duel: Duel, nombre: str) -> None:
    """ALLOW / DENY antes de que la carta llegue a la cadena."""
    from cards import CATALOGO

    definicion = CATALOGO.get(nombre)
    if definicion is None:
        raise Violacion("ILLEGAL_EFFECT", f"carta desconocida: {nombre}")

    # INV-005 -- prohibida: se comprueba aparte para dar un mensaje propio
    if definicion.estado == Estado.FORBIDDEN:
        raise Violacion(
            "STATE_INVARIANT_VIOLATION",
            f"{nombre} esta FORBIDDEN: no puede activarse nunca",
            "INV-005")

    # INV-001 -- cardinalidad. UNLIMITED es ilimitado de verdad: su valor
    # numerico es solo un marcador de orden, no un tope (lo era, y un programa
    # con 100 activaciones fallaba). Se salta ESTA comprobacion, no la funcion:
    # saltar la funcion entera dejaba pasar INV-006 sin mirar.
    if definicion.estado != Estado.UNLIMITED:
        usadas = duel.activaciones.get(nombre, 0)
        limite = definicion.estado.value
        if usadas >= limite:
            raise Violacion(
                "STATE_INVARIANT_VIOLATION",
                f"{nombre} es {definicion.estado.name} (limite {limite}) "
                f"y ya se uso {usadas} vez/veces",
                "INV-001")

    # INV-006 -- una sola carta de campo
    if definicion.familia == Familia.FIELD:
        if any(c.familia == Familia.FIELD for c in duel.campo):
            raise Violacion(
                "RESOLUTION_CONFLICT",
                "ya hay una carta de campo activa; dos modos globales se "
                "contradicen",
                "INV-006")


def comprobar_objetivo(duel: Duel, etiqueta: str) -> None:
    """INV-004 -- el objetivo tiene que existir."""
    if etiqueta not in duel.monstruos:
        raise Violacion(
            "ILLEGAL_TARGET",
            f"{etiqueta} no esta en el campo",
            "INV-004")


def describir() -> str:
    lineas = ["INVARIANTES DE DUELCODE", ""]
    for k, v in INVARIANTES.items():
        lineas.append(f"  {k}  {v}")
    lineas += ["", "CODIGOS DE ERROR", ""]
    for k, v in CODIGOS.items():
        lineas.append(f"  {k:28s} {v}")
    return "\n".join(lineas)
