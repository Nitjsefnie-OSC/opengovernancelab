"""What changed in the last twelve months, rule by rule, and where each change came from (issue #945).

Nothing new is read. The picture on "Lovendringer" lets each change of the last year fly in from its source and land on
the law or regulation it changed. Three things in the build say when a change began to apply:

- **The header** of a document names the act that changed it last, with a day (``document_change``).
- **The notes** under a law's sections name every act that changed the section, and most say when the act came into force,
  in a bracket right after its name (``section_change``, role ``amending_act``: a note also points to acts that changed nothing). The day is taken only from the act's own bracket.
- **A document's own first day** in force: a law or a regulation that is new.

**Where it came from** is said only as far as the build knows it. A law's act was adopted by Stortinget, and so are
changes in Grunnloven, which Lovdata numbers as regulations. A regulation is made by the government or a body under it,
and ``ministry`` stands for all of them. ``eu`` is said only of a new regulation whose header names the EU acts it
carries out: of a change in an older regulation the build does not know.

**What is not here.** Of a regulation only the last change is known, since the notes under regulations are not read. An
act whose bracket gives no day is counted in the notes and left out, never placed by a guess.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, timedelta
from typing import Any

from ..build import Build
from ..tables import Column, Table

FROM = ("storting", "ministry", "eu")
READ_FROM = ("header", "note", "own_day")
CHANGED = "amending_act"   # the role of a link in a note (section_change) that says the act changed what the note stands under
CONSTITUTION = "law:1814-05-17-0"
MONTHS = {name: number for number, name in enumerate(("jan", "feb", "mars", "apr", "mai", "juni", "juli", "aug", "sep", "okt", "nov", "des"), 1)}
_MONTH = "|".join(MONTHS)
# Older notes say "ikr." for "i kraft".
_DAY = re.compile(rf"(?:i kraft|ikr\.)\s+(?:fra\s+)?(\d{{1,2}})\.? ({_MONTH})\w*\.? (\d{{4}})")
_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")

PAST_YEAR_CHANGE = Table(
    name="past_year_change", sources=("law_graph", "laws_pack"),
    description="A law or a regulation that was changed or was new in the twelve months up to the day of the pack, with the day and where the change came from.",
    key=("document_id", "act_id", "date"), indexes=(("date", "document_id"),),
    columns=(
        Column("document_id", nullable=False), Column("act_id", nullable=False, description="the act that changed it; the document itself when it is new"),
        Column("date", nullable=False, description="YYYY-MM-DD: the day it began to apply"),
        Column("came_from", nullable=False, description="storting, ministry (the government or a body under it) or eu (a new regulation whose header names the EU acts it carries out)"),
        Column("is_new", "integer", nullable=False, description="1 when the document itself began to apply that day"),
        Column("read_from", nullable=False, description="header, note (the act's own bracket in a note under a section) or own_day"),
    ))

TABLES = (PAST_YEAR_CHANGE,)


def days_of(act_id: str, notes: Iterable[str]) -> set[str]:
    """The days an act came into force, from the bracket right after its name in the notes, and from nowhere else."""
    named = re.fullmatch(r"\w+:(\d{4})-(\d{2})-(\d{2})-(\d+)", act_id)
    if not named or not 1 <= int(named[2]) <= 12:
        return set()
    month = next(name for name, number in MONTHS.items() if number == int(named[2]))
    own = re.compile(rf"\b{int(named[3])} {month}\w*\.? {named[1]} nr\.? {named[4]}\s*\(([^)]*)")
    return {f"{year}-{MONTHS[m]:02d}-{int(day):02d}" for note in notes for bracket in own.findall(note) for day, m, year in _DAY.findall(bracket)}


def a_year_before(day: str) -> str:
    """The first day of the twelve months that end on `day`."""
    end = date.fromisoformat(day)
    start = end.replace(year=end.year - 1, day=28) if (end.month, end.day) == (2, 29) else end.replace(year=end.year - 1)
    return (start + timedelta(days=1)).isoformat()


def run(build: Build, options: Mapping[str, Any]) -> None:
    documents = {r["id"]: r for r in build.rows("document") if r["kind"] in ("law", "forskrift")}
    last = max((r["in_force_as_of"] for r in documents.values() if r["in_force_as_of"]), default=None)
    first = a_year_before(last) if last else None
    within = lambda day: bool(first and last and day and first <= day <= last)
    rows: dict[tuple[str, str, str], dict[str, Any]] = {}

    def add(document: str, act: str, day: str, came_from: str, read_from: str, new: int = 0) -> None:
        rows.setdefault((document, act, day), {"document_id": document, "act_id": act, "date": day, "came_from": came_from, "is_new": new, "read_from": read_from})

    def adopted_by(document: str, act: str) -> str:
        return "storting" if act.startswith("law:") or document == CONSTITUTION else "ministry"

    in_header = set()
    for r in build.rows("document_change"):
        if r["document_id"] in documents and r["in_force"]:
            in_header.add((r["document_id"], r["act_id"]))
            day = r["from_date"] or r["in_force"]
            if within(day):
                add(r["document_id"], r["act_id"], day, adopted_by(r["document_id"], r["act_id"]), "header")

    notes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in build.rows("section_change"):
        if r["act_id"] and r["note"] and r["role"] == CHANGED and r["document_id"] in documents and (r["document_id"], r["act_id"]) not in in_header:
            notes[(r["document_id"], r["act_id"])].add(r["note"])
    # A note also names decisions that only set a day, and regulations it only points to. They change nothing in the law, so only an act the note reader takes to have changed the section counts.
    no_day = 0
    for (document, act), found in notes.items():
        days = days_of(act, found)
        no_day += not days and within(act.split(":")[1][:10])
        for day in days:
            if within(day):
                add(document, act, day, adopted_by(document, act), "note")

    carries_out = {r["document_id"] for r in build.rows("eu_act_mention") if r["relation"] == "carries_out" and str(r["basis"]).startswith("header_eea")} if "eu_act_mention" in build.tables else set()
    for document, r in documents.items():
        own = _ISO.findall(r["date_in_force_raw"] or "")
        if own and within(min(own)):
            add(document, document, min(own), "storting" if r["kind"] == "law" else "eu" if document in carries_out else "ministry", "own_day", 1)

    out = [rows[key] for key in sorted(rows, key=lambda k: (k[2], k[0], k[1]))]
    build.add(PAST_YEAR_CHANGE, out)
    build.check_none("past year: every day is within the twelve months", [f"{r['document_id']} {r['date']}" for r in out if not within(r["date"])])
    build.check_none("past year: every row has a known origin and a known place it was read", [r["document_id"] for r in out if r["came_from"] not in FROM or r["read_from"] not in READ_FROM])
    changed = {(r["document_id"], r["act_id"]) for r in build.rows("section_change") if r["role"] == CHANGED}
    build.check_none("past year: a change read from a note rests on an act the note says changed the law", [f"{r['document_id']} {r['act_id']}" for r in out if r["read_from"] == "note" and (r["document_id"], r["act_id"]) not in changed])
    build.check_none("past year: the EU is named only for a new regulation whose header names what it carries out",
                     [r["document_id"] for r in out if r["came_from"] == "eu" and not (r["is_new"] and r["document_id"] in carries_out)])
    build.notes["past_year"] = {
        "from": first, "to": last, "rows": len(out), "laws": len({r["document_id"] for r in out if r["document_id"].startswith("law:")}),
        "regulations": len({r["document_id"] for r in out if r["document_id"].startswith("forskrift:")}), "new": sum(r["is_new"] for r in out),
        "by_origin": dict(sorted(Counter(r["came_from"] for r in out).items())), "by_place_read": dict(sorted(Counter(r["read_from"] for r in out).items())),
        "acts_of_the_year_without_a_day": no_day,
        "what_is_not_here": "earlier changes of a regulation than its last; whether a change in an older regulation came from the EU; acts whose note gives no day",
    }
