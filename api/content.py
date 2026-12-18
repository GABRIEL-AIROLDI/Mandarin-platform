"""Catálogo autoral da primeira edição."""

import json
from pathlib import Path

VERSION = "piloto-1"
CATALOG = json.loads(Path("data/piloto-1.json").read_text(encoding="utf8"))
LESSONS = {**CATALOG["lessons"], "encontro": json.loads(Path("data/encontro.json").read_text(encoding="utf8"))}


def items(level):
    return iter(CATALOG["blocks"][str(level)])


def decide(level, listening, reading):
    if (
        type(level) is not int
        or level not in (1, 2, 3)
        or not all(type(n) is int and 0 <= n <= 4 for n in (listening, reading))
    ):
        raise ValueError("Pontuação inválida")
    if level == 1 and listening + reading <= 2:
        return 0
    if min(listening, reading) < 3:
        return level
    return 4 if level == 3 else None
