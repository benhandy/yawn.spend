// Only source ordinals travel back. Monetary text is server-rendered, including
// conditional decimal readings and the sum of an incomplete selection.
import { $, esc, button } from "/decisions/ui.js";

const labels = {
  qty:"Quantity", rate:"Unit price", item:"Service", header:"Cost column", subtotal:"Service subtotal", total:"New charges",
  tax:"Tax added", credit:"Credit deducted", discount:"Discount deducted", paid:"Payments subtracted",
  separate:"Separate payment", receipt:"Receipt", invoice_paid:"Payment subtracted", opening:"Opening balance",
  due:"Amount due", closing:"Closing balance", dispute:"Dispute", unknown:"Needs review",
  context:"Context", invoice:"Invoice reference", currency:"Currency", period:"Period",
  account:"Account", issuer:"Issuer", caption:"Title", title:"Title", description:"Description",
  unit:"Unit", line_id:"Line number", list_price:"List price", allocation:"Allocation",
  section:"Section", section_total:"Section total", reference:"Reference",
  service:"Service", amount:"Line amount", sku:"Product code", status:"Status",
  witness:"Matching control",
};
// Even on a checked bill a row may be a heading or belong to another invoice.
const readings = {...labels, header:"Heading", tax:"Tax", credit:"Credit", discount:"Discount", paid:"Payment",
  invoice_paid:"Payment", payment:"Payment", item:"Service amount", total:"Invoice total"};
const quiet = (id, text) => button(id, text, "quiet");
const valueHeading = text => text.replace(/[\s_-]+/g,"").toLowerCase()==="value";
const firstOf = (m,...roles) => m.rows.findIndex(([role]) => roles.includes(role));

function story(m,v) {

  const invoice = m.rows[firstOf(m,"invoice")]?.[2];
  const header = firstOf(m,"header") >= 0;
  if (m.progressive && m.question) return [m.question.title,m.question.detail || ""];
  if (m.remittance && !m.remittance.enter && m.stage!=="checked") {
    const title = {
      needed:"Which remittance applies?",
      match:"Does this remittance match?",
      held:"The payment is on hold.",
      confirmed:"The invoice is on hold.",
    }[m.remittance.status];
    return [title || "Review the remittance.",
      m.remittance.status==="confirmed" ? m.reason || m.remittance.detail : m.remittance.detail];
  }
  switch (m.stage) {
    case "teach": return [m.lesson.title,m.lesson.deduction && m.lesson.requiresRemittance ?
      "The invoice prints this payment as a deduction. Add the remittance to verify the amount applied." : m.lesson.detail];
    case "table": return m.tables.some(t => t.options.length)
      ? ["Which column shows each line’s cost?", "Select the heading for the full charge per service. We’ll check every row against the bill."]
      : ["Keep this on hold.", m.reason || "We can’t tell which amounts are final. Inspect the source before asking the issuer."];
    case "decimal": return ["How is this number written?", "Compare the printed amount with a value you know. This choice applies to the whole bill."];
    case "charges": {
      if (header && valueHeading(m.rows[firstOf(m,"header")][2]))
        return ["Is this the cost?", "Choose Value only if it shows the amount charged for each line in "+m.currency+". If it counts units, ask for line costs."];
      return ["Where are the charges?", header
      ? "Choose the cost heading to include all service rows. Or select the first and last charges."
      : "Confirm the service amounts together, or select the first and last charges."];
    }
    case "receipt": return ["Which receipt applies?", "Match the invoice number " + invoice + " on the receipt. The amount alone can’t tell us."];
    case "hold": {
      if (m.progressive && !m.unresolved)
        return ["This bill is on hold.", m.equation || m.reason];
      if (m.unresolved) {
        const ask = {
          title:m.unresolved.section ? "Does this section list current service charges?" : "Is this just the supplier name, or does it change how the bill should be read?",
          amount:"Does each value show the full charge for that service?",
          payment:"Which invoice does this payment reduce?",
          history:"Are these periods closed and excluded from the current bill?",
          credit:"Does this credit reduce the invoice total?",
        }[m.unresolved.role] || "How does this entry affect the bill?";
        return ["Keep this on hold.",m.unresolved.source+" · Ask the issuer about “"+m.unresolved.label+"”. "+ask];
      }
      const entry = m.rows[m.focus];
      const place = entry?.[0]==="unknown" ? entry[1] + " · " : "";
      return ["Keep this on hold.",m.equation || place+m.reason];
    }
    default: return [m.creditBalance ? "A credit balance." : m.style ? "Check the scale." :
      v.trust.checkedBalance ? "Figures agree." : "Charges agree.",
      m.creditBalance ? "The balance is negative. Confirm how the issuer will apply the credit." : m.style ?
      "Both formats fit the printed digits. Confirm the price against your records before using this result." :
      v.trust.checkedBalance && (m.teaching || m.progressive) ? "With your choices, the calculation matches the printed balance." :
      v.trust.checkedBalance ? "Review the amounts before opening analysis."
      : "The itemized charges agree. Get the final statement to check the balance."];
  }
}

function effect(m,i) {
  const [role,loc] = m.rows[i];
  if (m.unresolved) return loc+" · Possible reading · "+(readings[role] || "Source")+". Nothing has been verified.";
  if (role==="header" && !m.selected && valueHeading(m.rows[i][2]))
    return "Possible cost column · "+loc+" — Check that these values are costs, not quantities.";
  const selected = m.selected?.includes(i);
  const payment = m.beforePayment ? "Reduces the balance from " + m.beforePayment + " to " +
    m.money[firstOf(m,"due","closing")] + ". This isn’t a saving." : "Only a linked payment reduces the balance.";
  const explain = {
    qty:"Multiplied by the unit price to check the line. Units are never added as money.",
    rate:"Multiplied by the quantity. Only the extended line cost enters the sum.",
    header: "This heading identifies the cost of each service. Repeated headings add nothing.",
    item: selected ? "Included once in the service sum." : "A possible service cost, before credits and tax.",
    total: "The printed invoice total checks new charges. It isn’t added again.",
    subtotal: "A check on the service lines. It isn’t another charge.",
    credit: "Reduces new charges.", discount:"Reduces new charges.", tax:"Increases new charges.",
    opening: "Carried over from the previous period. Excluded from new charges.",
    due: "Checks the balance after any account activity. It isn’t another charge.",
    closing: "Checks the closing account balance. It isn’t another charge.",
    receipt: m.stage==="checked" ? (m.receipt===i
      ? payment
      : "Excluded. This receipt names another invoice.") : "Only a receipt naming this invoice can reduce the balance.",
    paid: payment,
    invoice_paid:payment,
    separate:"Excluded. The statement explicitly assigns this payment to a different invoice.",
    dispute:"The warning stays with this bill. It doesn’t change the arithmetic.",
    unknown:"Not classified. We cannot leave this out.",
  };
  return (labels[role] || "Source") + " · " + loc + " — " +
    (explain[role] || "Used for context only. No money added.");
}

function summary(m) {
  const link = (i,name,value) => i<0 ? "" :
    `<button id="amount${i}" data-link="${i}"><span>${esc(name)}</span><b>${esc(value)}</b></button>`;
  const one = (...roles) => {
    const i = firstOf(m,...roles);
    if (i<0) return "";
    const [role,,value] = m.rows[i];
    return link(i,labels[role],m.money?.[i] || value);
  };
  if (!m.sum) return "";
  const ok = m.stage==="checked";
  const prices = ok && firstOf(m,"qty")>=0 ? "<small>Each quantity × unit price matches the printed line.</small>" : "";
  const services = link(m.selected[0],m.progressive && ok ? "Service charges" :
    m.selected.length + (m.selected.length===1 ? " line" : " lines"),m.sum);
  return `<div class="mapMath"><small>${ok ? "Checked arithmetic · Select a figure for its source" : "Selected lines only · Not verified"}</small>
    ${prices}${services}${ok ? one("discount")+one("credit")+one("tax")+one("total")+one("opening")+
      (m.remittance?.status==="confirmed" || m.worksheetPayment ? `<button id="paymentProofJump"><span>Payments subtracted</span><b>${esc(m.money[m.receipt])}</b></button>`
        : m.receipt!=null ? link(m.receipt,"Payments subtracted",m.money[m.receipt]) : one("paid","invoice_paid"))+
      one("due","closing") : ""}</div>`;
}

function excerpts(m, receipts=false) {
  return m.rows.map(([role,loc,value,label],i) => {
    if (m.stage==="receipt" && receipts!==(role==="receipt")) return "";
    const prompt = (role==="header" && m.stage==="charges") || (role==="receipt" && m.stage==="receipt");
    const used = m.stage==="checked" && (m.selected?.includes(i) || m.receipt===i);
    const name = esc(label || readings[role] || "Source");
    const text = role==="receipt" ? name.replace(/\b[\w-]{1,10}-[\w-]{1,10}\b/g,"<bdi>$&</bdi>") : name;
    return `<button type="button" id="piece${i}" data-row="${i}" class="piece ${prompt?"target":""}">
      <span class="coord">${esc(loc)}</span>
      <span>${used?'<span aria-label="Included">✓ </span>':""}${text}</span>
      <b>${esc(value)}${prompt?" →":""}</b></button>`;
  }).join("");
}

function rangePicker(t, index) {
  if (t.records.length < 2 || !t.options.length) return "";
  const columns = t.options.map(o => `<option value="${o.id}">${esc(t.columns[o.column])}</option>`).join("");
  const line = (label, name, selected) => `<label>${label}<select name="${name}">${t.records.map((row,i) =>
    `<option value="${i}" ${selected===i?"selected":""}>${esc(t.locations[i][0])} · ${esc(row[0])}</option>`).join("")}</select></label>`;
  return `<details id="range${index}" class="mapRange"><summary>Choose a range of rows</summary>
    <p>Use this to check where the charges start and end. Leaving out a charge stops the check.</p>
    <form>
      <label>Cost column<select name="cost">${columns}</select></label>
      ${line("First row","first",0)}${line("Last row","last",t.records.length-1)}
      <button id="useRange${index}">Check range →</button>
    </form></details>`;
}

function sourceTable(t, index, hints, action) {
  const suggested = t.shape && t.options.find(o => o.column===hints?.get(t.shape));
  const count = t.records.length;
  const heads = t.columns.map((name,j) => {
    const o = t.options.find(o => o.column===j);
    const label = `<bdi>${esc(name)}</bdi>`;
    return o ? `<th scope="col"><button id="${action?"teachYes":"column"+o.id}" aria-describedby="table${index} hint${index}${t.caption?" caption"+index:""}">
      ${label} <span aria-hidden="true">↓</span>${action?`<span class="teachAction">${esc(action)}</span>`:""}
      ${o===suggested?"<small>Used before</small>":""}</button></th>`
      : t.options.length ? `<th scope="col">${label}</th>`
      : `<th scope="col"><button class="askColumn" tabindex="-1" aria-describedby="hint${index}">${label}</button></th>`;
  }).join("");
  const rows = t.records.map((row,i) => `<tr>${row.map((cell,j) => {
    const value = `<bdi>${esc(cell)}</bdi>`;
    const inspect = `<button id="cell${index}-${i}-${j}" tabindex="-1">${cell ? value : "—"}</button>`;
    return `<td ${action && j===t.slot?"data-column":""} title="${esc(t.locations[i][j])}">${t.options.length ? value : inspect}</td>`;
  }).join("")}</tr>`).join("");
  const hint = suggested ? "You used this column position in a similar table. Check the heading again."
    : t.options.length ? t.note : "Select a cell or heading to see what to ask. Use arrows to move.";
  return `<section class="mapRegion">
    <div class="paperTitle" id="table${index}"><strong>${esc(t.title)}</strong><span>${count} ${count===1?"row":"rows"}</span></div>
    ${t.caption ? `<p class="mapWarning" id="caption${index}">Choose only if “<bdi>${esc(t.caption)}</bdi>” is a title with no payment terms.</p>` : ""}
    <div class="mapGrid" id="grid${index}" role="region" aria-labelledby="table${index}">
      <table aria-labelledby="table${index}"><thead><tr>${heads}</tr></thead><tbody>${rows}</tbody></table>
    </div>
    ${!t.options.length && t.note ? `<small>${esc(t.note)}</small>` : ""}
    <small class="mapHint" id="hint${index}" aria-live="polite">${esc(hint || "")}</small>
    ${suggested ? quiet("forgetHint"+index,"Forget this suggestion") : ""}
    ${action?"":rangePicker(t,index)}
  </section>`;
}

function tables(m,hints) {
  const context = m.context?.length ? `<details id="mapContext"><summary>Other source rows</summary>
    <dl>${m.context.map(([loc,text]) => `<div><dt>${esc(loc)}</dt><dd><bdi>${esc(text)}</bdi></dd></div>`).join("")}</dl>
    </details>` : "";
  return m.tables.map((t,i) => sourceTable(t,i,hints)).join("") + context;
}

// Exactly one supported interpretation. The source itself is the answer.
function lesson(t,hints) {
  if (t.role==="amount") {
    const table = {...t,title:t.source,options:[{column:t.slot}]};
    return sourceTable(table,0,hints,t.action);
  }
  return `<div class="paperTitle" id="lessonSource"><strong>Printed on the bill</strong>${esc(t.source)}</div>
    ${t.requiresRemittance ? `<p class="progressiveExcerpt"><bdi>${esc(t.label)}</bdi> · <bdi>${esc(t.value)}</bdi></p>` : `
    <button id="teachYes" class="pick" aria-describedby="lessonSource explain">
      <span><bdi>${esc(t.label)}</bdi>${t.value?` · <bdi>${esc(t.value)}</bdi>`:""}
      <small>${esc(t.action)}</small></span><span aria-hidden="true">→</span>
    </button>`}`;
}

function worksheetWitnesses(sheets) {
  return `<dl class="sheetWitnesses" aria-label="Printed worksheet references">${sheets.map(s=>`
    <div><dt><bdi>${esc(s.sheet)}</bdi><small>${esc(s.source)}</small></dt>
      <dd>Invoice <bdi>${esc(s.invoice)}</bdi><small>${esc(s.invoiceSource)}</small></dd>
      <dd>Currency <bdi>${esc(s.currency)}</bdi><small>${esc(s.currencySource)}</small></dd>
    </div>`).join("")}</dl>`;
}

export function worksheetEvidence(m) {
  return m.linkedSheets?.length > 1 ? `<details id="worksheetEvidence"><summary>Linked worksheets (${m.linkedSheets.length})</summary>
    ${worksheetWitnesses(m.linkedSheets)}</details>` : "";
}

function worksheetPayment(m) {
  const proof = m.worksheetPayment;
  if (!proof) return "";
  const paid = m.rows[firstOf(m,"paid","invoice_paid")];
  const invoice = {reference:proof.invoice, currency:proof.currency, source:paid[1], amount:paid[2]};
  const applied = {...proof, reference:proof.invoice, referenceSource:proof.invoiceSource, source:proof.amountSource};
  return `<details id="remittanceEvidence" class="remittanceReview"><summary>Checked allocation · ${esc(proof.sheet)}</summary>
    ${m.paymentDeduction ? "<p>The invoice prints this payment as a deduction. The applied amount reduces the balance once.</p>" : ""}
    <div class="remittanceCompare">${remittanceRecord("From the invoice",invoice,{invoice:true})}
      ${remittanceRecord("From the remittance sheet",applied,{allocation:true})}</div></details>`;
}

function progressiveQuestion(q, editing) {
  const option = (o,i) => `<button type="button" id="interpretationOption${i}"
    class="${Number.isInteger(o.column)?"progressiveColumn":"progressiveOption"}" data-interpret="${i}">
    <span>${esc(o.label)}</span>${o.effect ? `<small>${esc(o.effect)}</small>` : ""}</button>`;
  const table = q.columns?.length && q.records?.length;
  const columnChoices = table && q.options.some(o=>Number.isInteger(o.column));
  const plainChoices = q.options.map((o,i)=>!table || !Number.isInteger(o.column) ? option(o,i) : "").join("");
  const end = q.locations?.at(-1)?.at(-1);
  const range = end && end!==q.source ? q.source + " to " + end : q.source;
  const scope = q.scope?.length ? `<dl class="rowScope" aria-label="Printed invoice context">
    ${q.scope.map(({role,label,source,value})=>`<div><dt>${esc(label || readings[role] || "Source")}</dt>
      <dd><bdi>${esc(value)}</bdi> <small>${esc(source)}</small></dd></div>`).join("")}</dl>` : "";
  const nearby = q.nearby?.length ? `<ul class="rowContext" aria-label="Nearby printed entries">
    ${q.nearby.map(({source,value})=>`<li><small>${esc(source)}</small><bdi>${esc(value)}</bdi></li>`).join("")}</ul>` : "";
  const snippet = q.sheets ? worksheetWitnesses(q.sheets) : table ? `<div class="mapGrid progressiveGrid" role="region" aria-labelledby="progressiveLocation" tabindex="0">
    <table aria-labelledby="progressiveLocation">
      <thead><tr>${q.columns.map((label,j)=>{
        const pick = columnChoices ? q.options.findIndex(o=>o.column===j) : -1;
        if (pick<0) return `<th scope="col"><bdi>${esc(label)}</bdi></th>`;
        const o = q.options[pick];
        return `<th scope="col">${label===o.label?"":`<bdi>${esc(label)}</bdi>`}${option(o,pick)}</th>`;
      }).join("")}</tr></thead>
      <tbody>${q.records.map((row,i)=>`<tr>${row.map((cell,j)=>
        `<td title="${esc(q.locations?.[i]?.[j] || q.source)}"><bdi>${esc(cell)}</bdi></td>`).join("")}</tr>`).join("")}</tbody>
    </table></div>` : `<blockquote class="progressiveExcerpt">
      <bdi>${esc(q.label)}</bdi>${q.value==null ? "" : `<span class="progressiveValue">
        <bdi>${esc(q.value)}</bdi>${q.valueSource ? `<small>${esc(q.valueSource)}</small>` : ""}
      </span>`}
    </blockquote>`;
  return `<section class="progressiveReview" aria-labelledby="progressiveQuestion">
    <p class="paperTitle" id="progressiveLocation"><strong>${esc(table && q.label!=="Service table" ? q.label : "From the bill")}</strong><span>${esc(range)}</span></p>
    ${scope}${nearby}${snippet}
    ${plainChoices ? `<div class="progressiveOptions">${plainChoices}</div>` : ""}
    <div class="progressiveControls">
      ${quiet("progressiveUnsure","I’m not sure")}
      ${editing ? quiet("cancelInterpretation","Cancel change") : ""}
    </div>
  </section>`;
}

function teachingRecord(m) {
  if (!m.teaching && !m.progressive) return "";
  const decisions = m.taught.map((choice,i) =>
    `<button class="amend" data-amend="${choice.id ?? choice.pathIndex ?? i}"
      ${Number.isInteger(choice.id) ? `id="interpretationAnswer${choice.id}" data-interpretation` : ""}><span><bdi>${esc(choice.label)}</bdi>
      <small>${esc(choice.source)} · ${esc(choice.action)}</small></span>${choice.deferred?"Review":"Change"}</button>`).join("");
  return `${decisions ? `<details id="teachAnswers"><summary>Your answers (${m.taught.length})</summary>
      <p>${m.progressive ? "Changing an answer may reopen related questions." :
        "Changing an answer reopens the checks that follow it."}</p>${decisions}</details>` : ""}
    <details id="teachSource"><summary>All source entries (${m.coverage.length})</summary>
      <p>These are the original entries and our reading of each one. Your answers guide the calculation.</p>
      <table aria-label="Original entries"><thead><tr><th scope="col">Source</th>
        <th scope="col">Printed</th><th scope="col">Reading</th></tr></thead>
        <tbody>${m.coverage.map(c=>`<tr><td>${esc(c.source)}</td><td><bdi>${esc(c.value)}</bdi></td>
          <td>${esc(readings[c.role] || "Needs review")}</td></tr>`).join("")}</tbody>
      </table></details>`;
}

function sourceExcerpts(m,invoice) {
  const title = label => `<div class="paperTitle"><strong>${label}</strong><span>${invoice?esc(invoice):"File 1"}</span></div>`;
  const source = `<div id="mapSource" role="group" aria-label="Original evidence">${excerpts(m)}</div>`;
  if (m.stage!=="receipt") return title("Source excerpts")+source;
  // Let the page scroll the choices together. Keep all original positions
  // and let a link from a calculated amount reopen the other source rows.
  return `<div id="receiptChoices">${title("Receipts")}
    <div id="mapReceipts" role="group" aria-label="Select a receipt for ${esc(invoice)}">${excerpts(m,true)}</div></div>
    <details id="otherEvidence"><summary>Other source excerpts</summary>${source}</details>`;
}

function remittanceRecord(title, record, {invoice=false, allocation=false}={}) {
  const amountHeading = invoice ? "Printed payment" : record.amountHeading || (allocation ? "Applied amount" : "Printed amount");
  const fields = [
    ["Invoice reference","reference"], ["Currency","currency"],
    [amountHeading,"amount"],
    ["Receipt reference","receipt"], ["Payment status","status"],
  ].flatMap(([label,key]) => record[key] == null || record[key]==="" ? [] : [
    `<div><dt>${esc(label)}</dt><dd><bdi>${esc(record[key])}</bdi>
      ${record[key+"Source"] && record[key+"Source"]!==record.source ? `<small>${esc(record[key+"Source"])}</small>` : ""}</dd></div>`,
  ]).join("");
  return `<div class="remittanceRecord">
    <div class="paperTitle"><strong>${title}</strong><span>${esc(record.source || "")}</span></div>
    <dl>${fields}</dl></div>`;
}

export function renderRemittance(m, attached, disclosure=false) {
  const r = m.remittance;
  if (!r && !attached) return "";
  if (r?.enter) return `<div class="remittanceTools">${r.required ? button("pickRemittance","Add remittance","primary") : quiet("pickRemittance","Add remittance")}
    <small>CSV or TSV from the issuer</small><input type="file" accept=".csv,.tsv" hidden id="newRemittance"></div>`;
  const checked = r?.status==="confirmed";
  const printed = r?.invoice && m.rows.find(([role,source]) =>
    (role==="paid" || role==="invoice_paid") && source===r.invoice.amountSource)?.[3];
  const invoiceTitle = printed ? `From the invoice · <bdi>${esc(printed)}</bdi>` : "From the invoice";
  const compare = r?.invoice ? `<div class="remittanceCompare">
      ${remittanceRecord(invoiceTitle,r.invoice,{invoice:true})}
      ${r.candidate ? remittanceRecord(checked ? "Matched remittance" : "Proposed remittance",r.candidate,{allocation:true}) : ""}
    </div>` : "";
  const records = r?.records?.filter(record => !r.candidate || record.source!==r.candidate.source) || [];
  const others = records.length ? `<details id="remittanceRecords"><summary>
    ${r.candidate ? "Other remittance entries" : "Printed remittance entries"} (${records.length})</summary>
    ${records.map(record=>remittanceRecord("From the remittance",record)).join("")}</details>` : "";
  const needsReplacement = r?.status==="held" && !disclosure;
  const controls = attached ? `<div class="remittanceTools">
      ${button("pickRemittance","Replace remittance",needsReplacement?"primary":"quiet")}
      ${quiet("removeRemittance","Remove remittance")}
    </div>` : `<div class="remittanceTools">
      ${button("pickRemittance","Add remittance","primary")}<small>CSV or TSV from the issuer</small>
    </div>`;
  const assurance = checked ? "<p>Allocation checked against these documents. Funds clearance and payment authorization are unverified.</p>" : "";
  const deduction = m.paymentDeduction || r?.deduction || r?.invoice?.deduction;
  const panel = `${deduction ? "<p>The invoice prints this payment as a deduction. A matching applied allocation reduces the balance once.</p>" : ""}${compare}
    ${r?.status==="match" && r.token ? `<div class="remittanceTools">${button("confirmRemittance","Confirm match","primary")}</div>` : ""}
    ${assurance}${needsReplacement ? controls+others : others+controls}
    <input type="file" accept=".csv,.tsv" hidden id="newRemittance">`;
  return disclosure ? `<details id="remittanceEvidence" class="remittanceReview"><summary>
    ${checked ? "Checked allocation · Remittance" : "Remittance attachment"}</summary>${panel}</details>`
    : `<section class="remittanceReview" aria-label="Payment evidence">${panel}</section>`;
}

export function bindRemittance(m, change, confirm) {
  const picker = $("newRemittance");
  if (!picker) return;
  $("pickRemittance").onclick = () => picker.click();
  picker.onchange = () => {
    const file = picker.files[0];
    picker.value = "";
    if (!file || !picker.isConnected) return;
    if (!/\.(csv|tsv)$/i.test(file.name) || !file.size) {
      const alert = $("fileAlert");
      alert.textContent = "Choose a CSV or TSV remittance with at least one record.";
      alert.focus();
      return;
    }
    change(file);
  };
  if ($("removeRemittance")) $("removeRemittance").onclick = () => change(undefined);
  if ($("confirmRemittance")) $("confirmRemittance").onclick = () => confirm(m.remittance.token);
}

export function renderMap(page,v,active,hints,attached) {
  const m = v.mapping;
  const [title,detail] = story(m,v);
  const invoice = m.rows[firstOf(m,"invoice")]?.[2];
  const help = m.stage==="receipt" ? "Ask the issuer for a remittance record naming this invoice."
    : m.stage==="decimal" ? "Check the decimal mark with the issuer. Both readings fit the printed format."
    : "Ask for one final invoice with itemized service amounts, adjustments and a printed total.";
  const skipped = m.rows.flatMap(([role,loc],i)=>{
    if (role==="separate" || (role==="receipt" && m.stage==="checked" && m.receipt!==i)) return [loc+" · Receipt for another invoice."];
    if (role==="unknown") return [loc+" · Unresolved. No result released."];
    if (role==="item" && m.selected && !m.selected.includes(i)) return [loc+" · Outside selection. Check stopped."];
    return [];
  });
  const checked = m.stage==="checked";
  const table = m.stage==="table";
  const teaching = m.stage==="teach";
  const progress = m.progressive && m.question;
  const paymentStep = m.remittance && !m.remittance.enter && !checked && !progress;
  const change = !m.progressive && (m.teaching ? m.stage==="hold" && !m.retryReceipt : m.selected || m.tableLabel);
  const column = m.rows.find(([role,loc]) => role==="header" && loc===m.tableLabel);
  const remember = checked && m.shape && Number.isInteger(m.slot) && hints
    ? `<div class="mapRemember">${quiet("hintMap",hints.get(m.shape)===m.slot ? "Forget this suggestion" : "Suggest this column next time")}
      <small>Only the column position and table layout stay in this tab until the session ends. You’ll choose each time.</small></div>` : "";
  const convention = m.style ? `<div class="mapConvention">Decimal ${m.style==="dot"?"point":"comma"} ·
    ${esc(m.rows[m.decimal][2])} means ${esc(m.reading)}
    ${quiet("changeDecimal","Change decimal mark")}</div>` : "";
  const actions = progress || paymentStep ? "" : m.retryReceipt ? button("retryReceipt","Choose another receipt","primary") : checked ? button("openBatch",active?"Update analysis →":"Open analysis →","primary")
    : m.stage==="decimal" ? m.options.map((text,i)=>button("scale"+i,esc(text),"pick")).join("")
    : m.stage==="charges" ? button("whole",m.first===m.last?"Use this line":"Use all "+m.rows.filter(r=>r[0]==="item").length+" lines","primary") : "";
  const dispute = m.disputed ? '<p id="mapDispute" class="mapWarning">Dispute reported. Confirm its scope before paying.</p>' :
    m.checkNotice ? '<p id="mapDispute" class="mapWarning">Check the dispute wording with the issuer. Its status is unclear.</p>' : "";
  const source = progress ? progressiveQuestion(progress,m.editing) :
    teaching ? lesson(m.lesson,hints) : table ? tables(m,hints) : m.progressive && !m.rows.length ? "" : `
    ${sourceExcerpts(m,invoice)}
    <div id="meaning" aria-live="polite"></div>
    <details id="mapOmissions"><summary>What did you leave out?</summary>
      <p>${checked?"All service rows are included.":"Nothing has entered analysis."} Headings, identifiers and notes add no money. Printed totals check the calculation. A receipt and its payment are never added together.</p>
      ${skipped.map(text=>`<p>${esc(text)}</p>`).join("")}</details>`;
  const html = `<div id="fileDeck" class="mapDeck${m.progressive?" progressiveDeck":""}">
    ${paymentStep ? renderRemittance(m,attached) : source}
    <div id="fileAlert" role="alert" tabindex="-1"></div>
    ${paymentStep ? "" : renderRemittance(m,attached,true)}
    ${teaching?quiet("teachNo","I’m not sure"):""}
    ${checked ? worksheetPayment(m) : ""}
    ${checked ? worksheetEvidence(m) : ""}
    ${m.stage==="hold" && m.unresolved?.role==="payment" ? button("resumePayment","Review the payment again","primary") : ""}
    ${teachingRecord(m)}
    ${teaching || progress ? "" : checked ? remember : m.progressive && m.stage==="hold" ? "" :
      `<details id="mapHelp"><summary>I’m not sure</summary><p>${help} Cancel to leave the file unchanged.</p></details>`}
    <div class="tools">${m.path.length && !progress ? quiet("undoMap","Undo") : ""}
      ${m.path.length && !m.progressive ? quiet("resetMap","Start over") : ""}
      ${quiet("replaceMap","Replace file")}${quiet("cancelBatch",active?"Cancel changes":"Cancel")}
      <input type="file" hidden id="newMap"></div>
    </div>`;
  page(esc(title),html,"Document review · Preview",false,{
    lead:`<p id="explain"${detail?"":" hidden"}>${esc(detail)}</p>${dispute}
      ${!progress && m.stage==="decimal"?`<strong>Printed · ${esc(m.rows[m.decimal][2])}</strong>`:""}
      ${!progress && !paymentStep && m.stage==="receipt"?'<button class="jumpReceipt" id="jumpReceipt">Jump to receipts</button>':""}
      ${progress || paymentStep ? "" : convention+summary(m)}
      <div class="mapActions">${actions}</div>
      ${checked?'<small>Arithmetic only. No payment authorized.</small>':""}
      ${m.tableLabel?`<small>Cost column · ${column ? "<bdi>"+esc(column[2])+"</bdi> · " : ""}${esc(m.tableLabel)}</small>`:""}
      ${change ? quiet("changeMap","Change selection"):""}`,
    foot:"<small>Local to this tab · Selections end on reload</small>",
  });
}

// Keep even a large read-only table to one Tab stop. Moving through the
// source never submits an answer or assigns a role to an unknown amount.
function inspectCells(grid,t,hint) {
  const rows = grid.querySelector("table").rows;
  let current = grid.querySelector("td button");
  if (!current) return;
  current.tabIndex = 0;
  const inspect = event => {
    const button = event.target.closest("button");
    if (!button) return;
    current.tabIndex = -1;
    current = button;
    current.tabIndex = 0;
    const cell = button.closest("td,th");
    const j = cell.cellIndex;
    for (const row of rows)
      for (const el of row.cells) el.toggleAttribute("data-column",el.cellIndex===j);
    const span = [t.locations[0][j], t.locations.at(-1)[j]];
    const place = cell.title || [...new Set(span)].join(" to ");
    hint.textContent = place+" · Ask the issuer “What does ‘"+t.columns[j]+
      "’ represent, and which column gives the final cost per line?” Nothing has been added.";
  };
  grid.addEventListener("focusin",inspect);
  grid.onclick = inspect;
  grid.onkeydown = event => {
    const offset = {ArrowUp:[-1,0],ArrowDown:[1,0],ArrowLeft:[0,-1],ArrowRight:[0,1]}[event.key];
    if (!offset || event.target!==current) return;
    event.preventDefault();
    const cell = current.closest("td,th");
    rows[cell.parentNode.rowIndex+offset[0]]?.cells[cell.cellIndex+offset[1]]?.querySelector("button").focus();
  };
}

function bindTable(t,index,step,hints) {
  const grid = $("grid"+index);
  const hint = $("hint"+index);
  if (!t.options.length) return inspectCells(grid,t,hint);
  let idle = hint.textContent;
  const mark = o => {
    for (const row of grid.querySelectorAll("tr"))
      for (const cell of row.cells) cell.toggleAttribute("data-column", cell.cellIndex===o?.column);
    hint.textContent = o?.hint || idle;
  };
  for (const o of t.options) {
    const button = $("column"+o.id);
    button.onfocus = button.onmouseenter = () => mark(o);
    button.onblur = button.onmouseleave = () => mark(t.options.find(c => $("column"+c.id)===document.activeElement));
    button.onclick = () => step([o.id]);
  }
  const form = $("range"+index)?.querySelector("form");
  if (form) {
    const {first,last,cost} = form.elements;
    first.onchange = last.onchange = () => {
      last.setCustomValidity(+last.value < +first.value ? "Choose a last row at or after the first row." : "");
    };
    form.onsubmit = event => {
      event.preventDefault();
      step([+cost.value,+first.value,+last.value]);
    };
  }
  bindForget(t,index,hints,message=>{idle=message;});
}

function bindForget(t,index,hints,update) {
  const forget = $("forgetHint"+index);
  if (forget) forget.onclick = () => {
    hints.delete(t.shape);
    const badge = $("grid"+index).querySelector("button small");
    badge.closest("button").focus();
    badge.remove();
    const message = "Suggestion forgotten.";
    $("hint"+index).textContent = message;
    if (update) update(message);
    forget.remove();
  };
}

export function bindMap(m,step,back,replace,hints) {
  const heading = document.querySelector(".desk h1");
  heading.tabIndex = -1;
  const progress = m.progressive && m.question;
  if (progress) heading.id = "progressiveQuestion";
  heading.setAttribute("aria-describedby",
    ["explain",m.disputed || m.checkNotice ? "mapDispute" : ""].filter(Boolean).join(" "));
  heading.focus({preventScroll:true});
  if (m.progressive || m.remittance) heading.scrollIntoView({block:"nearest"});
  let start;
  function point(i,focus=false) {
    if (i==null) return;
    const el = $("piece"+i);
    for (const node of document.querySelectorAll("[data-row],[data-link]"))
      node.toggleAttribute("data-ink", Number(node.dataset.row??node.dataset.link)===i);
    $("meaning").textContent = effect(m,i);
    const paper = $("mapSource");
    if (paper.contains(el)) {
      const other = $("otherEvidence");
      if (other) other.open = true;
      paper.scrollTop += el.getBoundingClientRect().top-paper.getBoundingClientRect().top-(paper.clientHeight-el.offsetHeight)/2;
    }
    if (focus) {
      el.focus({preventScroll:true});
      el.scrollIntoView({block:"nearest"});
      if ($("meaning").getBoundingClientRect().bottom>innerHeight &&
          $("meaning").getBoundingClientRect().bottom-el.getBoundingClientRect().top<innerHeight)
        $("meaning").scrollIntoView({block:"nearest"});
    }
  }
  for (const el of document.querySelectorAll("[data-amend]")) el.onclick = () => {
    const id = Number(el.dataset.amend);
    if (el.hasAttribute("data-interpretation")) step([-1,id]);
    else back(id);
  };
  if (progress) {
    const grid = document.querySelector(".progressiveGrid");
    if (grid && grid.scrollWidth <= grid.clientWidth && grid.scrollHeight <= grid.clientHeight)
      grid.tabIndex = -1;
    for (const el of document.querySelectorAll("[data-interpret]"))
      el.onclick = () => step([progress.id,Number(el.dataset.interpret)]);
    $("progressiveUnsure").onclick = () => step([progress.id,-1]);
    if ($("cancelInterpretation")) $("cancelInterpretation").onclick = () => back(m.path.length);
  } else if (m.stage==="teach") {
    if ($("teachYes")) $("teachYes").onclick = () => step([0]);
    $("teachNo").onclick = () => step([1]);
    if (m.lesson.role==="amount") {
      bindForget(m.lesson,0,hints);
      const grid = $("grid0");
      grid.scrollLeft = Math.max(0,$("teachYes").getBoundingClientRect().right-grid.getBoundingClientRect().right);
    }
  } else if (m.stage==="table") m.tables.forEach((t,index) => bindTable(t,index,step,hints));
  else if (m.stage==="receipt" && $("jumpReceipt")) {
    $("jumpReceipt").onclick = () => {
      $("piece"+m.focus).focus({preventScroll:true});
      const choices = $("receiptChoices");
      if (choices.offsetHeight < innerHeight) choices.scrollIntoView({block:"nearest"});
      else $("piece"+m.focus).scrollIntoView({block:"start"});
    };
  } else if (m.rows.length && $("mapSource")) {
    const issue = m.stage==="hold" ? m.rows.findIndex(r => r[1] && m.reason.startsWith(r[1]+".")) : -1;
    // The question may point at the heading next to a payment or credit.
    // Highlight the amount only when its printed label and value agree.
    const q = m.unresolved;
    const entry = q?.value && m.rows.findIndex(([role,,value,label]) =>
      (role==="credit" || role==="paid") && value===q.value && label===q.label);
    point(issue>=0 ? issue : m.focus ?? (entry>=0 ? entry : null));
  }
  if ($("hintMap")) $("hintMap").onclick = () => {
    const saved = hints.get(m.shape)===m.slot;
    if (saved) hints.delete(m.shape);
    else hints.set(m.shape,m.slot);
    $("hintMap").textContent = saved ? "Suggest this column next time" : "Forget this suggestion";
  };
  if ($("retryReceipt")) $("retryReceipt").onclick = ()=>back(m.path.length-1);
  if ($("resumePayment")) $("resumePayment").onclick = ()=>back(m.path.length-1);
  if ($("paymentProofJump")) $("paymentProofJump").onclick = () => {
    const proof = $("remittanceEvidence");
    proof.open = true;
    proof.querySelector("summary").focus();
  };
  for (const el of document.querySelectorAll("[data-link]")) el.onclick = () => point(+el.dataset.link,true);
  for (const el of document.querySelectorAll("[data-row]")) el.onclick = () => {
    const i = +el.dataset.row, role=m.rows[i][0];
    point(i);
    if (m.stage==="receipt" && role==="receipt") return step([i]);
    if (m.stage!=="charges") return;
    if (role==="header") return step([i]);
    if (role!=="item") return;
    if (start!=null || m.first===m.last) return step([start??i,i].sort((a,b)=>a-b));
    start=i;
    el.setAttribute("aria-pressed","true");
    $("meaning").textContent = $("explain").textContent = "First charge selected. Choose the last charge, or select this one again for a single row.";
    $("whole").textContent = "Use all service rows instead";
  };
  if ($("whole")) $("whole").onclick = () => step([m.first,m.last]);
  if (!progress && m.stage==="decimal") m.options.forEach((_,i)=>$("scale"+i).onclick = ()=>step([m.decimal,i]));
  if ($("undoMap")) $("undoMap").onclick = ()=>back(m.path.length-1);
  if ($("changeDecimal")) $("changeDecimal").onclick = ()=>back(m.decimalPathIndex ??
    (m.teaching ? m.taught.length : m.tableLabel?1:0));
  if ($("resetMap")) $("resetMap").onclick = ()=>back(0);
  if ($("changeMap")) $("changeMap").onclick = () => {
    if (m.teaching) return back(m.unresolved ? m.path.length-1 : 0);
    back(m.style && !m.tableLabel ? 1 : 0);
  };
  $("replaceMap").onclick = ()=>$("newMap").click();
  $("newMap").onchange = event=>{if(event.target.files.length) replace(event.target.files[0]);};
}
