"""The issues a ministry should look at first, each tied to public sources and put in order by a rule (``ogl_publish.ministryissue``).

Four inputs meet here: the drafts of kind ``ministry_issues`` (``--model-drafts``), which name the issues, why each matters and ways to solve it; what
Stortinget has asked the government for; what each ministry's own budget proposal says; and the figures and quotes an
issue may show besides (``ogl_publish.issuefacts``). The last three are kept in ``core/publish/sources`` and are checked by ``scripts/ministry_priorities.py``. An issue that rests on something the build does not hold is left out, and the notes say why.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..issuefacts import Facts, row_faults
from ..kommunebrief import marking_faults
from ..ministry import MINISTRIES, TABLES as MINISTRY_TABLES
from ..ministryissue import FEWEST, KIND, MOST, SIGNS, TABLE, Evidence, order, rows_of
from ..modeltext import REVIEW_STATUS, mark
from ..tables import Column, Table
from . import ministries, publishedguidance
from .modeltext import INPUT, drafts_of

SOURCES = Path(__file__).resolve().parents[2] / "sources"
REQUESTS, REQUESTS_FILE = "storting_requests", SOURCES / "storting_requests.jsonl"
PROPOSALS, PROPOSALS_FILE = "ministry_priorities", SOURCES / "ministry_priorities.jsonl"
FACTS, FACTS_FILE = "issue_facts", SOURCES / "issue_facts.jsonl"
FACTS_SOURCE = "short quotes and figures from published documents, each with its address"   # many publishers; each row names its own
STORTINGET, KUDOS = "https://www.stortinget.no/", "https://kudos.dfo.no/dokument/"

MINISTRY_ISSUE = Table(
    name=TABLE, sources=(INPUT, ministries.BUDGET, ministries.SSB, ministries.AUDITS, REQUESTS, PROPOSALS, FACTS),
    description="An issue a ministry should look at first. A language model chose it, wrote why and how it can be solved, and tied it to its sources; the signs and the order are counted by a program. Not reviewed by anyone.",
    key=("ministry", "issue"), indexes=(("ministry", "position"),),
    columns=(
        Column("ministry", nullable=False), Column("issue", nullable=False, description="a short name, unique within the ministry"),
        Column("position", "integer", nullable=False, description="its place by the rule: most signs first, then the largest amount"),
        Column("listed", "boolean", nullable=False, description=f"whether the page lists it: at least {FEWEST} signs, and among the first {MOST}"),
        Column("type", nullable=False, description="utfordring (a problem) or mulighet (a chance)"), Column("title", nullable=False), Column("why", nullable=False, description="the model's analysis"),
        Column("signs", "json", nullable=False, description="those of " + ", ".join(SIGNS) + " that the build finds for it. A count of who has pointed at it, no score"),
        Column("audits", "json", nullable=False, description="ids in ministry_audit"),
        Column("findings", "json", nullable=False, description="by audit, the place in its conclusions of the one that is about this issue; an audit that is not there has the first"),
        Column("requests", "json", nullable=False, description="what Stortinget has asked for, word for word, with its address; unfinished says where a ministry writes that it is not done, and is null for one from this session"),
        Column("chapters", "json", nullable=False, description="chapters of the state budget it is tied to; each pays for other things too"),
        Column("posts", "json", nullable=False, description="for a chapter that mostly pays for other things: the posts in it that are about the issue, with the kroner of each, as the model picked them; an empty list when it has none, and then the chapter does not count"),
        Column("amount", "integer", nullable=False, description="kroner in the newest budget in those chapters, or only in the posts where posts has the chapter"), Column("share", "real", nullable=False, description="per cent of the ministry's spending"),
        Column("lines", "json", nullable=False, description="counts in ministry_line it is tied to, with the change in per cent since the first year and, for ages, to 2035"),
        Column("priority", "json", description="what the ministry writes itself in its budget proposal, word for word, with page and address"),
        Column("laws", "json", nullable=False, description="laws and regulations it touches"),
        Column("ways", "json", nullable=False, description="ways to solve it from at least two fields, each with what it gives and what it costs; needs is what must hold for it to work (null when not told), and today marks the plan that is followed now. Every one is the model's text"),
        Column("sources", "json", nullable=False, description="what the text rests on besides the ties, as the model picked it: the source's own words with publisher and address. It gives no sign"),
        Column("topics", "json", nullable=False, description="for an issue that is a choice between plans: points the model wrote, each with the figures and quotes it rests on, and lacks, what was looked for and not found. how says how a figure was worked out, and is null for the source's own"),
        Column("task", description="the matter of the ministry's workbench to go on with: a report from Riksrevisjonen, or the demands on kommuner; null when there is none"),
        Column("written_on", nullable=False), Column("edited_on"), Column("generated_by", "json", nullable=False, description="model and version"),
        Column("review_status", nullable=False, description="unreviewed on every row; a hard check holds it there"), Column("mark", nullable=False, description="the words that stand beside the text wherever it is shown"),
    ))
TABLES = (MINISTRY_ISSUE,)
MARKING = "ministry issues: every row carries generated_by, review_status unreviewed and the AI mark"


def run(build: Build, options: Mapping[str, Any]) -> None:
    drafts = drafts_of(build, KIND)
    build.check_none("ministry issues: every line names its model and version, its day and review_status unreviewed", [(d.get("ministry"), faults) for d in drafts if (faults := marking_faults(d))])
    build.check_none("ministry issues: every line is of a ministry that is there today, and none has two", [m for m, n in Counter(d.get("ministry") for d in drafts).items() if n > 1 or m not in MINISTRIES])
    held = {i.name for i in build.inputs}
    if not {REQUESTS, PROPOSALS, FACTS} <= held or not all(t in build.tables for t in MINISTRY_TABLES) or "document" not in build.tables:
        build.notes[TABLE] = {"drafts": len(drafts), "shown": 0, "why": "the build lacks the ministries' figures, Riksrevisjonen's findings or the laws"}
        return
    requests, proposals = (publishedguidance.rows_of(build.input(name).path) for name in (REQUESTS, PROPOSALS))
    decided = {r["id"]: r for r in ministries._lines(build, ministries.DECISIONS) if "id" in r} if ministries.DECISIONS in held else {}
    build.check_none("ministry issues: a request is in Stortinget's own words, as the build's decisions have it", [r["id"] for r in requests if r["id"] in decided and " ".join(decided[r["id"]]["text"].split()) != r["text"]])
    build.check_none("ministry issues: every request and every quote from a proposal has its address, and a quote its page",
                     [r["id"] for r in requests if not r["url"].startswith(STORTINGET)] + [r["id"] for r in proposals if not (r["url"].startswith(KUDOS) and r["page"] > 0)])
    facts = publishedguidance.rows_of(build.input(FACTS).path)
    build.check_none("ministry issues: every figure or quote beside an issue has its source and address, and the figure stands in the quote", [f"{r['id']}: {fault}" for r in facts for fault in row_faults(r)] + [i for i, n in Counter(r["id"] for r in facts).items() if n > 1])
    named = {r["section"] for r in facts if r.get("section")}
    law = {r["id"]: r["text"] for r in build.rows("section") if r["id"] in named} if named and "section" in build.tables else {}
    rows, refused = rows_of([d for d in drafts if not marking_faults(d) and d.get("ministry") in MINISTRIES], Evidence(build.rows, build.rows("document"), requests, proposals, Facts(facts, law.get)))
    build.add(MINISTRY_ISSUE, rows)
    # Read again, apart from the code that let them in.
    build.check_none(MARKING, [r["issue"] for r in rows if not (r["generated_by"].get("model") and r["generated_by"].get("version") and r["review_status"] == REVIEW_STATUS
                                                                and r["mark"] == mark("proposal", r["generated_by"], r["written_on"], r["edited_on"]))])
    build.check_none("ministry issues: a listed issue has two signs or more, each with what it rests on, and two ways to solve it",
                     [f"{r['ministry']} {r['issue']}" for r in rows if r["listed"] and (len(r["signs"]) < FEWEST or len(r["ways"]) < 2 or any(not r[part] for sign, part in (("audit", "audits"), ("storting", "requests"), ("money", "chapters"), ("change", "lines"), ("priority", "priority")) if sign in r["signs"]))])
    build.check_none("ministry issues: they stand in the order the rule gives", [m for m in MINISTRIES if (own := sorted((r for r in rows if r["ministry"] == m), key=lambda r: r["position"])) != order(own)])
    build.notes[TABLE] = {"drafts": len(drafts), "shown": sum(r["listed"] for r in rows), "also_looked_at": sum(not r["listed"] for r in rows), "refused": refused, "reviewed": 0,
                          "what_the_gate_does_not_see": "whether the issues are the right ones, whether a source is about the issue it is tied to, and whether a proposal is wise"}
