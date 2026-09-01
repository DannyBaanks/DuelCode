"""TESTURINGS -- investigacion de universalidad de DuelCode.

QUE SE AFIRMA Y QUE NO
----------------------
Lo que este archivo demuestra: DuelCode puede expresar CUALQUIER programa de
maquina de contadores, porque aqui hay un traductor mecanico que lo hace. No es
un ejemplo hecho a mano; es una funcion total sobre programas de contadores.

Lo que NO demuestra: que DuelCode sea universal "sin mas". Las maquinas de
contadores con dos registros son Turing-completas bajo una codificacion de la
entrada (Minsky, 1967); con tres o mas la construccion es directa. Nuestra
afirmacion hereda exactamente esas condiciones, ni una mas.

    OBSERVACION   el traductor produce DuelCode ejecutable
    RESULTADO     los programas traducidos calculan lo esperado
    CONCLUSION    DuelCode >= maquina de contadores
    LIMITE        la universalidad se hereda del resultado clasico,
                  con su codificacion; no se prueba aqui de cero

LA TRADUCCION
-------------
Cada estado del programa es una senal. Cada instruccion, una o dos trampas
continuas que escuchan esa senal.

    INC(r, j)          Vigilance ON SIGNAL:i DO Proclamation j   (puesta 1.a)
                       Vigilance ON SIGNAL:i DO Ascension r      (puesta 2.a)

    JZDEC(r, j, k)     Vigilance ON SIGNAL:i DO Descent r <tag>
                       Vigilance ON COUNTER_DROP:<tag>  DO Proclamation j
                       Vigilance ON COUNTER_EMPTY:<tag> DO Proclamation k

El orden de puesta importa y es el unico mecanismo de ordenacion del lenguaje:
la trampa puesta despues se encadena despues y por tanto RESUELVE ANTES. Por eso
en INC el incremento se pone en segundo lugar -- tiene que ocurrir antes de que
la senal mande el control al estado siguiente.

La etiqueta <tag> de JZDEC existe porque el evento de decremento es global: sin
ella, dos estados que decrementen el mismo registro compartirian rama. Se
descubrio al construir la primera multiplicacion, no al disenar.
"""

from __future__ import annotations

from duelcode import Duel
from parser import ejecutar


def INC(registro: str, siguiente: str):
    return ("INC", registro, siguiente)


def JZDEC(registro: str, si_no_cero: str, si_cero: str):
    return ("JZDEC", registro, si_no_cero, si_cero)


HALT = ("HALT",)


def compilar(programa: dict, registros: dict, inicio: str,
             mostrar: list | None = None) -> str:
    """Traduce una maquina de contadores a fuente DuelCode.

    programa   {estado: instruccion}
    registros  {nombre: valor inicial}
    inicio     estado inicial
    mostrar    registros a volcar a la salida al parar
    """
    lineas: list[str] = ["# generado por testurings.compilar()"]

    for nombre, valor in registros.items():
        lineas.append(f"ACTIVATE MagicalCitadel {nombre}")
        for _ in range(valor):
            lineas.append(f"ACTIVATE Ascension {nombre}")

    for estado, instruccion in programa.items():
        lineas.append(f"# --- {estado}: {instruccion[0]} ---")
        clase = instruccion[0]

        if clase == "INC":
            _, registro, siguiente = instruccion
            # el salto se pone PRIMERO para que resuelva DESPUES del incremento
            lineas.append(
                f"SET Vigilance ON SIGNAL:{estado} DO Proclamation {siguiente}")
            lineas.append(
                f"SET Vigilance ON SIGNAL:{estado} DO Ascension {registro}")

        elif clase == "JZDEC":
            _, registro, si_no_cero, si_cero = instruccion
            etiqueta = f"t_{estado}"
            lineas.append(
                f"SET Vigilance ON SIGNAL:{estado} DO Descent {registro} {etiqueta}")
            lineas.append(
                f"SET Vigilance ON COUNTER_DROP:{etiqueta} "
                f"DO Proclamation {si_no_cero}")
            lineas.append(
                f"SET Vigilance ON COUNTER_EMPTY:{etiqueta} "
                f"DO Proclamation {si_cero}")

        elif clase == "HALT":
            for registro in (mostrar or []):
                lineas.append(
                    f"SET Vigilance ON SIGNAL:{estado} DO Revelation {registro}")

        else:
            raise ValueError(f"instruccion desconocida: {clase}")

    lineas.append(f"ACTIVATE Proclamation {inicio}")
    return "\n".join(lineas)


def correr(programa, registros, inicio, mostrar=None, max_pasos=Duel.MAX_PASOS):
    fuente = compilar(programa, registros, inicio, mostrar)
    return ejecutar(fuente, max_pasos=max_pasos)


# ---------------------------------------------------------------------------
# programas de referencia
# ---------------------------------------------------------------------------

def suma(a: int, b: int):
    """a + b -- mueve b sobre a."""
    return correr(
        {
            "S1": JZDEC("b", "S2", "S3"),
            "S2": INC("a", "S1"),
            "S3": HALT,
        },
        {"a": a, "b": b}, "S1", mostrar=["a"])


def multiplica(a: int, b: int):
    """a * b -- suma 'a' veces el registro b sobre el acumulador.

    Necesita un tercer registro para restaurar b en cada vuelta: decrementar es
    destructivo y sin copia se perderia el multiplicando.
    """
    return correr(
        {
            "S1": JZDEC("a", "S2", "S6"),     # por cada unidad de a...
            "S2": JZDEC("b", "S3", "S4"),     # ...vuelca b en acc y en tmp
            "S3": INC("acc", "S2b"),
            "S2b": INC("tmp", "S2"),
            "S4": JZDEC("tmp", "S5", "S1"),   # restaura b desde tmp
            "S5": INC("b", "S4"),
            "S6": HALT,
        },
        {"a": a, "b": b, "acc": 0, "tmp": 0}, "S1", mostrar=["acc"])


if __name__ == "__main__":
    print(__doc__)
    print("=" * 60)
    for x, y in ((2, 3), (7, 5), (0, 4)):
        d = suma(x, y)
        print(f"  suma({x},{y})       -> {d.salida}  ({d.pasos} pasos)")
    for x, y in ((3, 4), (6, 7), (0, 9)):
        d = multiplica(x, y)
        print(f"  multiplica({x},{y}) -> {d.salida}  ({d.pasos} pasos)")
