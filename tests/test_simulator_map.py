"""SIM Norge on the map: the challenges and what may happen, as rows an AI wrote with a source behind what is known (issue #1181, part 2)."""

from __future__ import annotations

import copy
import json

import pytest

from ogl_publish import simulator
from ogl_publish.api import Api
from ogl_publish.export import export
from ogl_publish.store import load

from test_bill_remarks import failed
from test_publish import get
from test_simulator import DRAFTS, built

ROWS = [line for line in DRAFTS if line["kind"] == simulator.MAP]


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    folder = tmp_path_factory.mktemp("map")
    build = built(folder)
    assert failed(build) == []
    store = load(build.write(folder / "builds"), folder / "served")
    export(store, folder / "dist")
    return Api(store), json.loads((folder / "dist" / "data" / "simulator_map.json").read_text("utf-8")), json.loads((folder / "dist" / "data" / "simulator.json").read_text("utf-8"))


def test_the_file_and_the_route_say_the_same_and_the_other_pages_do_not_fetch_it(served):
    api, file, other = served
    body = get(api, "/v1/simulator-map")
    assert body["data"] == file and body["caveats"][0].startswith("The challenges and what may happen are written by a language model")
    assert (len(file["challenges"]), len(file["happenings"])) == (12, 18)
    assert "challenges" not in other and "happenings" not in other


def test_every_row_is_marked_and_no_private_page_is_linked(served):
    rows = [*served[1]["challenges"], *served[1]["happenings"]]
    assert all(r["review_status"] == "unreviewed" and "Claude Opus 5.6" in r["mark"] and r["mark"].endswith("Ikke validert.") for r in rows)
    assert "claude.ai" not in json.dumps(ROWS)


def test_a_challenge_shows_what_is_known_with_the_words_of_the_source(served):
    for row in served[1]["challenges"]:
        assert row["known"] and all(k["links"] and k["passages"] for k in row["known"]), row["key"]


def test_every_law_a_happening_touches_has_an_address(served):
    assert all(law["url"].startswith("https://lovdata.no/lov/") for r in served[1]["happenings"] for law in r["laws"])


def test_every_effect_has_a_unit_and_every_event_is_one_the_model_has(served):
    file = served[1]
    assert {k for r in file["happenings"] for k in r["shape"].get("effects", {})} <= set(file["effects"])
    assert {r["shape"]["event"] for r in file["happenings"] if "event" in r["shape"]} == set(simulator.EVENTS)


def test_a_lower_figure_is_never_called_a_saving():
    assert not [r["key"] for r in ROWS if any(word in json.dumps(r, ensure_ascii=False).lower() for word in ("besparelse", "innsparing", "staten sparer"))]


def _first(rows: list[dict], about: str, has: str | None = None) -> dict:
    return next(r for r in rows if r["about"] == about and (has is None or has in r["shape"]))


@pytest.mark.parametrize("change, said", [
    (lambda rows: rows.append(copy.deepcopy(rows[0])), "is there twice"),
    (lambda rows: _first(rows, "challenge").update(about="gull"), "about nothing the game has"),
    (lambda rows: _first(rows, "challenge")["known"][0].update(links=[]), "known without a source"),
    (lambda rows: _first(rows, "challenge")["known"][0].update(passages=[]), "known without a source"),
    (lambda rows: _first(rows, "challenge").update(known=[]), "does not say what is known"),
    (lambda rows: _first(rows, "challenge")["shape"].pop("unsure"), "does not say what is known"),
    (lambda rows: _first(rows, "challenge")["shape"].update(decide=[2050, 2030]), "does not say when to decide"),
    (lambda rows: _first(rows, "challenge")["shape"]["ways"][0].update(against=""), "what speaks for and against"),
    (lambda rows: _first(rows, "challenge").update(text="Det koster 987 milliarder kroner."), "987 has neither a source"),
    (lambda rows: _first(rows, "challenge")["shape"]["numbers"][0].update(how=""), "does not say what it rests on"),
    (lambda rows: _first(rows, "happening").update(laws=[]), "which law it touches"),
    (lambda rows: _first(rows, "happening")["shape"].update(span=[2020, 2030]), "a year the model cannot use"),
    (lambda rows: _first(rows, "happening")["shape"].update(touches=["gull"]), "gull is no challenge"),
    (lambda rows: _first(rows, "happening", "event")["shape"].update(event="gull"), "nothing the model can reckon with"),
    (lambda rows: _first(rows, "happening", "event")["shape"].update(effects={"cost": 1}), "or two things at once"),
    (lambda rows: _first(rows, "happening", "effects")["shape"]["effects"].update(gull=1), "gull is no effect"),
    (lambda rows: _first(rows, "happening")["shape"]["ways"][0]["effects"].update(gull=1), "gull is no effect of an answer"),
    (lambda rows: _first(rows, "happening")["shape"]["ways"][0].pop("after"), "does not say what follows"),
])
def test_a_row_that_lacks_what_the_page_must_say_is_named(change, said):
    rows = copy.deepcopy(ROWS)
    change(rows)
    assert simulator.map_faults(ROWS) == [] and any(said in fault for fault in simulator.map_faults(rows))


@pytest.mark.parametrize("change", [{"review_status": "reviewed"}, {"text": "Det koster 987 milliarder kroner."}])
def test_a_row_without_its_mark_or_a_number_nobody_can_trace_stops_the_build(tmp_path, change):
    lines = copy.deepcopy(DRAFTS)
    next(r for r in lines if r["kind"] == simulator.MAP).update(change)
    assert failed(built(tmp_path, drafts=lines))


def test_a_build_without_the_rows_still_has_the_simulator(tmp_path):
    build = built(tmp_path, drafts=[r for r in DRAFTS if r["kind"] != simulator.MAP])
    assert failed(build) == []
    store = load(build.write(tmp_path / "builds"), tmp_path / "served")
    assert get(Api(store), "/v1/simulator")["data"]["figures"]
    export(store, tmp_path / "dist")
    assert not (tmp_path / "dist" / "data" / "simulator_map.json").exists()
