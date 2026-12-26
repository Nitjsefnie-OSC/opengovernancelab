"""The page "Lovendringer": four steps towards a change in the law, the nearest first, each row in the step its own source gives it."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from test_portal_coming_changes import entry, part
from test_rundskriv_comments_portal import find, render, text

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page's own code")

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
NOW = 4_102_488_000_000  # 1 January 2100, at noon in UTC
LAW = {"document_id": "law:2001-01-01-1", "as_written": "prøveloven"}
SIGNS = {"laws": [], "service_words": [], "kommune_words": [], "may_concern_kommuner": False, "review_status": "unreviewed"}


def bill(case_id: str = "storting:case:1", state: str = "in_storting", events: tuple[str, ...] = (), **more) -> dict:
    return {"case_id": case_id, "state": state, "title": "Endringer i prøveloven", "reference": None, "url": f"https://www.stortinget.no/?p={case_id[-1]}", "session": "2099-2100", "documents": [],
            "events": [{"code": "X", "step": f"Steg {d}", "date": d} for d in events], **SIGNS, **more}


def consultation(ident: str, deadline: str | None, **more) -> dict:
    return {"id": ident, "title": "Forslag om prøving", "url": f"https://www.regjeringen.no/{ident}/", "ministry": "Kunnskapsdepartementet", "published": "2099-12-01", "deadline": deadline, "list_saved": "2099-12-31",
            "summary": None, "status_as_written": None, **SIGNS, **more}


def sort(scope: str = "alle", area: str | None = None, coming=(), bills=(), sent=(), areas=(), types=()) -> dict:
    """What sorted() puts in each step, by the key of the row, and what several() counts across them."""
    given = {"coming": list(coming), "bills": list(bills), "hearings": {"storting_hearings": [], "ministry_consultations": list(sent)}, "areas": list(areas), "types": list(types)}
    code = """(a => { const s = lawChanges.sorted(a.given, a.scope, a.area, a.now);
      return el("p", {}, JSON.stringify({ dated: s.dated.map(e => e.date), undated: s.undated.length, bills: s.bills.map(b => [b.case_id.slice(-1), b.next && b.next.date, b.last && b.last.step]),
        passed: s.passed.map(b => b.case_id.slice(-1)), open: s.open.map(h => h.id), several: lawChanges.several(s) })); })"""
    return json.loads(text(render(code, {"given": given, "scope": scope, "area": area, "now": NOW})))


def test_a_change_whose_day_has_come_is_no_longer_on_its_way():
    assert sort(coming=[entry(date="2100-01-01"), entry(date="2099-06-01"), entry(date="2100-01-02"), entry(date=None)]) | {"several": []} == {
        "dated": ["2100-01-02"], "undated": 1, "bills": [], "passed": [], "open": [], "several": []}


def test_bills_stand_by_their_next_day_and_a_step_that_is_planned_is_not_said_to_be_reached():
    found = sort(bills=[bill("c:1"), bill("c:2", events=("2099-12-01", "2100-03-01")), bill("c:3", events=("2099-11-01", "2100-02-01", "2100-02-09")), bill("c:4", "not_announced", events=("2099-12-20",))])
    assert found["bills"] == [["3", "2100-02-01", "Steg 2099-11-01"], ["2", "2100-03-01", "Steg 2099-12-01"], ["1", None, None]] and found["passed"] == ["4"]


def test_only_open_consultations_are_open_and_the_nearest_deadline_is_first():
    assert sort(sent=[consultation("b", "2100-02-01"), consultation("late", "2099-12-31"), consultation("a", "2100-01-05"), consultation("none", None)])["open"] == ["a", "b"]


def test_a_kommune_sees_what_may_concern_kommuner_and_nothing_else():
    rows = {"coming": [entry(date="2100-02-02"), entry(date="2100-03-03", levels=[])], "bills": [bill("c:1"), bill("c:2", may_concern_kommuner=True)], "sent": [consultation("a", "2100-01-05"), consultation("b", "2100-01-06", may_concern_kommuner=True)]}
    everything, kommune = sort(**rows), sort("kommune", **rows)
    assert (len(everything["dated"]), len(everything["bills"]), everything["open"]) == (2, 2, ["a", "b"])
    assert (kommune["dated"], [b[0] for b in kommune["bills"]], kommune["open"]) == (["2100-02-02"], ["2"], ["b"])


def test_a_service_area_is_tied_by_the_laws_it_rests_on_and_a_title_also_by_the_words_for_a_service():
    areas, types = [{"id": "service_area:prøving", "laws": [{"document_id": "law:2001-01-01-1"}]}, {"id": "service_area:annet", "laws": []}], [{"id": "service_type:prøve", "service_area_id": "service_area:annet"}]
    rows = {"areas": areas, "types": types, "coming": [entry(date="2100-02-02"), entry(date="2100-02-03", document_id="law:1999-01-01-9")],
            "bills": [bill("c:1", laws=[LAW]), bill("c:2", service_words=[{"service_type_id": "service_type:prøve"}]), bill("c:3")]}
    first, other = sort(area="service_area:prøving", **rows), sort(area="service_area:annet", **rows)
    assert (first["dated"], [b[0] for b in first["bills"]]) == (["2100-02-02"], ["1"]) and (other["dated"], [b[0] for b in other["bills"]]) == ([], ["2"])


def test_a_law_is_told_of_as_changing_in_several_steps_only_when_two_steps_name_it():
    twice = sort(coming=[entry(date="2100-02-02"), entry(date=None)])
    assert twice["several"] == []
    across = sort(coming=[entry(date="2100-02-02")], bills=[bill(laws=[LAW])], sent=[consultation("a", "2100-01-05", laws=[LAW])])
    assert across["several"] == [{"id": LAW["document_id"], "name": "Prøveloven", "adopted": 1, "bills": 1, "open": 1}]


def test_a_row_says_what_is_done_to_the_document_and_marks_a_possible_duty():
    node = render("lawChanges.changeRow", entry(parts=[part(), part(id="q"), part(id="r", change="add")]))
    said = " ".join(text(node).split())
    assert "2 deler endres, 1 del er ny" in said and "kan gi kommunen en plikt" in said and "Ikke validert" in said
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "#document/law%3A2001-01-01-1" in hrefs and any(h.startswith("#kommende-endringer/kommune/law%3A2001-01-01-1/2999-01-01") for h in hrefs)
    assert "plikt" not in text(render("lawChanges.changeRow", entry(levels=[])))
    assert "kan være i kraft før" in text(render("lawChanges.changeRow", entry(parts=[part(timing="effect")])))


def test_a_bill_links_to_the_case_and_its_papers_and_says_when_no_day_is_set():
    papers = [{"kind": "regjering", "text": "Prop. 1 L", "url": "https://www.regjeringen.no/prop-1/"}, {"kind": "annet", "text": "Noe annet", "url": "https://www.stortinget.no/annet"}]
    node = render("lawChanges.billRow", {"__args": [{**bill(documents=papers), "next": None, "last": None}, [], NOW]})
    hrefs = [a["attrs"]["href"] for a in find(node, "a")]
    assert "https://www.stortinget.no/?p=1" in hrefs and "https://www.regjeringen.no/prop-1/" in hrefs and "https://www.stortinget.no/annet" not in hrefs
    assert "ikke satt opp neste dato" in text(node)


@pytest.mark.parametrize(("title", "shown"), [
    ("Representantforslag fra stortingsrepresentantene Første Prøve og Andre Prøve om endringer i prøveloven", "Representantforslag om endringer i prøveloven"),
    ("Representantforslag fra stortingsrepresentant Første Prøve om lov om prøving", "Representantforslag om lov om prøving"),
    ("Endringer i prøveloven (prøving om natten)", "Endringer i prøveloven (prøving om natten)")])
def test_a_members_bill_is_named_by_its_matter(title, shown):
    assert text(render("(t => el('p', {}, lawChanges.matter(t)))", {"__args": [title]})) == shown


def test_every_older_address_is_still_an_address_and_the_page_promises_nothing_of_the_eu():
    routes = (SRC / "share.js").read_text("utf-8")
    assert all(re.search(rf'"?{name}"?\s*:', routes) or f'"{name}"' in routes for name in ("horinger", "kommende-endringer", "changes", "changed-sections"))
    page = (SRC / "lawchanges.js").read_text("utf-8")
    assert "#horinger" in page and "Si din mening" in page and not re.search(r"\bE[UØ]S?\b", page)
