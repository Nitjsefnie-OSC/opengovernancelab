"""The versions of each section in lexifina/norway-law: a git history where each commit is what one act changed on one day.

A commit that changes the law has the act in its author address (``lov-2014-06-20-52@lovdata.invalid``) and the day the
change took effect in the line ``In-force:``. The day of the commit is not used. Each section is a file of its own.
Everything read is data: nothing in the repository is run.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/lexifina/norway-law"
# The commit the check was made for, and the day Lexifina says it read Lovdata's data (REPRODUCE.md). A newer one comes in only by a reviewed change here.
COMMIT = "3abe234042eb427213b64d15f0e5a11e521dbf5c"
AS_OF = "2026-10-29"
LAWS = {"law:2018-06-22-83": "kommuneloven", "law:2008-06-27-71": "plan-og-bygningsloven", "law:2021-06-18-97": "barnevernsloven"}
_ACT = re.compile(r"lov-(\d{4}-\d{2}-\d{2}-\d+)@lovdata\.invalid")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_HEADING = re.compile(r"#+ § ?(\d+(?: ?[A-Z])?(?:-\d+)?(?: ?[a-zæøå])?)\. ?(.*)")


class SourceError(RuntimeError):
    """The history cannot be read, or is not what this code knows."""


def _git(folder: Path, *args: str, given: bytes | None = None) -> bytes:
    try:
        done = subprocess.run(["git", "-C", str(folder), *args], input=given, capture_output=True, check=False, timeout=180, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except subprocess.TimeoutExpired:
        raise SourceError(f"git {args[0]} did not finish in three minutes") from None
    if done.returncode:
        raise SourceError(f"git {args[0]} failed: {done.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    return done.stdout


def fetch(folder: Path, commit: str = COMMIT, repository: str = REPOSITORY) -> None:
    """The whole history up to ``commit``, some 80 MB, without a working copy."""
    folder.mkdir(parents=True, exist_ok=True)
    _git(folder, "init", "--quiet", "--bare", ".")
    _git(folder, "fetch", "--quiet", "--no-tags", repository, commit)


def _blobs(folder: Path, names: list[str]) -> list[str]:
    out, texts, at = _git(folder, "cat-file", "--batch", given="".join(n + "\n" for n in names).encode()), [], 0
    for name in names:
        end = out.index(b"\n", at)
        head = out[at:end].split()
        if head[-1] == b"missing":
            raise SourceError(f"{name} is not in the history")
        size = int(head[2])
        texts.append(out[end + 1:end + 1 + size].decode("utf-8"))
        at = end + size + 2
    return texts


def number_key(number: str) -> str:
    """"§ 29-7 a" and "§ 29-7a" are one section."""
    return re.sub(r"[§\s]", "", number).lower()


def read(folder: Path, commit: str = COMMIT, laws: dict[str, str] = LAWS) -> list[dict[str, Any]]:
    """Each change of a section, oldest first: ``law``, ``file``, ``day``, ``act``, ``commit``, ``number``, ``title`` and ``text`` (null when it is taken out)."""
    rows: list[dict[str, Any]] = []
    for law, name in laws.items():
        wanted = []
        log = _git(folder, "log", "--reverse", "--topo-order", "--format=%H|%ae|%(trailers:key=In-force,valueonly,separator=%x20)", commit, "--", name, f"lover/{name}").decode()
        for line in log.splitlines():
            sha, author, day = line.split("|")
            act = _ACT.fullmatch(author)
            if not act:
                continue  # a change of the repository's own, such as moving the folders
            if not _DAY.fullmatch(day.strip()):
                raise SourceError(f"commit {sha[:9]} has no day it took effect")
            changed = _git(folder, "diff-tree", "--root", "--no-commit-id", "--name-status", "--no-renames", "-r", sha, "--", name, f"lover/{name}").decode()
            for entry in changed.splitlines():
                status, path = entry.split("\t")
                file = path.rsplit("/", 1)[-1]
                if file.startswith("paragraf-"):
                    wanted.append((status, path, {"law": law, "file": f"{name}/{file}", "day": day.strip(), "act": act[1], "commit": sha}))
        if not wanted:
            raise SourceError(f"the history has no versions of {name}")
        texts = iter(_blobs(folder, [f"{row['commit']}:{path}" for status, path, row in wanted if status != "D"]))
        numbers: dict[str, str] = {}
        for status, _, row in wanted:
            if status == "D":
                rows.append({**row, "number": numbers[row["file"]], "title": None, "text": None})
                continue
            first, _, rest = next(texts).partition("\n")
            head = _HEADING.fullmatch(first.strip())
            if not head:
                raise SourceError(f"{row['file']} at {row['commit'][:9]} does not begin with a section's number")
            numbers[row["file"]] = head[1]
            rows.append({**row, "number": head[1], "title": head[2].strip(), "text": rest.strip()})
    return rows
