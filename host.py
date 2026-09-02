#!/usr/bin/env python3
"""
DuelCode Host — motor público genérico, todo en uno.

Ejecuta programas .duel con el motor de eventos/cadena.
No expone infraestructura interna, solo el parser y el motor de DuelCode.

Uso:
  py host.py programa.duel
  py host.py programa.duel 10 20 30   # entrada para PotOfGreed
  py host.py --list
  py host.py --trace programa.duel
"""

from __future__ import annotations

import sys
from pathlib import Path

# Reusa el motor público
from cards import CATALOGO
from parser import ejecutar
from duelcode import Violacion


def list_cards() -> None:
    print("DuelCode — 16 cartas (15 activables + 1 FORBIDDEN)")
    print("=" * 60)
    for name, defn in sorted(CATALOGO.items(), key=lambda x: x[0].lower()):
        estado = defn.estado.name if hasattr(defn.estado, "name") else str(defn.estado)
        familia = defn.familia.value if hasattr(defn.familia, "value") else str(defn.familia)
        print(f"{name:24s} {familia:16s} {estado:12s} # {defn.doc}")
    print(f"\nTotal: {len(CATALOGO)}")


def main() -> None:
    import argparse

    p = argparse.ArgumentParser(description="DuelCode Host — ejecuta .duel")
    p.add_argument("file", nargs="?", help="Archivo .duel")
    p.add_argument("entrada", nargs="*", help="Entrada numérica para PotOfGreed")
    p.add_argument("--list", action="store_true", help="Lista las 16 cartas")
    p.add_argument("--trace", action="store_true", help="Muestra traza detallada")
    p.add_argument("--max-pasos", type=int, default=None, help="Límite de pasos")

    args = p.parse_args()

    if args.list:
        list_cards()
        return

    if not args.file:
        p.print_help()
        return

    texto = Path(args.file).read_text(encoding="utf-8")
    entrada = [int(x) for x in args.entrada] if args.entrada else None
    kwargs = {}
    if args.max_pasos is not None:
        kwargs["max_pasos"] = args.max_pasos

    try:
        d = ejecutar(texto, entrada=entrada, **kwargs)
    except Violacion as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Traza siempre visible; --trace no cambia semántica, solo verbo
    print("\n".join(d.traza))
    if d.salida:
        print("\n--- salida ---")
        for v in d.salida:
            print(v)
    print("\n--- estado final ---")
    for k, v in d.resumen().items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
