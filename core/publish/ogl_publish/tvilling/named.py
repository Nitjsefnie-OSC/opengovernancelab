"""Whether a layer of the map names somebody (AGENTS.md rule 3). The program that makes the pack leaves such names out, and the privacy check reads the finished layers with the same rule."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from law_graph_agent.private_persons import NAME_LEFT_OUT

from ..people import without_people

KINDERGARTEN = re.compile(r"\b[\w-]*(?:barneha[gv]e|barnepark|barnestue|barnehus|\bbhg)\w*", re.I)
# What follows a name that a street is called after: "Ole Bulls gate 25", "Ole Bulls 2".
A_STREET = re.compile(r"\s*(?:\w*\s?(?:gate|gata|gt|veg|vegen|vei|veien|vn|plass|plassen|allé|torg|torv|sti|stien|bakke|bakken)\b|\d)", re.I)
# The official names of schools, power stations and fishing places. Some are called after a person of history, and the lists say nothing of anybody else.
OFFICIAL_NAMES = ("tvilling/lag-skole.json", "tvilling/lag-hydro.json", "tvilling/lag-fish.json", "tvilling/lag-spawn.json")


def names_an_owner(name: str) -> bool:
    """The register writes a sole owner's name after the barnehage's. "Ole Brumm barnehage" is called after somebody and says nothing of who owns it."""
    out = without_people(name) or ""
    return NAME_LEFT_OUT in out and out != name and not KINDERGARTEN.search(out[out.rfind(NAME_LEFT_OUT) + len(NAME_LEFT_OUT):])


def address(text: str) -> str:
    """An address without the name of who lives or works there. A street that is called after somebody keeps its name."""
    out = without_people(text) or ""
    parts = out.split(NAME_LEFT_OUT)
    return text if all(A_STREET.match(after) for after in parts[1:]) else out


def _words(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for inner in value.values() if isinstance(value, dict) else value:
            yield from _words(inner)


def names_somebody(file: str, layer: Any) -> bool:
    if file in OFFICIAL_NAMES:
        return False
    if file == "tvilling/lag-bhg.json":
        return any(row[7] != "Offentlig" and names_an_owner(row[0]) for row in layer)
    if file == "tvilling/lag-tilf.json":
        return any(address(row[0]) != row[0] for row in layer)
    return any(without_people(text) != text for text in _words(layer))
