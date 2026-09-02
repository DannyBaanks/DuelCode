#!/usr/bin/env python3
"""
Genera 16 .duel canónicos — uno por carta — verificados con el motor.
Cada archivo es flashcard ejecutable mínima, no sustituye tests/.
"""

import sys
from pathlib import Path

sys.path.insert(0, ".")
from parser import ejecutar
from duelcode import Violacion

OUT = Path("corpus")
OUT.mkdir(exist_ok=True)

# 16 cartas en orden canónico (15 activables + 1 FORBIDDEN)
CORPUS = {
    "001_PotOfGreed.duel": """# 001 PotOfGreed — SPELL LIMITED — lee entrada a contador
# PRE: entrada=[7]
# POST: contador x=7, salida=[]
# Forma mínima: ACTIVATE PotOfGreed <contador>
ACTIVATE PotOfGreed x
""",
    "002_DarkHole.duel": """# 002 DarkHole — SPELL SEMI_LIMITED — limpia monstruos
# PRE: campo a=10 b=20
# POST: campo vacío, cementerio=[a,b]
SUMMON a 10
SUMMON b 20
ACTIVATE DarkHole
""",
    "003_MonsterReborn.duel": """# 003 MonsterReborn — SPELL LIMITED — restaura último monstruo
# PRE: DarkHole destruyó a=10
# POST: campo a=10
SUMMON a 10
ACTIVATE DarkHole
ACTIVATE MonsterReborn
""",
    "004_Polymerization.duel": """# 004 Polymerization — SPELL — fusiona dos monstruos sumando
# PRE: a=10 b=20
# POST: c=30, a/b ya no están
SUMMON a 10
SUMMON b 20
ACTIVATE Polymerization a b c
""",
    "005_MysticalSpaceTyphoon.duel": """# 005 MysticalSpaceTyphoon — SPELL — destruye trampa puesta
# PRE: Vigilance escuchando SIGNAL:x
# POST: campo sin Vigilance
SET Vigilance ON SIGNAL:x DO Ascension y
ACTIVATE MysticalSpaceTyphoon Vigilance
""",
    "006_Ascension.duel": """# 006 Ascension — SPELL — contador +=1
# PRE: x=0
# POST: x=1
ACTIVATE MagicalCitadel x
ACTIVATE Ascension x
""",
    "007_Descent.duel": """# 007 Descent — SPELL — contador -=1 si >0, emite evento
# PRE: x=2
# POST: x=1, evento COUNTER_DROP:x
ACTIVATE MagicalCitadel x
ACTIVATE Ascension x
ACTIVATE Ascension x
ACTIVATE Descent x
""",
    "008_Proclamation.duel": """# 008 Proclamation — SPELL — emite señal
# PRE: -
# POST: evento SIGNAL:inicio en cola, luego procesado
ACTIVATE Proclamation inicio
""",
    "009_Revelation.duel": """# 009 Revelation — SPELL — escribe contador en salida
# PRE: x=5
# POST: salida=[5]
ACTIVATE MagicalCitadel x
ACTIVATE Ascension x
ACTIVATE Ascension x
ACTIVATE Ascension x
ACTIVATE Ascension x
ACTIVATE Ascension x
ACTIVATE Revelation x
""",
    "010_MirrorForce.duel": """# 010 MirrorForce — TRAP LIMITED — ante ATTACK destruye atacante
# PRE: dragon=3000 mago=1500, MirrorForce ON ATTACK
# POST: dragon destruido, mago sobrevive
SUMMON dragon 3000
SUMMON mago 1500
SET MirrorForce ON ATTACK
ATTACK dragon mago
""",
    "011_Foresight.duel": """# 011 Foresight — TRAP — manejador de un solo uso ON evento DO carta
# PRE: -
# POST: al llegar SIGNAL:x se dispara Ascension y=1 (una vez)
SET Foresight ON SIGNAL:x DO Ascension y
ACTIVATE Proclamation x
""",
    "012_Vigilance.duel": """# 012 Vigilance — CONTINUOUS_TRAP — manejador persistente (bucle)
# PRE: -
# POST: cada SIGNAL:loop dispara Descent+Revelation hasta COUNTER_EMPTY
# Cuenta atrás 2..0 sin salto
ACTIVATE MagicalCitadel a
ACTIVATE Ascension a
ACTIVATE Ascension a
SET Vigilance ON SIGNAL:loop DO Descent a
SET Vigilance ON COUNTER_DROP:a DO Proclamation loop
SET Vigilance ON COUNTER_DROP:a DO Revelation a
ACTIVATE Proclamation loop
""",
    "013_Interruption.duel": """# 013 Interruption — QUICK — manejador prioritario
# PRE: Foresight y Interruption escuchan SIGNAL:x, Foresight puesta primero
# POST: Interruption resuelve antes pese a orden (ver traza)
SET Foresight ON SIGNAL:x DO Ascension a
SET Interruption ON SIGNAL:x DO Ascension b
ACTIVATE Proclamation x
""",
    "014_MagicalCitadel.duel": """# 014 MagicalCitadel — CONTINUOUS_SPELL — declara contador en cero
# PRE: -
# POST: contador x=0 existe, campo contiene MagicalCitadel
ACTIVATE MagicalCitadel x
""",
    "015_Arena.duel": """# 015 Arena — FIELD — fija modo global SILENT (suprime salida)
# PRE: x=1, modo NORMAL
# POST: modo SILENT, Revelation no emite (salida []), solo una carta de campo activa
ACTIVATE MagicalCitadel x
ACTIVATE Ascension x
ACTIVATE Arena SILENT
ACTIVATE Revelation x
""",
    "016_PotOfAvarice.duel": """# 016 PotOfAvarice — SPELL FORBIDDEN — nunca se activa (INV-005)
# Este programa DEBE fallar con STATE_INVARIANT_VIOLATION
# Sirve como referencia de carta prohibida
ACTIVATE PotOfAvarice
""",
}

def _check_post(fname: str, d):
    """Verifica POST del corpus contra estado real."""
    if fname == "001_PotOfGreed.duel":
        assert d.contadores.get("x") == 7, f"PotOfGreed POST x=7, got {d.contadores.get('x')}"
    elif fname == "002_DarkHole.duel":
        assert d.monstruos == {}, f"DarkHole POST campo vacío, got {d.monstruos}"
        assert len(d.cementerio) >= 2, "DarkHole debe mover 2 al cementerio"
    elif fname == "003_MonsterReborn.duel":
        assert "a" in d.monstruos and d.monstruos["a"] == 10, f"MonsterReborn POST a=10, got {d.monstruos}"
    elif fname == "004_Polymerization.duel":
        assert d.monstruos.get("c") == 30 and "a" not in d.monstruos, f"Polymerization POST c=30, got {d.monstruos}"
    elif fname == "005_MysticalSpaceTyphoon.duel":
        assert not any(c.nombre == "Vigilance" for c in d.campo), "MST POST sin Vigilance en campo"
    elif fname == "006_Ascension.duel":
        assert d.contadores.get("x") == 1, f"Ascension POST x=1, got {d.contadores.get('x')}"
    elif fname == "007_Descent.duel":
        assert d.contadores.get("x") == 1, f"Descent POST x=1 (2-1), got {d.contadores.get('x')}"
    elif fname == "008_Proclamation.duel":
        # debe haber emitido y procesado SIGNAL:inicio
        assert any("SIGNAL:inicio" in t or "Proclamation" in t for t in d.traza), f"Proclamation POST debe emitir SIGNAL:inicio, traza {d.traza[:5]}"
    elif fname == "009_Revelation.duel":
        assert d.salida == [5], f"Revelation POST salida [5], got {d.salida}"
    elif fname == "010_MirrorForce.duel":
        assert "dragon" not in d.monstruos and "mago" in d.monstruos, f"MirrorForce POST dragon destruido, got {d.monstruos}"
    elif fname == "011_Foresight.duel":
        assert d.contadores.get("y") == 1, f"Foresight POST y=1, got {d.contadores.get('y')}"
    elif fname == "012_Vigilance.duel":
        assert d.contadores.get("a") == 0, f"Vigilance POST a=0, got {d.contadores.get('a')}"
        assert d.salida == [1, 0], f"Vigilance POST salida [1,0], got {d.salida}"
    elif fname == "013_Interruption.duel":
        assert d.contadores.get("a") == 1 and d.contadores.get("b") == 1, f"Interruption POST a=1 b=1, got {d.contadores}"
        # Verifica orden real en traza: Interruption antes que Foresight pese a orden de puesta
        traza_str = "\n".join(d.traza)
        idx_b = traza_str.find("Interruption dispara")
        idx_a = traza_str.find("Foresight dispara")
        assert idx_b != -1 and idx_a != -1 and idx_b < idx_a, f"Interruption debe resolver antes que Foresight en traza, b idx {idx_b} a idx {idx_a}"
    elif fname == "014_MagicalCitadel.duel":
        assert d.contadores.get("x") == 0, f"Citadel POST x=0, got {d.contadores.get('x')}"
        assert any(c.nombre == "MagicalCitadel" for c in d.campo), "Citadel debe permanecer en campo"
    elif fname == "015_Arena.duel":
        assert d.modo == "SILENT" and d.salida == [], f"Arena SILENT POST salida [], modo {d.modo} {d.salida}"
    elif fname == "016_PotOfAvarice.duel":
        pass  # debe fallar, no POST
    else:
        pass

def main():
    fails = []
    for fname, src in sorted(CORPUS.items()):
        path = OUT / fname
        path.write_text(src, encoding="utf-8")
        # verificar + POST
        entrada = [7] if "PotOfGreed" in fname else None
        should_fail = "PotOfAvarice" in fname
        try:
            d = ejecutar(src, entrada=entrada)
            if should_fail:
                fails.append((fname, "debió fallar INV-005 pero pasó"))
            else:
                _check_post(fname, d)
            if d.terminado_por_limite:
                fails.append((fname, "cortado por límite"))
        except AssertionError as e:
            fails.append((fname, f"POST fail: {e}"))
        except Violacion as e:
            if not should_fail:
                fails.append((fname, f"Violación inesperada: {e}"))
            elif "INV-005" not in str(e) and "FORBIDDEN" not in str(e):
                fails.append((fname, f"falló pero no por INV-005: {e}"))
        except Exception as e:
            fails.append((fname, f"Error: {e}"))

    print(f"Generados {len(CORPUS)} .duel en {OUT}/")
    if fails:
        print("FALLOS:")
        for f, e in fails:
            print(f"  {f}: {e}")
        sys.exit(1)
    print("Todos los 16 verificados (15 PASS, 1 FORBIDDEN DENY esperado).")
    # host check 3 muestras
    import subprocess
    for sample in ["006_Ascension.duel", "012_Vigilance.duel", "010_MirrorForce.duel"]:
        r = subprocess.run([sys.executable, "host.py", str(OUT / sample)], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"host.py falló en {sample}: {r.stderr[:200]}")
            sys.exit(1)
    print("host.py verifica 3 muestras OK")

if __name__ == "__main__":
    main()
