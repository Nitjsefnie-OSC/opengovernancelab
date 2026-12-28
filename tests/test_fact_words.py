"""The source's own words for a fact, looked up when the build runs (issue #669). Nothing is fetched here."""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from ogl_publish import factwords
from ogl_publish.build import BuildFailed
from ogl_publish.factwords import Words, faults, is_place, key, rows_with, sentence_with
from ogl_publish.kommunebrief import check, proof_faults

from test_kommune_brief import figures, held, with_briefs  # noqa: F401
from test_rundskriv_comments_portal import needs_node, render, text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fact_words  # noqa: E402

DRAFTS = ROOT / "core" / "publish" / "drafts" / "model_drafts.jsonl"
URL = "https://example.no/budsjett"   # the address of the fact "bygg" in the small brief
PLACE = {"words": ["vedtar et nytt bygg"]}
SAID = "Kommunestyret vedtar et nytt bygg."


def looking(*places: dict) -> dict:
    """The small brief, with the fact "bygg" looked up in the places."""
    brief = held()
    del brief["facts"]["bygg"]["passages"]
    brief["facts"]["bygg"]["find"] = list(places)
    return brief


def read(words: list[str] | None, place: dict = PLACE, why: str | None = None, day: str | None = "2026-12-27") -> dict:
    return {"key": key(URL, place), "url": place.get("url", URL), "words": words, "read_on": day, "why": why}


def bygg(row: dict) -> dict:
    return next(f for f in row["facts"] if f["id"] == "bygg")


# --- what a sentence and a line are ---------------------------------------------------------------------------------------

def test_the_whole_sentence_is_shown_and_never_the_fragment_alone():
    page = ["Budsjett 2027", "Planen er stram. Kommunestyret vedtar et nytt\u00a0bygg, 3. mai 2027.12 Det koster mye."]
    assert sentence_with(page, "vedtar et nytt bygg") == "Kommunestyret vedtar et nytt bygg, 3. mai 2027.", "without the number of the footnote"
    assert sentence_with(["5.1 Nye bygg Kommunestyret vedtar et nytt bygg."], "Kommunestyret vedtar") == SAID, "a heading is no part of the sentence"
    assert sentence_with(page, "river et bygg") is None


def test_a_fragment_that_fits_two_places_proves_nothing():
    assert sentence_with(["Vi bygger nå. Vi bygger siden."], "bygger") is None
    assert sentence_with(["Vi bygger nå.", "Vi bygger nå."], "bygger") == "Vi bygger nå.", "the same sentence twice is one"
    lines = ["3336 Rollag 5", "33361 Rollag 4"]
    assert rows_with(lines, "3336") is None and rows_with(lines, "3336", every=True) == lines


def test_a_line_of_a_table_is_shown_whole():
    assert rows_with(["Bø", "Bømlo"], "Bø") == ["Bø"], "a line that is the name and nothing more"
    assert rows_with(["Nr | Navn | Sone", " | | Rollag | 5 | "], "Rollag") == ["Rollag | 5"]


# --- the gate ---------------------------------------------------------------------------------------------------------------

def test_the_words_the_program_found_stand_beside_the_fact_with_the_day_and_the_other_place(figures):  # noqa: F811
    other = {"url": "https://example.no/tabell.csv", "title": "Tabellen", "rows": ["Bygg | 12"]}
    row, reasons = check(looking(PLACE, other), figures, words=Words([read([SAID]), read(["Bygg | 12"], other, day="2026-12-25")]))
    fact = bygg(row)
    assert reasons == [] and fact["passages"] == [SAID, "Bygg | 12"] and (fact["proof"], fact["no_proof"]) == ("words", None)
    assert fact["read_on"] == "2026-12-25", "the oldest of the days"
    assert fact["also"] == [{"title": "Tabellen", "url": "https://example.no/tabell.csv"}]


@pytest.mark.parametrize("given, why", [([], "not_read"), ([read(None, why="not_found", day=None)], "not_found")])
def test_a_fact_whose_source_did_not_give_the_words_says_so(figures, given, why):  # noqa: F811
    row, reasons = check(looking(PLACE), figures, words=Words(given))
    assert reasons == [] and (bygg(row)["proof"], bygg(row)["no_proof"], bygg(row)["passages"]) == (None, why, [])


def test_half_a_proof_is_none(figures):  # noqa: F811
    row, _ = check(looking(PLACE, {"words": ["står ikke der"]}), figures, words=Words([read([SAID])]))
    assert bygg(row)["passages"] == [] and bygg(row)["no_proof"] == "not_read"


TABLES = {
    "kommune_outlook_measure": [{"id": "dsb-ros", "asked": "Når ble analysen gjort?"}],
    "kommune_outlook_figure": [{"measure_id": "dsb-ros", "region_code": "0301", "text": "2024"}, {"measure_id": "dsb-ros", "region_code": "9999", "text": "2019"}],
    "ministry_consultation": [{"id": "c1", "title": "Høring om bygg", "deadline": "2027-03-19", "list_saved": "2026-12-25"}],
    "section": [{"id": "s1", "document_id": "law:x", "number": "11", "text": "Et organ kan bruke systemer.\nDet skal si fra.", "lovdata_url": "https://lovdata.no/x/§11"}],
    "document": [{"id": "law:x", "title": "Lov om prøver", "short_title": "Prøveloven", "eli": "https://lovdata.no/x", "in_force_state": "not_in_force", "date_in_force_raw": "Kongen bestemmer"}],
}
LAW = {"section_id": "s1", "words": ["kan bruke systemer"], "in_force_state": "not_in_force"}


def test_what_the_build_holds_is_looked_up_there(figures):  # noqa: F811
    words = Words(rows=lambda name: TABLES.get(name, []), answered_on="2026-12-24")
    row, reasons = check(looking({"answers": ["dsb-ros"]}), figures, words=words)
    assert reasons == [] and bygg(row)["passages"] == ["Når ble analysen gjort? 2024"] and bygg(row)["read_on"] == "2026-12-24"
    row, reasons = check(looking(LAW, {"consultation": "c1"}), figures, words=words)
    assert reasons == [] and bygg(row)["passages"] == ["Et organ kan bruke systemer.", "I kraft fra: Kongen bestemmer", "Høring om bygg Frist: 2027-03-19"]
    assert bygg(row)["also"] == [{"title": "Prøveloven § 11", "url": "https://lovdata.no/x/§11"}]


def test_a_law_that_has_come_into_force_takes_the_summary_out(figures):  # noqa: F811
    """The sentence says that the law does not apply yet, so it would be wrong, and not only without proof."""
    now = {**TABLES, "document": [{**TABLES["document"][0], "in_force_state": "in_force"}]}
    row, reasons = check(looking(LAW), figures, words=Words(rows=lambda name: now.get(name, [])))
    assert row is None and reasons == ["law_in_another_state: bygg"]


# --- the hard check ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fact, wrong", [
    ({}, ["fact_without_proof"]), ({"passages": []}, ["fact_without_proof"]), ({"passages": [SAID]}, []), ({"ssb": {"contents": ["KOSx"]}}, []), ({"find": [PLACE]}, []),
    ({"no_proof": "refused"}, []), ({"no_proof": "not_read"}, ["reason_not_known"]), ({"no_proof": "refused", "find": [PLACE]}, ["more_than_one_proof"]),
    ({"find": [{"words": ["n"]}]}, ["place_not_read"]), ({"find": [{"words": [SAID], "said": SAID}]}, ["place_not_read"]), ({"find": [{"words": [SAID], "url": "https://example.no"}]}, ["place_not_read"]),
    ({"find": [{"section_id": "s1", "words": [SAID]}]}, ["place_not_read"]),
])
def test_a_fact_has_one_proof_or_says_plainly_why_not(fact: dict, wrong: list[str]):
    assert faults({"source": "plan", "statement": "Et bygg.", **fact}) == wrong


def test_a_fact_without_proof_stops_the_build_and_the_note_counts_the_rest(tmp_path: Path):
    brief = held()
    del brief["facts"]["bygg"]["passages"]
    build = with_briefs(tmp_path / "none", brief)
    failed = [c["check"] for c in build.checks if not c["passed"]]
    assert len(failed) == 2 and failed[0] == "kommune brief: every fact in the drafts has the source's own words, an exact address at SSB or a reason why not"
    with pytest.raises(BuildFailed, match="fact_without_proof: bygg"):
        build.write(tmp_path / "builds")
    brief["facts"]["bygg"]["no_proof"] = "refused"
    build = with_briefs(tmp_path / "said", brief)
    assert [c for c in build.checks if not c["passed"]] == []
    assert build.notes["kommune_brief"]["proof"] == {"facts": 6, "words": 1, "ssb": 3, "worked_out": 1, "without": ["0301 bygg: refused"]}


def test_every_fact_in_the_repositorys_summaries_has_its_proof():
    """What the build holds hard, seen before a build. Two facts rest on a circular at regjeringen.no, which refuses programs."""
    briefs = [d for line in DRAFTS.read_text("utf-8").splitlines() if (d := json.loads(line))["kind"] in ("kommune_brief", "country_brief")]
    assert len(briefs) > 20 and [(b["id"], wrong) for b in briefs if (wrong := proof_faults(b))] == []
    assert sorted(f"{b['id']} {n}" for b in briefs for n, f in b["facts"].items() if f.get("no_proof")) == ["country_brief-EAK budsjett", "kommune_brief-3212 budsjett27"]


def test_every_fact_a_new_summary_may_name_says_where_its_words_stand():
    """The facts for all kommuner that scripts/kommune_briefs/brief.py puts into a line of the drafts: without a proof the build would stop on the line."""
    sys.path.insert(0, str(ROOT / "scripts" / "kommune_briefs"))
    import brief

    held_facts = json.loads((ROOT / "scripts" / "kommune_briefs" / "kommuner.json").read_text("utf-8"))
    assert [n for n, f in held_facts["for_all"].items() if faults(f)] == []
    wrong = [(code, name) for code, k in held_facts["kommuner"].items() for name, said in k["facts"].items() if not all(map(is_place, brief._find(name, said, code, k["name"])))]
    assert wrong == []


# --- the program that reads -------------------------------------------------------------------------------------------------

PAGE = f"<html><body><h2>Bygg</h2><p>{SAID} Det koster.</p><table><tr><th>Nr</th><th>Navn</th></tr>\n<tr><td>12</td>\n<td>Bygg &amp; vei</td></tr></table></body></html>".encode()


def places(*more: dict) -> dict:
    return fact_words.places([looking(PLACE, *more)])


def test_the_program_finds_the_sentence_and_the_row_and_asks_for_a_page_once():
    asked = []
    rows = fact_words.run(places({"rows": ["12 | Bygg"]}), date(2026, 12, 27), get=lambda url: asked.append(url) or PAGE)
    assert asked == [URL] and sorted(w for r in rows for w in r["words"]) == ["12 | Bygg & vei", SAID]
    assert {r["read_on"] for r in rows} == {"2026-12-27"} and {r["why"] for r in rows} == {None}


def test_only_the_places_outside_the_build_are_asked_for():
    assert places({"answers": ["dsb-ros"]}, {"consultation": "c1"}, LAW).keys() == {key(URL, PLACE)}


def _refuses(url: str) -> bytes:
    raise OSError("no")


def test_a_source_that_does_not_answer_leaves_a_reason_and_what_was_read_before_is_used_for_a_time(tmp_path: Path):
    day, folder = date(2026, 12, 1), str(tmp_path)
    assert [(r["words"], r["why"]) for r in fact_words.run(places(), day, folder, _refuses)] == [(None, "not_read")]
    assert fact_words.run(places(), day, folder, lambda _: PAGE)[0]["words"] == [SAID]
    asked = []
    assert fact_words.run(places(), day + timedelta(days=5), folder, lambda url: asked.append(url) or PAGE)[0]["read_on"] == "2026-12-01" and asked == []
    late = fact_words.run(places(), day + timedelta(days=20), folder, _refuses)[0]
    assert (late["words"], late["read_on"]) == ([SAID], "2026-12-01"), "with the day it was read"
    assert fact_words.run(places(), day + timedelta(days=31), folder, _refuses)[0]["why"] == "not_read"


def test_a_source_that_has_changed_its_words_is_not_quoted_from_before(tmp_path: Path):
    fact_words.run(places(), date(2026, 12, 1), str(tmp_path), lambda _: PAGE)
    row = fact_words.run(places(), date(2026, 12, 10), str(tmp_path), lambda _: b"<html><p>Bygget er utsatt.</p></html>")[0]
    assert (row["words"], row["why"], row["read_on"]) == (None, "not_found", None)


def test_the_ministries_site_and_lovdata_are_never_asked():
    for url in ("https://www.regjeringen.no/no/x", "https://lovdata.no/x"):
        with pytest.raises(OSError):
            fact_words.text_of(url)


# --- the page ---------------------------------------------------------------------------------------------------------------

@needs_node
@pytest.mark.parametrize("fact, said, not_said", [
    ({"passages": [SAID], "proof": "words", "no_proof": None, "also": [{"title": "Tabellen", "url": "https://example.no/tabell.csv"}]}, ["Står i kilden", f"«{SAID}»", "Se også", "Tabellen"], "Ikke vist"),
    ({"passages": [], "proof": None, "no_proof": "refused", "also": []}, ["Ikke vist med kildens ord", "slipper ikke programmer inn", "Åpne kilden og se selv."], "Står i kilden"),
    ({"passages": [], "proof": None, "no_proof": "not_read", "also": []}, ["Ikke vist med kildens ord", "svarte ikke da siden ble laget"], "Står i kilden"),
    ({"passages": [], "proof": None, "no_proof": "not_found", "also": []}, ["Ikke vist med kildens ord", "fant ikke igjen ordene"], "Står i kilden"),
])
def test_the_page_shows_the_words_or_says_why_it_cannot(fact: dict, said: list[str], not_said: str):
    whole = {"id": "bygg", "statement": "Et bygg er vedtatt.", "from": "source", "publisher": "Prøve kommune", "title": "Budsjett", "url": URL, "read_on": "2026-12-27", "exact": [], "worked_out": False, **fact}
    shown = text(render("(f => kiProof(f))", {"__args": [whole]}))
    assert all(words in shown for words in said) and not_said not in shown, shown
