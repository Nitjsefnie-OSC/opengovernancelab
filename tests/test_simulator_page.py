"""The page SIM Norge, drawn in a browser from the real starting figures: what it says first, and that it keeps figure, model, assumption and AI proposal apart."""

from __future__ import annotations

import functools
import html
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish.export import export
from ogl_publish.store import load

from test_simulator import ROOT, built

CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)
SRC = ROOT / "site" / "portal" / "src"
VIEW = (SRC / "sim_view.js").read_text("utf-8")
RUN = """<iframe id="f" style="width:1200px;height:900px;border:0" src="index.html#simnorge"></iframe><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms)), f = document.getElementById("f"), d = () => f.contentDocument, words = n => n ? n.textContent.replace(/\\s+/g, " ") : null;
(async () => {
  const until = async of => { for (let i = 0; i < 200 && !of(); i++) await wait(50); return of(); };
  await until(() => d() && d().querySelector(".sim-chart path")); const out = {}, sim = d().querySelector(".sim"), press = n => { n.click(); return wait(300); };
  out.first = words(sim).slice(0, 1600); out.all = words(sim); const over = () => d().documentElement.scrollWidth - d().documentElement.clientWidth; out.wide = over(); out.at = f.contentWindow.location.hash;
  await press(d().querySelectorAll(".sim-question button")[1]); out.tried = [f.contentWindow.location.hash, words(d().querySelector(".sim [role=status]"))];
  const tax = d().getElementById("sim-tax"); tax.value = 99; tax.dispatchEvent(new Event("input", { bubbles: true })); await wait(400); out.taxed = f.contentWindow.location.hash;
  await press([...d().querySelectorAll(".sim button")].find(b => b.textContent === "Lag en ny vei herfra")); out.paths = d().querySelectorAll('[aria-label="Veiene dine"] button').length;
  f.style.width = "375px"; await wait(400); out.narrow = over();
  f.contentWindow.location.hash = "simnorge/n1:tull"; await wait(900); out.bad = words(d().querySelector(".sim .error"));
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="module")
def drawn(tmp_path_factory) -> dict:
    if CHROME is None and not os.environ.get("CI"):
        pytest.skip("Chrome or Chromium is needed to draw the page")
    folder = tmp_path_factory.mktemp("sim")
    export(load(built(folder).write(folder / "builds"), folder / "served"), folder / "dist", ROOT / "site" / "portal")
    (folder / "dist" / "run.html").write_text(RUN, "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder / "dist")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", f"--user-data-dir={folder / 'profile'}", "--virtual-time-budget=30000", "--dump-dom",
                               f"http://127.0.0.1:{server.server_port}/run.html"], capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
    return json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', done.stdout, re.S).group(1)))


def test_the_page_opens_with_what_happens_when_how_much_and_what_must_be_chosen(drawn):
    first = drawn["first"]
    assert "ikke en prognose" in first and first.index("Hva skjer hvis vi fortsetter som i dag?") < first.index("Dette må Norge velge")
    assert re.search(r"27,\d prosent av alt arbeid i 2060, mot 20,\d prosent i dag", first) and re.search(r"Fra 20\d\d mangler det penger hvert år", first) and "Hvem skal gjøre arbeidet i helse og omsorg?" in first


def test_figure_model_assumption_and_proposal_are_told_apart_in_words(drawn):
    page = drawn["all"]
    for mark in ("Regnet ut av modellen", "Fra kilden", "Forslag fra KI", "Skrevet av KI", "Ikke validert", "Fasit modellen måles mot", "Claude Opus 5.6"):
        assert mark in page, mark
    assert "NaN" not in page and "undefined" not in page and "Infinity" not in page
    assert "Hvis KI ikke leverer" in page   # what a proposal rests on is said beside it


def test_a_choice_changes_the_path_and_the_address_and_never_leaves_the_rules(drawn):
    assert drawn["at"] == "#simnorge" and drawn["tried"][0].startswith("#simnorge/n1:pension=") and "lagt til" in drawn["tried"][1]
    assert "tax=2," in drawn["taxed"] and drawn["paths"] == 2   # two per cent is the most one term can raise it


def test_an_address_that_is_no_path_says_so(drawn):
    assert "ikke en vei vi kan lese" in drawn["bad"]


def test_the_page_is_no_wider_than_the_screen(drawn):
    assert drawn["wide"] == 0 and drawn["narrow"] == 0


def test_a_plan_without_its_mark_is_not_drawn_and_no_measure_or_choice_lacks_words():
    assert 'p.plan && p.generated_by && p.review_status === "unreviewed"' in VIEW
    levers = re.findall(r"(\w+): \{ min:", (SRC / "sim_model.js").read_text("utf-8"))
    named = re.findall(r'^    (\w+): \["', VIEW[VIEW.index("const CHOICES"):VIEW.index("const GROUPS")], re.M)
    grouped = re.findall(r'"(\w+)"', " ".join(re.findall(r'", (\[[^\]]*\])', VIEW[VIEW.index("const GROUPS"):VIEW.index("const OUTSIDE")])))
    assert sorted(levers) == sorted(named) == sorted(grouped)
