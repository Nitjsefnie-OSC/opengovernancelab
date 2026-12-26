// ---- what a section said on an earlier day, before this portal began to keep the wordings (issue #578) -------------------
// Three laws have it. Lexifina has put the versions together from Norsk Lovtidend, and the build shows only those that were held
// against the announcement and whose newest version is the text the portal has. A time whose wording is missing is said to be missing.
const dayBefore = text => { const d = new Date(text + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() - 1); return d.toISOString().slice(0, 10); };
const actLink = act => announced("lov/" + act, actWords("lov/" + act));
// The times the section has had, newest first: { from, to, version } where the wording is known, { from, to, gap } where it is not, { from, to } where the
// number was not in the law. The newest version is not among them: it is the section's own text.
function earlierTimes(versions, gaps) {
  const out = [];
  versions.slice(0, -1).forEach((v, i) => {
    const cut = v.text === null ? null : gaps.filter(g => g.day >= v.from && g.day < v.to).sort((a, b) => a.day < b.day ? -1 : 1)[0], next = versions[i + 1];
    if (v.text === null) { out.push({ from: v.from, to: v.to }); return; }
    if (!cut || cut.day > v.from) out.push({ from: v.from, to: cut ? cut.day : v.to, version: v, next: next.text === null ? null : next, missing: cut || null });
    if (cut) out.push({ from: cut.day, to: v.to, gap: cut });
  });
  return out.reverse();
}
const byAiToo = (v, readBy) => v.found === "read" ? " Programmet vårt kunne ikke avgjøre om ordlyden er riktig. KI (" + modelName(readBy.generated_by) + ") har lest den mot kunngjøringen " + day(readBy.read_on) + ". Ikke validert av et menneske." : "";
function earlierLaw(kept) {
  if (!kept) return null;
  const versions = kept.versions, newest = versions[versions.length - 1], times = earlierTimes(versions, kept.gaps), first = versions[0], known = times.filter(t => t.version).length;
  const moved = kept.formerly.map(f => f.day), another = t => moved.some(d => t.to <= d);   // the rule that has the number now came to it on that day: what stood there before is another rule
  const span = t => day(t.from) + " til og med " + day(dayBefore(t.to));
  const made = v => v.acts.length === 1 && v.acts[0] === kept.document_id.slice(4) ? ["Slik sto den i loven da den begynte å gjelde (", actLink(v.acts[0]), ")."] : ["Kom med ", v.acts.map((a, i) => [i ? i === v.acts.length - 1 ? " og " : ", " : "", actLink(a)]), "."];
  const now = !kept.newest_is_today ? ["Den siste ordlyden Lexifina har, gjaldt fra " + day(newest.from) + ". Den er endret etter det, se «Hva som er endret i teksten»."]
    : !kept.in_force ? ["Paragrafen gikk ut " + day(newest.from) + "."]
    : versions.length === 1 ? ["Ordlyden har vært den samme siden " + day(newest.from) + "."] : ["Dagens ordlyd har stått siden " + day(newest.from) + ". ", made(newest)];
  return el("details", { class: "lawtext earlierlaw" }, el("summary", {}, times.length ? "Hva paragrafen sa før (" + number(known) + " " + (known === 1 ? "tidligere ordlyd" : "tidligere ordlyder") + ")" : "Ordlyden er den samme siden " + day(newest.from)),
    el("div", { class: "earlier-in" }, el("p", {}, now),
      kept.gaps.length ? el("p", {}, el("strong", {}, "En endring mangler. "), "Vi har ikke ordlyden for hele tiden. Det står nedenfor hvor.") : null,
      times.map(t => t.version ? el("details", { class: "earlier-one" }, el("summary", {}, span(t)),
          another(t) ? el("p", {}, el("strong", {}, "En annen regel. "), "Lovens paragrafer fikk nye numre " + day(moved[0]) + ". Dette sto i § " + kept.number + " før det.") : null,
          el("p", {}, made(t.version), byAiToo(t.version, kept.read_by)),
          t.version.title ? el("p", {}, el("strong", {}, t.version.title)) : null,
          el("div", { class: "text" }, t.version.text),
          t.next && t.next.rewritten && !moved.includes(t.to) ? el("p", {}, "Teksten under dette nummeret ble nesten helt ny " + day(t.next.from) + ". Nummeret kan ha gått over til en annen regel.")
          : t.next && !moved.includes(t.to) ? later("Vis hva som ble endret " + day(t.next.from), () => [t.missing ? el("p", {}, "Her er også endringen fra " + day(t.missing.day) + ", som mangler hos Lexifina.") : null,
            el("p", { class: "difflegend" }, el("del", {}, "Gjennomstreket"), " er tatt ut. ", el("ins", {}, "Understreket"), " er satt inn."),
            t.version.title !== t.next.title ? el("p", {}, "Tittelen: ", (wordDiff(t.version.title || "", t.next.title || "") || []).map(([kind, words]) => changedPart(kind, words))) : null,
            diffText(t.version.text, t.next.text)]) : null)
        : t.gap ? el("p", { class: "earlier-gap" }, el("strong", {}, span(t) + ": ordlyden mangler. "), t.gap.said_nb + " Det kom med ", actLink(t.gap.act), ", men Lexifina har ikke tatt med endringen. Derfor viser vi ingen tekst for denne tiden.")
        : el("p", {}, el("strong", {}, span(t) + ": "), "ingen paragraf hadde dette nummeret.")),
      kept.formerly.length ? el("p", {}, "Innholdet sto før " + day(kept.formerly[0].day) + " helt eller delvis i § " + [...new Set(kept.formerly.map(f => f.number))].join(" og § ") + ".") : null,
      first.from > kept.since ? el("p", {}, "Fra " + day(kept.since) + " til " + day(first.from) + " gjaldt det ingen § " + kept.number + " i loven.") : null,
      el("p", { class: "soft" }, "Teksten før " + day(kept.since) + ", fra loven som gjaldt da, har vi ikke. Kilder: Norsk Lovtidend hos Lovdata (NLOD 2.0), og ", outside(kept.repository + "/blob/" + kept.commit + "/lover/" + kept.file, "Lexifina"),
        " (CC0 1.0), som har satt sammen ordlydene fra kunngjøringene. Vi har kontrollert dem mot kunngjøringene med et program. Det er ingen offisiell utgave. Trenger du ordlyden i en sak, så les kunngjøringen.")));
}
// A part that is made when the reader opens it: comparing many wordings at once would hold the page up.
function later(words, make) {
  const box = el("details", { class: "earlier-diff" }, el("summary", {}, words));
  box.addEventListener("toggle", () => { if (box.open && box.children.length === 1) box.append(el("div", {}, make())); });
  return box;
}
