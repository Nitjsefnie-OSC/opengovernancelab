#!/usr/bin/env python3
"""Makes audit_responsible.jsonl in core/publish/sources: who Riksrevisjonen's own reports say is responsible, where the committee's recommendation does not (issue #831).

    python -m stortinget audits --out DIR
    python scripts/audit_reports.py --audits DIR/storting_audits.jsonl

A ministry's page shows an audit's overall grade only with a sentence that names the ministry as responsible. For each audit with an overall grade
and a ministry without such a sentence, this fetches the report from Stortinget's own page of it (stortinget.no; riksrevisjonen.no turns programs
away and is not asked), 5 seconds apart as the site asks, and looks for the sentence. The file is kept in the repository: a report is not changed
after it is printed, and the build need not fetch 50 MB each night. An audit that is in the file is not fetched again without ``--again``.

One row per audit and ministry: the sentence word for word, the page of the PDF, its address and checksum. ``sentence`` is null when none was found.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core" / "connectors" / name) for name in ("kudos", "stortinget")]
from kudos import pdf  # noqa: E402
from stortinget import api, auditreports  # noqa: E402

OUT = ROOT / "core" / "publish" / "sources" / "audit_responsible.jsonl"
SITE = "https://www.stortinget.no"
PAUSE = 5.0   # what stortinget.no's robots.txt asks for
_PDF = re.compile(r'href="(/globalassets/pdf/[^"]+\.pdf)"')


def rows_of(audit: dict[str, Any], body: bytes, url: str, read_on: str) -> list[dict[str, Any]]:
    parts = auditreports.paragraphs(pdf.lines(body))
    return [{"audit": audit["id"], "ministry": ministry, **(auditreports.responsible_in(parts, ministry) or {"sentence": None, "page": None}),
             "url": url, "sha256": hashlib.sha256(body).hexdigest(), "read_on": read_on} for ministry in auditreports.missing(audit)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--audits", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--again", action="store_true", help="fetch every report again, also those in the file")
    args = parser.parse_args()
    audits = [json.loads(line) for line in args.audits.read_text("utf-8").splitlines() if line.strip()]
    held = [json.loads(line) for line in args.out.read_text("utf-8").splitlines() if line.strip()] if args.out.exists() and not args.again else []
    there, not_read = {(r["audit"], r["ministry"]) for r in held}, []
    for audit in audits:
        if not set((audit["id"], m) for m in auditreports.missing(audit)) - there:
            continue
        try:
            time.sleep(PAUSE)
            found = _PDF.search(api.http_get(audit["document_url"]).decode("utf-8", "replace"))
            if not found:
                raise api.SourceError("the page links no PDF")
            time.sleep(PAUSE)
            held = [r for r in held if r["audit"] != audit["id"]] + rows_of(audit, api.http_get(SITE + found[1]), SITE + found[1], datetime.now(timezone.utc).date().isoformat())
        except (api.SourceError, pdf.NotRead) as error:
            not_read.append({"audit": audit["id"], "reason": str(error)[:200]})
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(held, key=lambda r: (r["audit"], r["ministry"]))), "utf-8")
    print(json.dumps({"pairs": len(held), "with_a_sentence": sum(bool(r["sentence"]) for r in held), "not_read": not_read}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
