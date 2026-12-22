// Only source ordinals travel back. Monetary text is server-rendered, including
// conditional decimal readings and the sum of an incomplete selection.
import { $, esc, button } from "/decisions/ui.js";

const labels = {
  qty:"Quantity", rate:"Unit price", item:"Service", header:"Cost column", subtotal:"Service subtotal", total:"New charges",
  tax:"Tax added", credit:"Credit deducted", discount:"Discount deducted", paid:"Payments subtracted",
  separate:"Separate payment", receipt:"Receipt", invoice_paid:"Payment subtracted", opening:"Opening balance",
  due:"Amount due", closing:"Closing balance", dispute:"Dispute", unknown:"Needs review",
  context:"Context", invoice:"Invoice reference", currency:"Currency", period:"Period",
  account:"Account", issuer:"Issuer",
};
const quiet = (id, text) => button(id, text, "quiet");
const valueHeading = text => text.replace(/[\s_-]+/g,"").toLowerCase()==="value";
const firstOf = (m,...roles) => m.rows.findIndex(([role]) => roles.includes(role));

function story(m,v) {

  const invoice = m.rows[firstOf(m,"invoice")]?.[2];
  const header = firstOf(m,"header") >= 0;
  switch (m.stage) {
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
      const entry = m.rows[m.focus];
      const place = entry?.[0]==="unknown" ? entry[1] + " · " : "";
      return ["Keep this on hold.",place+m.reason];
    }
    default: return [m.creditBalance ? "A credit balance." : m.style ? "Check the scale." :
      v.trust.checkedBalance ? "Figures agree." : "Charges agree.",
      m.creditBalance ? "The balance is negative. Confirm how the issuer will apply the credit." : m.style ?
      "Both formats fit the printed digits. Confirm the price against your records before using this result." :
      v.trust.checkedBalance ? "Review the amounts before opening analysis."
      : "The itemized charges agree. Get the final statement to check the balance."];
  }
}

function effect(m,i) {
  const [role,loc] = m.rows[i];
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
  const services = link(m.selected[0],m.selected.length + (m.selected.length===1 ? " line" : " lines"),m.sum);
  return `<div class="mapMath"><small>${ok ? "Checked arithmetic · Select a figure for its source" : "Selected lines only · Not verified"}</small>
    ${prices}${services}${ok ? one("discount")+one("credit")+one("tax")+one("total")+one("opening")+
      (m.receipt!=null ? link(m.receipt,"Payments subtracted",m.money[m.receipt]) : one("paid","invoice_paid"))+
      one("due","closing") : ""}</div>`;
}

function excerpts(m) {
  return m.rows.map(([role,loc,value,label],i) => {
    const prompt = (role==="header" && m.stage==="charges") || (role==="receipt" && m.stage==="receipt");
    const used = m.selected?.includes(i) || (m.receipt===i && m.stage==="checked");
    return `<button type="button" id="piece${i}" data-row="${i}" class="piece ${prompt?"target":""}">
      <span class="coord">${esc(loc)}</span>
      <span>${used?'<span aria-label="Included">✓ </span>':""}${esc(label || labels[role])}</span>
      <b>${esc(value)}${prompt?" →":""}</b></button>`;
  }).join("");
}

export function renderMap(page,v,active) {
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
  const convention = m.style ? `<div class="mapConvention">Decimal ${m.style==="dot"?"point":"comma"} ·
    ${esc(m.rows[m.decimal][2])} means ${esc(m.reading)}
    ${quiet("changeDecimal","Change decimal mark")}</div>` : "";
  const actions = m.retryReceipt ? button("retryReceipt","Choose another receipt","primary") : checked ? button("openBatch",active?"Update analysis →":"Open analysis →","primary")
    : m.stage==="decimal" ? m.options.map((text,i)=>button("scale"+i,esc(text),"pick")).join("")
    : m.stage==="charges" ? button("whole",m.first===m.last?"Use this line":"Use all "+m.rows.filter(r=>r[0]==="item").length+" lines","primary") : "";
  const dispute = m.disputed ? '<p class="mapWarning">Dispute reported. Confirm its scope before paying.</p>' : "";
  const html = `<div id="fileDeck" class="mapDeck">
    <div class="paperTitle"><strong>Source excerpts</strong><span>${invoice?esc(invoice):"File 1"}</span></div>
    <div id="mapSource" role="group" aria-label="Original evidence">${excerpts(m)}</div>
    <div id="meaning" aria-live="polite"></div>
    <div id="fileAlert" role="alert" tabindex="-1"></div>
    <details><summary>What did you leave out?</summary>
      <p>${checked?"All service rows are included.":"Nothing has entered analysis."} Headings, identifiers and notes add no money. Printed totals check the calculation. A receipt and its payment are never added together.</p>
      ${skipped.map(text=>`<p>${esc(text)}</p>`).join("")}</details>
    ${checked?"":`<details><summary>I’m not sure</summary><p>${help} Cancel to leave the file unchanged.</p></details>`}
    <div class="tools">${m.path.length?quiet("undoMap","Undo")+quiet("resetMap","Start over"):""}
      ${quiet("replaceMap","Replace file")}${quiet("cancelBatch",active?"Cancel changes":"Cancel")}
      <input type="file" hidden id="newMap"></div>
    </div>`;
  page(esc(title),html,"Document review · Preview",false,{
    lead:`<p id="explain">${esc(detail)}</p>${dispute}
      ${m.stage==="decimal"?`<strong>Printed · ${esc(m.rows[m.decimal][2])}</strong>`:""}
      ${m.stage==="receipt"?'<button class="jumpReceipt" id="jumpReceipt">Jump to receipts</button>':""}
      ${convention}${summary(m)}
      <div class="mapActions">${actions}</div>
      ${checked?'<small>Arithmetic only. No payment authorized.</small>':""}
      ${m.selected?quiet("changeMap","Change selection"):""}`,
    foot:"<small>Local to this tab · Selections end on reload</small>",
  });
}

export function bindMap(m,step,back,replace) {
  const heading = document.querySelector(".desk h1");
  heading.tabIndex = -1;
  heading.setAttribute("aria-describedby","explain");
  heading.focus({preventScroll:true});
  let start;
  function point(i,focus=false) {
    if (i==null) return;
    const el = $("piece"+i);
    for (const node of document.querySelectorAll("[data-row],[data-link]"))
      node.toggleAttribute("data-ink", Number(node.dataset.row??node.dataset.link)===i);
    $("meaning").textContent = effect(m,i);
    const paper = $("mapSource");
    paper.scrollTop += el.getBoundingClientRect().top-paper.getBoundingClientRect().top-(paper.clientHeight-el.offsetHeight)/2;
    if (focus) {
      el.focus({preventScroll:true});
      el.scrollIntoView({block:"nearest"});
      if ($("meaning").getBoundingClientRect().bottom>innerHeight &&
          $("meaning").getBoundingClientRect().bottom-el.getBoundingClientRect().top<innerHeight)
        $("meaning").scrollIntoView({block:"nearest"});
    }
  }
  point(m.focus);
  if (m.stage==="receipt") {
    $("piece"+m.focus).removeAttribute("data-ink");
    $("jumpReceipt").onclick = () => $("piece"+m.focus).focus();
    $("meaning").textContent = "Select a receipt to check its invoice reference.";
  }
  if ($("retryReceipt")) $("retryReceipt").onclick = ()=>back(m.path.length-1);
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
  if (m.stage==="decimal") m.options.forEach((_,i)=>$("scale"+i).onclick = ()=>step([m.decimal,i]));
  if ($("undoMap")) $("undoMap").onclick = ()=>back(m.path.length-1);
  if ($("changeDecimal")) $("changeDecimal").onclick = ()=>back(0);
  if ($("resetMap")) $("resetMap").onclick = ()=>back(0);
  if ($("changeMap")) $("changeMap").onclick = ()=>back(m.style?1:0);
  $("replaceMap").onclick = ()=>$("newMap").click();
  $("newMap").onchange = event=>{if(event.target.files.length) replace(event.target.files[0]);};
}
