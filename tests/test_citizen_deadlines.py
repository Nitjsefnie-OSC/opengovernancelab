"""The citizen's workbench: the last day to complain (issue #994) and the services with rules of their own (issue #995).
The page's own code is run in node, with the law's sentences given here. Nothing is fetched."""

from __future__ import annotations

import datetime
import json
import re
import subprocess

import pytest

from ogl_ontology.services.fees import deadline

from test_portal_reader import NODE, ROOT

pytestmark = pytest.mark.skipif(NODE is None, reason="node is needed to run the page's code")
SRC = ROOT / "site/portal/src"
PAGE = (SRC / "workbench_citizen.js").read_text("utf-8")
WAYS = re.search(r"const workbenchWays = .+?\n}\)\(\);\n", (SRC / "workbench_ways.js").read_text("utf-8"), re.S).group(0)
HEALTH, SOCIAL, CHILD = "law:1999-07-02-63", "law:2009-12-18-131", "law:2021-06-18-97"
STUBS = """const day = w => { const [y, m, d] = w.split("-").map(Number); return d + "." + m + "." + y; }, number = String, docName = (t, s) => s || t, sectionHead = n => "§ " + n, sectionReport = { filled: t => !!String(t || "").trim() };
const enc = encodeURIComponent; var lowerFirst = t => t, tag = t => t, short = t => t;
"""


def run(then: str, rights: list[str] = (), service: bool = True):
    """What `then` gives, with `L` the page's letter, `m` a matter resting on `rights`, and `s(got, law)` what the reader has filled in."""
    shared = WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (SRC / "workbench.js").read_text("utf-8"), re.S).group(0)
    script = STUBS + shared + PAGE + f"""
      const L = citizenLetter, rules = Object.fromEntries(Object.entries(L.RULES).map(([k, all]) => [k, all.map(([id, words, lead]) => ({{ label: "Fakta", text: lead + "«" + words + "»", refs: [{{ publisher: "Lovdata", title: id, url: "https://lovdata.no/" + id, date: "24.12.2026" }}] }}))]));
      const m = {{ service: {json.dumps({"label": "Prøvetjeneste"} if service else None)}, limits: L.limitsFor({json.dumps([{"document_id": r} for r in rights])}), rules, texts: [], right: null }};
      const s = (got, law = "") => ({{ ...L.empty(), stand: "no", choice: "complain", what: "Prøvesak", got, law }});
      console.log(JSON.stringify({then}));"""
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


@pytest.mark.parametrize(("got", "weeks", "last"), [
    ("2026-12-03", 3, "2026-12-24"),   # a Thursday: the eve is a working day
    ("2026-12-04", 3, "2026-12-28"),   # Christmas Day, 26 December and a Sunday
    ("2026-12-05", 3, "2026-12-28"),
    ("2026-12-10", 3, "2026-12-31"),   # New Year's Eve is a working day
    ("2026-12-11", 3, "2027-01-04"),   # New Year's Day is a Friday, and a weekend follows
    ("2026-12-12", 3, "2027-01-04"),
    ("2026-11-27", 4, "2026-12-28"),
    ("2026-12-03", 4, "2026-12-31"),
    ("2026-12-04", 4, "2027-01-04"),
    ("2027-03-04", 3, "2027-03-30"),   # Maundy Thursday to Easter Monday
    ("2027-04-10", 3, "2027-05-03"),   # 1 May, a Saturday
    ("2027-04-15", 3, "2027-05-07"),   # Ascension Day
    ("2027-04-24", 3, "2027-05-18"),   # a Saturday, then Whit Sunday, and Whit Monday that is 17 May
    ("2028-04-26", 3, "2028-05-18"),   # 17 May on a Wednesday
    ("2026-06-01", 3, "2026-06-22"),
])
def test_a_time_limit_that_ends_on_a_day_off_runs_to_the_next_working_day(got: str, weeks: int, last: str):
    found = run(f"L.lastDay(m, s('{got}'), '{got}').days", [HEALTH if weeks == 4 else SOCIAL])
    assert [(d["weeks"], d["last"]) for d in found] == [(weeks, last)]


def test_every_day_of_twelve_years_is_moved_as_the_other_reader_of_the_same_rule_moves_it():
    days = [(datetime.date(2024, 1, 1) + datetime.timedelta(days=n)).isoformat() for n in range(12 * 365)]
    assert run(f"Array.from({{ length: {len(days)} }}, (_, n) => new Date(Date.UTC(2024, 0, 1 + n)).toISOString().slice(0, 10)).map(g => L.lastDay(m, s(g), g).days[0].last)", [SOCIAL]) == [deadline("complaint", d)["by"] for d in days]


def test_the_day_is_past_only_after_the_moved_day():
    assert run("['2026-12-27', '2026-12-28', '2026-12-29'].map(t => L.lastDay(m, s('2026-12-04'), t).state)", [SOCIAL]) == ["open", "open", "past"]
    assert run("[L.pastOf(m, s('2026-12-04'), L.lastDay(m, s('2026-12-04'), '2026-12-27')), L.pastOf(m, s('2026-12-03'), L.lastDay(m, s('2026-12-03'), '2026-12-27'))]", [SOCIAL]) == \
        ["", "Fristen vi har regnet ut, er gått ut. Spør den som traff vedtaket, om klagen likevel kan behandles."]


def test_a_moved_day_says_so_with_both_sections_and_a_day_that_is_not_moved_says_nothing_of_it():
    moved, plain, health = (run(f"L.limitOf(m, s('{got}'), '2026-12-27')", [law]) for got, law in (("2026-12-04", SOCIAL), ("2026-12-03", SOCIAL), ("2026-11-27", HEALTH)))
    assert moved["sums"][0]["text"] == "Fikk du vedtaket 4.12.2026, er siste dag 28.12.2026. Det er tre uker etter, flyttet fra fredag 25.12.2026 fordi fristen ikke kan ende på en lørdag, søndag eller helligdag."
    assert "§ 30 sier" in moved["moved"][0]["text"] and "§ 149 sier" in moved["moved"][1]["text"] and len(moved["moved"]) == 2 and len(moved["sums"][0]["refs"]) == 3
    assert plain["sums"][0]["text"] == "Fikk du vedtaket 3.12.2026, er siste dag 24.12.2026. Det er tre uker etter." and not plain["moved"] and len(plain["sums"][0]["refs"]) == 1
    assert "§ 7-7 sier" in health["moved"][2]["text"] and len(health["sums"][0]["refs"]) == 4   # why the rule holds for a health service too


@pytest.mark.parametrize(("rights", "service"), [([], False), ([SOCIAL, CHILD, HEALTH], True)])
def test_where_two_time_limits_are_possible_both_are_shown_until_the_reader_has_said_which(rights: list[str], service: bool):
    """24 days after the decision, three weeks have passed and four have not."""
    def said(law: str, today: str = "2026-12-27"):
        return run(f"[L.limitOf(m, s('2026-12-03', '{law}'), '{today}').sums.map(x => x.text), L.pastOf(m, s('2026-12-03', '{law}'), L.lastDay(m, s('2026-12-03', '{law}'), '{today}'))]", rights, service)
    sums, past = said("")
    assert len(sums) == 2 and "siste dag 31.12.2026" in sums[0] and "siste dag 24.12.2026" in sums[1]
    assert past == "Fristen på tre uker er gått ut. Gjelder vedtaket en helse- eller omsorgstjeneste, er fristen fire uker, og siste dag er 31.12.2026."
    assert said("health") == [["Fikk du vedtaket 3.12.2026, er siste dag 31.12.2026. Det er fire uker etter."], ""]
    sums, past = said("other")
    assert len(sums) == 1 and "24.12.2026" in sums[0] and "Helse- og omsorgstjenester har fire uker." in past
    assert ("Noen lover har en annen frist." in past) is (not service)
    assert "fire uker" in said("", "2027-01-20")[1]


def test_a_service_with_one_time_limit_asks_nothing():
    assert [run("m.limits.map(l => l.weeks)", rights) for rights in ([HEALTH], [SOCIAL], [SOCIAL, CHILD])] == [[4], [3], [3]]


def test_the_letter_has_the_moved_day_with_its_sections_and_only_the_time_limit_the_reader_chose():
    letter = "L.textOf(m, s('2026-12-04', '%s'), '2026-12-27').map(b => b.text).join('\\n')"
    health, both = run(letter % "health", service=False), run(letter % "", service=False)
    assert "er siste dag 4.1.2027" in health and "§ 149 sier" in health and "§ 7-5 sier" in health and "§ 29 sier" not in health
    assert "er siste dag 4.1.2027" in both and "er siste dag 28.12.2026" in both
    assert "Du har ikke valgt hva slags tjeneste vedtaket gjelder. Teksten har begge fristene." in run("L.missingOf(m, s('2026-12-04'))", service=False)


def test_no_rule_quoted_for_a_service_with_its_own_rules_is_forvaltningslovens():
    """Barnehageloven § 17 sets chapters IV to VI of forvaltningsloven aside, and tannhelsetjenesteloven § 2-1 the whole act."""
    own = run("Object.entries(CITIZEN_OWN_RULES).map(([id, x]) => [id, CITIZEN_ELSEWHERE.includes(id), x.rules.map(r => r[0])])")
    assert {i for i, _, _ in own} == {"service_type:barnehageplass", "service_type:tannhelsetjeneste"}
    for name, elsewhere, sections in own:
        assert elsewhere and len(sections) >= 3 and not any("1967-02-10-0" in x for x in sections), name


def test_an_individual_plan_rests_on_the_health_act_as_well():
    rows = [json.loads(line) for line in (ROOT / "core/publish/drafts/service_types.jsonl").read_text("utf-8").splitlines() if '"service-type-individuell-plan-og-koordinator"' in line]
    assert {b["ref"] for b in rows[0]["legal_basis"] if b["role"] == "right"} == {"LOV-1999-07-02-63 § 2-5", "LOV-2009-12-18-131 § 28", "LOV-2021-06-18-97 § 15-9"}


HOME = """(async () => {
  const seen = {}, on = {}, node = (t, a, ...c) => ({ t, a: a || {}, c: c.flat(9).filter(x => x !== null && x !== false && x !== undefined), value: "", addEventListener(e, f) { on[e] = f; }, replaceChildren(...n) { this.c = n; }, set textContent(x) { this.c = [x]; } });
  const words = n => typeof n === "string" ? n : n.c.map(words).join(" "), links = n => typeof n === "string" ? [] : [...(n.a.href ? [n.a.href] : []), ...n.c.flatMap(links)];
  globalThis.el = node; globalThis.link = (h, t) => node("a", { href: h }, t); globalThis.visit = () => {}; globalThis.foot = () => {}; globalThis.pageWatch = () => () => false; globalThis.draftList = () => null; globalThis.ofState = () => false;
  globalThis.localStorage = { length: 0 }; workbench.drafts = () => []; sectionReport.count = (n, a, b) => n + " " + (n === 1 ? a : b);
  let input, list; globalThis.show = (...n) => { const all = x => typeof x === "string" ? [] : [x, ...x.c.flatMap(all)], every = n.flat(9).filter(Boolean).flatMap(all); input = every.find(x => x.a.id === "wb-tjeneste"); list = every.find(x => x.a.class === "list"); };
  const right = [{ role: "right", in_build: true, document_title: "Prøveloven", section_number: "1" }], row = ([id, label]) => ({ id: "service_type:" + id, label, recipients: "alle", legal_basis: right });
  globalThis.everyRow = async () => ({ data: %s.map(row) });
  await citizenHome();
  for (const q of %s) { input.value = q; on.input(); seen[q] = links(list); }
  console.log("FOUND" + JSON.stringify(seen));
})()"""


def test_the_finder_finds_the_services_the_main_search_finds_and_leads_a_barnehage_to_its_own_rules():
    services = [["plass-i-sykehjem", "Plass i sykehjem"], ["hjemmet", "Helsetjenester i hjemmet og praktisk bistand"], ["barnehageplass", "Plass i barnehage"], ["stoettekontakt", "Støttekontakt"]]
    script = STUBS + (SRC / "find.js").read_text("utf-8") + WAYS + re.search(r"const workbench = .+?\n}\)\(\);\n", (SRC / "workbench.js").read_text("utf-8"), re.S).group(0) + PAGE + HOME % (json.dumps(services), json.dumps(["sykehjemsplass", "hjemmehjelp", "barnehageplass", "tøtte", "finnesikke"]))
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1500:]
    at = "arbeidsbenk/innbygger/service_type%3A"
    assert json.loads(done.stdout.split("FOUND")[1]) == {"sykehjemsplass": [at + "plass-i-sykehjem"], "hjemmehjelp": [at + "hjemmet"], "barnehageplass": [at + "barnehageplass"], "tøtte": [at + "stoettekontakt"], "finnesikke": []}
