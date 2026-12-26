"""Each version held against what Norsk Lovtidend announced, before the portal shows it (the steps of docs/lab/2026-12-26-lexifina-older-versions.md).

1. The new wording is looked for in the announcement of the act (``found``):
   ``whole``: the whole section stands there word for word;
   ``parts``: only the parts the act names have changed, and every new word stands there;
   ``read``: neither, and the change is in ``read_by_ai.json``: an AI has read it against the act and found it right. The line has the checksum
   of the wording that was read, so another wording is not taken for it.
   Anything else is not found, and the section is held back.
2. Lovdata's note under the section is held against the versions: an act in force that the note names and no version comes from is a
   change that is missing. ``read_by_ai.json`` says of each one either why it gave no new wording (``no_new_wording``), or that the version is missing
   (``gap``): the time from that day is then said to be a gap. An act that is not in the file holds the section back.

Whether the newest version is what the law says today is asked when the site is written (ogl_publish.earlierlaw), for only then is today's text there.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from lxml import html

from .history import number_key

READ = Path(__file__).parent / "read_by_ai.json"
REWRITTEN = 0.5  # less than half the words are the same: the number may have been given to another rule, and no difference between the two is shown
_BLOCKS = {"article", "li", "ul", "ol", "h2", "h3", "h4", "p", "section", "br", "tr"}
_ORDINALS = {"første": 1, "fyrste": 1, "andre": 2, "annet": 2, "anna": 2, "tredje": 3, "fjerde": 4, "femte": 5, "sjette": 6, "sjuende": 7, "syvende": 7,
             "åttende": 8, "niende": 9, "tiende": 10, "ellevte": 11, "tolvte": 12}
_CHANGES = re.compile(r"(skal (?:nytt? |ny )?.{0,60}lyde|oppheves|blir (?:ny|nytt|nåværende|§)|erstattes|endres til|tilføyes|utgår|strykes|flyttes)", re.IGNORECASE)
_STARTS = re.compile(r"(Ny|Nye|Nytt|Nåværende|§|I |Kapit|Over|Del|Etter|Til|Lov|Første|Følgende|Romer|[A-ZÆØÅ]\w+ ?(del|ledd))")
_OTHER_LAW = re.compile(r"(gjøres|gjerast|gjerest|gjer ein).{0,40}(endring|følg)|følgende endring")
_LAW_LINE = re.compile(r"(\d+\.? ?)?(I )?[Ll]ov \d+\. ?\w+ \d{4} nr")
_MONTHS = ("jan", "feb", "mar", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "des")
_DATE = r"\d{1,2}\.? [a-z]+\.? \d{4}"
_ACT_IN_NOTE = re.compile(rf"({_DATE}) nr\. (\d+)\b\s*(\((?:[^()]|\([^()]*\))*\))?")


def words(text: str) -> list[str]:
    return re.sub(r"[^\w§]+", " ", text).lower().split()


def run(text: str) -> str:
    """The words in a row with a space at each end, so that a search finds whole words only."""
    return " " + " ".join(words(text)) + " "


def checksum(text: str | None) -> str:
    return hashlib.sha256(run(text or "").encode("utf-8")).hexdigest()[:16]


def day_of(text: str) -> str:
    day, month, year = text.replace(".", " ").split()
    return f"{year}-{_MONTHS.index(month[:3]) + 1:02d}-{int(day):02d}"


# --- the announcements --------------------------------------------------------------------------------------------------------

def _lines(markup: bytes) -> list[str]:
    root = html.document_fromstring(markup, parser=html.HTMLParser(encoding="utf-8"))
    main = root.find(".//main")

    def text(element: Any) -> str:
        out = element.text or ""
        for child in element:
            if not isinstance(child.tag, str):
                out += child.tail or ""
                continue
            line = "\n" if child.tag in _BLOCKS or (child.get("class") or "").startswith(("future", "legalArticleHeader")) else ""
            mark = (child.get("data-name") or "") + " " if child.tag == "li" else ""  # Lovdata keeps the letter of a point in an attribute
            out += line + mark + text(child) + line + (child.tail or "")
        return out

    return [" ".join(line.split()) for line in text(root if main is None else main).split("\n") if line.strip()]


def file_name(act: str) -> str:
    year, month, day, number = act.split("-")
    return f"nl-{year}{month}{day}-{int(number):03d}.xml"


def announcements(packs: Iterable[Path], acts: set[str]) -> dict[str, list[str]]:
    """The lines of each act, from Lovdata's packs of Norsk Lovtidend avd. I."""
    wanted, found = {file_name(act): act for act in acts}, {}
    for pack in packs:
        with tarfile.open(pack, "r|*") as archive:
            for member in archive:
                act = wanted.get(member.name.rsplit("/", 1)[-1])
                if act and member.isfile():
                    found[act] = _lines(archive.extractfile(member).read())  # type: ignore[union-attr]
    return found


def about(lines: list[str], law: str) -> list[str]:
    """The part of an act that changes this law: one act often changes many."""
    year, month, day, number = law.split(":")[1].split("-")
    names = ("januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember")
    called, out, inside = f"{int(day)}. {names[int(month) - 1]} {year} nr. {number}", [], False
    for line in lines:
        if (_OTHER_LAW.search(line) and re.search(r"\d{4} nr", line)) or _LAW_LINE.match(line):
            inside = called in line
        if inside:
            out.append(line)
    return out


def _named_paragraphs(lines: list[str], number: str) -> tuple[bool, bool, set[int]]:
    """Whether a line of the act says it changes the section, whether it names the section and no paragraph (ledd), and the paragraphs it names."""
    named, whole, said = set(), False, False
    place = re.compile(r"§+ ?" + re.escape(number) + r"(?![\w-]| [a-zæøå]\b(?! ))")
    for line in lines:
        if not (_CHANGES.search(line) and len(line) < 600 and line.endswith((":", ".")) and _STARTS.match(line) and place.search(line)):
            continue
        said = True
        whole = whole or "ledd" not in line
        here = {_ORDINALS[w] for w in re.findall(r"\w+", line.lower()) if w in _ORDINALS}
        named |= set(range(min(here), max(here) + 1)) if here and " til " in line else here
    return said, whole, named


def _paragraphs(text: str) -> list[str]:
    out: list[str] = []
    for line in filter(str.strip, text.split("\n")):
        if out and re.match(r"\s*([-–*]|\(?[a-zæøå]{1,2}[.)]|\d+[.)])\s", line):  # a point belongs to the paragraph before it
            out[-1] += " " + line
        else:
            out.append(line)
    return [run(p) for p in out]


def found_in(row: Mapping[str, Any], before: Mapping[str, Any] | None, lines: list[str] | None) -> str | None:
    """``whole``, ``parts`` or None. ``before`` is the version this one replaced."""
    if lines is None or row["text"] is None:
        return None
    head = f"§ {row['number']} {row['title']}\n"
    act = run("\n".join(lines))
    if run(head + row["text"]) in act:
        return "whole"
    if before is None or before["text"] is None:
        return None
    old, new = words(f"§ {before['number']} {before['title']}\n{before['text']}"), words(head + row["text"])
    changes = [c for c in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if c[0] != "equal"]
    if any(" " + " ".join(new[c:d]) + " " not in act for kind, _, _, c, d in changes if kind != "delete"):
        return None
    here = about(lines, row["law"])
    said, whole, named = _named_paragraphs(here, row["number"])
    after = _paragraphs(row["text"])
    gone = {n for n, p in enumerate(_paragraphs(before["text"]), 1) if p not in after}
    return "parts" if said and (whole or (named and gone <= named)) else None


# --- Lovdata's note under each section -----------------------------------------------------------------------------------------

def notes(pack: Path, laws: Iterable[str]) -> dict[str, dict[str, list[tuple[str, str | None, str]]]]:
    """For each law and section: the acts the note names as changing it, with the day it took effect (None when the note gives none) and the words in brackets."""
    wanted, found = {file_name(law.split(":")[1]): law for law in laws}, {}
    with tarfile.open(pack, "r|*") as archive:
        for member in archive:
            law = wanted.get(member.name.rsplit("/", 1)[-1])
            if not law or not member.isfile():
                continue
            root = html.document_fromstring(archive.extractfile(member).read(), parser=html.HTMLParser(encoding="utf-8"))  # type: ignore[union-attr]
            found[law] = {}
            for article in root.iter("article"):
                if "legalArticle" not in (article.get("class") or "").split():
                    continue
                note = " ".join(" ".join(c.text_content().split()) for c in article if "changesToParent" in (c.get("class") or ""))
                acts = []
                for m in _ACT_IN_NOTE.finditer(note):
                    if note[:m.start()].count("(") > note[:m.start()].count(")"):
                        continue  # the decree that set the act in force
                    said = m[3] or ""
                    day = re.search(rf"(?:i kraft|ikr\.) ({_DATE})", said)
                    acts.append((f"{day_of(m[1])}-{m[2]}", day_of(day[1]) if day else None, said))
                found[law].setdefault(number_key(article.get("data-name") or ""), []).extend(acts)
    missing = set(laws) - set(found)
    if missing:
        raise ValueError(f"the pack of laws in force does not have {sorted(missing)}")
    return found


# --- the whole check --------------------------------------------------------------------------------------------------------------

def read_lines(path: Path = READ) -> dict[str, Any]:
    return json.loads(path.read_text("utf-8"))


def check(rows: list[dict[str, Any]], acts: Mapping[str, list[str]], named: Mapping[str, Mapping[str, list[tuple[str, str | None, str]]]],
          by_ai: Mapping[str, Any], as_of: str) -> dict[str, Any]:
    """``laws``: for each law ``since`` and ``sections``; ``held_back`` with the reason; and the counts."""
    read = {(r["law"], number_key(r["number"]), r["day"], r["act"]): r for r in by_ai["versions"]}
    silent = {(r["law"], number_key(r["number"]), r["act"]): r for r in by_ai["no_new_wording"]}
    gaps = {(r["law"], number_key(r["number"]), r["act"]): r for r in by_ai["gaps"]}
    of: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    before: dict[tuple[str, str], dict[str, Any]] = {}
    held: list[dict[str, Any]] = []
    tally: Counter[str] = Counter()
    for row in rows:
        place = (row["law"], row["file"])
        found = found_in(row, before.get(place), acts.get(row["act"]))
        before[place] = row
        key = number_key(row["number"])
        if found is None:
            line = read.get((row["law"], key, row["day"], row["act"]))
            found = "read" if line and line["checksum"] == checksum(row["text"]) else "not_found"
        tally[found] += 1
        if found == "not_found":
            held.append({"law": row["law"], "number": row["number"], "why": "wording_not_found", "act": row["act"], "day": row["day"]})
        of[row["law"]][key].append({**row, "found": found})
    laws: dict[str, Any] = {}
    for law, sections in of.items():
        out = {}
        for key, versions in sections.items():
            have, missing, formerly, same_wording = {v["act"] for v in versions}, [], [], []
            for act, day, said in named[law].get(key, []):
                if (day or "") <= as_of:
                    formerly += [{"number": n, "day": day} for n in re.findall(r"tidligere § ([\d-]+(?: ?[a-zæøå](?![a-zæøå]))?)", said)]
                if act in have or "Kongen bestemmer" in said or (day or act[:10]) > as_of:
                    continue
                gap = gaps.get((law, key, act))
                if gap and run(gap["quote"]) in run("\n".join(acts.get(act) or [])):  # the page quotes the act, so the words must be the act's own
                    missing.append({k: gap[k] for k in ("day", "act", "quote")})
                elif (law, key, act) in silent:
                    same_wording.append(act)
                else:
                    held.append({"law": law, "number": versions[-1]["number"], "why": "act_without_a_version", "act": act, "day": day})
            by_day: dict[str, dict[str, Any]] = {}
            for v in versions:  # two acts on one day: only the last wording was the law, and both made it
                same = by_day.get(v["day"])
                if same and same["text"] is None:
                    same = None  # taken out and put in again the same day: the act that put it in made the wording
                by_day[v["day"]] = {"from": v["day"], "acts": [*(same["acts"] if same else []), v["act"]], "title": v["title"], "text": v["text"],
                                    "found": "read" if same and "read" in (same["found"], v["found"]) else v["found"]}
            ordered = [by_day[d] for d in sorted(by_day)]
            for v, after in zip(ordered, [*ordered[1:], None]):
                v["to"] = after["from"] if after else None
                if after and v["text"] and after["text"]:
                    after["rewritten"] = difflib.SequenceMatcher(None, words(v["text"]), words(after["text"]), autojunk=False).ratio() < REWRITTEN
            last = [v for v in versions if v["text"] is not None][-1]  # the file as it was when the wording was written: it is there also when the section is gone today
            out[key] = {"number": versions[-1]["number"], "source": f"{last['commit']}/{last['path']}", "versions": ordered, "gaps": missing, "formerly": formerly, "no_new_wording": list(dict.fromkeys(same_wording))}
        for h in held:
            if h["law"] == law:
                out.pop(number_key(h["number"]), None)
        laws[law] = {"since": min(r["day"] for s in sections.values() for r in s), "sections": out}
    return {"laws": laws, "held_back": held, "changes": dict(sorted(tally.items()))}
