# Lexifina connector

Package `lexifina` (issues #556 and #578). It reads what the sections of three laws said on earlier days from [lexifina/norway-law](https://github.com/lexifina/norway-law), a git history that Lexifina has made from Norsk Lovtidend, and checks each version before the portal shows it.

```bash
python -m lexifina fetch --out data/derived/lexifina        # about 1,000 small files, each at a fixed commit
python -m lexifina check --versions data/derived/lexifina/lexifina_versions.jsonl --laws gjeldende-lover.tar.bz2 \
    --pack lovtidend-avd1-2001-2025.tar.bz2 --pack lovtidend-avd1-2026.tar.bz2 --out data/derived/lexifina
```

No law text is committed: `pinned.json` has only the commits, days, acts and file names, and one checksum of the whole. `fetch` reads from raw.githubusercontent.com. Lovdata's packs are NLOD 2.0, and Lexifina's own compilation is CC0 1.0, as [its README](https://github.com/lexifina/norway-law) states. The page names both.

## The check

1. Every new wording is looked for in the act that made it. On 26 December 2026: of 1,014 changes, 706 stand there whole, 248 have only the named parts changed, and 60 were read by an AI and are listed in `read_by_ai.json`.
2. Every act in Lovdata's note under a section must have a version, or be explained in that file. This finds the one known gap, plan- og bygningsloven § 26-1 from 20 April 2018 to 1 July 2025.
3. The newest version must be the text the portal has. `ogl_publish.earlierlaw` asks this when the site is written.

A section that fails is held back and named in the log. The test behind it is in [the lab note](../../../docs/lab/2026-12-26-lexifina-older-versions.md).

## A newer commit, or another law

Change `COMMIT` and `AS_OF`, or `LAWS`, in `history.py`, clone the repository, run `python -m lexifina pin --clone FOLDER`, and then both commands. Read each line the log names against the act before you add it to `read_by_ai.json`. Do not add a line to make the log quiet.
