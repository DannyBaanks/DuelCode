"""Parser de DuelCode.

Cuatro verbos, los mismos que el juego:

    SUMMON <etiqueta> <valor>            pone un monstruo (celda con nombre)
    ACTIVATE <Carta> [args...]           efecto inmediato
    SET <Carta> [ON <EVENTO>] [DO <Carta> [args...]]
                                         pone una trampa = registra manejador
    ATTACK <atacante> <objetivo>         emite el evento ATTACK

Un evento se escribe TIPO o TIPO:arg, por ejemplo `SIGNAL:inicio`,
`COUNTER_EMPTY:a`, `ATTACK:dragon`.

El parser acepta lineas bien formadas. Que la maquina las PERMITA es otra
capa distinta -- ver invariants.py.
"""

from __future__ import annotations

from cards import crear
from duelcode import Duel, Violacion


def _partir_do(tokens: list[str]) -> tuple[list[str], tuple | None]:
    """Separa la parte previa a DO de la carta interna que el manejador activa."""
    if "DO" not in tokens:
        return tokens, None
    i = tokens.index("DO")
    cabeza, cola = tokens[:i], tokens[i + 1:]
    if not cola:
        raise Violacion("ILLEGAL_EFFECT", "DO sin carta detras")
    return cabeza, (cola[0], cola[1:])


def ejecutar_linea(duel: Duel, linea: str) -> None:
    tokens = linea.split()
    if not tokens:
        return
    verbo = tokens[0].upper()

    if verbo == "SUMMON":
        if len(tokens) != 3:
            raise Violacion("ILLEGAL_EFFECT", "SUMMON <etiqueta> <valor>")
        duel.summon(tokens[1], int(tokens[2]))

    elif verbo == "ACTIVATE":
        if len(tokens) < 2:
            raise Violacion("ILLEGAL_EFFECT", "ACTIVATE <Carta> [args]")
        duel.activar(crear(tokens[1], tokens[2:]))

    elif verbo == "SET":
        resto, hace = _partir_do(tokens[1:])
        if not resto:
            raise Violacion("ILLEGAL_EFFECT", "SET <Carta> [ON <EVENTO>] [DO ...]")
        nombre = resto[0]
        escucha = ""
        args = resto[1:]
        if "ON" in args:
            i = args.index("ON")
            if i + 1 >= len(args):
                raise Violacion("ILLEGAL_EFFECT", "ON sin evento detras")
            escucha = args[i + 1]
            args = args[:i] + args[i + 2:]
        if hace is not None:
            # Rechaza cartas desconocidas y aridades incorrectas antes de mutar el campo.
            crear(hace[0], hace[1])
        duel.set_carta(crear(nombre, args, escucha=escucha, hace=hace))

    elif verbo == "ATTACK":
        if len(tokens) != 3:
            raise Violacion("ILLEGAL_EFFECT", "ATTACK <atacante> <objetivo>")
        duel.atacar(tokens[1], tokens[2])

    else:
        raise Violacion("ILLEGAL_EFFECT", f"verbo desconocido: {tokens[0]}")


def ejecutar(fuente: str, entrada=None, max_pasos: int = Duel.MAX_PASOS) -> Duel:
    """Corre un programa completo. Devuelve el Duel para poder inspeccionarlo."""
    duel = Duel(entrada=entrada, max_pasos=max_pasos)
    for bruto in fuente.splitlines():
        linea = bruto.split("#")[0].strip()
        if linea:
            ejecutar_linea(duel, linea)
    duel.procesar()
    return duel


if __name__ == "__main__":
    import sys
    from pathlib import Path

    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    texto = Path(sys.argv[1]).read_text(encoding="utf-8")
    entrada = [int(x) for x in sys.argv[2:]]
    try:
        d = ejecutar(texto, entrada=entrada)
    except Violacion as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    print("\n".join(d.traza))
    print("\n--- estado final ---")
    for clave, valor in d.resumen().items():
        print(f"  {clave}: {valor}")
