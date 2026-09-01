"""Catalogo de cartas de DuelCode.

Los nombres son REFERENCIA TEMATICA. La semantica es nuestra y esta definida
por comportamiento, no por la carta oficial: `PotOfGreed` aqui lee entrada
porque necesitabamos una primitiva de lectura, no porque robe dos cartas.

Quince cartas activables cubren las seis familias activables. Hay una carta
FORBIDDEN adicional para demostrar el checker. Con eso alcanza para memoria,
condicion, secuencia, bucle, entrada y salida; anadir mas no anadiria poder
expresivo, solo vocabulario.
"""

from __future__ import annotations

from duelcode import Carta, Duel, Estado, Evento, Familia, Violacion


# ---------------------------------------------------------------------------
# efectos
# ---------------------------------------------------------------------------

def _ef_pot_of_greed(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Lee un valor de la entrada a un contador. Sin entrada, lee 0."""
    nombre = str(carta.args[0])
    valor = duel.entrada.pop(0) if duel.entrada else 0
    duel.contadores[nombre] = valor
    duel._log(f"    lee {valor} -> contador {nombre}")


def _ef_dark_hole(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Limpia el estado: todos los monstruos al cementerio."""
    for etiqueta in list(duel.monstruos):
        valor = duel.monstruos.pop(etiqueta)
        duel.cementerio.append(
            Carta(nombre=etiqueta, familia=Familia.MONSTER, args=[valor]))
        duel._log(f"    destruye {etiqueta}")
        duel.emitir(Evento("DESTROYED", etiqueta, carta.nombre))


def _ef_monster_reborn(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Restaura el ultimo monstruo del cementerio. Estado anterior recuperado."""
    for i in range(len(duel.cementerio) - 1, -1, -1):
        muerto = duel.cementerio[i]
        if muerto.familia == Familia.MONSTER:
            duel.cementerio.pop(i)
            duel.monstruos[muerto.nombre] = muerto.args[0]
            duel._log(f"    revive {muerto.nombre} = {muerto.args[0]}")
            duel.emitir(Evento("SUMMON", muerto.nombre, carta.nombre))
            return
    duel._log("    cementerio sin monstruos: no hace nada")


def _ef_polymerization(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Combina dos monstruos en uno. Composicion de estados."""
    a, b, destino = str(carta.args[0]), str(carta.args[1]), str(carta.args[2])
    if len({a, b, destino}) != 3:
        raise Violacion("ILLEGAL_TARGET",
                        "Polymerization requiere dos origenes y un destino distintos",
                        "INV-004")
    if a not in duel.monstruos or b not in duel.monstruos:
        raise Violacion("ILLEGAL_TARGET",
                        f"Polymerization necesita {a} y {b} en el campo",
                        "INV-004")
    valor = duel.monstruos.pop(a) + duel.monstruos.pop(b)
    duel.monstruos[destino] = valor
    duel._log(f"    fusiona {a}+{b} -> {destino} = {valor}")
    duel.emitir(Evento("SUMMON", destino, carta.nombre))


def _ef_mst(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Destruye una trampa puesta: elimina un manejador de eventos vivo."""
    objetivo = str(carta.args[0])
    for c in list(duel.campo):
        if c.nombre == objetivo:
            duel.campo.remove(c)
            duel.cementerio.append(c)
            duel._log(f"    destruye {objetivo}: deja de escuchar {c.escucha}")
            return
    duel._log(f"    {objetivo} no estaba en el campo")


def _ef_ascension(duel: Duel, carta: Carta, ev: Evento) -> None:
    """contador += 1."""
    nombre = str(carta.args[0])
    duel.contadores[nombre] = duel.contadores.get(nombre, 0) + 1
    duel._log(f"    {nombre} = {duel.contadores[nombre]}")


def _ef_descent(duel: Duel, carta: Carta, ev: Evento) -> None:
    """contador -= 1 si puede; emite COUNTER_DROP. Si ya era 0: COUNTER_EMPTY.

    Esta carta sola es la rama condicional del lenguaje: no decide nada, pero
    emite un evento distinto segun el estado, y son las trampas las que
    convierten esa diferencia en dos caminos.

    El segundo argumento es opcional y ETIQUETA el evento. Sin el, dos sitios
    del programa que decrementen el mismo contador emiten el mismo evento y sus
    ramas se pisan -- se descubrio construyendo la maquina de Minsky, donde
    varios estados decrementan el mismo registro. Con etiqueta, cada sitio tiene
    su propia rama.
    """
    nombre = str(carta.args[0])
    etiqueta = str(carta.args[1]) if len(carta.args) > 1 else nombre
    actual = duel.contadores.get(nombre, 0)
    if actual > 0:
        duel.contadores[nombre] = actual - 1
        duel._log(f"    {nombre} = {actual - 1}")
        duel.emitir(Evento("COUNTER_DROP", etiqueta, carta.nombre))
    else:
        duel.contadores[nombre] = 0
        duel._log(f"    {nombre} ya era 0")
        duel.emitir(Evento("COUNTER_EMPTY", etiqueta, carta.nombre))


def _ef_proclamation(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Emite una senal con nombre. Es lo mas cercano a un 'goto' que existe."""
    senal = str(carta.args[0])
    duel.emitir(Evento("SIGNAL", senal, carta.nombre))


def _ef_revelation(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Escribe un contador en la salida. El campo global puede silenciarla."""
    nombre = str(carta.args[0])
    valor = duel.contadores.get(nombre, 0)
    if duel.modo == "SILENT":
        duel._log(f"    salida suprimida por el campo (valor era {valor})")
        return
    duel.salida.append(valor)
    duel._log(f"    salida <- {valor}")


def _ef_mirror_force(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Reacciona a un ataque destruyendo al atacante."""
    atacante = ev.arg
    if atacante in duel.monstruos:
        valor = duel.monstruos.pop(atacante)
        duel.cementerio.append(
            Carta(nombre=atacante, familia=Familia.MONSTER, args=[valor]))
        duel._log(f"    destruye al atacante {atacante}")
        duel.emitir(Evento("DESTROYED", atacante, carta.nombre))


def _ef_handler(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Foresight / Vigilance: activan la carta que llevan dentro.

    Es el manejador generico. Foresight se gasta al dispararse; Vigilance se
    re-arma, y de ahi salen los bucles.
    """
    if not carta.hace:
        return
    nombre, args = carta.hace
    # crear valida el catalogo y la aridad aun para cartas activadas por DO.
    interna = crear(nombre, args)
    from invariants import comprobar_activacion
    comprobar_activacion(duel, interna.nombre)
    interna.uid = duel._nuevo_uid()
    duel.activaciones[interna.nombre] = duel.activaciones.get(interna.nombre, 0) + 1
    duel._log(f"    {carta.nombre} dispara {nombre} {' '.join(map(str, args))}".rstrip())
    ejecutar_efecto(duel, interna, ev)


def _ef_magical_citadel(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Declara un contador en cero. Permanece en el campo."""
    nombre = str(carta.args[0])
    duel.contadores.setdefault(nombre, 0)
    duel.campo.append(carta)
    duel._log(f"    declara contador {nombre} = {duel.contadores[nombre]}")


def _ef_arena(duel: Duel, carta: Carta, ev: Evento) -> None:
    """Cambia el modo global. Mismo efecto, campo distinto, resultado distinto."""
    modo = str(carta.args[0]).upper()
    duel.modo = modo
    duel.campo.append(carta)
    duel._log(f"    modo global -> {modo}")


# ---------------------------------------------------------------------------
# catalogo
# ---------------------------------------------------------------------------

class Definicion:
    def __init__(self, familia, estado, aridad, efecto, doc):
        self.familia = familia
        self.estado = estado
        self.aridad = aridad
        self.efecto = efecto
        self.doc = doc


CATALOGO: dict[str, Definicion] = {
    # --- SPELL: accion inmediata ---
    "PotOfGreed": Definicion(
        Familia.SPELL, Estado.LIMITED, 1, _ef_pot_of_greed,
        "lee un valor de la entrada a un contador"),
    "DarkHole": Definicion(
        Familia.SPELL, Estado.SEMI_LIMITED, 0, _ef_dark_hole,
        "limpia todos los monstruos del campo"),
    "MonsterReborn": Definicion(
        Familia.SPELL, Estado.LIMITED, 0, _ef_monster_reborn,
        "restaura el ultimo monstruo del cementerio"),
    "Polymerization": Definicion(
        Familia.SPELL, Estado.UNLIMITED, 3, _ef_polymerization,
        "fusiona dos monstruos sumando sus valores"),
    "MysticalSpaceTyphoon": Definicion(
        Familia.SPELL, Estado.UNLIMITED, 1, _ef_mst,
        "destruye una trampa puesta (quita un manejador)"),
    "Ascension": Definicion(
        Familia.SPELL, Estado.UNLIMITED, 1, _ef_ascension,
        "incrementa un contador"),
    "Descent": Definicion(
        Familia.SPELL, Estado.UNLIMITED, (1, 2), _ef_descent,
        "decrementa un contador; emite COUNTER_DROP o COUNTER_EMPTY "
        "(2.o argumento opcional: etiqueta del evento)"),
    "Proclamation": Definicion(
        Familia.SPELL, Estado.UNLIMITED, 1, _ef_proclamation,
        "emite una senal con nombre"),
    "Revelation": Definicion(
        Familia.SPELL, Estado.UNLIMITED, 1, _ef_revelation,
        "escribe un contador en la salida"),

    # --- TRAP: reaccion ---
    "MirrorForce": Definicion(
        Familia.TRAP, Estado.LIMITED, 0, _ef_mirror_force,
        "ante un ataque, destruye al atacante"),
    "Foresight": Definicion(
        Familia.TRAP, Estado.UNLIMITED, 0, _ef_handler,
        "manejador de un solo uso: ON evento DO carta"),
    "Vigilance": Definicion(
        Familia.CONTINUOUS_TRAP, Estado.UNLIMITED, 0, _ef_handler,
        "manejador persistente: se re-arma tras dispararse (bucles)"),
    "Interruption": Definicion(
        Familia.QUICK, Estado.UNLIMITED, 0, _ef_handler,
        "manejador prioritario: resuelve antes que cualquier trampa normal "
        "del mismo evento, sin importar el orden de puesta"),

    # --- persistentes / globales ---
    "MagicalCitadel": Definicion(
        Familia.CONTINUOUS_SPELL, Estado.UNLIMITED, 1, _ef_magical_citadel,
        "declara un contador en cero"),
    "Arena": Definicion(
        Familia.FIELD, Estado.UNLIMITED, 1, _ef_arena,
        "fija el modo global (NORMAL / SILENT)"),
}

#: Carta prohibida de ejemplo: existe en el catalogo para poder demostrar que
#: el checker la rechaza. No tiene efecto porque nunca llega a resolver.
CATALOGO["PotOfAvarice"] = Definicion(
    Familia.SPELL, Estado.FORBIDDEN, 0, lambda d, c, e: None,
    "prohibida: sirve para probar el checker de invariantes")


def ejecutar_efecto(duel: Duel, carta: Carta, evento: Evento) -> None:
    definicion = CATALOGO.get(carta.nombre)
    if definicion is None:
        raise Violacion("ILLEGAL_EFFECT", f"carta desconocida: {carta.nombre}")
    definicion.efecto(duel, carta, evento)


def crear(nombre: str, args=None, escucha: str = "", hace=None) -> Carta:
    definicion = CATALOGO.get(nombre)
    if definicion is None:
        raise Violacion("ILLEGAL_EFFECT", f"carta desconocida: {nombre}")
    args = list(args or [])
    # aridad es un entero exacto, o (minimo, maximo) para cartas con opcionales
    if isinstance(definicion.aridad, tuple):
        minimo, maximo = definicion.aridad
        esperado = f"entre {minimo} y {maximo}"
    else:
        minimo = maximo = definicion.aridad
        esperado = str(minimo)
    if not (minimo <= len(args) <= maximo):
        raise Violacion(
            "ILLEGAL_EFFECT",
            f"{nombre} espera {esperado} argumento(s), recibio {len(args)}")
    return Carta(nombre=nombre, familia=definicion.familia, args=args,
                 escucha=escucha, hace=hace)
