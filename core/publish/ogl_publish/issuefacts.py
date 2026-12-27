"""Figures and quotes a ministry's issue may show beside the five signs, each from a named source (``core/publish/sources/issue_facts.jsonl``).

Some issues are a choice between plans, and the reader needs the prices, the law and what speaks against each. A language model picked these rows from public
documents. A row holds the source's own words (``quote``) with address, publisher and, for a PDF, the page. It may hold a figure (``value``, ``unit``), and then the
digits of the figure must stand in the quote; a figure from a table of SSB names the ``table`` and the address the cell is read at (``data_url``) and has no quote. A row of the law names its ``section``, and the build looks the words up there. A row with ``reckon`` holds no figure:
the build works it out here from rows that have one, so that no sum is typed in. ``scripts/ministry_priorities.py`` reads the documents again.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

OPERATIONS = {"minus": 2, "each": 1, "indexed": 3, "how_many": 2}   # and how many rows each takes: a - b; a by a number; a at the prices of b and not of c; how many b for one a
NUMBER_WORDS = {2: "to|two", 3: "tre|three", 4: "fire|four", 5: "fem|five", 6: "seks|six", 7: "sju|seven", 8: "åtte|eight", 9: "ni|nine", 10: "ti|ten", 11: "elleve|eleven", 12: "tolv|twelve"}
THOUSAND = {"milliarder kroner": "millioner kroner"}   # the unit a share of a large sum is told in


def letters(text: str) -> str:
    return "".join(re.findall(r"\w", text)).lower()


def told(value: float) -> str:
    """A figure as it is written in Norwegian: at most one decimal, and a space between thousands."""
    words = f"{value:,.1f}".replace(",", " ").replace(".", ",")
    return words.removesuffix(",0")


def row_faults(row: Mapping[str, Any]) -> list[str]:
    """What is wrong with one row of the file by itself."""
    if "reckon" in row:
        how = row["reckon"]
        out = [] if OPERATIONS.get(how["op"]) == len(how["of"]) and ("by" in how) == (how["op"] == "each") else ["unknown_operation"]
        return out + ([] if "value" not in row and "quote" not in row else ["a_sum_typed_in"])
    out = [f"lacks_{part}" for part in ("quote" if "table" not in row else "data_url", "publisher", "title", "read_on") if not row.get(part)]
    if not str(row.get("url", "")).startswith("https://"):
        out.append("lacks_address")
    if "value" in row and "table" not in row and (not row.get("unit") or re.sub(r"\D", "", f"{row['value']:.10g}") not in re.sub(r"[\s.,]", "", row.get("quote") or "")):
        out.append("figure_not_in_quote")
    return out


def _stands(number: int, quote: str) -> bool:
    return re.search(rf"(?<![\d,]){number}(?![\d,])", quote) is not None or (number in NUMBER_WORDS and re.search(rf"\b(?:{NUMBER_WORDS[number]})\b", quote.lower()) is not None)


class Facts:
    """The rows by id. ``section_text`` gives the words of a section of the law, or None when the build does not have it."""

    def __init__(self, rows: Iterable[Mapping[str, Any]], section_text: Callable[[str], str | None]) -> None:
        self.rows, self.section_text = {r["id"]: r for r in rows}, section_text

    def value(self, id_: str) -> tuple[float, str]:
        """A figure and its unit, worked out where the row says how."""
        row = self.rows[id_]
        if "reckon" not in row:
            return row["value"], row["unit"]
        how = row["reckon"]
        parts = [self.value(i) for i in how["of"]]
        (result, unit), units = parts[0], [u for _, u in parts]
        if how["op"] == "each":
            result = result / how["by"]
        elif units[-1] != units[-2] and not (how["op"] == "how_many" and THOUSAND.get(units[0]) == units[1]):
            raise ValueError(f"{id_}: {units[-2]} and {units[-1]} cannot be reckoned together")
        elif how["op"] == "minus":
            result -= parts[1][0]
        elif how["op"] == "indexed":
            result *= parts[1][0] / parts[2][0]
        else:
            return result * (1000 if units[0] != units[1] else 1) / parts[1][0], row["unit"]
        if row["unit"] != unit and THOUSAND.get(unit) == row["unit"]:
            result, unit = result * 1000, row["unit"]
        if row["unit"] != unit:
            raise ValueError(f"{id_}: {unit} cannot be told in {row['unit']}")
        return result, unit

    def faults(self, ids: Iterable[str]) -> list[str]:
        """Why these rows cannot be shown together (none when they can). What a sum rests on must be shown with it."""
        ids, out = list(ids), []
        for i in ids:
            row = self.rows.get(i)
            if row is None:
                out.append(f"unknown_fact: {i}")
                continue
            out += [f"{fault}: {i}" for fault in row_faults(row)]
            if section := row.get("section"):
                if letters(row["quote"]) not in letters(self.section_text(section) or ""):
                    out.append(f"words_not_in_law: {i}")
            if how := row.get("reckon"):
                rests_on = [*how["of"], *([how["by_in"]] if "by" in how else [])]
                out += [f"sum_without_what_it_rests_on: {i}" for part in rests_on if part not in ids]
                if "by" in how and not _stands(how["by"], self.rows.get(how["by_in"], {}).get("quote", "")):
                    out.append(f"number_not_in_source: {i}")
        return out

    def shown(self, id_: str) -> dict[str, Any]:
        """One row as the page gets it. ``figure`` is in words, and ``how`` says how a sum was made (null when the figure is the source's own)."""
        row, how = self.rows[id_], self.rows[id_].get("reckon")

        def figure(i: str) -> str:
            value, unit = self.value(i)
            return f"{told(value)} {unit}"
        def told_how() -> str | None:
            if not how:
                return None
            of = [figure(i) for i in how["of"]]
            return {"minus": "{0} minus {1}", "each": "{0} delt på " + str(how.get("by")), "indexed": "{0} ganget med prisveksten, {1} delt på {2}", "how_many": "{0} delt på {1}"}[how["op"]].format(*of)
        return {"id": id_, "what": row["what"], "figure": figure(id_) if how or "value" in row else None, "how": told_how(),
                **{part: row.get(part) for part in ("quote", "note", "publisher", "title", "url", "page")}}
