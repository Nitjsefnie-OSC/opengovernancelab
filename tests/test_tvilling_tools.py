"""The way from /tvilling/ to the workbenches and the other pages of the portal (issue #1264)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from node_script import run_node

SITE = Path(__file__).resolve().parents[1] / "site"
SRC = SITE / "tvilling" / "src"
OLD = SITE / "portal" / "src"


@pytest.fixture(scope="module")
def tools() -> dict:
    if not shutil.which("node"):
        pytest.skip("no node")
    program = ("const location = {href: 'https://portal.example/tvilling/#lover'}, store = {lock: ''}, out = (u, w) => [u, w];\n" + (SRC / "verktoy.js").read_text("utf-8")
               + "\nconst all = () => Object.keys(TOOL).map(toolLink); const free = all(); store.lock = '1103'; console.log(JSON.stringify({TOOL, TOOLS, free, locked: all()}));")
    done = run_node(program, timeout=30)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def test_every_workbench_can_be_reached_and_every_address_is_one_the_portal_knows(tools):
    benches = set(re.findall(r'if \(code === "(\w+)"\) return \w+Bench\(', (OLD / "workbench.js").read_text("utf-8")))
    assert len(benches) == 10, "the eleventh is the one for a kommune, and has no word of its own"
    there = {at for at, _ in tools["TOOL"].values()}
    assert {"arbeidsbenk", *(f"arbeidsbenk/{name}" for name in benches)} <= there and "landet" in there
    routes = set(re.findall(r'name === "([\w-]+)"', (OLD / "share.js").read_text("utf-8")))
    assert {at.split("/")[0] for at in there} | {"duties-doc"} <= routes


def test_the_links_stay_in_the_same_build_and_take_the_kommune_along(tools):
    assert all(url.startswith("https://portal.example/#") for url, _ in tools["free"])
    assert sorted(set(url for url, _ in tools["locked"]) - set(url for url, _ in tools["free"])) == ["https://portal.example/#arbeidsbenk/1103", "https://portal.example/#arbeidsbenk/motet/1103"]


def test_every_surface_has_its_tools_and_the_way_to_all_of_them(tools):
    ids = set(re.findall(r'"(\w+)"', re.search(r"const NAV = \[(.*?)\n  \],", (SRC / "pyramide.js").read_text("utf-8"), re.S)[1])) - {"Tvillingen", "Lovverk", "Tjenester", "Forvaltningen", "Kommune"}
    assert ids <= set(tools["TOOLS"]) and "min" in tools["TOOLS"]
    assert all(names and set(names) <= set(tools["TOOL"]) for names in tools["TOOLS"].values())
    assert "  toolRail();\n" in (SRC / "tilstand.js").read_text("utf-8") and '["verktoy", "Verktøy"]' in (SRC / "rader.js").read_text("utf-8")
    assert re.search(r'if \(t === "verktoy"\)\s+return \[[^;]*toolAll\(\)', (SRC / "om.js").read_text("utf-8"))


def test_the_window_of_a_law_leads_to_its_duties_and_to_what_a_change_would_touch():
    code = re.sub(r"\s+", " ", (SRC / "vindu-innhold.js").read_text("utf-8"))
    assert 'more: ["konsekvens", "duties-doc"].map((at, z) => [ old(at + "/" + encodeURIComponent((isLaw ? "law:" : "forskrift:") + x.k.slice(1))),' in code


def test_the_count_of_possible_duties_says_that_it_is_of_the_first_list():
    said = [m for name in ("temaer.js", "samme-tid.js") for m in re.findall(r'tip: "([^"]*en kommune skal gjøre noe[^"]*|Mulige plikter for kommuner som[^"]*)"', (SRC / name).read_text("utf-8"))]
    assert len(said) == 3 and all("Bare den første av to lister er talt opp." in tip for tip in said)
