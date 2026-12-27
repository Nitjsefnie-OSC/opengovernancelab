// ---- the kommune's own forms and local regulations, and Regel-IDE's list of kommune services (issues #276, #866, #867) ----
// The forms and the list are Regel-IDE's work, made by AI and not validated: the mark stands with them. The regulations are Norsk Lovtidend's own
// words. What is not listed is said to be not found, never to be missing, and no regulation is said to apply today.
const LOCAL_LEVEL = { nasjonalt_lik: "Likt i hele landet", lokalt_skjonn: "Kommunen bruker skjønn", lokal_forskrift_mulig: "Kommunen kan lage egen forskrift", lokal_forskrift_pakrevd: "Kommunen må lage egen forskrift" };
const REGELIDE_RIGHT = { legal_basis: "hjemlene", local_level: "hva kommunen kan bestemme selv", purpose_and_result: "formål og resultat", form: "koblingene mellom skjema og tjeneste" };
const REGELIDE_KOMMUNE_PAGE = "https://finnuro.github.io/regel-ide/kommunetjenester/";
const announcedLocally = r => /^LTII\/forskrift\/\d{4}-\d{2}-\d{2}-\d+$/.test(r.dokid || "") ? "https://lovdata.no/dokument/" + r.dokid : null;
const localRegulation = r => { const at = announcedLocally(r); return at ? outside(at, r.title) : r.title; };
function regelideKommuneMark(body) {   // who made it, said next to it (AGENTS.md rule 4)
  const p = (body.provenance || []).find(x => x.input === "regelide_kommune") || {};
  return el("p", {}, el("span", { class: "tag draft merke-ki" }, "Forslag fra KI"), notReviewed(), " ",
    el("span", { class: "soft" }, "Laget av KI hos Regel-IDE" + (p.as_of ? ", datert " + day(p.as_of) : "") + ". De oppgir ikke hvilken modell. ", outside(REGELIDE_KOMMUNE_PAGE, "Se listen hos Regel-IDE")));
}
// The links of a legal basis, each document once with its sections.
function lawLinks(bases) {
  const by = [...bases.reduce((m, b) => m.set(b.document_id, [...(m.get(b.document_id) || []), b]), new Map()).values()];
  return by.map((same, i) => [i ? "; " : "", link("document/" + enc(same[0].document_id), docName(same[0].document_title, same[0].document_short_title)),
    [...new Map(same.filter(b => b.section_number).map(b => [b.section_number, b])).values()].map(b => [" ", b.section_id ? link("section/" + enc(b.section_id), sectionName(b.section_number)) : sectionName(b.section_number)])]);
}
const lawWords = bases => bases.map(b => docName(b.document_title, b.document_short_title) + (b.section_number ? " " + sectionName(b.section_number) : "")).join("; ");

// One kommune: what it has a form for, and what it has made regulations on.
async function kommuneLocalView(code) {
  if (!/^\d{4}$/.test(code || "")) { location.replace("#kommune"); return; }
  const [whole, forms, rules] = await Promise.all([api("/kommuner/" + code), api("/kommuner/" + code + "/service-forms").catch(notThere), api("/kommuner/" + code + "/local-regulations").catch(notThere)]);
  const name = whole.data.region_name, services = forms ? forms.data : [], rows = services.flatMap(s => s.forms.map(f => ({ ...f, service: s.title, area: s.under_law ? s.area : "Kommunens egne ordninger" })));
  visit("Skjemaer og forskrifter: " + short(name, 20));
  show(trailBar(), el("p", { class: "not-in-note" }, link("kommune/" + enc(code), "Tilbake til " + name)),
    el("p", { class: "overline" }, name), el("h1", { class: "small" }, "Skjemaer og lokale forskrifter i " + name),
    el("p", { class: "lead" }, forms ? rows.length ? "Vi har lenker til " + number(rows.length) + (rows.length === 1 ? " skjema" : " skjemaer") + " for " + number(services.length) + (services.length === 1 ? " tjeneste. " : " tjenester. ")
      : "Vi har ingen lenker til skjemaer fra " + name + ". Det betyr ikke at kommunen ikke har noen. " : null,
      rules ? rules.data.length ? "Norsk Lovtidend har kunngjort " + number(rules.data.length) + (rules.data.length === 1 ? " forskrift" : " forskrifter") + " fra kommunen siden 2001. Den nyeste er fra " + day(rules.data[0].date) + "."
        : "Vi fant ingen forskrifter fra kommunen i Norsk Lovtidend siden 2001, med det navnet kommunen har i dag." : null),
    forms && rows.length ? el("section", { class: "group", id: "l-skjemaer", tabindex: "-1" }, el("h2", { class: "small" }, "Skjemaer"), regelideKommuneMark(forms),
      el("p", {}, "KI har koblet hvert skjema til en tjeneste. ", link("regelide-kommune", "Se tjenestene og paragrafene bak")),
      dataTable("Skjemaer på kommunens egne nettsider, slik Regel-IDE fant dem. Koblingen til tjenesten er ikke validert.", [
        { head: "Skjema", value: r => r.name, cell: r => outside(r.url, r.name) }, { head: "Tjeneste", value: r => r.service }, { head: "Område", value: r => r.area }],
        rows, { id: "l-skjema", label: "Søk i skjemaene", hint: "f.eks. barnehage" }), caveats(forms)) : null,
    rules && rules.data.length ? el("section", { class: "group", id: "l-forskrifter", tabindex: "-1" }, el("h2", { class: "small" }, "Lokale forskrifter"),
      el("p", {}, "Listen viser hva kommunen har kunngjort, også endringer. Den viser ikke hva som gjelder i dag. Åpne forskriften hos Lovdata for å se det."),
      dataTable("Forskrifter kunngjort i Norsk Lovtidend, de nyeste først", [
        { head: "Forskrift", value: r => r.title, cell: r => [localRegulation(r), r.changes ? el("div", { class: "soft" }, "Endrer en tidligere forskrift") : null] },
        { head: "Vedtatt", value: r => r.date, cell: r => day(r.date) },
        { head: "I kraft fra", value: r => r.date_in_force_raw, cell: r => (r.date_in_force_raw || "–").replace(/\d{4}-\d{2}-\d{2}/g, d => day(d)) },
        { head: "Hjemmel", value: r => lawWords(r.legal_basis), cell: r => r.legal_basis.length ? lawLinks(r.legal_basis) : "Finnes ikke i dataene våre" }],
        rules.data, { id: "l-forskrift", label: "Søk i forskriftene", hint: "f.eks. gebyr" }), caveats(rules)) : null,
    forms || rules ? null : el("p", {}, "Dette bygget har verken skjemaer eller lokale forskrifter."));
  foot(...(forms || rules ? [forms, rules].filter(Boolean) : [whole]));   // the sources of what the page shows, not of all the kommune's figures
}

// The whole list: every service, the sections behind it, and how much the kommune decides itself.
function regelideKommuneItem(s, section) {   // on a section's page the other sections are left out
  return el("li", {}, el("strong", {}, s.title), " ", el("span", { class: "tag draft merke-ki" }, "Forslag fra KI"),
    s.purpose ? el("div", {}, s.purpose) : null, s.recipients.length ? el("div", { class: "soft" }, "For: " + s.recipients.join(", ")) : null,
    el("div", { class: "soft" }, [LOCAL_LEVEL[s.local_level], s.kommuner_with_a_form ? "Skjema funnet hos " + number(s.kommuner_with_a_form) + (s.kommuner_with_a_form === 1 ? " kommune" : " kommuner") : null].filter(Boolean).join(" · ")),
    section ? null : regelideKommuneBasis(s));
}
const regelideKommuneBasis = s => s.legal_basis.length ? [lawLinks(s.legal_basis.filter(b => b.document_id)), s.legal_basis.some(b => !b.document_id) ? el("div", { class: "soft" }, "Ikke i dataene våre: " + s.legal_basis.filter(b => !b.document_id).map(b => b.ref || b.eli).join(", ")) : null] : s.legal_basis_text || "–";
async function regelideKommuneView() {
  const body = await api("/regelide-kommune-services"), all = body.data.services, listed = all.filter(s => s.under_law), own = all.filter(s => !s.under_law);
  visit("Kommunetjenester fra Regel-IDE");
  show(trailBar(), regelideKommuneMark(body), el("p", { class: "overline" }, "Tjenester og lovhjemler"), el("h1", { class: "small" }, "Kommunetjenester etter loven, fra Regel-IDE"),
    el("p", { class: "lead" }, number(listed.length) + " tjenester og vedtak kommunene har ansvar for, med paragrafene bak. Listen viser også hva kommunen kan bestemme selv."),
    el("p", {}, "Listen er laget av Regel-IDE og kommer i tillegg til ", link("service-types", "vår egen liste"), ". De to er ikke slått sammen, så samme tjeneste kan stå i begge."),
    el("p", {}, "Regel-IDE har latt KI kontrollere stikkprøver. Riktig var " + body.data.measured.map(m => number(m.right) + " av " + number(m.drawn) + " for " + (REGELIDE_RIGHT[m.what] || m.what)).join(", ") + "."),
    el("p", {}, notReviewed(), " KI (Claude Opus 5.6) leste for oss 60 tilfeldige koblinger mellom skjema og tjeneste 26.12.2026. Etter KI-ens vurdering passet 57, én passet delvis og to passet ikke. Ingen person har kontrollert det. ", outside(REPO + "/blob/main/docs/lab/2026-12-26-regel-ide-form-links.md", "Se alle 60"), "."),
    caveats(body),
    dataTable("Tjenester og vedtak i Regel-IDEs liste. Laget av KI, ikke validert.", [
      { head: "Tjeneste", value: s => s.title, cell: s => [el("strong", {}, s.title), s.purpose ? el("div", {}, s.purpose) : null, s.result ? el("div", { class: "soft" }, "Resultat: " + s.result) : null, s.recipients.length ? el("div", { class: "soft" }, "For: " + s.recipients.join(", ")) : null] },
      { head: "Område", value: s => s.area },
      { head: "Paragrafer", value: s => lawWords(s.legal_basis.filter(b => b.document_id)) || s.legal_basis_text, cell: s => [regelideKommuneBasis(s), s.duty === "power" ? el("div", { class: "soft" }, "Kommunen kan, men må ikke") : null, s.basis_unsure ? el("div", { class: "soft" }, "Regel-IDE er usikker på hjemmelen") : null] },
      { head: "Hva kommunen kan bestemme", value: s => LOCAL_LEVEL[s.local_level], cell: s => [LOCAL_LEVEL[s.local_level] || "–", s.local_regulation_basis ? el("div", { class: "soft" }, "Etter " + s.local_regulation_basis) : null, s.local_discretion ? el("div", { class: "soft" }, s.local_discretion) : null] },
      { head: "Kommuner med skjema", number: true, value: s => s.kommuner_with_a_form }], listed, { id: "rk", label: "Søk i tjenestene", hint: "f.eks. barnehage" }),
    own.length ? el("details", { class: "more" }, el("summary", {}, "Ordninger kommuner har skjema for, uten at listen oppgir en lov (" + number(own.length) + ")"),
      el("ul", { class: "list" }, own.map(s => el("li", {}, s.title, el("div", { class: "soft" }, "Skjema funnet hos " + number(s.kommuner_with_a_form) + (s.kommuner_with_a_form === 1 ? " kommune" : " kommuner")))))) : null,
    reviewIt());
  foot(body);
}

// The two blocks on a section's page.
const regelideKommuneBlock = (body, id) => el("section", { class: "group", id: "liste-regelide-kommune", tabindex: "-1", "aria-label": "Kommunetjenester i Regel-IDEs liste" },
  el("h3", {}, "Kommunetjenester i Regel-IDEs liste som bygger på paragrafen (" + number(body.data.length) + ")"), regelideKommuneMark(body),
  el("ul", { class: "list" }, body.data.map(s => regelideKommuneItem(s, id))), el("p", { class: "soft" }, link("regelide-kommune", "Se hele listen")), caveats(body));
function localRegulationsBlock(body) {
  const { total, shown } = body.page;
  return el("section", { class: "group", id: "liste-lokale", tabindex: "-1", "aria-label": "Lokale forskrifter gitt med hjemmel i paragrafen" },
    el("h3", {}, "Lokale forskrifter gitt med hjemmel i paragrafen (" + number(total) + ")"),
    el("p", {}, "Kunngjort i Norsk Lovtidend siden 2001, også endringer." + (total > shown ? " Her er de " + number(shown) + " nyeste." : "") + " Listen viser ikke hva som gjelder i dag."),
    el("ul", { class: "list" }, body.data.slice(0, 5).map(localRegulationItem)),
    body.data.length > 5 ? el("details", { class: "more" }, el("summary", {}, "Vis de " + number(body.data.length - 5) + " neste"), el("ul", { class: "list" }, body.data.slice(5).map(localRegulationItem))) : null, caveats(body));
}
const localRegulationItem = r => el("li", {}, localRegulation(r), el("div", { class: "soft" }, day(r.date), r.kommune_code ? [" · ", link("kommune-lokalt/" + enc(r.kommune_code), "Alt fra " + r.kommune_name)] : [r.applies_to ? " · Gjelder for " + r.applies_to : null, r.issued_by ? " · Fastsatt av " + r.issued_by : null]));
