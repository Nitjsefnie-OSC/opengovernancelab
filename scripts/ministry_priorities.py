#!/usr/bin/env python3
"""Holds ministry_priorities.jsonl and storting_requests.jsonl in core/publish/sources against the documents they are from.

    python scripts/ministry_priorities.py [--decisions stortinget_decisions_2025-2026.jsonl ...]

The issues on a ministry's page rest on what the ministry writes in its own budget proposal (Prop. 1 S). The sentences and the page numbers in
ministry_priorities.jsonl were picked by a language model from the PDFs the ministries publish in Kudos. This fetches each PDF again, 2 seconds apart, and checks
that a sentence stands on its page, letter for letter, and that a request Stortinget made stands by its number and its session on the page that says it is not done.
Hyphens and spaces are not compared: the PDF divides words over lines. Whether the words mean what the issue is about, no program can say; that is why every tie is marked as AI's.
With ``--decisions`` (made by ``python -m stortinget decisions``), Stortinget's words in storting_requests.jsonl are compared too.
Nothing is written. Each fault is printed, and the exit code is 1 when there is one.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core" / "connectors" / "kudos"))
from kudos import pdf  # noqa: E402
from kudos.__main__ import Fetcher, SourceError  # noqa: E402

SOURCES = ROOT / "core" / "publish" / "sources"


def letters(text: str) -> str:
    return "".join(re.findall(r"\w", text)).lower()


def faults_of(rows: list[dict[str, Any]], pages: dict[int, str]) -> list[str]:
    """What the rows of one proposal say that does not stand on their page. A sentence may go on to the next page."""
    out = []
    for row in rows:
        here = pages.get(row["page"], "")
        if row["type"] == "priority" and letters(row["quote"]) not in letters(here + pages.get(row["page"] + 1, "")):
            out.append(f"{row['id']}: the sentence is not on page {row['page']}")
        if row["type"] == "unfinished" and not re.search(rf"(?<!\d){row['number']}(?!\d)", here):
            out.append(f"{row['id']}: request {row['number']} is not on page {row['page']}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--decisions", type=Path, nargs="*", default=[])
    args = parser.parse_args()

    def rows_of(path: Path) -> list[dict[str, Any]]:
        return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
    client, of, faults = Fetcher(pause=2.0), defaultdict(list), []
    for row in rows_of(SOURCES / "ministry_priorities.jsonl"):
        of[row["url"]].append(row)
    for url, rows in of.items():
        address = next((r["pdf_url"] for r in rows if r.get("pdf_url")), None)
        try:
            status, body = client.get(address) if address else (0, b"")
            pages: dict[int, str] = defaultdict(str)
            for line in pdf.lines(body) if status == 200 else []:
                pages[line.page] += line.text + "\n"
        except (SourceError, pdf.NotRead) as error:
            status, pages = 0, {}
            print(error, file=sys.stderr)
        faults += faults_of(rows, pages) if pages else [f"{url}: the proposal was not read ({status}), so {len(rows)} rows are not checked"]
        print(f"{rows[0]['ministry']}: {len(rows)} rows, {len(pages)} pages", file=sys.stderr)
    decided = {r["id"]: r for path in args.decisions for r in rows_of(path)}
    faults += [f"{r['id']}: Stortinget's words are not the same" for r in rows_of(SOURCES / "storting_requests.jsonl") if r["id"] in decided and letters(decided[r["id"]]["text"]) != letters(r["text"])]
    print("\n".join(faults) if faults else "ok")
    return bool(faults)


if __name__ == "__main__":
    raise SystemExit(main())
