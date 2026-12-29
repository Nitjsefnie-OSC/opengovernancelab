"""The front page of the site is the one at /tvilling/, and every address the portal has had still works (issue #1153)."""

from __future__ import annotations

import functools
import json
import re
import shutil
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from ogl_publish import tvilling
from ogl_publish.portal import page

from node_script import run_node
from portal_no_build import NO_BUILD, READER
from test_portal_layout import Quiet

ROOT = Path(__file__).resolve().parents[1]

LOOK = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch(), at = {}, base = %s, tab = await browser.newPage();
  const where = async address => { await tab.goto("about:blank"); await tab.goto(base + address); await tab.waitForTimeout(400); return tab.url().slice(base.length); };
  for (const address of ["", "#", "#forside", "#lover", "#section/a:b", "#kommune/0301", "index.html", "index.html#personvern", "tvilling/", "tvilling/#lover"]) at[address] = await where(address);
  await where("#lover");
  await tab.locator('[data-menu="forside"]').evaluate(link => link.click());
  await tab.waitForTimeout(400);
  at.menu = tab.url().slice(base.length);
  await where("#lover");
  await tab.evaluate(() => { history.replaceState(null, "", "/les/lov/side.html#lover"); location.hash = ""; });
  await tab.waitForTimeout(400);
  at.plain = tab.url().slice(base.length);
  console.log(JSON.stringify(at));
  await browser.close();
})();
"""


def test_the_way_is_put_in_once_and_only_where_it_belongs(tmp_path: Path):
    whole = page(ROOT / "site" / "portal")
    (tmp_path / "index.html").write_text(whole, "utf-8")
    tvilling.lead_front_here(tmp_path)
    led = (tmp_path / "index.html").read_text("utf-8")
    assert led.replace(tvilling.TO_FRONT, "", 1) == whole and led.index(tvilling.TO_FRONT) < led.index("<title>")
    (tmp_path / "index.html").write_text("<!doctype html><title>portal</title>", "utf-8")
    with pytest.raises(tvilling.TvillingError):
        tvilling.lead_front_here(tmp_path)


def test_the_export_leads_there_only_when_the_page_was_written():
    code = re.sub(r"\s+", " ", (ROOT / "core" / "publish" / "ogl_publish" / "export.py").read_text("utf-8"))
    assert 'if "files" in new_surfaces[tvilling.FOLDER]: tvilling.lead_front_here(out)' in code and code.count("lead_front_here") == 1


def test_nothing_after_the_sign_leads_to_the_new_page_and_an_old_address_stays(tmp_path: Path):
    if not shutil.which("node") or run_node("require('playwright')", cwd=tmp_path).returncode:
        pytest.skip("Playwright is not here")
    (tmp_path / "index.html").write_text(page(ROOT / "site" / "portal").replace(READER, NO_BUILD), "utf-8")
    tvilling.lead_front_here(tmp_path)
    (tmp_path / "tvilling").mkdir()
    (tmp_path / "tvilling" / "index.html").write_text("<!doctype html><title>ny</title>", "utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        done = run_node(LOOK % json.dumps(f"http://127.0.0.1:{server.server_port}/"), timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 0, done.stderr[-800:]
    at = json.loads(done.stdout)
    assert {k: at[k] for k in ("", "#", "index.html", "menu", "plain")} == dict.fromkeys(("", "#", "index.html", "menu", "plain"), "tvilling/")
    assert [at[k].removeprefix("index.html") for k in ("#forside", "#lover", "#section/a:b", "#kommune/0301", "index.html#personvern")] == ["#forside", "#lover", "#section/a:b", "#kommune/0301", "#personvern"]
    assert at["tvilling/"] == "tvilling/" and at["tvilling/#lover"] == "tvilling/#lover"
