"""Tests de DuelCode.

Orden deliberado: primero las piezas (cartas, eventos, cadena), despues el
comportamiento (bucles, ramas), despues los programas completos y la
traduccion. Un fallo en las primeras clases explica los fallos de las ultimas.
"""

from __future__ import annotations

import sys
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from cards import CATALOGO, crear                     # noqa: E402
from duelcode import Duel, Estado, Familia, Violacion  # noqa: E402
from invariants import INVARIANTES                     # noqa: E402
from parser import ejecutar, ejecutar_linea            # noqa: E402
import testurings                                      # noqa: E402


def correr(fuente, entrada=None, max_pasos=5000):
    return ejecutar(fuente, entrada=entrada, max_pasos=max_pasos)


# ---------------------------------------------------------------------------
# cartas y efectos individuales
# ---------------------------------------------------------------------------

class TestCartas(unittest.TestCase):

    def test_summon_pone_valor_en_el_campo(self):
        d = correr("SUMMON dragon 3000")
        self.assertEqual(d.monstruos, {"dragon": 3000})

    def test_ascension_incrementa(self):
        d = correr("ACTIVATE Ascension a\nACTIVATE Ascension a")
        self.assertEqual(d.contadores["a"], 2)

    def test_descent_no_baja_de_cero(self):
        d = correr("ACTIVATE Descent a")
        self.assertEqual(d.contadores["a"], 0)

    def test_dark_hole_limpia_el_campo(self):
        d = correr("SUMMON a 100\nSUMMON b 200\nACTIVATE DarkHole")
        self.assertEqual(d.monstruos, {})
        self.assertEqual(len(d.cementerio), 3)      # dos monstruos + la carta

    def test_monster_reborn_restaura_estado_previo(self):
        d = correr("SUMMON a 100\nACTIVATE DarkHole\nACTIVATE MonsterReborn")
        self.assertEqual(d.monstruos, {"a": 100})

    def test_polymerization_compone_dos_estados(self):
        d = correr("SUMMON a 100\nSUMMON b 250\n"
                   "ACTIVATE Polymerization a b fusion")
        self.assertEqual(d.monstruos, {"fusion": 350})

    def test_mst_desregistra_un_manejador(self):
        d = correr("SUMMON dragon 3000\nSUMMON mago 1500\n"
                   "SET MirrorForce ON ATTACK\n"
                   "ACTIVATE MysticalSpaceTyphoon MirrorForce\n"
                   "ATTACK dragon mago")
        # sin la trampa, el ataque si aplica
        self.assertNotIn("mago", d.monstruos)
        self.assertIn("dragon", d.monstruos)

    def test_catalogo_cubre_las_familias_activables(self):
        """Seis familias en el catalogo; MONSTER no se activa, se invoca."""
        familias = {d.familia for d in CATALOGO.values()}
        self.assertEqual(familias, {
            Familia.SPELL, Familia.TRAP, Familia.CONTINUOUS_TRAP,
            Familia.CONTINUOUS_SPELL, Familia.FIELD, Familia.QUICK})
        self.assertNotIn(Familia.MONSTER, familias)

    def test_los_monstruos_existen_como_familia_en_ejecucion(self):
        d = correr("SUMMON a 100\nACTIVATE DarkHole")
        self.assertIn(Familia.MONSTER, {c.familia for c in d.cementerio})


# ---------------------------------------------------------------------------
# eventos, cadena y resolucion
# ---------------------------------------------------------------------------

class TestCadena(unittest.TestCase):

    def test_trampa_reacciona_a_evento(self):
        d = correr("SUMMON dragon 3000\nSUMMON mago 1500\n"
                   "SET MirrorForce ON ATTACK\nATTACK dragon mago")
        self.assertNotIn("dragon", d.monstruos)     # murio el atacante
        self.assertIn("mago", d.monstruos)          # el objetivo sobrevivio

    def test_la_cadena_resuelve_al_reves(self):
        """La ultima trampa encadenada resuelve primero. Es LIFO, no FIFO."""
        d = correr(
            "SET Vigilance ON SIGNAL:x DO Ascension primero\n"
            "SET Vigilance ON SIGNAL:x DO Descent primero\n"
            "ACTIVATE Proclamation x")
        # puesta 2.a (Descent) resuelve 1.a sobre 0 -> queda 0; luego Ascension -> 1
        self.assertEqual(d.contadores["primero"], 1)
        despachos = [l.split("dispara ")[1].split()[0]
                     for l in d.traza if "dispara" in l]
        self.assertEqual(despachos, ["Descent", "Ascension"])

    def test_quick_resuelve_antes_aunque_se_ponga_primero(self):
        """La prioridad es lo unico que se salta el orden de puesta."""
        d = correr(
            "SET Interruption ON SIGNAL:x DO Ascension quick\n"
            "SET Vigilance ON SIGNAL:x DO Ascension normal\n"
            "ACTIVATE Proclamation x")
        # entre los dos manejadores del mismo evento, la QUICK resuelve antes
        manejadores = [l for l in d.traza
                       if l in ("resuelve Interruption", "resuelve Vigilance")]
        self.assertEqual(manejadores, ["resuelve Interruption", "resuelve Vigilance"])
        self.assertEqual(d.contadores, {"quick": 1, "normal": 1})

    def test_escucha_por_tipo_capta_cualquier_argumento(self):
        d = correr("SUMMON a 10\nSUMMON b 20\n"
                   "SET Vigilance ON SUMMON DO Ascension vistos\n"
                   "SUMMON c 30")
        self.assertEqual(d.contadores["vistos"], 1)   # solo el posterior al SET

    def test_escucha_por_clave_exacta_discrimina(self):
        d = correr("SET Vigilance ON SUMMON:elegido DO Ascension visto\n"
                   "SUMMON otro 1\nSUMMON elegido 2")
        self.assertEqual(d.contadores["visto"], 1)

    def test_trap_se_gasta_y_continuous_trap_persiste(self):
        una = correr("SET Foresight ON SIGNAL:x DO Ascension n\n"
                     "ACTIVATE Proclamation x\nACTIVATE Proclamation x")
        self.assertEqual(una.contadores["n"], 1)     # se gasto

        persistente = correr("SET Vigilance ON SIGNAL:x DO Ascension n\n"
                             "ACTIVATE Proclamation x\nACTIVATE Proclamation x")
        self.assertEqual(persistente.contadores["n"], 2)


# ---------------------------------------------------------------------------
# comportamiento: condicion, bucle, contexto
# ---------------------------------------------------------------------------

class TestComportamiento(unittest.TestCase):

    def test_descent_ramifica_segun_estado(self):
        """Mismo efecto, contador distinto, evento distinto: eso es la rama."""
        vacio = correr("SET Vigilance ON COUNTER_EMPTY:a DO Ascension rama_cero\n"
                       "SET Vigilance ON COUNTER_DROP:a DO Ascension rama_no_cero\n"
                       "ACTIVATE Descent a")
        self.assertEqual(vacio.contadores.get("rama_cero"), 1)
        self.assertIsNone(vacio.contadores.get("rama_no_cero"))

        lleno = correr("ACTIVATE Ascension a\n"
                       "SET Vigilance ON COUNTER_EMPTY:a DO Ascension rama_cero\n"
                       "SET Vigilance ON COUNTER_DROP:a DO Ascension rama_no_cero\n"
                       "ACTIVATE Descent a")
        self.assertEqual(lleno.contadores.get("rama_no_cero"), 1)
        self.assertIsNone(lleno.contadores.get("rama_cero"))

    def test_bucle_emerge_sin_instruccion_de_salto(self):
        d = correr(
            "ACTIVATE Ascension a\nACTIVATE Ascension a\nACTIVATE Ascension a\n"
            "SET Vigilance ON SIGNAL:loop DO Descent a\n"
            "SET Vigilance ON COUNTER_DROP:a DO Proclamation loop\n"
            "SET Vigilance ON COUNTER_DROP:a DO Revelation a\n"
            "ACTIVATE Proclamation loop")
        self.assertEqual(d.salida, [2, 1, 0])
        self.assertFalse(d.terminado_por_limite)     # paro solo, por condicion

    def test_el_campo_cambia_el_resultado_del_mismo_efecto(self):
        normal = correr("ACTIVATE Ascension a\nACTIVATE Revelation a")
        self.assertEqual(normal.salida, [1])

        silencioso = correr("ACTIVATE Arena SILENT\n"
                            "ACTIVATE Ascension a\nACTIVATE Revelation a")
        self.assertEqual(silencioso.salida, [])
        self.assertEqual(silencioso.contadores["a"], 1)   # el estado si cambio

    def test_bucle_infinito_se_corta_y_lo_declara(self):
        d = correr("SET Vigilance ON SIGNAL:x DO Proclamation x\n"
                   "ACTIVATE Proclamation x", max_pasos=200)
        self.assertTrue(d.terminado_por_limite)


# ---------------------------------------------------------------------------
# entrada / salida y memoria
# ---------------------------------------------------------------------------

class TestMemoriaES(unittest.TestCase):

    def test_pot_of_greed_lee_entrada(self):
        d = correr("ACTIVATE PotOfGreed x", entrada=[42])
        self.assertEqual(d.contadores["x"], 42)

    def test_sin_entrada_lee_cero_no_falla(self):
        d = correr("ACTIVATE PotOfGreed x")
        self.assertEqual(d.contadores["x"], 0)

    def test_cementerio_conserva_historia(self):
        d = correr("SUMMON a 100\nACTIVATE DarkHole")
        nombres = [c.nombre for c in d.cementerio]
        self.assertIn("a", nombres)

    def test_contadores_no_estan_acotados(self):
        d = correr("ACTIVATE MagicalCitadel g\n" +
                   "ACTIVATE Ascension g\n" * 300)
        self.assertEqual(d.contadores["g"], 300)     # sin 8 bits ni desbordes


# ---------------------------------------------------------------------------
# invariantes: sintaxis valida != programa valido
# ---------------------------------------------------------------------------

class TestInvariantes(unittest.TestCase):

    def test_INV001_cardinalidad_limited(self):
        with self.assertRaises(Violacion) as ctx:
            correr("ACTIVATE MonsterReborn\nACTIVATE MonsterReborn")
        self.assertEqual(ctx.exception.codigo, "STATE_INVARIANT_VIOLATION")
        self.assertEqual(ctx.exception.invariante, "INV-001")

    def test_INV001_semi_limited_permite_dos(self):
        d = correr("ACTIVATE DarkHole\nACTIVATE DarkHole")
        self.assertEqual(d.activaciones["DarkHole"], 2)
        with self.assertRaises(Violacion):
            correr("ACTIVATE DarkHole\nACTIVATE DarkHole\nACTIVATE DarkHole")

    def test_INV005_forbidden_nunca_se_activa(self):
        with self.assertRaises(Violacion) as ctx:
            correr("ACTIVATE PotOfAvarice")
        self.assertEqual(ctx.exception.invariante, "INV-005")

    def test_INV004_objetivo_inexistente(self):
        with self.assertRaises(Violacion) as ctx:
            correr("SUMMON a 10\nATTACK fantasma a")
        self.assertEqual(ctx.exception.codigo, "ILLEGAL_TARGET")

    def test_attack_requires_an_existing_target(self):
        with self.assertRaises(Violacion) as ctx:
            correr("SUMMON a 10\nATTACK a fantasma")
        self.assertEqual(ctx.exception.codigo, "ILLEGAL_TARGET")

    def test_polymerization_rejects_aliases_before_mutation(self):
        for args in (("a", "a", "fusion"), ("a", "b", "a")):
            with self.subTest(args=args):
                d = Duel()
                d.summon("a", 100)
                d.summon("b", 250)
                with self.assertRaises(Violacion) as ctx:
                    d.activar(crear("Polymerization", args))
                self.assertEqual(ctx.exception.codigo, "ILLEGAL_TARGET")
                self.assertEqual(d.monstruos, {"a": 100, "b": 250})

    def test_INV006_dos_campos_en_conflicto(self):
        with self.assertRaises(Violacion) as ctx:
            correr("ACTIVATE Arena SILENT\nACTIVATE Arena NORMAL")
        self.assertEqual(ctx.exception.codigo, "RESOLUTION_CONFLICT")

    def test_do_honors_cardinality(self):
        with self.assertRaises(Violacion) as ctx:
            correr("SET Vigilance ON SIGNAL:x DO MonsterReborn\n"
                   "ACTIVATE Proclamation x\nACTIVATE Proclamation x")
        self.assertEqual(ctx.exception.codigo, "STATE_INVARIANT_VIOLATION")
        self.assertEqual(ctx.exception.invariante, "INV-001")

    def test_do_rejects_forbidden_cards(self):
        with self.assertRaises(Violacion) as ctx:
            correr("SET Foresight ON SIGNAL:x DO PotOfAvarice\n"
                   "ACTIVATE Proclamation x")
        self.assertEqual(ctx.exception.codigo, "STATE_INVARIANT_VIOLATION")
        self.assertEqual(ctx.exception.invariante, "INV-005")

    def test_do_honors_field_invariant_before_mutation(self):
        with self.assertRaises(Violacion) as ctx:
            correr("SET Vigilance ON SIGNAL:x DO Arena NORMAL\n"
                   "ACTIVATE Arena SILENT\nACTIVATE Proclamation x")
        self.assertEqual(ctx.exception.codigo, "RESOLUTION_CONFLICT")
        self.assertEqual(ctx.exception.invariante, "INV-006")

    def test_set_rejects_non_traps_without_mutating_state(self):
        d = Duel()
        with self.assertRaises(Violacion) as ctx:
            d.set_carta(crear("Ascension", ["a"]))
        self.assertEqual(ctx.exception.codigo, "ILLEGAL_EFFECT")
        self.assertEqual(d.campo, [])
        self.assertEqual(d.activaciones, {})

    def test_max_pasos_is_capped_at_the_documented_limit(self):
        d = Duel(max_pasos=Duel.MAX_PASOS + 1)
        self.assertEqual(d.max_pasos, Duel.MAX_PASOS)
        limitado = correr("SET Vigilance ON SIGNAL:x DO Proclamation x\n"
                          "ACTIVATE Proclamation x", max_pasos=5)
        self.assertTrue(limitado.terminado_por_limite)
        self.assertLessEqual(limitado.pasos, limitado.max_pasos)

    def test_INV003_cadena_demasiado_profunda(self):
        fuente = "\n".join(
            f"SET Vigilance ON SIGNAL:x DO Ascension c{i}" for i in range(70))
        with self.assertRaises(Violacion) as ctx:
            correr(fuente + "\nACTIVATE Proclamation x")
        self.assertEqual(ctx.exception.codigo, "CHAIN_VIOLATION")

    def test_sintaxis_valida_pero_ilegal_en_ESTE_estado(self):
        """La misma linea pasa o falla segun el estado. Ese es el punto."""
        linea = "ACTIVATE Polymerization a b fusion"
        ok = correr(f"SUMMON a 1\nSUMMON b 2\n{linea}")
        self.assertIn("fusion", ok.monstruos)
        with self.assertRaises(Violacion) as ctx:
            correr(linea)                            # misma linea, campo vacio
        self.assertEqual(ctx.exception.codigo, "ILLEGAL_TARGET")

    def test_cada_invariante_documentada_tiene_texto(self):
        for clave, texto in INVARIANTES.items():
            self.assertTrue(texto.strip(), clave)


# ---------------------------------------------------------------------------
# errores de forma
# ---------------------------------------------------------------------------

class TestErrores(unittest.TestCase):

    def test_carta_desconocida(self):
        with self.assertRaises(Violacion) as ctx:
            correr("ACTIVATE CartaQueNoExiste")
        self.assertEqual(ctx.exception.codigo, "ILLEGAL_EFFECT")

    def test_aridad_incorrecta(self):
        with self.assertRaises(Violacion):
            correr("ACTIVATE Polymerization a b")

    def test_do_malformado_se_rechaza_antes_de_set(self):
        for linea in ("SET Vigilance ON SIGNAL:x DO CartaQueNoExiste",
                      "SET Vigilance ON SIGNAL:x DO Polymerization a b"):
            with self.subTest(linea=linea):
                d = Duel()
                with self.assertRaises(Violacion) as ctx:
                    ejecutar_linea(d, linea)
                self.assertEqual(ctx.exception.codigo, "ILLEGAL_EFFECT")
                self.assertEqual(d.campo, [])

    def test_cli_muestra_el_error_de_dominio_sin_traceback(self):
        resultado = subprocess.run(
            [sys.executable, str(RAIZ / "parser.py"), str(RAIZ / "examples" / "ilegal.duel")],
            capture_output=True, text=True, check=False)
        self.assertEqual(resultado.returncode, 1)
        self.assertIn("[ILLEGAL_TARGET] INV-004", resultado.stderr)
        self.assertNotIn("Traceback", resultado.stderr)

    def test_verbo_desconocido(self):
        with self.assertRaises(Violacion):
            correr("INVOCAR algo")

    def test_comentarios_y_lineas_vacias(self):
        d = correr("# comentario\n\nACTIVATE Ascension a  # al final\n")
        self.assertEqual(d.contadores["a"], 1)


# ---------------------------------------------------------------------------
# programas completos y traduccion
# ---------------------------------------------------------------------------

class TestTraduccion(unittest.TestCase):

    def test_suma(self):
        for a, b in ((2, 3), (7, 5), (0, 4), (9, 0)):
            with self.subTest(a=a, b=b):
                d = testurings.suma(a, b)
                self.assertEqual(d.salida, [a + b])
                self.assertFalse(d.terminado_por_limite)

    def test_multiplicacion(self):
        for a, b in ((3, 4), (6, 7), (0, 9), (5, 1)):
            with self.subTest(a=a, b=b):
                d = testurings.multiplica(a, b)
                self.assertEqual(d.salida, [a * b])
                self.assertFalse(d.terminado_por_limite)

    def test_el_traductor_produce_fuente_ejecutable(self):
        fuente = testurings.compilar(
            {"S1": testurings.JZDEC("b", "S2", "S3"),
             "S2": testurings.INC("a", "S1"),
             "S3": testurings.HALT},
            {"a": 1, "b": 1}, "S1", mostrar=["a"])
        self.assertIn("SET Vigilance", fuente)
        self.assertEqual(ejecutar(fuente).salida, [2])


class TestTraza(unittest.TestCase):
    """La Escuela necesita comportamiento observable, no narrado."""

    def test_la_traza_registra_cada_resolucion(self):
        d = correr("SUMMON dragon 3000\nSUMMON mago 1500\n"
                   "SET MirrorForce ON ATTACK\nATTACK dragon mago")
        texto = "\n".join(d.traza)
        for esperado in ("SET MirrorForce", "ATTACK dragon", "encadena MirrorForce",
                         "resuelve MirrorForce", "destruye al atacante"):
            self.assertIn(esperado, texto)

    def test_resumen_expone_todo_el_estado(self):
        d = correr("ACTIVATE Ascension a")
        for clave in ("monstruos", "contadores", "campo", "cementerio",
                      "salida", "pasos", "modo", "cortado_por_limite"):
            self.assertIn(clave, d.resumen())


if __name__ == "__main__":
    unittest.main(verbosity=2)
