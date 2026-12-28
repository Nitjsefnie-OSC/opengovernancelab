"""The issues a ministry should look at first, and the rule that puts them in order (issue #913).

A language model chose the issues, wrote why each matters and ways to solve it, and tied each to public sources (drafts of kind ``ministry_issues``).
Everything else is counted here from the build, so that a reader can see why an issue stands where it does and disagree. Five signs are looked for:

- ``audit``: Riksrevisjonen has found it, in an audit that names the ministry.
- ``storting``: Stortinget has asked the government to do something about it, this session, or in the last one when the ministry itself says it is not done.
- ``money``: the parts of the state budget it is tied to hold at least ``SHARE`` per cent of the ministry's spending. A chapter that mostly pays for other things counts
  only with the posts that are about the issue (``posts``), and not at all when it has none.
- ``change``: a count tied to it has moved at least ``MOVED`` per cent since the first year we have, or will by 2035 as the ages change.
- ``priority``: the ministry says in its own budget proposal that it is a goal or a concern.

The more signs, the higher it stands; with as many, the one with most money in its chapters comes first. An issue with fewer than ``FEWEST`` signs is not on
the list, and the page shows ``MOST``. An issue that is a choice between plans may also have ``topics``: what each plan costs, what speaks against it, what the law
says. Each point there names its own sources (``issuefacts``), and what was looked for and not found is said. Any issue may name further ``sources`` of the same kind,
for what its text says and the ties do not show. Neither gives a sign or moves anything. No model gives a score. The signs say that others have pointed at the issue, not that it matters most.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .issuefacts import Facts
from .kommunebrief import loose_digits, marking_faults
from .ministry import APART, MAIN, landing_of
from .ministrybrief import grade_faults
from .modeltext import mark
from .statebudget import SPENDING, TABLE as BUDGET_POSTS

KIND = "ministry_issues"   # a line of the drafts holds all of a ministry's
TABLE = "ministry_issue"
SIGNS = ("audit", "storting", "money", "change", "priority")
SHARE, MOVED, FEWEST, MOST = 5, 5, 2, 10
THEN = "2035"
KINDS_OF_POINT = ("analyse", "forslag")   # a point says what the sources mean, or proposes something; the page marks each
LISTS = ("signs", "audits", "findings", "requests", "chapters", "posts", "lines", "priority", "laws", "ways", "sources", "topics", "generated_by")   # the columns that hold JSON
TYPES = ("utfordring", "mulighet")
SPENDING_TERMS = re.compile(r", (?:kan (?:overføres|nyttes)|overslagsbevilgning).*")   # what the budget says after a post's name about how it may be spent
DEMANDS = "kommunekrav"   # the task of the workbench that asks for fewer demands on kommuner; any other task is an audit's


def _percent(now: float, before: float) -> float:
    return 100 * (now - before) / before


def movement(line: Mapping[str, Any]) -> dict[str, Any]:
    """How a count has moved since its first year, and how SSB's projected ages alone will move it to 2035 (null for a count without ages)."""
    first = min(line["years"])
    ahead = next((a["value"] for a in line["ahead"] or [] if a["alternative"] == MAIN and a["year"] == THEN), None)
    return {"id": line["id"], "from_year": first, "from": line["years"][first], "year": line["year"], "value": line["value"], "since": round(_percent(line["value"], line["years"][first]), 1),
            "ahead_year": None if ahead is None else THEN, "ahead": ahead, "until": None if ahead is None else round(_percent(ahead, line["value"]), 1)}


def _way(change: float | None) -> str | None:
    return None if change is None else "opp" if change > 0 else "ned" if change < 0 else "likt"


class Evidence:
    """What the build holds of each ministry, and the two source files the issues are tied to."""

    def __init__(self, rows: Callable[[str], Iterable[Mapping[str, Any]] | None], documents: Iterable[Mapping[str, Any]], requests: Iterable[Mapping[str, Any]], proposals: Iterable[Mapping[str, Any]],
                 facts: Facts | None = None) -> None:
        self.rows, self.pages, self.facts = rows, {}, facts or Facts((), lambda section: None)
        self.documents = {d["id"]: d for d in documents}
        self.requests = {r["id"]: r for r in requests}
        proposals = list(proposals)
        self.priorities = {r["id"]: r for r in proposals if r["type"] == "priority"}
        self.unfinished = {r["request"]: r for r in proposals if r["type"] == "unfinished"}
        self.session = max((r["session"] for r in self.requests.values()), default="")
        posts = [r for r in rows(BUDGET_POSTS) or () if r["side"] == SPENDING and r["post_group"] != APART]
        newest = max((r["year"] for r in posts), default=0)
        self.posts = {(r["chapter"], r["post"]): r for r in posts if r["year"] == newest}

    def page(self, ministry: str) -> dict[str, Any]:
        if ministry not in self.pages:
            self.pages[ministry] = landing_of(self.rows, ministry)
        return self.pages[ministry]


def _texts(issue: Mapping[str, Any]) -> list[str]:
    return [issue["title"], issue["why"], *(w[k] for w in issue["ways"] for k in ("field", "what", "gives", "costs")), *(w["needs"] for w in issue["ways"] if w.get("needs")),
            *(t for topic in issue.get("topics", ()) for t in (topic["title"], *(p["text"] for p in topic["points"]), topic.get("lacks")) if t)]


def _topics(issue: Mapping[str, Any], held: Facts) -> tuple[list[dict[str, Any]], list[str]]:
    """The points of each topic with the sources they rest on, and why they cannot be shown."""
    points = [p for topic in issue.get("topics", ()) for p in topic["points"]]
    faults = [f"point_without_a_source: {p['text'][:60]}" for p in points if not p["facts"]] + [f"unknown_kind_of_point: {p['kind']}" for p in points if p.get("kind", "analyse") not in KINDS_OF_POINT]
    faults += held.faults(i for p in points for i in p["facts"])
    if faults:
        return [], faults
    return [{"title": t["title"], "points": [{"text": p["text"], "kind": p.get("kind", "analyse"), "facts": [held.shown(i) for i in p["facts"]]} for p in t["points"]], "lacks": t.get("lacks")} for t in issue.get("topics", ())], []


def _row(draft: Mapping[str, Any], issue: Mapping[str, Any], held: Evidence) -> tuple[dict[str, Any], list[str]]:
    """One issue with what it rests on, and why it cannot be shown (none when it can)."""
    ministry, page, faults = draft["ministry"], held.page(draft["ministry"]), []
    audits, chapters, lines = ({a["id"]: a for a in page["audits"]}, {c["chapter"]: c for c in page["budget"]["chapters"]}, {r["id"]: r for r in page["lines"]})

    def known(what: str, ids: Iterable[str], have: Mapping[str, Any]) -> list[str]:
        ids = list(ids)
        faults.extend(f"unknown_{what}: {i}" for i in ids if i not in have)
        return [i for i in ids if i in have]
    faults += [f"digits_in_text: {t[:60]}" for t in _texts(issue) if loose_digits(t)]
    faults += [f"grade_told_of_ministry: {t[:60]}" for t in grade_faults(issue)]
    if issue["type"] not in TYPES:
        faults.append(f"unknown_type: {issue['type']}")
    if len({w["field"] for w in issue["ways"]}) < 2:
        faults.append("fewer_than_two_ways_from_different_fields")
    asked = []
    for i in known("request", issue["requests"], held.requests):
        request, open_ = held.requests[i], held.unfinished.get(i)
        if request["session"] != held.session and open_ is None:
            faults.append(f"request_not_said_to_be_open: {i}")
        asked.append({**{k: request[k] for k in ("id", "session", "number", "decided", "text", "url")}, "unfinished": open_ and {k: open_[k] for k in ("ministry", "page", "title", "url")}})
    moves = []
    for said in issue["lines"]:
        for i in known("line", [said["id"]], lines):
            moves.append(move := movement(lines[i]))
            if (_way(move["since"]), _way(move["until"])) != (said["since"], said["ahead"]):   # the text was written when the figures went the other way
                faults.append(f"figures_changed: {i}")
    found = known("audit", issue["audits"], audits)
    first = {}   # the place of the finding that is about this very issue, when an audit has several
    for a, start in issue.get("findings", {}).items():
        at = next((n for n, c in enumerate(audits[a]["conclusions"]) if " ".join([c["text"], *c["items"]]).startswith(start)), None) if a in found else None
        if at is None:
            faults.append(f"finding_not_in_audit: {a}")
        else:
            first[a] = at
    paid = known("chapter", issue["chapters"], chapters)
    picked = issue.get("posts", {})   # of a chapter that mostly pays for other things: the posts that are about this issue, or none
    faults += [f"posts_of_a_chapter_not_named: {c}" for c in picked if c not in issue["chapters"]]
    known("post", [f"{c}-{n}" for c, some in picked.items() for n in some], {f"{c}-{n}" for c, n in held.posts})
    posts = [{"chapter": c, "post": n, "title": SPENDING_TERMS.sub("", post["post_title"]), "amount": post["amount"]} for c in paid for n in picked.get(c, ()) if (post := held.posts.get((c, n)))]
    laws = known("law", issue["laws"], held.documents)
    faults += [f"law_not_in_force: {i}" for i in laws if not held.documents[i]["in_force_state"].startswith("in_force")]
    own = [held.priorities[i] for i in known("priority", [issue["priority"]] if issue["priority"] else [], held.priorities)]
    faults += [f"priority_of_another_ministry: {p['id']}" for p in own if p["ministry"] != ministry]
    if issue.get("task") not in (None, DEMANDS):
        faults.append(f"unknown_task: {issue['task']}")
    topics, wrong = _topics(issue, held.facts)
    behind = issue.get("sources", [])   # what the text rests on besides the ties: quotes and figures, which give no sign
    unheld = held.facts.faults(behind)
    faults += wrong + unheld
    amount = sum(chapters[c]["now"] for c in paid if c not in picked) + sum(p["amount"] for p in posts)
    share = round(100 * amount / page["budget"]["now"], 1) if page["budget"]["now"] else 0
    signs = {"audit": any(audits[a]["conclusions"] for a in found), "storting": bool(asked), "money": share >= SHARE, "priority": bool(own),
             "change": any(abs(m["since"]) >= MOVED or abs(m["until"] or 0) >= MOVED for m in moves)}
    return {
        "ministry": ministry, "issue": issue["id"], "type": issue["type"], "title": issue["title"], "why": issue["why"], "signs": [s for s in SIGNS if signs[s]],
        "audits": found, "findings": first, "requests": asked, "chapters": paid, "posts": {c: [p for p in posts if p["chapter"] == c] for c in paid if c in picked}, "amount": amount, "share": share, "lines": moves,
        "priority": {k: own[0][k] for k in ("quote", "page", "title", "url")} if own else None,
        "laws": [{"document_id": i, "title": held.documents[i]["short_title"] or held.documents[i]["title"]} for i in laws], "ways": [{**{k: w[k] for k in ("field", "what", "gives", "costs")}, "needs": w.get("needs"), "today": bool(w.get("today"))} for w in issue["ways"]],
        "sources": [] if unheld else [held.facts.shown(i) for i in behind], "topics": topics,
        "task": issue.get("task") or (next(iter(found), "").rpartition(":")[2] or None), "written_on": draft["written_on"], "edited_on": draft.get("edited_on"), "generated_by": draft["generated_by"],
        "review_status": draft["review_status"], "mark": mark("proposal", draft["generated_by"], draft["written_on"], draft.get("edited_on")),
    }, faults


def order(rows: Iterable[Mapping[str, Any]], signs: Iterable[str] = SIGNS) -> list[Mapping[str, Any]]:
    """The rows in the order the rule gives when these signs count. ``ministry_issues.js`` does the same when a reader turns a sign off."""
    counted = set(signs)
    return sorted(rows, key=lambda r: (-len(counted & set(r["signs"])), -r["amount"], r["issue"]))


def rows_of(drafts: Iterable[Mapping[str, Any]], held: Evidence) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Every issue that can be shown, with its place in its ministry's list, and those that cannot, each with the reasons."""
    out: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for draft in drafts:
        page = held.page(draft["ministry"])
        lacks = [part for part in ("audits", "budget", "lines") if page[part] is None]
        reasons = marking_faults(draft) or [f"not_in_build: {part}" for part in lacks] or ([] if page["budget"]["year"] == draft["budget_year"] else [f"budget_is_of_another_year: {page['budget']['year']}"])
        if reasons:
            refused.append({"ministry": draft["ministry"], "issue": None, "reasons": reasons})
            continue
        rows = []
        for issue in draft["issues"]:
            row, faults = _row(draft, issue, held)
            if faults:
                refused.append({"ministry": draft["ministry"], "issue": issue["id"], "reasons": faults})
            else:
                rows.append(row)
        out += [{**row, "position": at, "listed": len(row["signs"]) >= FEWEST and at <= MOST} for at, row in enumerate(order(rows), 1)]
    return out, refused
