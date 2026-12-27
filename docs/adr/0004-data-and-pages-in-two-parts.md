---
title: "ADR 0004: the data is made on GitHub, and the host makes only the pages"
type: adr
date: 2026-12-27
status: proposed
source: "the owner's question in chat on 27 Dec 2026, whether the solution can be split in parts now that it is very big; written by a project thread (AI)"
related:
  issues: [432, 611, 900, 903]
  prs: [901, 902]
depends_on: "ADR 0002 (one read-only database file per build) and ADR 0003 (the build as plain files)"
sources:
  - id: measured
    title: "Our own runs of the build script, 27 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/issues/903
    kind: owner
    note: "figures in the section Measured"
  - id: merges
    title: "The merges to main from 24 to 27 Dec 2026"
    url: https://github.com/yazzamanz/opengovernancelab/commits/main
    kind: owner
    note: "counted with git diff --name-only on each merge"
---

# ADR 0004: the data is made on GitHub, and the host makes only the pages

Status: **proposed**. Only the owner marks it accepted.

## Context

Every build on Netlify asked all the sources, read the whole law, made the database and wrote the pages, also when a pull request changed one button. On 27 December 2026 the morning build was stopped by Netlify's limit of about 18 minutes. The build can be made faster (issue #900), and it still grows with every source.

## Decision

**The build script has two parts. The line between them is the database file of ADR 0002.**

| Part | From | To | Where it runs |
| --- | --- | --- | --- |
| Data | the sources, Lovdata's packs, the drafts | the database file, with the packs, the kommune boundaries and the earlier law texts | GitHub, by the workflow `portal-data`: each night, and after a merge that changed what the data is made from |
| Pages | that data, `site/portal`, the live site's kept wordings | the folder `dist/`, checked | Netlify, in every build |

The data is kept on the release `portal-data`, under a **key**: a checksum of every file the data can be made from. A build on Netlify works out the key of its own commit and takes the data with that key. **When there is none, it makes the data itself, as before.** The same script does both, so there is one description of how the data is made.

Data is not taken when

- it was made by other code (another key);
- it is more than 36 hours old, or 6 hours for the nightly build;
- the build is for the live site and Lovdata has published a newer pack since;
- it is not whole.

**A file counts as a part of the data until somebody says that it does not** (`PAGE_FOLDERS` and `PAGE_FILES` in `scripts/portal_data.py`). The workflow deletes the page files before it makes the data, so a step that began to read one of them fails there.

## Why this line and not one per topic

- A site of its own for SIM Norge, Lovlab or the kommune pages would still need the same database, so the long part would be made once for each. Each publish of a site also costs credits.
- Of the 204 merges from 24 to 27 December, about one in four changed no data code [merges]. Most changes cross topics: a source, a step and a page. A line between topics would be crossed by most of them.
- The hard checks, the export and the comparison with the live site stay in one place and run in every build.

## What it costs

- **After a merge that changes the data, the next build is only short when the workflow has finished.** A build that starts at the merge finds nothing with its key and makes everything. For a short build: merge with `[skip netlify]`, wait until `portal-data` is green, then publish.
- A preview of a pull request that changes the data makes everything, since only reviewed code on main may keep data.
- The database file can be downloaded by anyone. What it holds is checked for personal data in the build (`ogl_publish.privacy`), and the pages are made from it. If a name must be taken out in a hurry, the files on the release must be deleted too; the three newest are kept.
- The figures of a build by day are from the data's own time and not from the minute of the build. The pages show the day each source was read, as before.

## How to turn it off

`OGL_TAKE_DATA=0` in Netlify's environment, or delete the release. Every build then makes everything.

## Measured

On a cloud machine with four cores, from an empty store, before pull requests 901 and 902:

| | Seconds |
| --- | --- |
| The data part | 769 |
| Both parts in one build, while other tests ran on the machine | 866 |
| The page part, with the data taken from a server on the same machine | 136, of which 118 for the kept wordings and the export |

The kept data is 163 MB to fetch and 693 MB as a database. The two ways gave the same site: 18,774 files, the same byte for byte but for `data/portal_data.json` and `data/store.json`, which are about the build. The data was made with the page files deleted, and the other build from the whole repository. Not measured: a build on Netlify, and the workflow on GitHub.

### On Netlify, 27 December 2026

Production builds as Netlify's public deploy list gives them (`deploy_time`, in seconds):

| Deploy | Commit | Data | Seconds |
| --- | --- | --- | --- |
| 26 Dec, 18:47 UTC | `4c8dbb6` | made on Netlify | 1041 |
| 27 Dec, 06:12 UTC | `f49c75a` | made on Netlify | stopped, no time given |
| 27 Dec, 08:37 UTC | `4dd8647` | made on Netlify, after pull requests 901 and 902 | 786 |
| 27 Dec, 12:23 UTC | `20aa437` | taken from the workflow `portal-data` | 141 |

For the last of them, the live site's `data/portal_data.json` said `{"taken":true,"made_at":"2026-12-27T11:17:45Z"}`, so the data was made on GitHub. That was one build each way, on different commits, so it says how large the gain is, not that every build will be as quick.

## Next

- Run only the tests a change can affect on a pull request, and the whole suite on main.
- Fetch the large parts of the page (SIM Norge, Lovlab, the pyramid) when they are opened, each from its own files, so that pull requests on different topics do not meet in the same lines.
