---
title: "The state's services: how the first ones were chosen, and how well their sections fit"
type: lab
date: 2026-12-27
status: proposed
source: "State bodies' own service pages, Felles datakatalog, Oppgaveregisteret and Regel-IDE's catalogue, read 27 December 2026; Lovdata's open packs"
related:
  issues: [866, 23]
---

# The state's services on the one list

AI chose, wrote and checked everything here. No person who knows the field, and no lawyer, has read it. There are no figures for how much a service is used.

## How they were chosen

An AI (Claude Opus 5.6) read the pages where state bodies list their services, and chose a service when all three held:

1. It is for private persons, or for someone who starts or runs a small business or association.
2. People meet it in an ordinary life event: family, study, work, illness, disability, housing, driving, travel and ID, tax and moving, pension, death, disputes, starting a business, military service.
3. A national body or Statsforvalteren decides, registers or pays it.

Left out: single aids, calculators, look-ups, grants to organisations and industry permits, also when many use them. That gave 349 services from 24 bodies. Two of them, økonomisk sosialhjelp and kvalifiseringsprogrammet, are the kommune's by law and were on the list already. There the page at Nav is one more source, so 347 are new.

For 327 of the 349 the AI read the body's page. For 22 it read only the title of the page, and the portal says so on the service.

## Their sections

The same AI read the laws and regulations in Lovdata's open packs and tied each service to the sections it rests on, with the exact words it chose them for. Another model (Claude Fable 5.2) then judged every tie. It was not told that 113 wrong neighbouring sections had been mixed in.

| First reading | Judged | Whole | Part | Rejected |
|---|---|---|---|---|
| The ties | 806 | 482 | 319 | 5 |
| The wrong ones mixed in | 113 | 4 | 28 | 81 |

The five it rejected were removed, which left 801. So a "whole" is a fairly safe yes, and a "part" is a weak one: about a quarter of the wrong sections were also called "part". The portal writes beside such a section that it covers only a part of the service, and what is missing.

The file has 812 ties, 485 whole and 327 part. The way from 801 to 812:

| | Ties | Whole | Part |
|---|---|---|---|
| Left from the first reading | 801 | 482 | 319 |
| Taken out: three services where the sections were too general | -4 | 0 | -4 |
| Added: rules that apply from 1 January 2027, judged by the same second model, with no wrong ones mixed in | +19 | +5 | +14 |
| Left out: the two services that are the kommune's, which have their sections on the list already | -4 | -2 | -2 |
| In the file | 812 | 485 | 327 |

336 of the 347 new services have a section. The other 11 say why the AI found none.

## The rest that were found

The same reading found 3,793 more services at 139 bodies. They are on the list under the body that has them, without sections. Nobody has looked for the law behind them, so none of them is said to lack one.

| What the AI saw | Services |
|---|---|
| The body's page | 3,103 |
| Only the title of the page | 462 |
| Only an entry in a public register | 228 |

- 4 of them are services a kommune provides that were on the list already. They lead there and are not counted once more, so the list has 3,789 new ones.
- The list is not complete. Of the services the bodies themselves have in public registers, the reading found about two in three on the pages. Ten sites were closed to programs or did not answer, regjeringen.no among them. Large sites are only partly read. Universities, colleges and hospitals are not included.
- A second reading of 160 by the same model (Claude Opus 5.6), without the first answers, agreed for 152 on whether our list had the service from before. How often a name, a recipient or a result is right has not been measured.
- On 27 December 457 of the addresses were opened: those where only the title had been read, and six without https. 424 answered. Of the other 33, 12 are closed to programs by robots.txt, and 21 gave no usable answer, which can be the network we asked from. The weekly link check reads the rest.

## What the build does with them

The words each section was chosen for are looked up in the law on the day of the build. When they are gone, the section is not shown. A section that applies only from a later day, or no longer applies, is not shown either.

The ministry comes from Enhetsregisteret, as the unit above the body (`scripts/public_bodies.py`). Statsforvalteren is looked up as Statsforvalterens fellestjenester, and Helsenorge as Helsedirektoratet. The courts are under no ministry there, and the portal says that.
