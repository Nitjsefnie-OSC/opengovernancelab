// ---- the workbench for a citizen (issue #851): from a service and where the matter stands to a question, a request or a complaint -------
// #arbeidsbenk/innbygger lists the services where the law gives someone a right, #arbeidsbenk/innbygger/<service> is one of them and
// #arbeidsbenk/innbygger/annet is any other decision. The page quotes the law, works out the last day to complain and marks that as a calculation.
// It never says that the reader has the right or that the kommune is wrong, and it asks for nothing about the reader's health or life.
const citizenLetter = (() => {
  const { LABEL } = workbench, { filled } = sectionReport;
  const STANDS = [["apply", "Jeg har ikke søkt ennå"], ["wait", "Jeg venter på svar"], ["no", "Jeg har fått nei, eller mindre enn jeg ba om"], ["unclear", "Jeg har fått et svar jeg ikke forstår"]];
  const WAYS = [["ask", "Spørre hva som gjelder"], ["when", "Spørre når svaret kommer"], ["reasons", "Be om begrunnelsen"], ["access", "Be om å få se dokumentene"], ["complain", "Klage"], ["help", "La noen hjelpe deg"]];
  // Which ways are shown first for each place the matter can stand. The others can still be opened; none is chosen beforehand.
  const FIRST = { apply: ["ask", "help"], wait: ["when", "access", "help"], no: ["reasons", "access", "complain", "help"], unclear: ["ask", "reasons", "access", "help"] };
  const KIND = { ask: "SPØRSMÅL OM EN TJENESTE (UTKAST)", when: "SPØRSMÅL OM NÅR SVARET KOMMER (UTKAST)", reasons: "SPØRSMÅL OM BEGRUNNELSE (UTKAST)", access: "SPØRSMÅL OM INNSYN (UTKAST)", complain: "KLAGE (UTKAST)" };
  const HEAD = { ask: "Spørsmål om ", when: "Når kommer svaret om ", reasons: "Begrunnelse for vedtaket om ", access: "Innsyn i saken om ", complain: "Klage på vedtaket om " };
  const SAME_FOR_ALL = "Det KI har skrevet om hva du kan gjøre, er det samme for alle tjenester.";
  const HEALTH = "law:1999-07-02-63";   // pasient- og brukerrettighetsloven has a time limit of its own for a complaint
  const RULES = {   // the law's own sentences, looked up in the build before they are shown
    ask: [["section:1967-02-10-0:kapittel-3-paragraf-1", "Uavhengig av om sak pågår, plikter forvaltningsorganet innen sitt sakområde å gi veiledning som nevnt i annet ledd til en person som spør om sine rettigheter og plikter i et konkret forhold som har aktuell interesse for ham.", "Forvaltningsloven § 11 sier: "]],
    when: [["section:1967-02-10-0:kapittel-3-paragraf-2", "Forvaltningsorganet skal forberede og avgjøre saken uten ugrunnet opphold.", "Forvaltningsloven § 11 a sier: "], ["section:1967-02-10-0:kapittel-3-paragraf-2", "I saker som gjelder enkeltvedtak, skal det gis foreløpig svar etter annet ledd dersom en henvendelse ikke kan besvares i løpet av en måned etter at den er mottatt.", "Den samme paragrafen sier: "]],
    reasons: [["section:1967-02-10-0:kapittel-5-paragraf-2", "Enkeltvedtak skal grunngis.", "Forvaltningsloven § 24 sier: "], ["section:1967-02-10-0:kapittel-5-paragraf-3", "I begrunnelsen skal dessuten nevnes de faktiske forhold som vedtaket bygger på.", "Forvaltningsloven § 25 sier: "]],
    access: [["section:1967-02-10-0:kapittel-4-paragraf-3", "En part har rett til å gjøre seg kjent med sakens dokumenter, for så vidt ikke annet følger av reglene i §§ 18 til 19", "Forvaltningsloven § 18 sier: "]],
    complain: [["section:1967-02-10-0:kapittel-6-paragraf-6", "Underinstansen skal foreta de undersøkelser klagen gir grunn til.", "Underinstansen er den som traff vedtaket. Forvaltningsloven § 33 sier: "]],
    help: [["section:1967-02-10-0:kapittel-3-paragraf-7", "En part har rett til å la seg bistå av advokat eller annen fullmektig på alle trinn av saksbehandlingen.", "Forvaltningsloven § 12 sier: "]],
    told: [["section:1967-02-10-0:kapittel-5-paragraf-5", "I underretningen skal videre gis opplysning om klageadgang, klagefrist, klageinstans og den nærmere fremgangsmåte ved klage", "Brevet du fikk, skal si hvordan du kan klage. Forvaltningsloven § 27 sier: "]],
    weeks3: [["section:1967-02-10-0:kapittel-6-paragraf-2", "Fristen for å klage er 3 uker fra det tidspunkt underretning om vedtaket er kommet frem til vedkommende part.", "Forvaltningsloven § 29 sier: "]],
    weeks4: [["section:1999-07-02-63:kapittel-8-paragraf-6", "Fristen for klage etter § 7-2 er fire uker etter at vedkommende fikk eller burde ha fått tilstrekkelig kunnskap til å fremme en klage.", "Pasient- og brukerrettighetsloven § 7-5 sier: "]],
    late: [["section:1967-02-10-0:kapittel-6-paragraf-4", "Selv om klageren har oversittet klagefristen, kan klagen tas under behandling", "Det finnes unntak når fristen er ute. Forvaltningsloven § 31 sier: "]],
    postpone: [["section:1967-02-10-0:kapittel-8-paragraf-2", "Underinstansen, klageinstans eller annet overordnet organ kan beslutte at vedtak ikke skal iverksettes før klagefristen er ute eller klagen er avgjort.", "Forvaltningsloven § 42 sier: "]],
  };
  const DAY = /^\d{4}-\d\d-\d\d$/, onDay = (date, days) => { const [y, m, d] = date.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10); };
  // The last day to complain, worked out from the day the reader got the decision. `state` is what cannot be worked out, or whether the day has passed.
  function lastDay(m, s, today) {
    if (!DAY.test(s.got) || onDay(s.got, 0) !== s.got) return { state: "none" };
    if (s.got > today) return { state: "ahead" };
    const last = onDay(s.got, m.weeks * 7); return { state: last < today ? "past" : "open", last };
  }
  function dayOf(m, s, today) {
    const d = lastDay(m, s, today), rule = m.rules[m.weeks === 4 ? "weeks4" : "weeks3"][0];
    return d.last && rule ? { label: LABEL.sum, text: "Fikk du vedtaket " + day(s.got) + ", er siste dag " + day(d.last) + ". Det er " + (m.weeks === 4 ? "fire" : "tre") + " uker etter. Vi har ikke flyttet dagen hvis den er i en helg.", refs: rule.refs } : null;
  }
  // One month after the reader asked or applied: from that day the law wants a preliminary answer in a case about a decision. Null while there is no day, or it is ahead.
  function monthOf(m, s, today) {
    const rule = m.rules.when[1]; if (!rule || !DAY.test(s.sent) || onDay(s.sent, 0) !== s.sent || s.sent > today) return null;
    const [y, mo, d] = s.sent.split("-").map(Number), days = new Date(Date.UTC(y, mo + 1, 0)).getUTCDate(), after = new Date(Date.UTC(y, mo, Math.min(d, days))).toISOString().slice(0, 10);
    return { label: LABEL.sum, text: "Kom søknaden eller spørsmålet fram " + day(s.sent) + ", er en måned gått " + day(after) + ".", refs: rule.refs };
  }
  const empty = () => ({ v: 1, what: "", stand: "", got: "", sent: "", want: "", because: "", asks: "", postpone: false, helper: false, own: { title: "" }, choice: "" });
  const alternativesOf = s => [...WAYS.filter(([id]) => id !== "help").map(([id, title]) => ({ id, title, on: true })), { id: "own", title: s.own.title.trim(), on: !!s.own.title.trim() }];
  const about = (m, s) => m.service ? "«" + m.service.label + "»" : filled(s.what) ? s.what.trim() : "[skriv hva saken gjelder]";
  const need = what => "Må fylles ut av deg: " + what + ".";
  const LACKS = { ask: [["asks", "hva du lurer på"]], when: [["sent", "når du søkte eller spurte"]], reasons: [["got", "når du fikk vedtaket"]], access: [], complain: [["got", "når du fikk vedtaket"], ["want", "hvilken endring du ber om"], ["because", "hvorfor du mener det"]], own: [["asks", "hva du vil skrive"]] };
  function missingOf(m, s) {
    const today = new Date().toLocaleDateString("sv-SE"), d = lastDay(m, s, today);
    return [s.stand ? null : "Du har ikke valgt hvor saken står.", s.choice ? null : "Du har ikke valgt hva du vil gjøre. Teksten er et spørsmål til du velger noe annet.", m.service || filled(s.what) ? null : need("hva saken gjelder"),
      ...LACKS[s.choice || "ask"].map(([key, what]) => filled(s[key]) ? null : need(what)), d.state === "ahead" ? "Dagen du fikk vedtaket, er fram i tid. Sjekk datoen." : null,
      s.choice === "complain" && d.state === "past" ? "Fristen vi har regnet ut, er gått ut. Spør den som traff vedtaket, om klagen likevel kan behandles." : null].filter(Boolean);
  }
  function textOf(m, s, today) {
    const w = workbench.writer({ ...m, name: "Utkast" }), { blocks, head, p, say, mine, made, list } = w, way = s.choice === "own" ? "own" : s.choice || "ask", of = about(m, s), rules = key => { for (const r of m.rules[key] || []) say(r, key); };
    const open = (key, more, what, at) => filled(s[key]) ? mine(more, s[key], at) : p(need(what), at), complain = way === "complain";
    blocks.push({ kind: "kind", text: KIND[way] || KIND.ask }, { kind: "title", text: way === "own" ? s.own.title.trim() : HEAD[way] + of + (way === "when" ? "?" : ""), at: "saken" });
    made(today);
    p("Til: " + (complain || way === "reasons" ? "den som traff vedtaket." : "kommunen eller fylkeskommunen som har ansvar for tjenesten."), "saken");
    head("SAKEN", "saken");
    p({ ask: "Jeg ber om veiledning om " + of + ".", when: "Jeg venter på svar i saken min om " + of + ".", reasons: "Jeg ber om å få begrunnelsen for vedtaket om " + of + ".", access: "Jeg ber om å få se dokumentene i saken min om " + of + ".", complain: "Jeg klager på vedtaket om " + of + ".", own: "Saken gjelder " + of + "." }[way], "saken");
    if (DAY.test(s.got) && ["reasons", "complain", "access", "own"].includes(way)) mine(", når jeg fikk vedtaket", day(s.got), "got"); else if (complain || way === "reasons") p(need("når du fikk vedtaket"), "got");
    if (way === "when") { if (DAY.test(s.sent)) mine(", når jeg søkte eller spurte", day(s.sent), "sent"); else p(need("når du søkte eller spurte"), "sent"); }
    if (m.right) say(m.right, "saken");
    if (complain) {
      head("DETTE BER JEG OM", "want"); open("want", ", endringen jeg ber om", "hvilken endring du ber om", "want");
      if (s.postpone) { p("Jeg ber om at vedtaket ikke settes i verk før klagen er avgjort.", "postpone"); rules("postpone"); }
      head("DERFOR KLAGER JEG", "because"); open("because", ", begrunnelse", "hvorfor du mener det", "because");
    } else {
      head("DETTE BER JEG OM", "asks");
      if (way === "when") p("Når kan jeg regne med svar? Hvis saken tar lang tid, ber jeg om å få vite hvorfor.", "asks");
      if (way === "reasons") p("Hvilke regler bygger vedtaket på, og hvilke opplysninger om saken er lagt til grunn?", "asks");
      if (way === "access") p("Jeg ber om en liste over dokumentene. Hvis noe er unntatt, ber jeg om å få vite hvilken regel det bygger på.", "asks");
      if (["ask", "own"].includes(way)) open("asks", ", spørsmål", way === "own" ? "hva du vil skrive" : "hva du lurer på", "asks"); else if (filled(s.asks)) mine(", spørsmål", s.asks, "asks");
    }
    if (s.helper) p("Jeg har en som hjelper meg i saken. Skriftlig fullmakt ligger ved hvis hjelperen ikke er advokat.", "help");
    const law = way === "own" ? "" : way;
    if ((m.rules[law] || []).length || complain || s.helper) { head("REGLENE JEG VISER TIL", law || "help"); if (law) rules(law); if (way === "when" && monthOf(m, s, today)) say(monthOf(m, s, today), "sent"); if (s.helper) rules("help"); if (complain) { rules(m.weeks === 4 ? "weeks4" : "weeks3"); const d = dayOf(m, s, today); if (d) say(d, "got"); } }
    head("FØR DU SENDER (TA BORT DENNE DELEN)");
    p("Skriv navn, adresse og saksnummer først når du sender. Send teksten i skjemaet eller postkassen den som har saken, oppgir.");
    if (complain) p("Står det en annen frist i brevet du fikk, følg den tidligste av de to. Klagen skal være undertegnet.");
    p("Teksten sier ikke at du har rett til tjenesten, eller at noen har gjort en feil. Det er det den som behandler saken, som må vurdere.");
    p("Opplysninger kan mangle eller være endret. Åpne kildene for å kontrollere dem.");
    return list();
  }
  return { STANDS, WAYS, FIRST, KIND, RULES, HEALTH, SAME_FOR_ALL, lastDay, dayOf, monthOf, empty, alternativesOf, missingOf, textOf };
})();

// Services that are themselves a step in a case, or whose complaints follow rules of their own. They are left out of the list, and the page says so.
const CITIZEN_ELSEWHERE = ["service_type:klage-paa-vedtak", "service_type:klage-paa-karakter", "service_type:partsinnsyn", "service_type:innsyn-i-egne-personopplysninger", "service_type:valg-av-og-fritak-for-meddommere", "service_type:forhaandskonferanse-i-byggesak", "service_type:vitnemaal-og-foering-av-fravaer", "service_type:trygt-og-godt-skolemiljoe"];
const citizenRight = t => t.legal_basis.filter(b => b.role === "right" && b.in_build);
async function citizenHome(says) {
  const at = "arbeidsbenk/innbygger/", body = await everyRow("/service-types"), rows = body.data.filter(t => !ofState(t) && citizenRight(t).length && !CITIZEN_ELSEWHERE.includes(t.id)).sort((a, b) => a.label.localeCompare(b.label, "nb")), away = body.data.filter(t => CITIZEN_ELSEWHERE.includes(t.id)).sort((a, b) => a.label.localeCompare(b.label, "nb"));
  const input = el("input", { type: "search", id: "wb-tjeneste", class: "wb-field", autocomplete: "off" }), count = el("p", { role: "status", class: "soft" }), list = el("ul", { class: "list" });
  const item = t => { const b = citizenRight(t)[0]; return el("li", {}, link(at + enc(t.id), t.label), el("div", { class: "soft" }, "For: " + lowerFirst(t.recipients) + " · " + docName(b.document_title, b.document_short_title) + " " + sectionHead(b.section_number))); };
  const draw = () => { const q = input.value.trim().toLowerCase(), met = rows.filter(t => !q || (t.label + " " + t.recipients).toLowerCase().includes(q)); list.replaceChildren(...met.map(item)); count.textContent = met.length ? sectionReport.count(met.length, "tjeneste", "tjenester") + "." : "Ingen treff. Prøv et annet ord, eller velg «Et annet vedtak»."; };
  input.addEventListener("input", draw); draw();
  visit("Arbeidsbenk: innbyggere");
  show(el("p", {}, link("for/innbygger", "Rettigheter og tjenester")), el("p", { class: "overline" }, "Arbeidsbenk · Rettigheter og tjenester"), el("h1", { class: "small" }, "Hvilken tjeneste gjelder det?"), says ? el("p", { class: "note" }, says) : null,
    el("p", { class: "lead" }, "Velg tjenesten. Du får se hva loven sier, og et utkast til et spørsmål eller en klage som du kan sende selv."), draftList(workbench.drafts("innbygger"), at),
    el("p", {}, link(at + "annet", "Et annet vedtak, eller en tjeneste som ikke står her")),
    el("section", { class: "group" }, el("h2", { class: "small" }, "Tjenester der loven gir noen en rett"), body.data.some(ofState) ? el("p", {}, "Her er kommunens og fylkeskommunens tjenester. Staten har egne frister og regler for klage på flere områder. ", link("service-types/stat", "Se statens tjenester"), ".") : null, el("p", { class: "soft" }, "KI har koblet tjenestene til paragrafene. Ikke validert, og listen er ikke fullstendig. Om retten gjelder deg, avhenger av vilkårene i paragrafen."), el("p", { class: "wb-p" }, el("label", { for: "wb-tjeneste" }, "Finn tjenesten"), input), count, list),
    away.length ? el("details", { class: "more" }, el("summary", {}, "Saker som følger andre regler"), el("p", { class: "soft" }, "Disse har egne regler for klage, eller er selv et steg i en sak. Les paragrafene på siden for hver av dem."), el("ul", { class: "list" }, away.map(t => el("li", {}, link("service-type/" + enc(t.id), t.label))))) : null);
  foot(body);
}

async function citizenBench(id) {
  if (!id) return citizenHome();
  const [body, written] = await Promise.all([everyRow("/service-types"), api("/area-texts").catch(notThere)]), service = id === "annet" ? null : body.data.find(t => t.id === id && !ofState(t) && citizenRight(t).length && !CITIZEN_ELSEWHERE.includes(id));
  if (id !== "annet" && !service) return citizenHome("Vi fant ikke tjenesten i adressen, eller den følger andre regler. Velg en annen, eller «Et annet vedtak».");
  const L = citizenLetter, dated = lawDated(body.build), rights = service ? citizenRight(service) : [], keys = Object.keys(L.RULES), sections = await Promise.all(rights.map(b => api("/sections/" + enc(b.section_id)).catch(notThere)));
  const quoted = await Promise.all(keys.map(k => Promise.all(L.RULES[k].map(r => quotedRule(r, dated)))));
  const refs = sections.filter(Boolean).map(x => x.data).map(x => ({ publisher: "Lovdata", title: docName(x.document.title, x.document.short_title) + " " + sectionHead(x.number), url: x.lovdata_url || "https://api.lovdata.no/", date: dated(x.document.id) }));
  const m = { name: service ? service.label : "Et annet vedtak", alone: true, service, code: "", areas: [], figures: null, duties: null, lawSource: {}, dated, weeks: rights.some(b => b.document_id === L.HEALTH) ? 4 : 3, rules: Object.fromEntries(keys.map((k, i) => [k, quoted[i].filter(Boolean)])), texts: written ? written.data.citizen.filter(kiMarked) : [],
    right: refs.length ? { label: workbench.LABEL.analysis, more: ", ikke validert", text: "Tjenesten bygger på " + sectionReport.joined(refs.map(r => r.title)) + ". Om vilkårene er oppfylt, må vurderes i saken.", refs } : null };
  const today = new Date().toLocaleDateString("sv-SE"), choice = sectionChoice(L.alternativesOf, "Hva vil du skrive?", ""), wayBox = el("div", {}), dayBox = el("div", {}), ruleBox = el("div", {}), only = {}, nodes = {};
  const facts = (ui, rows) => el("ul", { class: "wb-facts" }, rows.filter(Boolean).map(f => ui.statement(f)));
  function drawDay(ui) {   // the time limit, as soon as there is a decision
    const d = L.lastDay(m, ui.s, today), sum = L.dayOf(m, ui.s, today), got = ["no", "unclear"].includes(ui.s.stand);
    nodes.got.hidden = !got; nodes.sent.hidden = ui.s.stand !== "wait";
    const month = ui.s.stand === "wait" ? L.monthOf(m, ui.s, today) : null;
    dayBox.replaceChildren(...(!got ? month ? [facts(ui, [m.rules.when[1], month])] : [] : [el("h3", {}, "Fristen for å klage"), facts(ui, [...m.rules[m.weeks === 4 ? "weeks4" : "weeks3"], sum, ...m.rules.told, ...(d.state === "past" && m.weeks === 3 ? m.rules.late : [])]),
      el("p", { class: "note" }, d.state === "none" ? "Fyll inn når du fikk vedtaket, så regner vi ut siste dag." : d.state === "ahead" ? "Dagen du skrev, er fram i tid. Sjekk datoen." : d.state === "past" ? "Fristen vi har regnet ut, er gått ut. Spør den som traff vedtaket, om klagen likevel kan behandles." : "Står det en annen frist i brevet, følg den tidligste.")]));
  }
  function drawWays(ui) {
    const first = L.FIRST[ui.s.stand] || [], rest = L.WAYS.filter(([k]) => !first.includes(k)); ruleBox.replaceChildren(...(first.length ? [facts(ui, first.flatMap(k => m.rules[k]))] : [el("p", {}, "Velg hvor saken står under «Saken» først.")]));
    const way = ([key]) => nodes[key];
    wayBox.replaceChildren(...(first.length ? [...L.WAYS.filter(([k]) => first.includes(k)).map(way), el("details", { class: "more" }, el("summary", {}, "Andre ting du kan gjøre"), rest.map(way))] : L.WAYS.map(way))); }
  const showFor = ui => { const at = ui.s.choice || "ask"; only.asks.hidden = at === "complain"; only.complain.hidden = at !== "complain"; };
  const parts = ui => {
    const { field, tick, ownPart } = ui, date = (key, label) => { const node = el("input", { type: "date", id: "wb-" + key, class: "wb-field", max: today }); node.addEventListener("input", () => { ui.s[key] = node.value; drawDay(ui); ui.changed(key); }); ui.controls.push(() => { node.value = ui.s[key]; }); return el("p", { class: "wb-p" }, el("label", { for: "wb-" + key }, label), node); };
    nodes.got = date("got", "Når fikk du vedtaket?"); nodes.sent = date("sent", "Når søkte eller spurte du?");
    const stand = el("fieldset", { class: "wb-choice" }, el("legend", {}, "Hvor står saken?"), el("div", { class: "wb-options" }, L.STANDS.map(([key, title]) => { const r = el("input", { type: "radio", name: "wb-stand", value: key }); r.addEventListener("change", () => { ui.s.stand = key; drawDay(ui); drawWays(ui); ui.changed("saken"); }); ui.controls.push(() => { r.checked = ui.s.stand === key; }); return el("label", { class: "wb-tick" }, r, el("span", {}, title)); })));
    only.asks = el("div", {}, ownPart("spørsmål", field("Hva vil du spørre om eller si?", () => ui.s.asks, v => { ui.s.asks = v; }, "asks", 3)));
    only.complain = el("div", {}, ownPart("klagen", field("Hvilken endring ber du om?", () => ui.s.want, v => { ui.s.want = v; }, "want", 2), field("Hvorfor mener du det?", () => ui.s.because, v => { ui.s.because = v; }, "because", 4)),
      el("p", { class: "soft" }, "Private opplysninger, for eksempel om helse, kan du heller skrive inn når du sender klagen."), tick("Be om at vedtaket ikke settes i verk før klagen er avgjort", () => ui.s.postpone, on => { ui.s.postpone = on; }, "postpone"));
    const pickedBox = el("div", {}, choice.box(ui, null)); for (const does of ["change", "click"]) pickedBox.addEventListener(does, () => showFor(ui));
    for (const [key, title] of L.WAYS) nodes[key] = el("article", { class: "wb-alt" }, el("h3", {}, title), sectionSides(m, title, sectionReport.textFor(m, key)), key === "help" ? tick("Jeg har en som hjelper meg. Ta det med i teksten", () => ui.s.helper, on => { ui.s.helper = on; }, "help") : null);
    return [
      [service ? null : ownPart("hva saken gjelder", field("Hva gjelder saken?", () => ui.s.what, v => { ui.s.what = v; }, "saken")), stand, nodes.got, nodes.sent, el("p", { class: "soft" }, "Vi spør ikke om navn, helse eller hvorfor du søker."), dayBox],
      [service ? [el("h3", {}, "Paragrafen tjenesten bygger på"), sections.filter(Boolean).map((x, i) => [i ? null : facts(ui, [m.right]), el("details", {}, el("summary", {}, "Les " + sectionHead(x.data.number) + " i " + docName(x.data.document.title, x.data.document.short_title)), el("p", { style: "white-space:pre-line" }, x.data.text))]), el("p", {}, link("service-type/" + enc(service.id), "Mer om tjenesten"))] : null, el("h3", {}, "Hva loven sier om saken din nå"), ruleBox],
      [el("p", { class: "note" }, m.texts.length ? L.SAME_FOR_ALL : "KI har ikke skrevet hva som taler for og mot. Det må du vurdere selv."), el("p", {}, "Det ene hindrer ikke det andre. Rekkefølgen er ikke en rangering."), wayBox,
        el("article", { class: "wb-alt" }, el("h3", {}, "Vente og ikke gjøre noe nå"), el("p", {}, "Har du fått et vedtak, løper klagefristen likevel. KI har ikke skrevet noe om dette valget."), facts(ui, m.rules[m.weeks === 4 ? "weeks4" : "weeks3"])),
        el("article", { class: "wb-alt" }, el("h3", {}, "Noe annet"), ownPart("noe annet", field("Hva skal teksten handle om?", () => ui.s.own.title, v => { ui.s.own.title = v; }, "alt-own"))), pickedBox, only.asks, only.complain]];
  };
  return workbench.bench({ key: "innbygger." + id, m, areas: [], first: L.empty, parts, textOf: L.textOf, missingOf: L.missingOf, into: "skjemaet eller postkassen den som har saken, oppgir", pick: "", nameOf: s => service ? service.label : s.what.trim() || "Et annet vedtak",
    tidy: s => { if (!L.STANDS.some(([k]) => k === s.stand)) s.stand = ""; if (s.choice && !L.alternativesOf(s).some(a => a.id === s.choice && a.on)) s.choice = ""; },
    redraw: (ui, where) => { if (where === "alt-own") choice.draw(ui); if (["alt-own", "valg"].includes(where)) showFor(ui); }, filled: ui => { choice.clear(); choice.draw(ui); drawDay(ui); drawWays(ui); showFor(ui); }, visited: "Brev: " + short(m.name, 26), bodies: [body, written].filter(Boolean),
    heads: () => [el("p", {}, link("arbeidsbenk/innbygger", "Velg en annen tjeneste")), el("p", { class: "overline" }, "Arbeidsbenk · Rettigheter og tjenester"), el("h1", { class: "small" }, "Hva gjør du videre?"), el("p", { class: "lead" }, m.name), el("p", { class: "wb-when" }, el("strong", {}, "Når: "), "Har du fått et vedtak, løper en frist for å klage. Fyll inn dagen under, så regner vi den ut.")] });
}
