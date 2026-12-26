"""The figures SIM Norge starts from, as tables with a source behind each. What they are and how they are reckoned: ``ogl_publish.simulator``.

A figure SSB or the state budget no longer has leaves the simulator out and says so in the build's notes; it never stops the rest of the portal. A fault in this project's own
file or in how an assumption is marked does stop the build.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from .. import simulator, statebudget
from ..build import Build
from ..modeltext import REVIEW_STATUS, mark, marking_faults
from ..tables import Column, Table
from .ministries import BUDGET, SSB
from .modeltext import INPUT as DRAFTS
from .modeltext import MARKS_HELD_BY, drafts_of, sources_of

INPUT = "simulator_figures"
FILE = Path(__file__).resolve().parents[2] / "sources" / "simulator_figures.json"
SOURCE = "public bodies' own pages, read by hand"
ATTRIBUTION = "Kilde: den som er nevnt ved hvert tall i SIM Norge."

SIMULATOR_FIGURE = Table(
    name=simulator.FIGURE, sources=(INPUT, SSB, BUDGET),
    description="A figure SIM Norge starts from, or one it is held against. Read from a source, or this project's arithmetic on figures that were. Never an assumption.",
    key=("key",),
    columns=(Column("key", nullable=False), Column("title", nullable=False, description="what a reader calls it"), Column("value", "real", description="null for a series"), Column("unit", nullable=False), Column("year", "integer", nullable=False),
             Column("kind", nullable=False, description="read, reckoned, or known: a figure the model is held against and not given"), Column("how", description="how it is reckoned; null for a figure as the source has it"),
             Column("publisher", nullable=False), Column("links", "json", nullable=False, description="words and url, one or more"), Column("note"), Column("series", "json", description="year and figure, where there are several"),
             Column("read_on", description="the day a person or a model read the page; null for SSB, whose day is the input's")))
SIMULATOR_PEOPLE = Table(
    name=simulator.PEOPLE, sources=(SSB,),
    description="The residents of each age in SSB's main projection and in the one with no migration, the share that lives to the next year, and the moves in and out.",
    key=("year", "age"),
    columns=(Column("year", "integer", nullable=False), Column("age", "integer", nullable=False, description="105 is 105 and older"), Column("residents", "integer", nullable=False), Column("without_moves", "integer", nullable=False),
             Column("lives_on", "real", description="null for the last year and the oldest"), Column("moves", "integer")))
SIMULATOR_EARLIER = Table(
    name=simulator.EARLIER_PEOPLE, sources=(SSB,), description="The registered residents by age in earlier years, for holding the model against what happened.", key=("year",),
    columns=(Column("year", "integer", nullable=False), Column("residents", "json", nullable=False, description="one number per age from 0 to 105 and older")))
SIMULATOR_FISH = Table(
    name=simulator.FISH, sources=(INPUT,),
    description="Cod and herring as the model needs them: shape by age fitted to the official stock and landings, and the real year classes the future is drawn from.",
    key=("stock",),
    columns=(Column("stock", nullable=False), Column("title", nullable=False), Column("publisher", nullable=False), Column("url", nullable=False), Column("read_on", nullable=False), Column("safe", "integer", nullable=False), Column("danger", "integer", nullable=False),
             Column("death", "real", nullable=False), *(Column(c, "json", nullable=False) for c in ("weight", "mature", "caught", "start", "young")), Column("usual", "integer", nullable=False), Column("landed_2025", "integer", nullable=False),
             Column("rule", "json", nullable=False, description="the pressure the agreed rule allows for the size of the stock, in numbers and words, with its source"), Column("quotas", "json", nullable=False), Column("young_next", "json", nullable=False), Column("error", "json", nullable=False, description="how far off the model is for 2009 to 2026 when fitted to the years before")))
SIMULATOR_ASSUMPTION = Table(
    name=simulator.ASSUMPTION, sources=(DRAFTS,),
    description="What SIM Norge takes for granted where no source has a figure, written by a language model with its reason. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("title", nullable=False), Column("text", nullable=False, description="what is assumed and why"), Column("values", "json", nullable=False, description="key, value, what it is, and what it rests on: source (set after a page in links), reckoned (from figures in its links, with how, and low and high where the sources give a range), today (no change), choice (a rule of the game) or judgement (no source; how says the nearest thing found)"),
             Column("links", "json", nullable=False, description="what it rests on, where there is something"), Column("written_on", nullable=False), Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
SIMULATOR_PLAN = Table(
    name=simulator.PLAN, sources=(DRAFTS,),
    description="A set of choices to try in SIM Norge, written by a language model or found by a search program it wrote. What follows from it is worked out by the model, not said here. Not reviewed by anyone.",
    key=("id",),
    columns=(Column("id", nullable=False), Column("about", nullable=False, description="player: a whole plan to play against. way: one way to answer a question"), Column("question", description="the question a way answers"),
             Column("title", nullable=False), Column("text", nullable=False, description="what it does, and for a way what speaks for and against it"), Column("code", nullable=False, description="the choices, as they stand in the address of the page"),
             Column("links", "json", nullable=False), Column("written_on", nullable=False), Column("generated_by", "json", nullable=False), Column("review_status", nullable=False), Column("mark", nullable=False)))
TABLES = (SIMULATOR_FIGURE, SIMULATOR_PEOPLE, SIMULATOR_EARLIER, SIMULATOR_FISH, SIMULATOR_ASSUMPTION, SIMULATOR_PLAN)


def run(build: Build, options: Mapping[str, Any]) -> None:
    lines, plans = drafts_of(build, simulator.ASSUMPTION), drafts_of(build, simulator.PLAN)
    if not lines:
        return
    build.check_none("simulator: every assumption and plan names its model and version, its day and review_status unreviewed", [(a.get("id"), wrong) for a in [*lines, *plans] if (wrong := marking_faults(a))])
    held = json.loads(Path(build.input(INPUT).path).read_text("utf-8"))
    wrong = [*simulator.faults(held), *simulator.assumption_faults(lines), *simulator.plan_faults(plans, (v.get("key", "") for a in lines for v in a.get("values", [])))]
    build.check_none("simulator: every figure read by hand has a source, every assumption a number and a reason, and every plan choices the model has", wrong)
    if wrong or any(marking_faults(a) for a in [*lines, *plans]):
        return
    records = [r for line in Path(build.input(SSB).path).read_text("utf-8").splitlines() if '"simulation_' in line for r in (json.loads(line),)]
    try:
        budget = simulator.budget_of(statebudget.of(build.rows(statebudget.TABLE)) if statebudget.TABLE in build.tables else None)
        figures, people, earlier = simulator.figure_rows(records, held, budget), simulator.people_rows(records), simulator.earlier_rows(records)
    except simulator.Missing as missing:
        build.notes["simulator"] = {"made": False, "missing": str(missing)}
        return
    if any(budget["left_over_kroner"]):      # as for the budget itself: in December the committees' decisions come one by one
        build.notes["simulator"] = {"made": False, "missing": "a state budget that balances to the krone", "left_over_kroner": budget["left_over_kroner"]}
        return
    fish = simulator.fish_rows(held)
    build.add(replace(SIMULATOR_FIGURE, sources=(INPUT, SSB, *build.tables[statebudget.TABLE].sources)), figures)
    build.add(SIMULATOR_PEOPLE, people)
    build.add(SIMULATOR_EARLIER, earlier)
    build.add(SIMULATOR_FISH, fish)
    build.add(replace(SIMULATOR_ASSUMPTION, sources=sources_of(build, SIMULATOR_ASSUMPTION, simulator.ASSUMPTION)),
              [{**{k: a[k] for k in ("id", "title", "text", "values", "links", "written_on", "generated_by", "review_status")}, "mark": simulator.assumed_by(a["generated_by"], a["written_on"])} for a in lines])
    build.add(replace(SIMULATOR_PLAN, sources=sources_of(build, SIMULATOR_PLAN, simulator.PLAN)),
              [{**{k: a[k] for k in ("id", "about", "question", "title", "text", "code", "links", "written_on", "generated_by", "review_status")}, "mark": mark("proposal", a["generated_by"], a["written_on"])} for a in plans])
    for table, said in ((simulator.ASSUMPTION, simulator.assumed_by), (simulator.PLAN, lambda *by: mark("proposal", *by))):
        build.check_none(MARKS_HELD_BY[table], [r["id"] for r in build.rows(table) if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                                                           and r["mark"] == said(r["generated_by"], r["written_on"]))])
    build.check_none("simulator: every figure has a publisher and an address", [f["key"] for f in figures if not (f["publisher"] and f["links"] and all(link["words"] and link["url"] for link in f["links"]))])
    build.check_none("simulator: no figure is both read and assumed", sorted({f["key"] for f in figures} & {v["key"] for a in lines for v in a["values"]}))
    build.notes["simulator"] = {"made": True, "figures": len(figures), "assumed": sum(len(a["values"]) for a in lines), "fish_error": {r["stock"]: r["error"] for r in fish}}
