"""What an act says takes effect "straks", from Norsk Lovtidend to the row of the changed section (issue #1089)."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest
from lovtidend import atonce
from lovtidend.__main__ import run_repeals
from ogl_publish.steps.changedsections import said_at_once

# Lov 19. juni 2026 nr. 35, part II, word for word from Lovdata's open pack lovtidend-avd1-2026.
BARNEVERN = ["Loven gjelder fra den tiden Kongen bestemmer. De enkelte bestemmelsene kan settes i kraft til ulik tid.",
             "Endringene i barnevernsloven § 1-2, § 5-1 første ledd bokstav e, § 12-3, § 13-4, § 14-16 og § 14-23 trer i kraft straks.",
             "Departementet kan gi overgangsbestemmelser. Ny § 14-26 gjelder kontroll av vedtak som treffes etter ikrafttredelsestidspunktet."]


def test_the_sections_an_act_names_are_read_and_the_sentence_is_kept_word_for_word():
    assert atonce.said_in(BARNEVERN) == [{"words": BARNEVERN[1], "law": "barnevernsloven", "sections": ["1-2", "5-1", "12-3", "13-4", "14-16", "14-23"]}]


@pytest.mark.parametrize("words", ["Loven trer i kraft straks.", "Forskriften trer i kraft straks", "Endringene trer i kraft straks.", "Denne forskrift trer i kraft straks og gjelder til og med 31. desember 2021.", "Lova tek til å gjelde straks.",
                                   "Endringane blir sette i verk straks.", "Vedtaket trer i kraft straks med virkning for inntektsåret 2022."])
def test_an_act_that_says_it_of_the_whole_of_itself(words):
    assert atonce.said_in(["§ 2 skal lyde:", words]) == [{"words": words.rstrip(".") + ".", "law": None, "sections": None}]


@pytest.mark.parametrize("blocks", [
    ["Forskriften trer i kraft straks, med unntak for § 3 og § 24, som trer i kraft fra den tid Miljødirektoratet bestemmer."],
    ["Forskriften trer i kraft straks, men § 3 trer i kraft 1. juli 2026."],
    ["Loven trer i kraft straks. Endringen i § 4 trer i kraft 1. juli 2026."],
    ["Endringene under I trer i kraft straks."],
    ["Endringene i §§ 3 til 7 trer i kraft straks."],
    ["Endringene i lov A § 3 og lov B § 4 trer i kraft straks."],
    ["§ 2 trer i kraft straks."],   # it can be the act's own § 2
    ["Loven trer ikke i kraft straks."],
    # Lov 30. juni 2006 nr. 53, word for word: the section it names is the one that does not take effect at once (QA on PR 1144).
    ["Alle endringane med unnatak av endringa i straffeprosesslova § 102 tek til å gjelde straks. Endringa i straffeprosesslova § 102 gjeld frå det tidspunktet Kongen fastset."],
    ["Alle endringane med unnatak av endringa i straffeprosesslova § 102 tek til å gjelde straks."],
    ["Alle endringene med unntak av endringen i straffeprosessloven § 102 trer i kraft straks."],
    ["Endringene i barnevernsloven og barnelova § 3 trer i kraft straks."],
    ["Endringene i § 3 unntatt annet ledd trer i kraft straks."],
    ["Forskriften trer i kraft straks med virkning fra 1. januar 2020, med unntak av bestemmelsen om gebyr."],
    ["Forskriften trer i kraft straks og gjelder til den dagen departementet bestemmer."],
    ["Forskriften trer i kraft straks og gjelder § 3 fra 1. juli 2020."],
    ["Endringene i § 3 trer i kraft straks og gjelder § 4 fra 1. juli 2020."],
    ["Endringen i § 3 om gebyr og vedlegg 2 trer i kraft straks."],
    ["Loven trer i kraft straks.", "Forskriften trer i kraft straks."],
    ["Endringen i § 2-8 sjette ledd trer i kraft straks. Endringen i § 2-8 sjuende ledd trer i kraft 1. juli 2016."],
    ["Rederiet skal straks varsle politiet om vilkår som trer i kraft."],
    ["Loven trer i kraft 1. januar 2027."],
])
def test_where_the_words_leave_a_doubt_nothing_is_read(blocks):
    assert atonce.said_in(blocks) == []


def test_what_hangs_on_the_day_of_the_act_is_no_other_day():
    assert [s["words"] for s in atonce.said_in(["Loven trer i kraft straks.", "Når loven trer i kraft, oppheves lov 1. juni 1990 nr. 2.", "Samtidig med at loven trer i kraft, endres navnet."])] == ["Loven trer i kraft straks."]


def test_a_section_with_another_day_too_is_left_out_and_the_others_are_kept():
    (said,) = atonce.said_in(["Endringene i § 2-8 sjette ledd og § 3 trer i kraft straks.", "Endringen i § 2-8 sjuende ledd trer i kraft 1. juli 2016."])
    assert said["sections"] == ["3"]


@pytest.mark.parametrize("law", ["barnevernsloven", "plan- og bygningsloven", "helse- og omsorgstjenesteloven", "straffeprosesslova"])
def test_the_name_of_one_law_is_read(law):
    assert atonce.said_in([f"Endringen i {law} § 3 trer i kraft straks."])[0]["law"] == law


def test_a_sentence_that_names_no_law_is_kept_only_when_the_act_changes_one_document():
    """Lov 23. oktober 2020 nr. 117 changes more than one law and says "Endringen i § 13 annet ledd trer i kraft straks." (QA on PR 1144)."""
    def read(*changes: str) -> list:
        listed = "".join(f"<li>{c}</li>" for c in changes)
        return atonce.read_act("law:2020-10-23-117", "2020-10-23", f'<dd class="changesToDocuments"><ul>{listed}</ul></dd><main><p>Endringen i § 13 annet ledd trer i kraft straks.</p></main>')["at_once"]
    assert len(read("lov/2020-06-12-62")) == 1 and read("lov/2020-06-12-62", "lov/2020-06-23-99") == read() == []


@pytest.mark.parametrize(("listed", "numbers"), [("§§ 3, 4 og 5 a", ["3", "4", "5a"]), ("§ 10 a første ledd og § 11", ["10a", "11"]), ("§ 3-2 nytt fjerde punktum", ["3-2"])])
def test_the_ways_a_list_of_sections_is_written(listed, numbers):
    assert atonce.said_in([f"Endringene i {listed} trer i kraft straks."])[0]["sections"] == numbers


def test_a_sentence_is_used_only_for_the_section_and_the_law_it_names():
    said = {"at_once": atonce.said_in(BARNEVERN)}
    name = ("Lov om barnevern (barnevernsloven)", "Barnevernsloven – bvl")
    assert said_at_once(said, "13-4", name, only_document=False) == said_at_once(said, "§ 5-1", name, False) == BARNEVERN[1]
    assert said_at_once(said, "3-2", name, True) is None and said_at_once(said, "13-4", ("Lov om barn (barnelova)", "Barnelova"), True) is None
    unnamed = {"at_once": atonce.said_in(["Endringen i § 13 trer i kraft straks."])}
    assert said_at_once(unnamed, "13", ("X", None), only_document=True) and said_at_once(unnamed, "13", ("X", None), only_document=False) is None


def _file(legacy: str, announced: str, body: str) -> bytes:
    return (f'<html><body><header><dl><dd class="legacyID">{legacy}</dd><dd class="dateOfPublication">{announced}</dd></dl></header>'
            f"<main>{''.join(f'<p>{b}</p>' for b in body)}</main></body></html>").encode()


def test_every_act_of_the_packs_has_a_record_and_two_files_that_disagree_give_none(tmp_path: Path):
    pack = tmp_path / "lovtidend-avd1-2026.tar.bz2"
    files = {"nl-1.xml": _file("LOV-2026-06-19-35", "2026-06-19 12:05", BARNEVERN), "sf-2.xml": _file("FOR-2026-06-20-1", "2026-06-23 14:10", ["Forskrift 6. januar 1990 nr. 7 om ting oppheves."]),
             "sf-3.xml": _file("FOR-2026-06-21-2", "2026-06-23 14:10", ["Forskriften trer i kraft straks."]), "sf-4.xml": _file("FOR-2026-06-21-2", "2026-06-24 14:10", ["Noe annet."])}
    with tarfile.open(pack, "w:bz2") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(f"lti/2026/{name}")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    manifest = run_repeals(tmp_path / "out", [pack], "2026-12-28T00:00:00Z")
    assert (manifest["repeals"], manifest["announcements"], manifest["acts_that_say_at_once"]) == (1, 3, 1)
    rows = {r["act"]: r for r in map(json.loads, (tmp_path / "out" / "announcements.jsonl").read_text("utf-8").splitlines())}
    assert (rows["law:2026-06-19-35"]["announced"], len(rows["law:2026-06-19-35"]["at_once"])) == ("2026-06-19", 1)
    assert (rows["forskrift:2026-06-20-1"]["announced"], rows["forskrift:2026-06-20-1"]["at_once"]) == ("2026-06-23", [])
    assert (rows["forskrift:2026-06-21-2"]["announced"], rows["forskrift:2026-06-21-2"]["at_once"]) == (None, [])
