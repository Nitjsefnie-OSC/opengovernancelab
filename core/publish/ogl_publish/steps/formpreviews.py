"""Previews of forms, drawn from the definitions their owners publish in Altinn (the solution catalogue).

``python -m altinn_resources forms`` reads the open definitions and writes one record per app: its pages and the fields on them, in the
form's own words. This step keeps the records and ties each to what the build already has of the same form: the service in Felles
datakatalog, by the id both have, and the form in Oppgaveregisteret: by the web address the register gives, or by the form's own number or exact name
in the title of an app of the same body in Altinn's registry. No tie is guessed.

A preview is a picture of a form. It is not the form, it cannot be sent, and what depends on an answer is only marked.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from ..build import Build
from ..tables import Column, Table

INPUT = "form_definitions"
SOURCE, ATTRIBUTION = "altinn-apps, read by altinn_resources", "Kilde: Altinn, skjemadefinisjoner publisert av organene som eier skjemaene."
TIED_BY = {"address", "number", "name"}
COVERS = "the previews without the time they were fetched"
WORDS_ONLY, HOLDERS = ("heading", "text", "notice"), ("group", "repeated")
KINDS = (*WORDS_ONLY, *HOLDERS, "short", "long", "date", "time", "address", "one", "list", "many", "file", "person", "organisation", "map", "other")

PREVIEW = Table(
    name="form_preview", sources=(INPUT,),
    description="The pages and fields of a form in Altinn 3, from the definition the app gives openly. A picture of the form in its own words, not the form.",
    key=("id",),
    columns=(
        Column("id", nullable=False, description="altinn-app:{owner's code}:{app}"), Column("title", nullable=False, description="the app's own title"),
        Column("web_address", nullable=False, description="where the form itself is opened; most ask the user to sign in"),
        Column("definition_address", nullable=False, description="the open definition the preview is drawn from (JSON)"),
        Column("services", "json", nullable=False, description="the services in Felles datakatalog that are this app"),
        Column("forms", "json", nullable=False, description="the forms in Oppgaveregisteret that are this app"),
        Column("forms_tied_by", "json", nullable=False, description="for each of these forms what the tie rests on: address (the register gives the app as the form's address), number (the form's own number stands in the title of an app of the same body) or name (the two have the same name and body)"),
        Column("page_count", "integer", nullable=False), Column("field_count", "integer", nullable=False, description="fields somebody fills in, those that show only in some cases included"),
        Column("pages", "json", nullable=False, description="each page with title and fields; a field has kind (" + ", ".join(KINDS) + "), label, help, and when they apply required, "
                                                            "sometimes (it depends on an answer), options (null: the form fetches the list itself) and fields (what a group holds)"),
        Column("retrieved_at", nullable=False)))
TABLES = (PREVIEW,)


def _lines(path: str | Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text("utf-8").split("\n") if line.strip()]


def records_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    for record in _lines(path):
        digest.update(json.dumps({k: v for k, v in record.items() if k != "retrieved_at"}, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n")
    return digest.hexdigest()


def read_on(path: str | Path) -> str | None:
    return max((r["retrieved_at"] for r in _lines(path)), default=None)


def every(fields: Iterable[Mapping[str, Any]]) -> Iterable[Mapping[str, Any]]:
    for f in fields:
        yield f
        yield from every(f.get("fields") or [])


def run(build: Build, options: Mapping[str, Any]) -> None:
    records = _lines(build.input(INPUT).path)
    known = {table: {r["id"] for r in build.rows(table)} if table in build.tables else set() for table in ("catalogue_service", "form")}
    rows = [{"id": r["id"], "title": r["title"], "web_address": r["web_address"], "definition_address": r["definition_address"],
             "services": [s for s in r["services"] if s in known["catalogue_service"]], "forms": [f for f in r["forms"] if f in known["form"]], "forms_tied_by": {f: how for f, how in r["forms_tied_by"].items() if f in known["form"]},
             "page_count": len(r["pages"]), "field_count": sum(f["kind"] not in WORDS_ONLY + HOLDERS for p in r["pages"] for f in every(p["fields"])),
             "pages": r["pages"], "retrieved_at": r["retrieved_at"]} for r in records]
    build.add(PREVIEW, rows)
    build.check_none("form previews: every form is an Altinn app at its owner's own address",
                     [r["id"] for r in rows if not (r["web_address"] == "https://{0}.apps.altinn.no/{0}/{1}/".format(*r["id"].split(":")[1:]) and r["definition_address"].startswith(r["web_address"] + "api/layouts"))])
    build.check_none("form previews: every field is of a kind the page can draw", [f"{r['id']}: {f['kind']}" for r in rows for p in r["pages"] for f in every(p["fields"]) if f["kind"] not in KINDS])
    build.check_none("form previews: every form has something to fill in", [r["id"] for r in rows if not r["field_count"]])
    build.check_none("form previews: every form of the register says what it is tied by", [r["id"] for r in rows if set(r["forms"]) != set(r["forms_tied_by"]) or not set(r["forms_tied_by"].values()) <= TIED_BY])
    build.check_none("form previews: a form of the register has one preview", [f for f, n in Counter(f for r in rows for f in r["forms"]).items() if n > 1])
    build.notes["form_previews"] = {"forms": len(rows), "fields": sum(r["field_count"] for r in rows), "tied_to_a_service": sum(bool(r["services"]) for r in rows), "tied_to_the_register": sum(bool(r["forms"]) for r in rows),
                                    "fields_that_depend_on_an_answer": sum(bool(f.get("sometimes")) for r in rows for p in r["pages"] for f in every(p["fields"]))}
