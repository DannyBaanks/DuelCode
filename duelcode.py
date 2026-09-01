"""DuelCode -- maquina dirigida por eventos con resolucion en cadena.

QUE HACE DISTINTO A ESTO DE POKECODE
------------------------------------
PokeCode es una maquina de acumulador: hay un PC, las instrucciones se
ejecutan en orden y el salto mueve el PC. DuelCode NO tiene PC.

Aqui un programa es un conjunto de cartas. Una accion emite un EVENTO; las
trampas puestas boca abajo que escuchan ese evento se ENCADENAN; y la cadena
resuelve al reves (LIFO): lo ultimo que se encadena resuelve primero.

    ACTIVATE A
        -> evento ACTIVATE:A
        -> trampa B escuchaba: se encadena
        -> trampa C escuchaba a B: se encadena
        -> resolucion: C, luego B, luego A

De ahi salen las tres cosas que hacen falta para computar, y ninguna es un
salto:

    condicion   una trampa se dispara solo si su evento ocurre
    secuencia   el orden de encadenado decide el orden de resolucion
    bucle       una trampa continua sigue en el campo y vuelve a dispararse

El bucle no se programa: EMERGE de un ciclo de eventos. Ese es el puente
pedagogico que buscamos -- primero "es una cadena", despues "es un sistema
dirigido por eventos", y solo al final "es un bucle".

TRAZA
-----
Todo paso queda en `duel.traza`. No es depuracion: La Escuela necesita
comportamiento observable, y una afirmacion sobre lo que hizo el programa
tiene que poder comprobarse contra el registro en vez de narrarse.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional


class Familia(Enum):
    """Familias de carta. La semantica la define el comportamiento, no el nombre."""
    MONSTER = "MONSTER"                    # valor con nombre en el campo
    SPELL = "SPELL"                        # accion inmediata
    TRAP = "TRAP"                          # reaccion a evento, una sola vez
    CONTINUOUS_TRAP = "CONTINUOUS_TRAP"    # reaccion persistente -> bucle
    CONTINUOUS_SPELL = "CONTINUOUS_SPELL"  # modificador persistente
    FIELD = "FIELD"                        # estado global
    QUICK = "QUICK"                        # respuesta prioritaria: resuelve antes


class Estado(Enum):
    """Cardinalidad permitida. Inspirado en la banlist; reglas propias.

    La banlist oficial es referencia tematica. Estos son limites de NUESTRO
    lenguaje y no pretenden reproducir ninguna regla real del juego.
    """
    FORBIDDEN = 0      # nunca puede activarse
    LIMITED = 1        # una copia por programa
    SEMI_LIMITED = 2   # dos copias
    UNLIMITED = 99     # libre


class Violacion(Exception):
    """Programa sintacticamente valido pero ilegal en este estado.

    Esta distincion es el corazon didactico de DuelCode: que el parser acepte
    una linea no significa que la maquina pueda ejecutarla aqui y ahora.
    """

    def __init__(self, codigo: str, mensaje: str, invariante: str = ""):
        self.codigo = codigo
        self.invariante = invariante
        etiqueta = f"[{codigo}]"
        if invariante:
            etiqueta += f" {invariante}"
        super().__init__(f"{etiqueta}: {mensaje}")


@dataclass(frozen=True)
class Evento:
    """Algo que ocurrio. Las trampas escuchan por `clave`."""
    tipo: str
    arg: str = ""
    origen: str = ""

    @property
    def clave(self) -> str:
        return f"{self.tipo}:{self.arg}" if self.arg else self.tipo

    def __str__(self) -> str:
        return self.clave


@dataclass
class Carta:
    """Una carta concreta puesta en juego (no la definicion del catalogo)."""
    nombre: str
    familia: Familia
    args: list = field(default_factory=list)
    boca_abajo: bool = False
    escucha: str = ""              # clave de evento que dispara la trampa
    hace: Optional[tuple] = None   # (nombre_carta, args) que activa al dispararse
    uid: int = 0

    def __str__(self) -> str:
        return self.nombre


@dataclass
class Eslabon:
    """Un eslabon de la cadena: carta pendiente de resolver."""
    carta: Carta
    evento: Evento
    profundidad: int


class Duel:
    """Estado de la maquina.

    El estado minimo que hace falta para computar, y nada mas:

        monstruos   celdas con nombre y valor
        contadores  memoria no acotada (enteros de Python)
        campo       cartas boca arriba y trampas boca abajo = handlers vivos
        cementerio  historia; permite restaurar estado anterior
        cadena      pila LIFO de resoluciones pendientes
        pendientes  cola de eventos por procesar
    """

    MAX_PROFUNDIDAD = 64      # INV-003
    MAX_PASOS = 100_000       # corta bucles infinitos sin fingir que terminaron

    def __init__(self, entrada: Optional[list] = None, max_pasos: int = MAX_PASOS):
        self.monstruos: dict[str, int] = {}
        self.contadores: dict[str, int] = {}
        self.campo: list[Carta] = []
        self.cementerio: list[Carta] = []
        self.desterradas: list[Carta] = []
        self.cadena: list[Eslabon] = []
        self.pendientes: deque = deque()
        self.entrada: list = list(entrada or [])
        self.salida: list = []
        self.traza: list[str] = []
        self.modo: str = "NORMAL"
        self.activaciones: dict[str, int] = {}   # cuantas veces se uso cada carta
        self.pasos = 0
        if max_pasos < 0:
            raise ValueError("max_pasos no puede ser negativo")
        self.max_pasos = min(max_pasos, self.MAX_PASOS)
        self.terminado_por_limite = False
        self._uid = 0

    # ------------------------------------------------------------------
    # traza
    # ------------------------------------------------------------------

    def _log(self, texto: str) -> None:
        self.traza.append(texto)

    def _nuevo_uid(self) -> int:
        self._uid += 1
        return self._uid

    # ------------------------------------------------------------------
    # eventos y cadena
    # ------------------------------------------------------------------

    def emitir(self, evento: Evento) -> None:
        """Encola un evento. No se procesa dentro de la cadena actual.

        Un evento emitido durante una resolucion espera a que la cadena
        termine. Sin esa regla, una trampa que responde a su propio efecto
        recursaria hasta agotar la pila; asi el ciclo se convierte en
        iteracion y sigue siendo observable paso a paso.
        """
        self.pendientes.append(evento)
        self._log(f"  emite {evento}")

    def _trampas_que_escuchan(self, evento: Evento) -> list[Carta]:
        """Casan la clave exacta (`ATTACK:dragon`) o el tipo suelto (`ATTACK`).

        Escuchar el tipo suelto es escuchar "cualquier ataque"; con argumento,
        "el ataque de ese monstruo". Sin los dos niveles habria que registrar un
        manejador por cada valor posible.
        """
        return [c for c in self.campo
                if c.boca_abajo and c.escucha
                and c.escucha in (evento.clave, evento.tipo)]

    def _construir_cadena(self, evento: Evento, semilla: Optional[Eslabon]) -> None:
        """Encadena las trampas que responden al evento.

        Se encadenan en el orden en que fueron puestas, asi que la puesta mas
        tarde queda mas arriba de la pila y resuelve ANTES. Es la regla real
        del juego y aqui es el unico mecanismo de ordenacion que existe.
        """
        if semilla is not None:
            self.cadena.append(semilla)

        pendiente_evento = [evento]
        while pendiente_evento:
            ev = pendiente_evento.pop(0)
            candidatas = self._trampas_que_escuchan(ev)
            # las QUICK se encadenan al final -> quedan arriba de la pila ->
            # resuelven PRIMERO. Es prioridad, y es lo unico que puede saltarse
            # el orden de puesta.
            candidatas.sort(key=lambda c: c.familia == Familia.QUICK)
            for trampa in candidatas:
                if any(e.carta.uid == trampa.uid for e in self.cadena):
                    continue                      # INV-002: una carta aparece una vez por cadena
                profundidad = len(self.cadena)
                if profundidad >= self.MAX_PROFUNDIDAD:
                    raise Violacion(
                        "CHAIN_VIOLATION",
                        f"la cadena supero {self.MAX_PROFUNDIDAD} eslabones",
                        "INV-003")
                trampa.boca_abajo = False
                self.cadena.append(Eslabon(trampa, ev, profundidad))
                self._log(f"  encadena {trampa.nombre} (eslabon {profundidad + 1})"
                          f" ante {ev}")

    def _resolver_cadena(self) -> None:
        """Resuelve la cadena al reves. Ultimo encadenado, primero en resolver."""
        from cards import ejecutar_efecto

        while self.cadena:
            eslabon = self.cadena.pop()
            if self.pasos >= self.max_pasos:
                self.terminado_por_limite = True
                self.cadena.clear()
                self._log(f"  LIMITE de {self.max_pasos} pasos alcanzado")
                return
            self.pasos += 1
            self._log(f"resuelve {eslabon.carta.nombre}")
            ejecutar_efecto(self, eslabon.carta, eslabon.evento)
            self._despues_de_resolver(eslabon.carta)

    def _despues_de_resolver(self, carta: Carta) -> None:
        """Una trampa normal se va al cementerio; una continua se queda armada."""
        if carta.familia == Familia.TRAP:
            if carta in self.campo:
                self.campo.remove(carta)
            self.cementerio.append(carta)
            self._log(f"  {carta.nombre} al cementerio")
        elif carta.familia in (Familia.CONTINUOUS_TRAP, Familia.QUICK):
            carta.boca_abajo = True               # se re-arma: esto es el bucle
            self._log(f"  {carta.nombre} sigue en el campo (re-armada)")
        elif carta.familia == Familia.SPELL:
            self.cementerio.append(carta)

    def procesar(self) -> None:
        """Vacia la cola de eventos, construyendo y resolviendo una cadena cada vez."""
        while self.pendientes:
            if self.pasos >= self.max_pasos:
                self.terminado_por_limite = True
                return
            evento = self.pendientes.popleft()
            self._log(f"evento {evento}")
            self._construir_cadena(evento, semilla=None)
            if self.cadena:
                self._resolver_cadena()

    # ------------------------------------------------------------------
    # acciones del programa
    # ------------------------------------------------------------------

    def summon(self, etiqueta: str, valor: int) -> None:
        self.monstruos[etiqueta] = valor
        self._log(f"SUMMON {etiqueta} = {valor}")
        self.emitir(Evento("SUMMON", etiqueta, etiqueta))
        self.procesar()

    def set_carta(self, carta: Carta) -> None:
        from invariants import comprobar_activacion
        if carta.familia not in (Familia.TRAP, Familia.CONTINUOUS_TRAP, Familia.QUICK):
            raise Violacion(
                "ILLEGAL_EFFECT",
                f"SET solo admite trampas; {carta.nombre} es {carta.familia.value}")
        comprobar_activacion(self, carta.nombre)
        carta.boca_abajo = True
        carta.uid = self._nuevo_uid()
        self.campo.append(carta)
        self.activaciones[carta.nombre] = self.activaciones.get(carta.nombre, 0) + 1
        self._log(f"SET {carta.nombre} escuchando {carta.escucha or '(nada)'}")

    def activar(self, carta: Carta) -> None:
        from invariants import comprobar_activacion
        comprobar_activacion(self, carta.nombre)
        carta.uid = self._nuevo_uid()
        self.activaciones[carta.nombre] = self.activaciones.get(carta.nombre, 0) + 1
        self._log(f"ACTIVATE {carta.nombre} {' '.join(map(str, carta.args))}".rstrip())

        evento = Evento("ACTIVATE", carta.nombre, carta.nombre)
        semilla = Eslabon(carta, evento, 0)
        self._construir_cadena(evento, semilla=semilla)
        self._resolver_cadena()
        self.procesar()

    def atacar(self, atacante: str, objetivo: str) -> None:
        from invariants import comprobar_objetivo
        comprobar_objetivo(self, atacante)
        comprobar_objetivo(self, objetivo)
        self._log(f"ATTACK {atacante} -> {objetivo}")
        self.emitir(Evento("ATTACK", atacante, atacante))
        self.procesar()
        # el ataque solo aplica si el atacante sigue vivo tras la cadena
        if atacante in self.monstruos and objetivo in self.monstruos:
            if self.monstruos[atacante] > self.monstruos[objetivo]:
                del self.monstruos[objetivo]
                self._log(f"  {objetivo} destruido por {atacante}")

    # ------------------------------------------------------------------

    def resumen(self) -> dict:
        return {
            "monstruos": dict(self.monstruos),
            "contadores": dict(self.contadores),
            "campo": [c.nombre for c in self.campo],
            "cementerio": [c.nombre for c in self.cementerio],
            "salida": list(self.salida),
            "pasos": self.pasos,
            "modo": self.modo,
            "cortado_por_limite": self.terminado_por_limite,
        }
