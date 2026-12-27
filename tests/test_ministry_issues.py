"""The issues a ministry should look at first: the rule that counts and orders them, the gate, the answer, the plain page and the view. No network.

The figures are the small made-up ones of test_ministry.py; the last tests read the drafts and the source files in the repository.
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from ogl_publish import plainpages
from ogl_publish.api import Api
from ogl_publish.build import Input, sha256_of
from ogl_publish.export import export
from ogl_publish.kommunebrief import loose_digits, marking_faults
from ogl_publish.ministry import LINES, MINISTRIES
from ogl_publish.ministrybrief import grade_faults
from ogl_publish.ministryissue import FEWEST, KIND, MOST, SIGNS, Evidence, order, rows_of
from ogl_publish.steps import ministryissue as step, modeltext
from ogl_publish.store import load

from test_ministry import DRAFTS, FIN, HOD, ROOT, built, failed
from test_plain_pages import ki_lines_without_a_source
from test_publish import AI_DRAFT, REASONS, get
from test_rundskriv_comments_portal import find, needs_node, render, text

OLD, NEW = "storting:decision:1", "storting:decision:2"
MADE = {"model": "Prøvemodell", "version": "1"}
WAY = {"gives": "Mer tid.", "costs": "Mer arbeid."}
PROPOSAL = {"page": 14, "title": "Prop. 1 S", "url": step.KUDOS + "prove"}


def request(id_: str, session: str) -> dict:
    return {"id": id_, "session": session, "number": 7, "decided": "2026-11-01", "text": f"Stortinget ber om noe ({session}).", "case_title": "Sak", "url": step.STORTINGET + id_, "read_on": "2026-12-27"}


REQUESTS = [request(OLD, "2025-2026"), request(NEW, "2026-2027")]
PROPOSALS = [{"type": "priority", "id": f"{HOD}:koe", "ministry": HOD, "quote": "Køene skal ned.", "read_on": "2026-12-27", **PROPOSAL},
             {"type": "priority", "id": f"{FIN}:skatt", "ministry": FIN, "quote": "Skatten skal være enkel.", "read_on": "2026-12-27", **PROPOSAL},
             {"type": "unfinished", "id": f"{HOD}:{OLD}", "request": OLD, "session": "2025-2026", "number": 7, "ministry": HOD, "read_on": "2026-12-27", **PROPOSAL}]


def issue(id_: str, **ties) -> dict:
    return {"id": id_, "type": "utfordring", "title": f"Sak om {id_}", "why": "Køen er lang.", "audits": [], "requests": [], "chapters": [], "lines": [], "priority": None, "laws": [],
            "ways": [{"field": "Teknologi", "what": "Følg opp hjemme.", **WAY}, {"field": "Regler", "what": "Gjør henvisningen enklere.", **WAY}], **ties}


def draft(*issues: dict, **changed) -> dict:
    return {"id": f"{KIND}-{HOD}", "kind": KIND, "ministry": HOD, "written_on": "2026-12-27", "budget_year": 2027, "generated_by": MADE, "review_status": "unreviewed", "issues": list(issues), **changed}


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    return built(tmp_path_factory.mktemp("issues"))


@pytest.fixture(scope="module")
def held(base) -> Evidence:
    return Evidence(base.rows, base.rows("document"), REQUESTS, PROPOSALS)


def shown(held: Evidence, *issues: dict, **changed) -> dict[str, dict]:
    rows, refused = rows_of([draft(*issues, **changed)], held)
    assert refused == []
    return {r["issue"]: r for r in rows}


def why_not(held: Evidence, *issues: dict, **changed) -> list[str]:
    rows, refused = rows_of([draft(*issues, **changed)], held)
    assert rows == []
    return refused[0]["reasons"]


# --- the signs and the order ----------------------------------------------------------------------------------------

def test_each_sign_is_counted_from_what_the_build_holds(held):
    budget = held.page(HOD)["budget"]
    chapter = next(c for c in budget["chapters"] if c["now"] >= 0.05 * budget["now"])
    rows = shown(held, issue("alle", audits=["storting:audit:7"], requests=[OLD, NEW], chapters=[chapter["chapter"]], lines=[{"id": "liggedoegn", "since": _went(held)[0], "ahead": _went(held)[1]}], priority=f"{HOD}:koe"),
                 issue("ingen"))
    row = rows["alle"]
    assert row["signs"] == list(SIGNS) and row["listed"] and row["position"] == 1 and row["amount"] == chapter["now"] and row["task"] == "7"
    assert [r["unfinished"] and r["unfinished"]["ministry"] for r in row["requests"]] == [HOD, None] and row["priority"]["quote"] == "Køene skal ned."
    assert rows["ingen"]["signs"] == [] and not rows["ingen"]["listed"] and rows["ingen"]["task"] is None


def _went(held: Evidence) -> tuple[str | None, str | None]:
    from ogl_publish.ministryissue import _way, movement
    move = movement(next(x for x in held.page(HOD)["lines"] if x["id"] == "liggedoegn"))
    return _way(move["since"]), _way(move["until"])


def test_an_audit_with_several_findings_gives_the_one_that_is_about_the_issue(base):
    audits = [{**r, "conclusions": ["Noe annet.", "Køen vokser."]} if r["id"] == "storting:audit:7" else r for r in base.rows("ministry_audit")]
    held = Evidence(lambda name: audits if name == "ministry_audit" else base.rows(name), base.rows("document"), REQUESTS, PROPOSALS)
    assert shown(held, issue("sak", audits=["storting:audit:7"], findings={"storting:audit:7": "Køen"}))["sak"]["findings"] == {"storting:audit:7": 1}


def test_most_signs_first_then_most_money_then_the_name_and_a_sign_can_be_left_out():
    rows = [{"issue": i, "signs": s, "amount": n} for i, s, n in (("b", ["audit", "money"], 5), ("a", ["audit", "money"], 5), ("c", ["storting", "priority"], 9), ("d", ["audit", "storting", "priority"], 0))]
    assert [r["issue"] for r in order(rows)] == ["d", "c", "a", "b"]
    assert [r["issue"] for r in order(rows, ["audit", "money"])] == ["a", "b", "d", "c"]


def test_the_list_stops_at_ten_and_has_no_issue_with_fewer_than_two_signs(held):
    two = {"audits": ["storting:audit:7"], "priority": f"{HOD}:koe"}
    rows = shown(held, *({**issue(f"sak-{n:02}", **two), "title": "Sak"} for n in range(MOST + 2)), issue("en", audits=["storting:audit:7"]))
    assert sum(r["listed"] for r in rows.values()) == MOST and len(rows["en"]["signs"]) == FEWEST - 1 and not rows["en"]["listed"]
    assert sorted(r["position"] for r in rows.values()) == list(range(1, MOST + 4))


# --- what is left out -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("ties, reason", [
    ({"audits": ["storting:audit:99"]}, "unknown_audit: storting:audit:99"),
    ({"audits": ["storting:audit:7"], "findings": {"storting:audit:7": "Noe annet"}}, "finding_not_in_audit: storting:audit:7"),
    ({"requests": ["storting:decision:9"]}, "unknown_request: storting:decision:9"),
    ({"chapters": ["9999"]}, "unknown_chapter: 9999"),
    ({"lines": [{"id": "finnes-ikke", "since": "opp", "ahead": None}]}, "unknown_line: finnes-ikke"),
    ({"laws": ["law:1800-01-01-1"]}, "unknown_law: law:1800-01-01-1"),
    ({"priority": f"{FIN}:skatt"}, f"priority_of_another_ministry: {FIN}:skatt"),
    ({"task": "noe"}, "unknown_task: noe"),
    ({"type": "problem"}, "unknown_type: problem"),
    ({"why": "Køen er på 40 dager."}, "digits_in_text: Køen er på 40 dager."),
    ({"why": "Riksrevisjonen sier det er kritikkverdig."}, "grade_told_of_ministry"),
    ({"ways": [{"field": "Regler", "what": "En.", **WAY}, {"field": "Regler", "what": "To.", **WAY}]}, "fewer_than_two_ways_from_different_fields"),
])
def test_an_issue_that_rests_on_something_not_held_is_left_out_with_the_reason(held, ties: dict, reason: str):
    assert [r for r in why_not(held, issue("sak", **ties)) if r.startswith(reason)]


def test_an_issue_waits_when_a_count_has_turned_since_the_text_was_written(held):
    since, ahead = _went(held)
    turned = {"opp": "ned", "ned": "opp", "likt": "opp"}[since]
    assert why_not(held, issue("sak", lines=[{"id": "liggedoegn", "since": turned, "ahead": ahead}])) == ["figures_changed: liggedoegn"]


def test_a_request_from_an_earlier_session_counts_only_when_a_ministry_says_it_is_not_done(base):
    held = Evidence(base.rows, base.rows("document"), REQUESTS, [r for r in PROPOSALS if r["type"] == "priority"])
    assert why_not(held, issue("sak", requests=[OLD])) == [f"request_not_said_to_be_open: {OLD}"] and shown(held, issue("sak", requests=[NEW]))["sak"]["signs"] == ["storting"]


def test_all_wait_when_the_budget_is_of_another_year_or_a_part_was_not_fetched(held):
    assert why_not(held, issue("sak"), budget_year=2026) == ["budget_is_of_another_year: 2027"]
    assert why_not(Evidence(lambda name: None, [], REQUESTS, PROPOSALS), issue("sak")) == [f"not_in_build: {part}" for part in ("audits", "budget", "lines")]


# --- the build, the answer, the export, the plain page and the view ----------------------------------------------------

LISTED, NAMED = issue("koe", audits=["storting:audit:7"], requests=[OLD], priority=f"{HOD}:koe"), issue("bare-en", priority=f"{HOD}:koe")


def with_issues(folder: Path, line: dict):
    build = built(folder)
    for name, rows in ((step.REQUESTS, REQUESTS), (step.PROPOSALS, PROPOSALS), (modeltext.INPUT, [AI_DRAFT, *REASONS, line])):
        path = folder / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
        build.inputs[:] = [i for i in build.inputs if i.name != name] + [Input(name=name, path=str(path), source="prøve", licence="NLOD", licence_verified=False, attribution="Prøve")]
        build.input_sha256[name] = sha256_of(path)
    step.run(build, {})
    return build


@pytest.fixture(scope="module")
def served(tmp_path_factory) -> tuple[Path, Api]:
    folder = tmp_path_factory.mktemp("served-issues")
    build = with_issues(folder, draft(NAMED, LISTED))
    assert failed(build) == [] and build.notes["ministry_issue"]["shown"] == 1 and build.notes["ministry_issue"]["also_looked_at"] == 1
    database = load(build.write(folder / "builds"), folder / "served")
    export(database, folder / "dist", ROOT / "site" / "portal")
    return folder / "dist", Api(database)


def answer(api: Api, name: str) -> dict:
    from urllib.parse import quote
    return get(api, "/v1/ministries/" + quote(name))


def test_the_answer_and_the_file_have_the_issues_in_order_with_their_marks(served):
    dist, api = served
    body = answer(api, HOD)
    assert [(r["issue"], r["listed"]) for r in body["data"]["issues"]] == [("koe", True), ("bare-en", False)] and any("chosen by a language model" in c for c in body["caveats"])
    assert all(r["review_status"] == "unreviewed" and r["generated_by"] == MADE and r["mark"].endswith("Ikke validert.") for r in body["data"]["issues"])
    assert all(json.loads(f.read_text("utf-8"))["issues"] is None for f in (dist / "data" / "ministry").glob("*") if not f.name.startswith("helse"))
    assert json.loads(next((dist / "data" / "ministry").glob("helse*")).read_text("utf-8"))["issues"] == body["data"]["issues"]


def test_a_line_without_its_mark_stops_the_build(tmp_path: Path):
    assert "ministry issues: every line names its model and version, its day and review_status unreviewed" in failed(with_issues(tmp_path, draft(LISTED, review_status="reviewed")))


def test_the_plain_page_has_the_sources_own_words_and_a_mark_on_every_line_ai_wrote(served):
    page = (served[0] / "les" / plainpages.ministry_file(HOD)).read_text("utf-8")
    own = page[page.index('<h2 id="saker">'):page.index("KI-oppsummeringen er ikke med")] if "KI-oppsummeringen er ikke med" in page else page[page.index('<h2 id="saker">'):page.index('<h2 id="ki">')]
    assert "viktigst" not in own.lower() and "Saker å se på først" in own   # the count says who has pointed at an issue, not how much it matters
    assert "Prøvemodell 1, 27.12.2026" in own and "[Ikke validert]" in own and "1. Sak om koe" in own and "bare-en" not in own
    assert "«Ventetiden er for lang.»" in own and "«Køene skal ned.»" in own and "Stortinget ber om noe (2025-2026)." in own and "skriver at arbeidet ikke er ferdig" in own and "3 av 5 tegn" in own
    assert own.count("[Forslag fra KI]") == 2 and own.count("[Analyse fra KI]") == 1 and ki_lines_without_a_source(own) == []


@needs_node
def test_the_box_says_what_ai_chose_what_was_counted_and_what_each_source_says(served):
    data = answer(served[1], HOD)["data"]
    box = render("ministryIssues.draw", {"__args": [HOD, data]})
    words = text(box)
    assert "viktigst" not in words.lower() and "Saken å se på først" in words
    assert "Prøvemodell" in words and "Ikke validert" in words and "KI har valgt sakene, koblet kildene til dem" in words and "Rekkefølgen er en telling" in words
    assert "3 av 5 tegn: Riksrevisjonen, Stortinget, Eget mål" in words and "«Ventetiden er for lang.»" in words and "side 14 i PDF-en" in words and "Listen har færre enn ti saker" in words
    assert "Dette har vi ikke funnet for saken: kapitler som til sammen er minst 5 prosent av departementets utgifter og et tall fra SSB som har endret seg minst 5 prosent, eller ventes å gjøre det til 2035." in words
    assert "Sak om bare-en (1 av 5 tegn)" in words and len(find(box, "input")) == len(SIGNS)
    links = [a["attrs"]["href"] for a in find(box, "a")]
    assert f"#arbeidsbenk/departement/{'Helse-%20og%20omsorgsdepartementet'}/sak-koe" in links and step.KUDOS + "prove" in links and step.STORTINGET + OLD in links


@needs_node
def test_there_is_no_box_without_a_mark_or_without_a_listed_issue(served):
    data = answer(served[1], HOD)["data"]
    unmarked = copy.deepcopy(data)
    for r in unmarked["issues"]:
        r["generated_by"] = None
    for m in (unmarked, {**data, "issues": None}, {**data, "issues": data["issues"][1:]}):
        assert render("ministryIssues.draw", {"__args": [HOD, m]}) is None


@needs_node
@pytest.mark.parametrize("signs", [list(SIGNS), ["audit", "money"], ["storting"], ["change", "priority", "storting"]])
def test_the_page_orders_by_the_same_rule_as_the_build(signs: list[str]):
    rows = [{"issue": f"s{n:02}", "signs": [s for k, s in enumerate(SIGNS) if n >> k & 1], "amount": n * 7 % 5} for n in range(32)]
    said = render("((rows, on) => el('p', {}, ministryIssues.order(rows, on).map(r => r.issue).join(' ')))", {"__args": [rows, signs]})
    assert text(said).split() == [r["issue"] for r in order(rows, signs)]


# --- what is in the repository -------------------------------------------------------------------------------------------

def lines_of(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def test_the_issues_in_the_repository_are_marked_and_tied_to_what_the_source_files_hold():
    drafts = [d for d in lines_of(DRAFTS) if d["kind"] == KIND]
    requests, proposals = {r["id"]: r for r in lines_of(step.REQUESTS_FILE)}, lines_of(step.PROPOSALS_FILE)
    priorities, unfinished = {r["id"]: r for r in proposals if r["type"] == "priority"}, {r["request"] for r in proposals if r["type"] == "unfinished"}
    newest, counts = max(r["session"] for r in requests.values()), {x["id"] for x in LINES}
    assert sorted(d["ministry"] for d in drafts) == sorted(MINISTRIES)
    for d in drafts:
        assert marking_faults(d) == [] and len({i["id"] for i in d["issues"]}) == len(d["issues"]), d["ministry"]
        for i in d["issues"]:
            words = [i["title"], i["why"], *(w[k] for w in i["ways"] for k in ("field", "what", "gives", "costs"))]
            assert [t for t in words if loose_digits(t)] == [] and grade_faults(i) == [] and len({w["field"] for w in i["ways"]}) >= 2, (d["ministry"], i["id"])
            assert all(r in requests and (requests[r]["session"] == newest or r in unfinished) for r in i["requests"]), (d["ministry"], i["id"])
            assert i["priority"] is None or priorities[i["priority"]]["ministry"] == d["ministry"], (d["ministry"], i["id"])
            assert {x["id"] for x in i["lines"]} <= counts, (d["ministry"], i["id"])


def test_the_script_says_which_sentence_and_which_request_no_longer_stand_on_their_page():
    spec = importlib.util.spec_from_file_location("ministry_priorities", ROOT / "scripts" / "ministry_priorities.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    rows = [r for r in PROPOSALS if r["ministry"] == HOD]
    assert script.faults_of(rows, {14: "Vedtak 7 Nei. Kø-\nene skal", 15: "ned."}) == []
    assert script.faults_of(rows, {14: "Vedtak 17 Nei.", 15: "Køene skal ned."}) == [f"{HOD}:{OLD}: request 7 is not on page 14"]
    assert script.faults_of(rows, {13: "Køene skal ned. 7"}) == [f"{HOD}:koe: the sentence is not on page 14", f"{HOD}:{OLD}: request 7 is not on page 14"]
