"""The definitions of the forms this project already has a service or a register entry for, one record per Altinn 3 app.

Which apps: those a kommune (or an interkommunalt selskap or a fylkeskommune) has registered in Felles datakatalog, and those a form
in Oppgaveregisteret has as its web address. No app is searched for. Five or so open addresses are asked per app, at most
``WORKERS`` at a time. An app that does not answer is counted and left out; nothing is said about why.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__, definitions

LOCAL_FORMS = ("KOMM", "FYLK", "IKS")
WORKERS = 8
FEWEST_SHARE = 0.5   # below this share of the apps, the run did not read the source and says so
OUT = "altinn_forms.jsonl"
LICENCE = {"claimed": None, "verified": False, "evidence": "No licence is stated for the definitions. They are what public bodies have written and published themselves (contract, section 6).",
           "attribution": "Kilde: Altinn, skjemadefinisjoner publisert av organene som eier skjemaene."}
Fetch = Callable[[str], bytes | None]


def fetch(address: str, tries: int = 3) -> bytes | None:
    """What the address answers, or None when it answers that there is nothing there for us. Other faults are tried again, then raised."""
    request = urllib.request.Request(address, headers={"User-Agent": f"opengovernancelab-altinn-resources/{__version__}", "Accept": "application/json, text/plain"})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429:
                return None
            fault: Exception = error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            fault = error
        if attempt < tries:
            time.sleep(attempt)
    raise fault


def _json(body: bytes | None) -> Any:
    try:
        found = json.loads(body.decode("utf-8-sig")) if body and body.strip() else None
        return json.loads(found) if isinstance(found, str) else found   # newer apps answer with the JSON as one JSON string
    except ValueError:
        return None


def wanted(services: Iterable[Mapping[str, Any]], register: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, list[str]]]:
    """Each app with the services of the catalogue and the forms of the register that are it."""
    apps: dict[str, dict[str, list[str]]] = {}
    for record in services:
        app, form = definitions.app_of_service(record["id"]), (record.get("competent_authority") or [{}])[0].get("organisation_form")
        if app and form in LOCAL_FORMS:
            apps.setdefault(app, {"services": [], "forms": []})["services"].append(record["id"])
    for record in register:
        app = definitions.app_of_address((record.get("web_addresses") or [None])[0])
        if app:
            apps.setdefault(app, {"services": [], "forms": []})["forms"].append(record["id"])
    return dict(sorted(apps.items()))


def read_app(app: str, get: Fetch) -> dict[str, Any] | None:
    """One app's preview, or None when it does not give its definition or has no fields."""
    base = definitions.address_of(app)
    metadata = _json(get(base + "api/v1/applicationmetadata"))
    if not isinstance(metadata, dict):
        return None
    listed = _json(get(base + "api/layoutsets"))
    names = [s["id"] for s in (listed if isinstance(listed, dict) else {}).get("sets") or [] if isinstance(s, dict) and s.get("id")] or [""]
    sets = {}
    for name in names:
        end = f"/{name}" if name else ""
        layouts = _json(get(base + "api/layouts" + end))
        if isinstance(layouts, dict):
            sets[name] = (layouts, _json(get(base + "api/layoutsettings" + end)))
    texts = _json(get(base + "api/v1/texts/nb"))
    first = definitions.preview(sets, texts, {})
    if not first:
        return None
    chosen = {first[0]: sets[first[0]]}
    lists = {name: _json(get(f"{base}api/options/{name}")) for name in definitions.option_ids(chosen)}
    name, pages = definitions.preview(chosen, texts, lists) or first
    title = metadata.get("title") or {}
    return {"id": "altinn-app:" + app.replace("/", ":"), "app": app, "title": definitions.plain(title.get("nb") or title.get("nn") or app), "web_address": base,
            "definition_address": base + "api/layouts" + (f"/{name}" if name else ""), "pages": pages, "fields": sum(definitions.count_fields(p["fields"]) for p in pages)}


def run(services: Path, register: Path | None, out: Path, get: Fetch = fetch, retrieved_at: str | None = None) -> dict[str, Any]:
    retrieved_at = retrieved_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = lambda path: [json.loads(line) for line in path.read_text("utf-8").split("\n") if line.strip()] if path else []  # noqa: E731
    apps, lost = wanted(lines(services), lines(register)), []

    def one(app: str) -> dict[str, Any] | None:
        try:
            return read_app(app, get)
        except Exception:  # noqa: BLE001  one app that does not answer, or whose definition is malformed, does not cost the others theirs
            lost.append(app)
            return None

    with ThreadPoolExecutor(WORKERS) as pool:
        records = [{**found, **apps[app], "retrieved_at": retrieved_at} for app, found in zip(apps, pool.map(one, apps)) if found]
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records).encode()
    failures = ["no_apps_to_ask"] if not apps else ["too_few_definitions"] if len(records) < FEWEST_SHARE * len(apps) else []
    manifest = {"connector": "altinn_resources forms", "connector_version": __version__, "retrieved_at": retrieved_at, "apps_asked": len(apps), "definitions": len(records),
                "without_a_definition": sorted(set(apps) - {r["app"] for r in records} - set(lost)), "not_answering": sorted(lost), "fields": sum(r["fields"] for r in records),
                "licence": LICENCE, "outputs": {OUT: {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}, "failures": failures, "ok": not failures}
    out.mkdir(parents=True, exist_ok=True)
    (out / OUT).write_bytes(body)
    (out / "altinn_forms.manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    return manifest
