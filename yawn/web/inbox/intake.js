// A draft contains local File references and explicit answers. The server owns
// recognition, all quoted amounts, reconciliations and any decision evidence.
import { $, button, esc } from "/decisions/ui.js";
import { renderMap, bindMap, renderRemittance, bindRemittance, worksheetEvidence } from "./mapping.js";
import { lens, bindLens, why } from "./source.js";
import { review, remember, remembered, forget, forgetAll, renderOutcome, wireOutcome } from "./ordinary.js";

const formats = ".csv,.tsv,.xlsx,.json,.jsonl,.ndjson,.txt,.html,.htm,.eml";
const quiet = (id, text) => button(id, text, "quiet");
const lines = list => (list || []).map(line => `<li>${esc(line)}</li>`).join("");
const source = file => ({ file, answers: [], id: Symbol(), replacements: 0 });
function label(file, index) {
  const format = file.name.match(/\.(csv|tsv|xlsx|json|jsonl|ndjson|txt|html?|eml|pdf|xls|xlsm|png|jpg|jpeg)$/i)?.[1];
  return `File ${index + 1}${format ? " · " + format.toUpperCase() : ""}`;
}

function sourceLabel(row, index) {
  const name = label(row.file, index);
  return row.replacements ? name + " · Replacement " + row.replacements : name;
}

function choiceLabel(q, option) {
  return q.key === "payment" && q.references && option.value !== "separate" ? "Yes, link for review" : option.label;
}

function ask(item, name, primary) {
  const q = item.question;
  const detail = text => text ? `<small>${text.split(" · ").map(esc).map(part =>
    `<span>${part}</span>`).join(" · ")}</small>` : "";
  const guidance = {
    heading: "Compare the highlighted line with the issuer on the original bill. Request a labelled final copy if it might be an estimate or draft.",
    payment: "Request a remittance record from the issuer that names this invoice. Leave the receipt unlinked until you have it.",
    link: "Ask the issuer for the full itemized statement with matching invoice numbers, service dates and payment allocations.",
    invoice: "Find the account on your original bill. Match its first sheet and row before choosing.",
    association: "Use a reference supplied by the issuer. Your answer only compares these figures for review.",
    sheet: "Check which sheet lists the individual charges or records for this period.",
    amount: "Match a line against the invoice. Check the currency, units and whether discounts are included.",
    scale: "Check the export’s unit label or match a single line against its price on the invoice.",
    dates: "Check how the export writes a date you know, such as the first day of the period.",
    numbers: "Compare a line with a known price to see which mark separates the decimal places.",
    summaryNumbers: "Compare the printed total with a known amount on the original statement. Check how that sheet writes decimals.",
    credit: "Check whether a positive credit reduces the invoice total or reverses an earlier credit.",
  }[q.key] || "Check the original file before choosing.";
  return `<section class="askFile" aria-labelledby="fileQuestion">
    ${primary ? "" : `<small id="questionSource">${name}</small>
    <h2 id="fileQuestion" tabindex="-1" aria-describedby="questionSource questionReason">${esc(q.text)}</h2>
    <p id="questionReason">${esc(q.why)}</p>`}
    ${q.key === "payment" ? '<small class="previewOnly">Preview only · No payment will be made</small>' : ""}
    ${q.options.map((option, index) =>
      `<button id="answer${index}" class="pick"><span>${esc(option.example || choiceLabel(q,option))}
        ${detail(option.detail)}</span>
        <span aria-hidden="true">→</span></button>`).join("")}
    <details id="questionHelp"><summary>I’m not sure</summary>
      <p>${guidance} You can leave this question open while you check.</p>
    </details>
  </section>`;
}

// Locations stay alongside their calculations, including in print.
function evidenceLines(item) {
  if (item.role !== "Invoice") return lines(item.notes);
  return (item.notes || []).map(note => {
    const match = /^(Sheet \d+ · row \d+ · column [A-Z]+|Record [^·]+) · (.+)$/.exec(note);
    return match ? `<li><span class="sourceLocation">${esc(match[1])}</span> ${esc(match[2])}</li>`
      : `<li>${esc(note)}</li>`;
  }).join("");
}

function proof(v, sources, log) {
  // Track the local source, not its position. A removed file can never
  // donate a choice to its replacement. Retain no previous File handles.
  const current = [], past = [];
  for (const {id, name, entry} of log) {
    const i = sources.findIndex(row => row.id === id);
    if (i < 0) past.push(name + " · " + entry);
    else current.push(sourceLabel(sources[i], i) + " · " + entry);
  }
  const evidence = v.evidence;
  const scope = evidence?.confirmations?.length
    ? `<p>You confirmed the ${esc(evidence.confirmations.join(" and "))} for this file only.</p>` : "";
  const recipient = evidence?.locations?.bill_to;
  return `<details id="readFiles"><summary>How we read this</summary>
    ${scope}
    ${v.warningCoverage ? "<p>We checked for explicit warnings in the text. Other issues may still need review.</p>" : ""}
    ${recipient ? `<p>${esc(recipient)} · Customer named on the bill. Account ownership was not verified.</p>` : ""}
    ${v.items.map((item, i) => `<h2>${sourceLabel(sources[i], i)} · ${esc(item.role)}</h2>
      ${item.question ? `<p>${esc(item.question.why)}</p><small>Possible outcomes · No choice made</small>
        <ul>${lines(item.question.options.map(o => [o.example || choiceLabel(item.question,o),o.detail].filter(Boolean).join(" · ")))}</ul>
        ${item.question.checks?.length ? `<small>From the invoice</small><ul>${lines(item.question.checks)}</ul>` : ""}`
        : ""}
      <ul>${evidenceLines(item)}</ul>`).join("")}
    ${current.length ? `<h2>Corrections</h2><ol>${lines(current)}</ol>` : ""}
    ${past.length ? `<details><summary>Earlier files · excluded</summary><ol>${lines(past)}</ol></details>` : ""}
    ${v.facts.length || v.operation?.facts?.length ?
      `<h2>Scope</h2><ul>${lines(v.facts)}${lines(v.operation?.facts)}</ul>` : ""}
    <div class="resetLayouts">${quiet("forgetLayouts", "Forget all saved layouts")}</div>
  </details>`;
}

function attachment(item, i, sources) {
  const record = sources[i], name = sourceLabel(record, i);
  const action = (id, text) => `<button id="${id}${i}" class="quiet" aria-label="${text} ${name}">${text}</button>`;
  const choice = record.answers.at(-1);
  return `<li>
    ${item.error ? `<p class="fileError" tabindex="-1">${esc(item.error)}</p>` : ""}
    <div class="fileRow"><div><strong>${esc(item.role)}</strong><small>${name}</small></div>
      <div>${action("replace", "Replace")}${sources.length > 1 ? action("remove", "Remove") : ""}</div></div>
    ${choice ? `<div class="fileChoice"><div><small>You chose</small>
      ${record.answers.map(a => esc(a.label)).join("<br>")}</div>
      <button id="undo${i}" class="quiet" aria-label="Undo ${esc(choice.label)} · ${name}">Undo</button></div>` : ""}
    ${layoutTools(item, i, choice)}
  </li>`;
}

function layoutTools(item, i, choice) {
  const layout = item.layout;
  if (!layout) return "";
  const saved = remembered(layout);
  const key = esc(layout.value.replace(/(.+)(amount|cost|price)$/, "$1 $2"));
  return `<div class="fileLayout">
    ${choice?.key === "amount" ? "" : `<small>${layout.reused ? "Used saved layout" : "Amount column"} · ${key}</small>`}
    ${layout.reused ? quiet("editLayout" + i, "Change column") : ""}
    ${quiet("layout" + i, saved ? "Forget this layout" : "Remember this layout")}
    <small>Only the column rule is saved in this browser. Check it if the column’s meaning changes.</small></div>`;
}

function heading(v) {
  if ("contested" in v && (!v.mapping || v.trust.checkedBalance)) {
    const state = v.trust.dispute === "disputed" ? "Dispute open" : "Arithmetic checked";
    return `<span class="amount wide">${esc(v.title)}</span>
      <span class="unit">${v.invoice_only ? "invoice amount due" : "statement balance"}</span><span class="filePeriod">${state} · No payment authorized</span>`;
  }
  if (!v.caption || !v.caption.includes(" · ")) return `<span class="fileHeadline">${esc(v.title)}</span>${v.caption ? `<span class="filePeriod">${esc(v.caption)}</span>` : ""}`;
  const [basis, ...scope] = v.caption.split(" · ");
  const gap = v.discrepancies?.at(-1);
  const title = gap?.difference || v.title;
  const size = title.length > 18 ? " long" : title.length > 9 ? " wide" : "";
  const unit = gap?.difference ? `${gap.relation} the printed ${gap.label.split(" · printed ").at(-1)}` : basis;
  return `<span class="amount${size}">${esc(title)}</span> <span class="unit">${esc(unit)}</span>
    ${scope.length ? `<span class="filePeriod">${esc(scope.join(" · "))}</span>` : ""}`;
}

// Amounts and signs come from the server, including fractional currency units.
// A disputed statement shows only the controls to check, never a settled due.
function statement(v) {
  if (v.sections?.length) return `<dl class="fileSections">${v.sections.map(s =>
    `<div><dt>${esc(s.label)}</dt><dd>${esc(s.amount)}<small>${esc(s.detail)}</small></dd></div>`).join("")}</dl>`;
  const rows = v.residual ? v.discrepancies : v.bridge;
  if (!rows?.length) return "";
  // The headline explains the last failed check. Keep the complete audit
  // trail in How we read this even when many group totals disagree.
  const last = rows.at(-1);
  const shown = v.residual ? [last] : rows;
  if (v.residual && last.calculated) {
    shown.push({label:"Calculated " + last.label.split(" · printed ").at(-1), amount:last.calculated});
  }
  return `<section class="statement${"contested" in v ? " itemized" : ""}${v.residual ? " disputed" : ""}" aria-labelledby="statementTitle">
    <h2 id="statementTitle">${v.residual ? "Check the difference" : v.invoice_only ? "How the amounts compare" : "contested" in v ? "How the balance adds up" : "Statement breakdown"}</h2>
    <dl>${shown.map(({label, amount}) => `<div>
      <dt>${esc(label)}</dt><dd>${esc(amount)}</dd></div>`).join("")}
    </dl>
    ${v.residual ? `<small>${esc(v.title)} ${esc(v.caption.split(" · ")[0])}</small>` : ""}
    ${v.residual && rows.length > 1 ? `<small>See all ${rows.length} differences in How we read this.</small>` : ""}
  </section>`;
}

function actionLabel(v, active) {
  if (v.evidence && v.driver) return "See the largest charge →";
  if (v.residual || v.due_authority) return "Open for review →";
  if (active) return "Update analysis →";
  if (v.bridge) return "Open analysis →";
  return v.driver && !v.operation ? "See what drove the bill →" : "Use these files →";
}

function driver(v) {
  const d = v.driver;
  if (!d || v.operation || v.outcome) return "";
  const line = v.mapping?.rows.find(([r,loc])=>r==="item" && loc===d.source);
  const others = line ? v.mapping.selected.filter(i=>v.mapping.rows[i]!==line) : [];
  const entries = others.map(i=>{
    const [,place,,name] = v.mapping.rows[i];
    return `<div><dt><bdi>${esc(name)}</bdi><small>${esc(place)}</small></dt><dd>${esc(v.mapping.money[i])}</dd></div>`;
  }).join("");
  const additional = `<dl class="serviceLines">${entries}</dl>`;
  return `<section class="fileContext"><h2>Largest service line · ${esc(d.amount)}</h2>
    ${line?`<p class="privateLine">${esc(line[3])}</p>`:""}
    <p>${esc(d.reason)} ${esc(d.next)}</p>
    ${!others.length ? "" : others.length<=2 ? `<div class="privateLine">${additional}</div>` :
      `<details class="privateLine"><summary>Other service lines (${others.length})</summary>${additional}</details>`}
    ${v.trust.dispute === "disputed" ? "<p>Check the dispute separately. The largest charge may be unrelated.</p>" : ""}</section>`;
}

function context(v, opened = false) {
  const op = v.operation;
  const result = v.outcome?.bill.outcome;
  if (!op || (result && (!op.critical || result.records.some(r => r.quality.status === "critical")))) return "";
  return `<section class="fileContext${op.critical ? " critical" : ""}">
    <h2>${esc(op.summary)}</h2>${op.detail !== v.detail ? `<p>${esc(op.detail)}</p>` : ""}
    ${opened && !result && op.facts?.length ? `<ul class="fileObservations">${lines(op.facts)}</ul>` : ""}
    ${!op.critical && op.next && !op.next.startsWith("Add ") ? `<p>${esc(op.next)}</p>` : ""}
  </section>`;
}

// Forward browser events only to the living view. No global callback can
// retain a closed import, and there are no source identifiers in history.
window.addEventListener("popstate", () => ($("fileDeck") || $("progress"))?.dispatchEvent(new Event("leaveBatch")));

export function intake(files, {page, exit, change, commit, withdraw, valid, clear, replacing, tableHints}) {
  let active, draft, pending, position, prior;

  function locationInView() {
    const el = document.activeElement;
    return {
      top: scrollY,
      open: [...$("main").querySelectorAll("details[id][open]")].map(d => d.id),
      focus: el.id || el.closest("details")?.id,
    };
  }

  function restore(view) {
    for (const id of view.open) if ($(id)) $(id).open = true;
    const el = $(view.focus);
    (el?.querySelector("summary") || el || $("main")).focus({preventScroll:true});
    window.scrollTo(0, view.top);
  }

  function resume() {
    if (!active || !valid()) return;
    pending?.abort();
    pending = prior = null;
    draw(active);
    if (position) restore(position);
  }

  function cancel() {
    pending?.abort();
    if (active) resume();
    else exit();
  }

  function bindDeck(deck = $("fileDeck")) {
    deck.addEventListener("leaveBatch", () => {
      if (pending) $("stopBatch").click();
      else if (draft !== active || !active) cancel();
      else { position = locationInView(); change(); }
    });
    deck.closest(".desk").onkeydown = event => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      const detail = event.target.closest("details[open]");
      if (detail) {
        detail.open = false;
        detail.querySelector("summary").focus();
      } else if (!active || draft !== active) cancel();
    };
  }

  function recheck(candidate, title) {
    if (active?.v.mapping && active.sources[0]===candidate.sources[0]) {
      active = position = null;
      withdraw();
    }
    prior = null;
    const next = draft = {...candidate, v:undefined};
    const retry = () => {
      $("recheckTools").hidden = true;
      check(next,"map");
    };
    page(title, `<div id="fileDeck" class="mapDeck"><div id="fileAlert" role="alert" tabindex="-1"></div>
      <div class="tools" id="recheckTools" hidden>${button("retryBatch","Retry check","primary")}${quiet("cancelBatch","Cancel")}</div>
    </div>`, "Document review · Preview",false);
    bindDeck();
    $("retryBatch").onclick = retry;
    $("cancelBatch").onclick = cancel;
    retry();
  }

  function draw(state, correction) {
    draft = state;
    const {v, sources, log} = state;
    const opened = active === state;
    const m = v.mapping;
    const here = m && {stamp:m.stamp,path:m.path};
    const open = (request, trail=[]) => {
      const candidate = {...state, request, trail};
      const checkedSource = active?.sources[0]===sources[0] && active?.v.mapping?.stage==="checked";
      const recovery = m?.progressive || state.remittance || (checkedSource && active.remittance);
      if (recovery && (checkedSource || m?.stage==="checked") &&
          (request?.move || request?.stamp!==state.request?.stamp || request?.match!==state.request?.match))
        return recheck(candidate,"Review the invoice");
      check(candidate,"map");
    };
    const changeRemittance = file => {
      const enter = file && m.remittance?.enter;
      recheck({...state,remittance:file,request:enter ? {...here,move:[2]} : here,
        trail:enter ? [...state.trail,here] : state.trail},"Review the remittance");
    };
    const confirmRemittance = token =>
      open({...here,match:token},state.trail);
    if (m && !opened) {
      renderMap(page,v,active,tableHints,!!state.remittance);
      bindDeck();
      bindMap(m, move => open({...here,move},m.editing
        ? move[0] === -1 ? state.trail : [...state.trail.slice(0,-1),here]
        : [...state.trail,here]),
        n => open(state.trail[n],state.trail.slice(0,n)),
        file => check({sources:[source(file)],next:null,log:[]}, "replace"),tableHints);
      bindRemittance(m,changeRemittance,confirmRemittance);
      if ($("openBatch")) $("openBatch").onclick = () => check(state,"accept");
      $("cancelBatch").onclick = cancel;
      return;
    }
    const stage = opened ? "Analysis" : active ? "Preview changes" : "Preview";
    const previous = !v.trust.reviewable && (active || prior?.state);
    const status = previous ? "Changes on hold" : stage;
    const index = v.nextQuestion ?? v.items.findIndex(item => item.question);
    const primary = index >= 0 && !previous;
    const name = index < 0 ? "" : sourceLabel(sources[index], index);
    const question = index < 0 ? "" : ask(v.items[index], name, primary);
    const add = v.operation?.next?.startsWith("Add ") && !v.outcome ? v.operation.next : "Add files";
    const read = proof(v, sources, log);
    const confirmed = sources.length === 1 && sources[0].answers.length && v.trust.checkedBalance
      ? `<div class="assumption">Based on your answer · ${esc(sources[0].answers.at(-1).label)}
          <button type="button" class="quiet" id="reviseAnswer">Change</button></div>` : "";
    // Preserve the first Tab stop for the first answer. Keep noninteractive
    // references beside the question and put source controls after its options.
    const trace = m ? {context:"",disclosure:""} : lens(v, sources, index);
    const offer = v.inspectOffer?.progressive ? v.inspectOffer : v.mapOffer || v.inspectOffer;
    const entry = offer ? button("beginMap", (offer.teaching || offer.progressive) ? "Review the bill →" : v.inspectOffer ? "Inspect source rows →" : offer.table ? "Choose cost column →"
      : offer.held ? "Inspect the bill →" : "Show the charges →","primary")
      : m ? quiet("beginMap","Review source & selections") : "";
    const setting = m?.style ? `<small>Decimal ${m.style==="dot"?"point":"comma"} confirmed for this file only.</small>` : "";
    const inspect = setting + entry + confirmed + trace.context + (question ? "" : trace.disclosure);
    const list = `<div class="fileSources">
      <ol>${v.items.map((item, i) => attachment(offer ? {...item,error:null} : item, i, sources)).join("")}</ol>
      <input type="file" accept="${formats}" hidden id="addFiles" multiple>
      <input type="file" accept="${formats}" hidden id="replaceFile">
      <div class="fileAdd">${quiet("addMore", "+ " + esc(add))}<small>or drop here</small></div>
    </div>`;
    const ready = !opened && v.trust.reviewable && !question && !v.items.some(i => i.error);
    const accept = ready ? button("openBatch", actionLabel(v, active), "primary") : "";
    const controls = opened ? quiet("change", "Change source") + quiet("clear", "Clear session")
      : accept + quiet("cancelBatch", active ? "Cancel changes" : "Cancel");
    const foot = `<p class="privacy">${replacing && !opened && !active ? "Opening replaces the current analysis in this tab."
      : "This session ends on reload or after an hour."}</p>
      ${opened ? `<div class="tools">${controls}</div>` : ""}`;
    const rollback = prior && !active ? quiet("restoreBatch", "Undo changes") : "";
    const toolbar = opened ? "" : `${active && ready ? "<small>Opening replaces the analysis in this tab.</small>" : ""}<div class="tools fileConfirm">${rollback}${controls}</div>`;
    const body = `<div id="fileDeck">${previous && question ? inspect : ""}${question}${question ? trace.disclosure : ""}${primary ? read : ""}${statement(v)}${opened ? driver(v) : ""}${v.outcome ? "" : context(v,opened)}
      ${m ? renderRemittance(m,!!state.remittance,true) : ""}
      ${m?.stage==="checked" ? worksheetEvidence(m) : ""}
      ${previous ? `<small>${esc(v.detail)}</small>` : ""}
      <div id="fileAlert" role="alert" tabindex="-1"></div>
      ${v.outcome || !ready ? "" : toolbar}${list}${v.outcome || ready ? "" : toolbar}
      <div id="layoutStatus" role="status"></div>
    </div>`;
    if (v.outcome) {
      page(stage, `${toolbar}${context(v)}<div id="billResult">${renderOutcome(v)}</div>
        <div class="fileEvidence"><div>${read}</div>${body}</div><div class="shelf">${foot}</div>`, "", false);
    } else if (primary) {
      const q = v.items[index].question;
      page(esc(q.text), body, `Review · ${name}`, false, {
        lead: `<p id="questionReason">${esc(why(q))}${v.trust.dispute === "disputed" ? " A dispute is also reported in this upload." : ""}</p>${inspect}`, foot,
      });
      const title = document.querySelector(".desk h1");
      title.id = "fileQuestion";
      document.querySelector(".desk .caption").id = "questionSource";
      title.setAttribute("aria-describedby", "questionSource questionReason");
    } else {
      // Never place an accepted number or its proof beside a rejected replacement.
      const lead = previous ? {
        title: index < 0 ? (sources.some(s=>s.answers.at(-1)?.value==="separate") ? "Kept separate." : "Check the new file.") : "One detail to check.",
        detail: active ? "Your earlier analysis is unchanged. Cancel changes to return to it." :
          "The previous preview is unchanged. Undo changes to return to it.",
      } : v;
      const unreadable = !offer?.table && !previous && ["unsupported","invalid"].includes(v.trust.state);
      const separate = !previous && !v.trust.reviewable && sources.some(s=>s.answers.at(-1)?.value==="separate");
      const totalsDiffer = !previous && v.items.some(t=>t.error?.startsWith("Invoice total differs at "));
      const notice = offer?.disputed ? " A dispute is reported." :
        offer?.checkNotice ? " Check the dispute wording with the issuer. Its status is unclear." : "";
      const headingText = offer?.teaching ? {
        title: "Help us read this bill.",
        detail: "Tell us what the highlighted entries mean. We’ll check the figures against the bill."
          + notice
          + (previous ? " Your previous result is unchanged." : ""),
      } : offer?.table ? {
        title: offer?.progressive ? "Review the unfamiliar sections." : v.inspectOffer ? "Check the source." : "Where are the charges?",
        detail: (offer?.progressive ? "Start with a section you recognize. We’ll check the full bill after the source is clear." : v.inspectOffer ? "We can show the original rows, but can’t safely identify a cost column."
          : "We found " + (offer.count === 1 ? "a table." : offer.count + " tables.") + " Choose the heading for the full cost of each service.")
          + notice
          + (previous ? " Your previous result is unchanged." : ""),
      } : offer && !previous ? {title:offer.held?"One entry needs review.":"Check the charges.",
        detail:"We found " + offer.count + (offer.count===1?" possible charge.":" possible charges.") +
          (offer.held?" An unclassified entry could change the total.":" Point to the amounts to check this bill.") +
          notice}
        : separate ? {...lead,title:"No confirmed balance."}
        : totalsDiffer ? {...lead,title:"Invoice totals disagree."}
        : unreadable ? {...lead,title:"We need a clearer copy."} : lead;
      page(heading(headingText), body, status, false, {
        lead: `${lead.detail || offer ? `<p>${esc(offer ? headingText.detail : lead.detail)}</p>` : ""}${previous && question ? "" : inspect}${unreadable ? '<small>Some charges or disputes may be missing. <a href="/charges.csv" download>Get a CSV template ↓</a></small>' : ""}${read}`,
        foot,
      });
    }
    bindDeck();
    bindSources(state, index);
    if (!m) bindLens(v, sources, index);
    if (m) bindRemittance(m,changeRemittance,confirmRemittance);
    if ($("beginMap")) $("beginMap").onclick = () => m
      ? open(state.request,state.trail) : open({stamp:offer.stamp,path:[]});
    if ($("reviseAnswer")) $("reviseAnswer").onclick = () => $("undo0").click();
    if ($("openBatch")) $("openBatch").onclick = () => check(state, "accept");
    if ($("restoreBatch")) $("restoreBatch").onclick = () => {
      const {state, position} = prior;
      prior = null;
      draw(state);
      restore(position);
    };
    if ($("cancelBatch")) $("cancelBatch").onclick = cancel;
    if (opened) {
      $("change").onclick = () => { position = locationInView(); change(); };
      $("clear").onclick = clear;
    }
    if (v.outcome) wireOutcome($("billResult"), v, next => check({...state, next}, "goal"));
    const target = $("fileQuestion") || document.querySelector(".fileError, .desk:has(.outcome) > h1, .outcomeVerdict h2") || document.querySelector(".desk h1");
    target.tabIndex = -1;
    if (correction) {
      if (correction.open.includes("readFiles")) $("readFiles").open = true;
      window.scrollTo(0, correction.top);
    }
    target.focus({preventScroll:true});
    const bounds = target.getBoundingClientRect();
    if (bounds.top < 0 || bounds.bottom > innerHeight)
      target.scrollIntoView({block:"nearest"});
  }

  function bindSources(state, index) {
    const { v, sources, log } = state;
    const add = selected => {
      if (selected.length) check({...state, sources: [...sources, ...Array.from(selected, source)]});
    };
    const modify = (i, replacement, entry, action) => {
      const next = sources.slice();
      next.splice(i, 1, ...replacement);
      const record = {id:sources[i].id, name:sourceLabel(sources[i], i), entry};
      check({...state, sources:next, log:[...log, record]}, action);
    };
    if (index >= 0) {
      const q = v.items[index].question, row = sources[index];
      q.options.forEach((option, i) => {
        $("answer" + i).onclick = () => {
          const answer = {...option, key:q.key, label:option.example || choiceLabel(q,option)};
          modify(index, [{...row, answers:[...row.answers, answer]}], q.text + " " + answer.label, "answer");
        };
      });
    }
    const picker = $("addFiles");
    $("addMore").onclick = () => picker.click();
    picker.onchange = () => {
      if (picker.isConnected) add(picker.files);
      picker.value = "";
    };
    const desk = picker.closest(".desk");
    desk.ondragover = event => event.preventDefault();
    desk.ondrop = event => {
      event.preventDefault();
      event.stopPropagation();
      add(event.dataTransfer.files);
    };
    $("forgetLayouts").onclick = () => {
      forgetAll();
      tableHints?.clear();
      if (v.items.some(item => item.layout?.reused)) return check(state);
      const before = locationInView();
      draw(state);
      restore(before);
      $("layoutStatus").textContent = "Removed saved layouts from this browser.";
    };
    sources.forEach((row, i) => {
      const layout = v.items[i].layout;
      const saved = layout && remembered(layout);
      if (layout?.reused) $("editLayout" + i).onclick = () =>
        modify(i, [{...row, omit:layout.key}], "Reopened the saved column choice");
      if (layout) $("layout" + i).onclick = () => {
        // Another tab may have forgotten this rule since the button was
        // drawn. Never turn an intended Forget into a new opt-in.
        const changed = remembered(layout) !== saved;
        if (!changed) {
          if (saved) forget(layout);
          else remember(layout);
          if (saved && layout.reused) return check(state);
        }
        const before = locationInView();
        draw(state);
        restore(before);
        $("layoutStatus").textContent = changed ? "Saved layouts changed. Review this column before saving or forgetting it."
          : remembered(layout) === saved ? "Could not update browser storage."
          : saved ? "Layout forgotten." : "Layout saved on this browser.";
      };
      if ($("remove" + i)) $("remove" + i).onclick = () => modify(i, [], "Removed");
      $("replace" + i).onclick = () => {
        const replacement = $("replaceFile");
        replacement.onchange = () => {
          const file = replacement.files[0];
          if (file && replacement.isConnected) modify(i, [{...source(file), replacements:(row.replacements || 0) + 1}], "Replaced", "replace");
          replacement.value = "";
        };
        replacement.click();
      };
      if ($("undo" + i)) $("undo" + i).onclick = () => {
        const last = row.answers.at(-1);
        const omit = last.key === "amount" ? layout?.key : row.omit;
        modify(i, [{...row, omit, answers:row.answers.slice(0, -1)}], "Undid " + last.label, "undo");
      };
    });
  }

  async function check(candidate, action = "preview") {
    const goal = action === "goal";
    const deck = $("fileDeck") || $("progress");
    if (!deck || pending || !valid()) return;
    const before = locationInView(), { sources } = candidate;
    if (!goal && active && active === draft) {
      position = before;
      history.pushState(null, "");
    }
    const request = pending = new AbortController();
    const recheckTools = deck.querySelector("#recheckTools");
    const busy = document.createElement("div");
    busy.className = "readingFiles";
    busy.innerHTML = `<span role="status"></span>${quiet("stopBatch", "Cancel")}`;
    const desk = deck.closest(".desk");
    $("fileAlert")?.replaceChildren();
    desk.inert = true;
    desk.after(busy);
    const current = () => pending === request && !request.signal.aborted && deck.isConnected && valid();
    const stop = $("stopBatch");
    const escape = event => {
      if (event.key === "Escape" && current()) stop.click();
    };
    window.addEventListener("keydown", escape);
    // Keep quick checks on the current page. Only long checks need a
    // visible control. Escape and browser Back work throughout the request.
    const delay = setTimeout(() => {
      if (!current()) return;
      busy.classList.add("visible");
      busy.firstElementChild.textContent = "Checking files locally…";
      stop.focus({preventScroll:true});
    }, 180);
    const done = () => {
      clearTimeout(delay);
      window.removeEventListener("keydown", escape);
      busy.remove();
      desk.inert = false;
      if (recheckTools) recheckTools.hidden = false;
      if (pending === request) pending = null;
    };
    request.signal.addEventListener("abort", done, {once:true});
    stop.onclick = () => {
      request.abort();
      if (draft) {
        restore(before);
        if (recheckTools) $("retryBatch").focus();
      } else exit();
    };
    let v;
    const requestMap = action==="map" || action==="accept" || goal ? candidate.request : undefined;
    try {
      const choices = {}, bindings = {};
      sources.forEach(({answers}, i) => {
        if (answers.length) bindings[i] = Object.fromEntries(answers.map(a => [a.key, a.binding]));
        if (answers.length) choices[i] = Object.fromEntries(answers.map(a => [a.key, a.value]));
      });
      const omitted = sources.map(s => s.omit).filter(Boolean);
      v = await review(sources.map(s => s.file), choices, candidate.next, request.signal, omitted, bindings,
        requestMap, requestMap ? candidate.remittance : undefined);
      if (goal) {
        const unchanged = result => JSON.stringify({...result, outcome:undefined});
        if (!v.outcome || unchanged(v) !== unchanged(candidate.v))
          throw Error("Check the goal and the original evidence, then retry.");
      }
    } catch (error) {
      if (!current()) return done();
      done();
      if (!draft) {
        page("Check your files.", `<div id="fileDeck"><div id="fileAlert" tabindex="-1" role="alert"></div>
          ${quiet("retryBatch", "Retry")}${quiet("cancelBatch", "Return to Workspace")}</div>`, "Preview", false);
        bindDeck();
        $("cancelBatch").onclick = cancel;
        $("retryBatch").onclick = () => check(candidate,action);
      }
      const alert = $("fileAlert");
      alert.textContent = error.message || "Could not check the files. Retry with the local server running.";
      alert.focus();
      return;
    }
    if (!current()) return done();
    done();
    if (action !== "undo" && !active && draft?.v?.trust.reviewable && !v.trust.reviewable) prior = {state:draft, position:before};
    if (v.trust.reviewable) prior = null;
    const m = v.mapping;
    const state = { ...candidate, v, request:m ? {path:m.path,stamp:m.stamp,match:m.match} : undefined,
      trail:m ? candidate.trail : undefined, remittance:m && requestMap ? candidate.remittance : undefined };
    if (action === "accept") {
      if (!v.trust.reviewable || JSON.stringify(v) !== JSON.stringify(candidate.v)) {
        draw(state);
        $("fileAlert").textContent = "The result changed. Review it before opening.";
        $("fileAlert").focus();
        return;
      }
      if (!active) commit(resume);
      active = state;
      draw(state);
      // Open a reviewed bill at its balance and any dispute warning, even
      // when the last action was deep in a scrolled list of source rows.
      if (v.mapping) return;
      restore({...before, focus:"main"});
      if (!v.outcome) {
        const headline = document.querySelector("#fileDeck .fileContext h2") || document.querySelector(".desk h1");
        headline.tabIndex = -1;
        headline.focus({preventScroll:true});
        // Keep the disclosure open, but bring the newly requested finding
        // into view even on a phone with a long evidence list.
        if (headline.closest(".fileContext")) {
          headline.closest(".fileContext").scrollIntoView({block:"center"});
        } else {
          headline.scrollIntoView({block:"nearest"});
        }
      }
      if (v.outcome) document.querySelector(".outcomeVerdict h2")?.focus({preventScroll:true});
      return;
    }
    // Changing the next goal applies only to the analysis that owned the form.
    if (goal && active && active === draft) active = state;
    draw(state, action === "undo" || action === "answer" ? before : null);
    if (goal) {
      if (before.open.includes("outcomeWhy") && $("outcomeWhy")) $("outcomeWhy").open = true;
      const heading = document.querySelector(".outcomeVerdict h2");
      heading?.focus();
      heading?.scrollIntoView({block:"nearest"});
    } else if (action !== "replace" && v.trust.reviewable && before.open.includes("readFiles") && $("readFiles")) $("readFiles").open = true;
  }

  history.pushState(null, "");
  bindDeck($("progress"));
  check({sources:Array.from(files, source), next:null, log:[]});
  return resume;
}
