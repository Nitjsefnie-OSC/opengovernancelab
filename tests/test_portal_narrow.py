"""A ministry's page on a narrow phone (issue #1060): a long name or a long word wraps, and the page does not scroll sideways.

The page as it is joined from its parts is opened in Chrome without a window, and the shapes of the ministry page that stuck out
are put into it with words longer than the window, so that the test does not rest on how wide one machine's font is.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from ogl_publish.portal import join

from portal_no_build import READER
from test_portal_layout import CHROME

SRC = Path(__file__).resolve().parents[1] / "site" / "portal" / "src"
WAITING = "<script>const api = () => new Promise(() => {});</script>"
RUN = """
<!doctype html><meta charset="utf-8"><pre id="out"></pre><script>
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const out = {}, word = "informasjonssikkerhetsarbeidet".repeat(2);
  const frame = document.createElement("iframe"); frame.style.cssText = "width:320px;height:800px;border:0"; frame.src = "index.html"; document.body.append(frame);
  await new Promise(r => frame.addEventListener("load", r)); await wait(500);
  const d = frame.contentDocument, wide = () => d.documentElement.scrollWidth - d.documentElement.clientWidth;
  d.getElementById("view").innerHTML = `<div class="landet"><h1 class="small">${word}</h1><section class="d-audits"><div class="d-in"><ul><li>${word}<ul><li>${word}</li></ul></li></ul></div></section></div>`;
  out.page = wide();
  d.querySelector("#view .landet").className = ""; out.without = wide();
  document.getElementById("out").textContent = JSON.stringify(out);
})();
</script>
"""


def test_long_names_and_words_on_a_ministry_page_stay_inside_a_window_of_320_px(tmp_path: Path):
    if CHROME is None:
        if os.environ.get("CI"):
            pytest.fail("Chrome or Chromium is needed to measure the page")
        pytest.skip("Chrome or Chromium is needed to measure the page")
    (tmp_path / "index.html").write_text(join(SRC).replace(READER, WAITING), "utf-8")
    (tmp_path / "run.html").write_text(RUN, "utf-8")
    done = subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--no-proxy-server", "--allow-file-access-from-files", "--window-size=1000,900",
                           f"--user-data-dir={tmp_path / 'profile'}", "--virtual-time-budget=30000", "--dump-dom", (tmp_path / "run.html").as_uri()],
                          capture_output=True, text=True, timeout=120)
    found = re.search(r'<pre id="out">(.+?)</pre>', done.stdout, re.S)
    assert found, done.stderr[-2000:]
    out = json.loads(found.group(1).replace("&quot;", '"'))
    assert out["page"] == 0 and out["without"] > 0, out   # and the same words do stick out without the part's rule
    assert 'el("div", { class: "landet" }' in (SRC / "ministry.js").read_text("utf-8")
