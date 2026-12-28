"""Faults from a keyboard and accessibility sweep (issue #978): the skip link, the header over a focused element, a status
that is there before it has something to say, motion that stops when less motion is asked for, and bars that can be seen.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import READER

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "site" / "portal" / "src"
CSS = (SRC / "styles.css").read_text("utf-8")
CHROME = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))), None)

# No build: the check of the links, which the first view waits for, finds nothing; every other request waits, so a view stands
# at "Henter …" under its own address.
WAITING = """<script>const api = path => path.includes("link") ? Promise.reject(new Error("no build here")) : new Promise(() => {});</script>"""
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const frame = document.createElement("iframe"); frame.style.cssText = "width:1920px;height:900px;border:0"; frame.src = "index.html#lovendringer"; document.body.append(frame);
  await new Promise(r => frame.addEventListener("load", r)); await wait(300);
  const d = frame.contentDocument, w = frame.contentWindow, view = d.getElementById("view"), link = d.querySelector("a.skip");
  const before = view.textContent; link.focus(); link.click(); await wait(300);
  const out = { hash: w.location.hash, focus: d.activeElement.id, same: view.textContent === before, words: before,
    padding: parseFloat(w.getComputedStyle(d.documentElement).scrollPaddingTop), header: d.querySelector("aside.stage").getBoundingClientRect().height + d.querySelector("header.top").getBoundingClientRect().height };
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>
"""


@pytest.fixture(scope="module")
def seen(tmp_path_factory) -> dict:
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to press the skip link")
        pytest.skip("Chrome or Chromium is needed to press the skip link")
    tmp = tmp_path_factory.mktemp("access")
    (tmp / "index.html").write_text(join(SRC).replace(READER, WAITING), "utf-8")
    (tmp / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=2000,1200", f"--user-data-dir={tmp / 'profile'}",
                           "--virtual-time-budget=30000", "--dump-dom", (tmp / "run.html").as_uri()], capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    return json.loads(found.group(1).replace("&quot;", '"').replace("&amp;", "&"))


def test_the_skip_link_leads_to_the_content_of_the_view_the_reader_is_on(seen: dict):
    assert seen["hash"] == "#lovendringer" and seen["focus"] == "view" and seen["same"] and "Henter" in seen["words"]


def test_a_focused_element_stands_clear_of_the_header_that_stays_at_the_top(seen: dict):
    assert seen["padding"] >= seen["header"] > 0


def test_the_twins_status_is_in_the_page_on_a_phone_before_it_has_something_to_say():
    # A status that is not shown when its words arrive may not be read out, so it is hidden from the eye only.
    rule = re.search(r"#xp #xp-chosen:not\(\.on\)\{([^}]*)\}", (SRC / "explore.css").read_text("utf-8")).group(1)
    assert "display:none" not in rule and "clip-path:inset(50%)" in rule


def test_the_front_pyramid_stops_when_less_motion_is_chosen_while_the_page_is_open():
    js = (SRC / "front_pyramid.js").read_text("utf-8")
    assert 'calm.addEventListener("change", settle)' in js and 'calm.removeEventListener("change", settle)' in js and "moving = !calm.matches" in js


def test_the_bars_of_earlier_years_and_the_empty_figures_are_seen_on_the_page():
    outlook = (SRC / "outlook.js").read_text("utf-8")
    assert 'fill: r === last ? "var(--ridge)" : "var(--ghost)" })' in outlook   # no opacity: the colour as it is
    assert 'person(x, h + 2, h, "var(--bg)", { stroke: "var(--ghost)"' in outlook

    def light(colour: str) -> float:
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), parts))

    pairs = list(zip(re.findall(r"(?<![a-z0-9-])--bg:(#[0-9a-f]{6})", CSS), re.findall(r"--ghost:(#[0-9a-f]{6})", CSS)))
    assert len(pairs) == 3   # light, dark by the system, dark by the reader's choice
    for bg, ghost in pairs:
        low, high = sorted((light(bg), light(ghost)))
        assert (high + 0.05) / (low + 0.05) >= 3, (bg, ghost)   # WCAG 1.4.11
