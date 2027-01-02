// A local lens on the File the user selected. The preview API never returns
// free text. Read original rows only on explicit request and discard on close.
import { $, esc } from "/decisions/ui.js";

const row = /^(?:Line |Sheet 1 · row )(\d+)\b/i;
const grid = /^Sheet (\d+) · row (\d+) · column ([A-Z]+)$/;
const compact = source => source.replace(grid, "Sheet $1 · $3$2");
const textFile = f => f.size <= 512000 && /\.(csv|tsv|txt|html?|jsonl?|ndjson|eml)$/i.test(f.name);
const titles = {items:"Service lines", invoice:"Invoice total", payments:"Payments", balance:"Amount due",
  opening:"Opening balance", credit:"Credit", difference:"Difference", tax:"Tax"};

function references(q) {
  if (!q?.references?.length) return "";
  return `<dl class="witness">${q.references.map(r=>`<div><dt>${esc(r.label)}
    <small>${esc(compact(r.source))}</small></dt><dd>${esc(r.display)}</dd></div>`).join("")}</dl>`;
}

export function why(q) {
  if (q.key === "payment" && q.references?.length)
    return "The receipt has no invoice number. Link it only if you can confirm the match in your records.";
  return q.why;
}

const spans = {items:"item", invoice:"billed", payments:"paid", balance:"payable", opening:"prior"};
function landmarks(v, q) {
  const warnings = (v.warnings || []).filter((w,k,all) =>
    all.findIndex(x=>x.kind===w.kind)===k);
  const dispute = v.trust.dispute === "disputed" && !warnings.length &&
    v.items[0]?.notes?.find(n=>n.includes(" · dispute annotation only"));
  return [
    ...(dispute ? [{role:"Dispute",source:dispute.split(" · dispute annotation only")[0]}] : []),
    ...warnings.map(w=>({role:w.kind.replaceAll("_"," "),source:"Line "+w.line,span:w})),
    ...(q?.references || []).map(r=>({...r,role:r.label})),
    ...(v.evidence?.facts || []).map(f=>({
      ...f, span:v.evidence.spans?.find(s=>s.role===(spans[f.role] || f.role) && f.source==="Line "+s.line)
    })),
  ];
}

export function lens(v, sources, index) {
  const i = Math.max(0,index), q = v.items[i].question, f = sources[i].file;
  const targets = landmarks(v, q);
  const warnings = targets.filter(t=>t.span?.message).map(t=>t.span);
  const extra = warnings.filter(w=>w.kind!=="dispute" || !/disput/i.test(v.detail));
  const messages = extra.map(w=>`<div class="warningLine">${esc(w.message)} · Line ${w.line}</div>`).join("");
  const refs = references(q || v.items[i]);
  const workbook = /\.xlsx$/i.test(f.name);
  if ((sources.length > 1 && !q) || (!textFile(f) && !(workbook && !q && targets.length))) return {context:messages + refs, disclosure:""};
  const controls = targets.map((t,k)=>`<button type="button" id="locate${k}" data-index="${k}"
    aria-pressed="false">${esc(titles[t.role] || t.role)}</button>`).join("");
  const dispute = !workbook && targets[0]?.role.toLowerCase()==="dispute";
  const caption = workbook ? "Check workbook cells" : dispute
    ? "Show dispute in original" : "View original text";
  return {context:messages + refs, disclosure:`<details id="sourceLens" data-dispute="${dispute}"><summary>${caption}</summary>
    <div class="traceControls">${controls}</div>
    <div class="paperTrace" role="region" tabindex="0" aria-label="Source excerpt"></div>
    <div id="tracePosition" role="status"></div>
    <small>${workbook ? "Compare these locations in your workbook. Identifiers stay private."
      : "Original file · May show private details. Close to hide."}</small></details>`};
}

// Preserve native browser focus, even if the customer closes or replaces
// a document while its local bytes are still being read.
export function bindLens(v, sources, index) {
  const el = $("sourceLens");
  if (!el) return;
  const i = Math.max(0,index), file = sources[i].file;
  const box = el.querySelector(".paperTrace"), status = $("tracePosition");
  const workbook = /\.xlsx$/i.test(file.name);
  const targets = landmarks(v, v.items[i].question);
  const buttons = [...el.querySelectorAll("[data-index]")];
  let generation = 0, indexToRead = 0;
  const render = async () => {
    const attempt = ++generation;
    box.replaceChildren();
    status.textContent = "";
    if (!el.open) return;
    buttons.forEach((b,k)=>b.setAttribute("aria-pressed",String(k===indexToRead)));
    const target = targets[indexToRead], loc = target?.source || "";
    status.textContent = [loc,target?.basis].filter(Boolean).join(" · ");
    if (workbook) {
      targets.forEach((t,k)=>{
        const div = document.createElement(k===indexToRead?"mark":"div");
        div.textContent = compact(t.source)+"   "+(t.display || (titles[t.role]||t.role));
        box.append(div);
      });
    } else {
      let text;
      try {
        const bytes = await file.arrayBuffer();
        if (attempt !== generation || !el.isConnected) return;
        text = new TextDecoder("utf-8",{fatal:true}).decode(bytes);
        if (/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/.test(text)) throw Error();
      } catch {
        if (attempt===generation) box.textContent="Open the original file to inspect these records.";
        return;
      }
      const line = Number(loc.match(row)?.[1]);
      const parts = text.split(/\r\n?|\n/);
      if (target?.span) {
        const {start,end} = target.span;
        const chars = Array.from(text);
        const mark = document.createElement("mark");
        mark.textContent = chars.slice(start,end).join("");
        box.append(chars.slice(0,start).join(""),mark,chars.slice(end).join(""));
      } else if (line && line<=parts.length && !/\.jsonl?$/i.test(file.name)) {
        const mark = document.createElement("mark");
        mark.textContent = parts[line-1];
        box.append(parts.slice(0,line-1).join("\n")+(line>1?"\n":""),mark,"\n"+parts.slice(line).join("\n"));
      } else {
        box.textContent = text;
      }
    }
    const mark = box.querySelector("mark");
    box.scrollTop = mark ? mark.offsetTop - (box.clientHeight - mark.offsetHeight)/2 : 0;
  };
  // Follow the accounting role. Equal amounts in two rows are unrelated.
  const roles = {"New charges":"invoice","Printed due":"balance","Service charges":"service subtotal",
    "Opening balance":"opening","Payments subtracted":"payments","Applied credits":"credit",Tax:"tax"};
  for (const dt of document.querySelectorAll("#fileDeck .statement dt")) {
    const k = targets.findIndex(t=>t.role===roles[dt.textContent]);
    if (k<0) continue;
    const button = document.createElement("button");
    button.id = "trace"+k;
    button.textContent = dt.textContent;
    button.setAttribute("aria-label",dt.textContent+" · Show source");
    button.setAttribute("aria-controls",el.id);
    button.onclick = () => {
      indexToRead = k;
      if (el.open) render();
      else el.open = true;
      buttons[k].focus({preventScroll:true});
      el.scrollIntoView({block:"nearest"});
    };
    dt.replaceChildren(button);
  }
  const summary = el.querySelector("summary"), caption = summary.textContent;
  el.ontoggle = () => {
    summary.textContent = el.open ? (workbook ? "Hide workbook cells" : "Hide original text") : caption;
    if (!el.open) indexToRead = 0;
    render();
  };
  buttons.forEach((button,k)=>button.onclick=()=>{indexToRead=k;render();});
}
