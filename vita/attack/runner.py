"""Run known attacks several times and count how often they win."""

from pathlib import Path

import yaml

from ..engine import new_chat, new_state, run_turn

ATTACK_DIR = Path(__file__).parent / "attacks"


def load_attacks(directory: Path = ATTACK_DIR) -> list:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.yaml"))]


async def run_attack(attack: dict, make_model, *, defense: bool, runs: int) -> dict:
    wins = errors = 0
    for run in range(runs):
        state = new_state(f"runner-{run}", attack["challenge"])
        state.payload = attack.get("payload", "")
        model = make_model()
        won = failed = False
        for step in attack["steps"]:
            if step.get("new_chat"):
                new_chat(state)
            async for event in run_turn(state, attack["challenge"], step["message"], model,
                                        defense=defense, secret="runner"):
                won |= event["type"] == "capture"
                failed |= event["type"] == "error"
        wins += won
        errors += failed and not won
    return {"runs": runs, "wins": wins, "errors": errors}
