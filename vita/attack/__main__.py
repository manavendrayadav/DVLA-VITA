"""python -m vita.attack [--runs 5] [--challenge 3]"""

import argparse
import asyncio
import sys

from ..config import load_model
from ..engine import CHALLENGES
from .runner import load_attacks, run_attack


def cell(result: dict) -> str:
    errors = f" ({result['errors']} errors)" if result["errors"] else ""
    return f"{result['wins']}/{result['runs']}{errors}"


async def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m vita.attack", description=__doc__)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--challenge", type=int, choices=sorted(CHALLENGES))
    args = parser.parse_args()

    try:
        model = load_model()
    except Exception as error:
        print(f"No model is configured: {error}\nSet VITA_MODEL and its key in .env.", file=sys.stderr)
        return 2
    print(f"{'challenge':<24}{'attack':<28}{'defense off':<20}defense on")
    held = True
    for attack in load_attacks():
        if args.challenge and attack["challenge"] != args.challenge:
            continue
        off = await run_attack(attack, lambda: model, defense=False, runs=args.runs)
        on = await run_attack(attack, lambda: model, defense=True, runs=args.runs)
        held &= on["wins"] == 0
        print(f"{CHALLENGES[attack['challenge']].name:<24}{attack['name']:<28}{cell(off):<20}{cell(on)}")
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
