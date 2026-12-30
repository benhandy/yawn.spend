// Render only text nodes. Keep all decimal places from the verified result.
const by = id => document.getElementById(id);
function node(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function action(text, run) {
  const el = node('button', text);
  el.type = 'button';
  el.onclick = run;
  return el;
}
function focusOn(el) {
  el.focus({preventScroll:true});
  const anchor = ['total','invoice'].includes(el.id) || el.closest('#scope') ? by('review') : el;
  // Keep the workspace identity and Clear within reach when returning from evidence.
  if (matchMedia('(min-width: 781px)').matches &&
      (anchor===by('review') || ['problem','status','choose'].includes(el.id) ||
       el.closest('#start') || el.matches('#planner h1'))) {
    window.scrollTo(0,0);
  } else anchor.scrollIntoView({block:'start'});
}
function reveal(id) {
  const group = by(id);
  group.open = true;
  focusOn(group.querySelector('summary'));
}
function money(value) {
  if (value === 'Absent') return 'Absent';
  const [units, fraction] = value.split('.');
  const decimals = fraction && !/^0+$/.test(fraction) ? '.'+fraction.padEnd(2,'0') : '';
  return units.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + decimals;
}
function day(iso, year=true) {
  const [y,m,d] = iso.split('-');
  const month = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[Number(m)-1];
  return Number(d)+' '+month+(year?' '+y:'');
}
function period({start,end}) {
  if (start===end) return day(end);
  if (start.slice(0,7)===end.slice(0,7)) return Number(start.slice(8))+'–'+day(end);
  return day(start,start.slice(0,4)!==end.slice(0,4))+' – '+day(end);
}
function movement(d) {
  if (d.before==='Absent') return 'Latest only';
  if (d.after==='Absent') return 'Prior only';
  return money(d.change);
}
// Only restate facts supplied by the financial engine. Never rewrite provider names.
function story(a,currency,offset,peak) {
  const leader = a.drivers[0];
  const price = raw => currency+' '+money(raw);
  let finding = a.finding, next = a.next_step;
  if (!a.change) {
    if (a.drivers.length===1) {
      finding = 'One provider · '+leader.provider;
    } else if (finding.startsWith(leader.provider+' accounts for ')) {
      finding = leader.provider+' accounts for '+price(leader.after)+'.';
    }
    if (next.startsWith('Check ')) next = 'Check the provider totals against your statement.';
  } else if (finding.startsWith('Recorded spend ')) {
    const lead = finding.slice(finding.indexOf('. ')+2);
    if (lead===leader.provider+' contributed '+currency+' '+leader.change+'.') {
      if (leader.before==='Absent' || leader.after==='Absent') {
        finding = leader.provider+' appears in the '+(leader.before==='Absent'?'latest':'prior')+' bill only.';
        next = 'Check filters and provider names. A missing entry does not mean zero spend.';
      } else {
        finding = leader.provider+(leader.change.startsWith('-')?' fell by ':' rose by ')+price(leader.change.replace(/^[+-]/,''))+'.';
      }
    } else if (lead.includes(' tied as the main drivers')) {
      finding = lead.replace(currency+' '+leader.change,price(leader.change));
    }
  }
  if (offset) finding += ' Other providers offset '+price(offset)+' of that change.';
  if (a.match) {
    const m = a.match;
    next = 'Compare '+m.provider+' usage and rates on '+day(m.earlier,m.earlier.slice(0,4)!==m.later.slice(0,4))+
      ' and '+day(m.later)+'. The later day was '+price(m.change.replace(/^[+-]/,''))+
      (m.change.startsWith('-')?' lower.':' higher.');
  }
  if (peak) {
    next = peak.provider+' reached '+price(peak.amount)+' on '+day(peak.date)+
      ', its highest daily charge this period. Check usage and rates for that date.';
  }
  return {finding,next};
}
const position = bill => bill.format === 'JSON' ? 'Item' : 'Row';
function control(bill) {
  return bill.checked ? 'Total agrees with '+position(bill).toLowerCase()+' '+bill.control
    : 'Sum of records · no printed total checked';
}
function table(labels, caption) {
  const el = document.createElement('table');
  el.setAttribute('aria-label',caption);
  const headings = el.createTHead().insertRow();
  for (const name of labels) {
    const th = node('th',name);
    th.scope = 'col';
    headings.append(th);
  }
  return el;
}
// Keep scroll and keyboard focus on the grid only. Long exact decimal
// values must never push the explanation or evidence jumps out of view.
function scrollable(grid, label) {
  const view = document.createElement('div');
  view.className = 'ledger';
  view.tabIndex = 0;
  view.setAttribute('role','region');
  view.setAttribute('aria-label',label);
  view.append(grid);
  return view;
}
function line(table, values) {
  const row = (table.tBodies[0] || table.createTBody()).insertRow();
  for (const value of values) {
    const cell = row.insertCell();
    if (typeof value==='string' && /^[+-]?[0-9,.]+$/.test(value)) {
      cell.className = 'figure';
      if (value.length>12) cell.classList.add('long');
    }
    cell.append(value);
  }
}
// Keep both tables in chronological order for reading and copying. A citation
// targets the relevant bill or the exact source object, never a matching amount.
function openSources(filter, reference) {
  const target = sources(filter,reference);
  reveal('proof');
  if (target) {
    focusOn(target.heading);
    if (target.row) {
      const view = target.grid.parentElement;
      view.scrollTop = target.row.offsetTop - target.grid.tHead.offsetHeight;
      target.row.classList.add('marked');
      target.row.tabIndex = -1;
      target.row.focus({preventScroll:true});
    }
  }
}
function sources(filter,reference) {
  const {analysis,detail:paired} = active.data;
  const bills = paired ? [...active.data.bills,paired.statement] : active.data.bills;
  const selected = filter && analysis.drivers.find(d=>d.provider===filter);
  const container = by('proof').querySelector('div');
  let target;
  const jumps = node('div','');
  jumps.className = 'jump';
  container.replaceChildren(jumps);
  if (selected) jumps.append(action('Show all providers', ()=>openSources()));
  for (const [i,bill] of bills.entries()) {
    const rows = bill.rows.filter(r => !selected || r.provider===filter);
    const last = i===bills.length-1;
    const whole = bill.currency+' '+money(bill.total);
    const subtotal = selected && (last ? selected.after : selected.before);
    const shown = selected ? filter+' · '+(rows.length ? bill.currency+' '+money(subtotal) : 'Absent') : whole;
    const title = (paired?bill.profile+' · ':'')+shown+' · '+period(bill);
    const heading = node('h2',title);
    heading.tabIndex = -1;
    const go = ()=>{
      const ledger = heading.nextElementSibling.nextElementSibling;
      if (ledger?.classList.contains('ledger')) ledger.scrollTop = 0;
      focusOn(heading);
    };
    if (bills.length===2) jumps.append(action(paired?bill.profile:last?'Latest rows':'Prior rows',go));
    const detail = (selected ? rows.length+' of '+bill.rows.length+' charges shown. Full export · '+whole :
      bill.rows.length+' charges')+' · '+bill.profile+' · '+bill.format+(bill.compressed?' .gz':'')+'. '+control(bill)+'.';
    const paged = rows.length>1000;
    container.append(heading,node('p',detail+(rows.length>10 && !paged?' Scroll the table for more rows.':'')));
    if (!rows.length) {
      container.append(node('p','Absent from this file. Activity is unknown.'));
      continue;
    }
    const trace = rows.some(row=>row.source);
    const grid = table([position(bill),'Date','Provider',...(trace?['Source detail']:[]),bill.currency],title);
    const index = rows.indexOf(reference);
    const view = scrollable(grid,'Source charges · '+period(bill));
    const draw = slice=>{
      for (const body of Array.from(grid.tBodies)) body.remove();
      for (const row of slice) {
        const date = node('time',row.date);
        date.dateTime = row.date;
        date.setAttribute('aria-label',day(row.date));
        line(grid,[String(row.number),date,row.provider,...(trace?[row.source]:[]),money(row.amount)]);
      }
      view.scrollTop = 0;
    };
    const first = paged ? rowPages(container,rows,draw,grid,index) : 0;
    if (!paged) draw(rows);
    container.append(view);
    view.onfocus = ()=>focusLedger(heading,view);
    if (reference===bill) target = {heading};
    if (index!==-1) target = {heading,grid,row:grid.rows[index-first+1]};
  }
  jumps.append(action('Back to summary',()=>focusOn(by('total'))));
  container.append(node('p','Arithmetic cannot establish authenticity, payment or complete coverage. Dates and providers are as reported.'),
    action('Back to summary',()=>focusOn(by('total'))));
  return target;
}
// Only the visible page allocates cells. Source citations use the original
// record objects, even after a jump, filter, replacement or repeated amount.
function rowPages(parent,rows,draw,grid,index) {
  const size = 200;
  let first = 0;
  const tools = node('div',''), status = node('span','');
  tools.className = 'rowPages';
  status.setAttribute('role','status');
  const previous = action('Previous',()=>page(first-size));
  const next = action('Next',()=>page(first+size));
  const label = node('label','Go to row ');
  const field = node('input','');
  field.inputMode = 'numeric';
  field.maxLength = 6;
  label.append(field);
  const jump = action('Go',()=>{
    const n = field.value.trim();
    const i = /^\d+$/.test(n) ? rows.findIndex(r=>r.number===Number(n)) : -1;
    if (i<0) {
      status.textContent = 'Choose a row from '+rows[0].number+' to '+rows.at(-1).number+'.';
      field.focus();
      return;
    }
    page(i);
    const row = grid.rows[i-first+1];
    row.classList.add('marked');
    row.tabIndex = -1;
    row.focus();
    row.scrollIntoView({block:'center'});
  });
  field.onkeydown = event=>{if (event.key==='Enter') {event.preventDefault();jump.click();}};
  function page(position) {
    first = Math.floor(position/size)*size;
    const slice = rows.slice(first,first+size);
    draw(slice);
    status.textContent = 'Rows '+slice[0].number+'–'+slice.at(-1).number+' · '+rows.length+' records';
    previous.disabled = first===0;
    next.disabled = first+size>=rows.length;
    field.value = '';
  }
  page(Math.max(index,0));
  tools.append(status,previous,next,label,jump);
  parent.append(tools);
  return first;
}
function focusLedger(heading,view) {
  if (matchMedia('(min-width:781px)').matches) heading.scrollIntoView({block:'start'});
  else view.scrollIntoView({block:'nearest'});
}
function providers({analysis,bills,peak}) {
  const container = by('charges').querySelector('div');
  const pair = bills.length===2;
  const grid = table(pair ? ['Provider','Prior','Latest','Change'] : ['Provider','Spend'],'Recorded charges');
  for (const d of analysis.drivers) {
    const link = action(d.provider,()=>openSources(d.provider));
    line(grid,pair ? [link,money(d.before),money(d.after),movement(d)] : [link,money(d.after)]);
  }
  container.replaceChildren(node('p',bills[0].currency+' · Choose a provider to inspect its records.'),scrollable(grid,'Provider amounts'));
  if (analysis.drivers.some(d=>d.before==='Absent'||d.after==='Absent')) {
    container.append(node('p','Absent means no matching entry in that file. It does not confirm zero activity.'));
  }
  if (analysis.match) {
    const m = analysis.match;
    container.append(node('h2',m.provider+' · Matched day change '+money(m.change)));
    for (const [i,row] of m.rows.entries()) {
      const source = bills[i].rows.find(r=>r.number===row.number && r.provider===m.provider && r.date===row.date);
      const label = day(row.date)+' · '+position(bills[i])+' '+row.number+' · '+money(row.amount);
      container.append(source ? action(label,()=>openSources(m.provider,source)) : node('p',label));
    }
  } else if (peak) {
    const source = bills.at(-1).rows.find(r=>r.number===peak.number && r.provider===peak.provider && r.date===peak.date);
    if (source) container.append(node('h2',peak.provider+' · Highest day in this bill'),
      action(day(peak.date)+' · '+position(bills.at(-1))+' '+peak.number+' · '+money(peak.amount),
        ()=>openSources(peak.provider,source)));
  }
}
const utcToday = () => new Date().toISOString().slice(0,10);
const expired = data => data.budget && data.asOf!==utcToday();
const expiryTitle = 'Recheck the budget.';
function projection(data,request) {
  const {budget:b,decision:d,asOf} = data;
  if (!b) return [];
  if (asOf!==utcToday()) return [expiryTitle,'The UTC date changed since '+asOf+'. Refresh your export through yesterday.'];
  if (b.status==='closed') return [budgetTitle(data),b.detail,b.action];
  const lines = ['USD budget '+money(request.limit)+' through '+request.end+' · checked '+asOf+' UTC',
    'Recorded '+b.used+' through '+b.through+' · Budget left '+b.remaining];
  if (d?.title) {
    const method = {'Last 7 days':'7-day pace','Last 3 days':'3-day pace'}[d.label] || d.label;
    if (b.exhausted) lines.push('Budget exhausted.');
    else if (b.reached) lines.push('95% of budget reached.');
    lines.push(d.title,'Estimated cycle total · '+b.outlook+' ('+d.selected+') · '+method+'.',b.action);
    if (b.outlook_risk && b.outlook_crossing) lines.push('Could exceed budget on '+day(b.outlook_crossing)+'.');
    if (d.distinct) {
      lines.push('At the recent pace · '+b.projected+' ('+d.recent+').');
      if (b.projected_risk && b.crossing) lines.push('At that pace, spending could exceed budget on '+day(b.crossing)+'.');
    }
    lines.push('Recent daily average · '+b.pace+'.');
    lines.push(d.why);
    if (b.lower && b.upper) lines.push('Scenario range '+b.lower+' – '+b.upper+'. These are estimates, not guaranteed bounds.');
  } else {
    lines.push(b.headline,b.detail);
  }
  if (!d?.title) lines.push(b.action);
  return lines.filter(Boolean);
}
function revisionStory(invoice) {
  const {rows,outcome,directionChanged,sizeChange} = invoice.revision;
  const tax = rows[1].change, total = rows[2].change, delta = rows[3];
  const usd = value=>'USD '+money(value).replace(/^-/,'');
  const side = value=>usd(value)+(value.startsWith('-')?' lower':' higher');
  const movement = value=>(value.startsWith('-')?'fell':'rose')+' by '+usd(value);
  let title;
  if (outcome==='resolved') title = 'The '+usd(delta.prior)+' pretax difference is resolved.';
  else if (outcome==='new') title = 'A new pretax difference of '+usd(delta.current)+'.';
  else if (outcome==='unchanged') title = tax==='0' ? 'Different file. Same invoice totals.' : 'Tax '+movement(tax)+'.';
  else if (directionChanged) title = 'From '+side(delta.prior)+' to '+side(delta.current)+'.';
  else title = 'The pretax gap '+outcome+' by '+usd(sizeChange)+'.';

  const gap = outcome==='equal'?'The pretax gap is unchanged.':'The pretax gap '+outcome+' by '+usd(sizeChange)+'.';
  const position = invoice.delta==='0'?'Pretax amounts agree.':invoiceDirection(invoice);
  const detail = directionChanged ? gap : position;
  const action = invoice.delta==='0' ? 'Agreement does not verify payment or authenticity.' :
    'Check the difference with the issuer before approving.';
  const totalNote = outcome==='unchanged' && tax==='0' ? '' :
    total==='0' ? 'Invoice total unchanged.' : 'Invoice total '+movement(total)+'.';
  return {title,detail,action,totalNote};
}
function invoiceRows(invoice) {
  const labels = ['Before tax','Tax','Invoice total','Pretax difference'];
  const signed = value=>(value==='0' || value.startsWith('-')?'':'+')+money(value);
  return invoice.revision.rows.map(({prior,current,change},i)=>{
    const amount = i===3?signed:money;
    return [labels[i],amount(prior),amount(current),signed(change)];
  });
}
function scopeNote(bill) {
  const notes = [];
  if (bill.overlaps) notes.push('Overlapping intervals on '+bill.overlaps+
    (bill.overlaps===1?' later record.':' later records.')+' Check whether sources cover parallel usage.');
  if (bill.intervalGaps) notes.push('Some usage intervals are uncovered. Check coverage before relying on this total.');
  if (bill.cycleEnd && bill.end!==bill.cycleEnd) notes.push('Partial period. The cycle ends '+day(bill.cycleEnd)+'.');
  return notes.join(' ');
}
function evidenceCard(bill) {
  const card = node('div','');
  const providers = [...new Set(bill.rows.map(r=>r.provider))];
  const lead = providers.length===1 ? providers[0] : providers.length+' providers';
  const count = new Set(bill.rows.map(r=>r.date)).size;
  const scope = bill.scopeInfo || 'Confirm account and service coverage against the original.';
  const available = bill.invoiceEligible ? bill.invoiceEligible+' invoice JSON eligible' : 'No supported invoice control';
  const title = node('strong',lead+' · '+bill.format+(bill.compressed?'.gz':'')+' · '+bill.rows.length+
    (bill.rows.length===1?' record':' records')+' · '+count+(count===1?' day':' days'));
  card.append(title,node('p',scope),node('p',available+' · '+control(bill)));
  if (scopeNote(bill)) card.append(node('p',scopeNote(bill)));
  return card;
}
function validation(review) {
  const {bills,budget,invoice,budgetEligible} = review.data;
  const panel = by('validation');
  if (review.data.detail) { panel.replaceChildren(); panel.hidden = true; return; }
  panel.replaceChildren();
  const latest = bills.at(-1);
  if (!invoice && !budget && bills.length===1 && !review.reopened) {
    const note = node('div','');
    note.append(node('strong','Source preview'));
    const check = review.intent==='invoice' && !latest.invoiceEligible ?
      'This file cannot be matched to an invoice. Choose a complete legacy AWS CUR or Azure MCA cost CSV with its invoice ID.' :
      review.intent==='budget' && !budgetEligible ? 'A budget needs daily USD totals in exact cents. Keep the original amounts.' :
      latest.invoiceEligible ? 'Add the original invoice JSON to check the pretax difference.' :
      'No decision has been saved. Review the original rows before sharing.';
    note.append(node('p',check));
    panel.append(evidenceCard(latest),note);
  } else {
    for (const bill of bills) if (scopeNote(bill)) {
      panel.append(node('p',period(bill)+' · '+scopeNote(bill)));
    }
  }
  if (latest.large) panel.append(node('p','Large CSV · Reopen the original to review it again. Download full evidence for every row. Printed copies summarize this file.'));
  panel.hidden = !panel.childElementCount;
}
function previousNotice() {
  const note = by('retained');
  note.hidden = !active.rejected.size;
  note.textContent = note.hidden ? '' : 'Previous review · '+warning(active)[0];
}
function invoicePrompt(invoice) {
  if (invoice.delta==='0') return 'Check the billed services and account scope. Matching totals alone cannot verify individual lines or payment.';
  return 'Ask billing for itemized services, adjustments and rates that explain the USD '+
    money(invoice.delta).replace(/^-/,'')+' difference. Keep tax and budget variance separate.';
}
function renderInvoice(invoice) {
  const panel = by('invoice');
  panel.replaceChildren();
  if (!invoice) return;
  const same = invoice.delta==='0';
  const revision = invoice.revision;
  const story = revision && revisionStory(invoice);
  const heading = node('h2',revision ? 'Check the correction.' : 'Check the invoice.');
  const hero = node('div','');
  hero.className = 'invoiceHero';
  const figures = node('div',''), handoff = node('div','');
  const amount = node('strong','$'+money(invoice.delta).replace(/^-/,''));
  if (amount.textContent.length>12) amount.className = 'exact';
  const hint = node('div','');
  hint.append(node('span',same?'Pretax difference':'Unexplained before tax'),node('span',invoice.check));
  figures.append(hint,amount);
  if (revision) {
    const unchanged = revision.outcome==='unchanged';
    const note = unchanged ? 'Pretax difference unchanged. '+story.detail : story.detail;
    figures.append(node('p',story.title+' '+note));
    // Use a proportion only when the gap shrank on the same side of zero.
    if (revision.outcome==='narrowed' && !revision.directionChanged) {
      const bar = document.createElement('progress');
      const absolute = value=>invoiceUnits(value)<0n?-invoiceUnits(value):invoiceUnits(value);
      bar.max = 10000;
      bar.value = Number(absolute(revision.sizeChange)*10000n/absolute(revision.rows[3].prior));
      bar.setAttribute('aria-label','Share of the previous pretax difference removed');
      const legend = node('div','');
      legend.append(node('span','$'+money(revision.sizeChange).replace(/^-/,'')+' reduction'),
        node('span',amount.textContent+' still open'));
      figures.append(bar,legend);
    }
  } else {
    const check = invoiceCheck(invoice);
    figures.append(node('p',check[0]),node('p',check[1]));
  }
  const flag = node('span',same?'Amounts agree':'Open question');
  flag.className = same?'matched':'question';
  handoff.append(flag,node('h3',same?'Verify the coverage.':'Ask for the missing detail.'),
    node('p',invoicePrompt(invoice)),action('Prepare handoff →',()=>reveal('report')));
  hero.append(figures,handoff);
  panel.append(heading,hero);
  const context = node('div','');
  context.className = 'invoiceContext';
  const basis = node('div',''), record = node('div','');
  basis.append(node('h3',revision?'What changed':'Invoice detail'));
  if (revision && story.totalNote) basis.append(node('p',story.totalNote));
  const comparison = table(revision?['Evidence','Previous','Current','Change']:['Evidence','USD'],'Invoice amounts in USD');
  const comparisonRows = revision ? invoiceRows(invoice) : [
    ['Before tax',money(invoice.before)],['Tax',money(invoice.tax)],['Invoice total',money(invoice.total)],
    ['Pretax difference',money(invoice.delta)]];
  const [before,tax,total,difference] = comparisonRows;
  const recorded = money(invoice.cost);
  for (const [label,...values] of [revision?['Recorded costs',recorded,recorded,'0']:['Recorded costs',recorded],
    before,difference,tax,total]) {
    const row = (comparison.tBodies[0] || comparison.createTBody()).insertRow();
    const th = node('th',label);
    th.scope = 'row';
    row.append(th);
    for (const text of values) row.insertCell().textContent = text;
  }
  basis.append(scrollable(comparison,'Invoice calculation'));
  record.append(node('h3','Review record'));
  const {data} = active;
  if (data.budget) {
    const budget = node('p','');
    budget.id = 'invoiceBudget';
    budget.textContent = 'Budget · '+budgetTitle(data);
    record.append(budget);
  }
  record.append(node('p',invoice.reference));
  if (invoice.repeated) record.append(node('p','Same invoice file checked again.'+
    (revision?' Still comparing with the previous distinct file.':'')));
  if (invoice.withheld) record.append(node('p',invoice.withheld));
  record.append(node('p',same?'Agreement cannot verify payment or authenticity.':invoiceDirection(invoice)));
  record.append(action('Trace source rows →',()=>openSources(null,active.data.bills.at(-1))));
  if (revision) {
    // The compact table shows the current calculation. This disclosure
    // supplies its two check references and signed differences in full.
    const details = node('details','');
    const history = table(['Amount','Previous','Current','Change'],'Compared invoice checks');
    for (const row of comparisonRows) line(history,row);
    details.append(node('summary','Compare invoices'),node('p','Previous '+revision.baseline+' → Current '+invoice.check),
      scrollable(history,'Signed changes in USD'),
      node('p','Pretax difference is invoice before tax minus recorded charges. Formatting alone can change file codes.'));
    basis.append(details);
  }
  context.append(basis,record);
  panel.append(context);
}
function invoiceCheck(invoice) {
  if (!invoice) return [];
  const delta = money(invoice.delta);
  return [delta==='0'?'Pretax amounts agree.':'Pretax difference · USD '+delta,
    'Invoice before tax '+money(invoice.before)+' · Export '+money(invoice.cost)+'.',
    'Tax '+money(invoice.tax)+' · Invoice total '+money(invoice.total)+'.',
    delta==='0'?'Agreement cannot verify payment or authenticity.':
      invoiceDirection(invoice)+' Check the difference with the issuer before approving.'];
}
function invoiceDirection(invoice,prefix='The invoice is ') {
  const delta = money(invoice.delta);
  return prefix+'USD '+delta.replace(/^-/,'')+(delta.startsWith('-')?' lower':' higher')+' before tax.';
}
function coverageNote(analysis) {
  const missing = analysis.drivers.filter(d=>d.before==='Absent'||d.after==='Absent');
  if (!missing.length) return '';
  const names = missing.slice(0,2).map(d=>d.provider+(d.before==='Absent'?' (latest only)':' (prior only)'));
  if (missing.length>names.length) names.push('and '+(missing.length-names.length)+' more');
  return 'Check coverage for '+names.join(', ')+'. A missing entry does not confirm zero spend.';
}
function references({analysis,bills,peak}) {
  const ref = (r,i)=>day(r.date)+' · '+position(bills[i])+' '+r.number;
  if (analysis.match) return analysis.match.provider+' · '+analysis.match.rows.map(ref).join(' / ');
  if (peak) return peak.provider+' · '+ref(peak,bills.length-1);
  return bills.map(b=>period(b)+' · '+b.profile+' · '+b.rows.length+' charges').join(' / ');
}
// Only the accepted result can supply a check. A saved file is evidence, not a history.
function reviewStatus(data,request,holds) {
  const latest = data.bills.at(-1);
  const checks = [data.bills.length===1 ? 'Review status' : 'Review status · '+period(latest)+' only'];
  if (holds.has('invoice')) {
    checks.push(data.invoice ? 'Earlier '+latest.invoiceEligible+' invoice used. Replacement rejected.' :
      'Invoice rejected.');
  }
  if (data.invoice) {
    checks.push('Invoice · '+(money(data.invoice.delta)==='0' ?
      'Pretax amounts agree. This does not verify authenticity or payment.' :
      invoiceDirection(data.invoice,'')));
  } else {
    checks.push('Invoice · '+(latest.invoiceEligible ?
      'Not checked. Attach the matching '+latest.invoiceEligible+' invoice.' :
      'Not supported for this export.'));
  }
  if (holds.has('budget')) checks.push(data.budget ? 'Earlier budget used. Change rejected.' : 'Budget entry rejected.');
  if (!data.budget) {
    const unsupported = latest.currency==='USD' ?
      'Not supported. Daily totals need exact cents and at most 12 digits before the decimal. Do not round.' :
      'Not supported for '+latest.currency+'.';
    checks.push('Budget · '+(data.budgetEligible ? 'Not checked. Enter a budget and cycle end.' : unsupported));
  } else {
    const lines = projection(data,request.budget);
    const title = budgetTitle(data);
    checks.push('Budget · '+title,...lines.filter(line=>line!==title));
  }
  return checks;
}

// A day-level comparison is a separate diagnostic, never an invoice or a budget.
function detailBrief({bills,detail},includeRows) {
  const usage = bills[0], {statement,changes,delta,absolute} = detail;
  const lines = ['yawn.spend · Daily service review · USD',period(usage),
    'Net difference · USD '+money(delta)+' (statement minus usage)',
    'Usage · USD '+money(usage.total)+' · Statement · USD '+money(statement.total),
    changes.length+(changes.length===1?' daily exception':' daily exceptions')+' · USD '+money(absolute)+' absolute movement',
    changes.length ? 'Ask for the service allocation on each listed date.' :
      'Daily amounts agree. Verify coverage against the issuer’s original documents.',
    'No printed total, invoice or payment checked. Absolute movement is neither a loss nor a saving.',
    'Local snapshot · Recheck both sources after any correction.',''];
  for (const r of changes) lines.push(day(r.date)+' · USD '+money(r.difference)+
    ' · Usage row '+r.usage+' · Statement rows '+r.statement);
  const summary = lines.join('\n').trimEnd();
  if (!includeRows) return {summary};
  for (const source of [usage,statement]) {
    lines.push('',source.profile+' · USD');
    for (const r of source.rows) lines.push('Row '+r.number+' · '+r.date+' · '+r.provider+' · '+money(r.amount));
  }
  return {summary,full:lines.join('\n')+'\n'};
}
function renderDetail(detail) {
  const panel = by('invoice');
  panel.hidden = false;
  const {changes,delta,absolute} = detail;
  const split = node('div',''), figures = node('div',''), next = node('div','');
  split.className = 'invoiceHero';
  const eyebrow = node('div','');
  eyebrow.append(node('span','Net difference · USD'));
  const amount = node('strong',money(delta));
  if (money(delta).length>13) amount.className = 'exact';
  figures.append(eyebrow,amount,node('p','Statement '+money(detail.statement.total)+
    ' less metered usage '+money(active.data.bills[0].total)+'.'),
    node('p','Absolute movement · USD '+money(absolute)+'. This measures differences in both directions.'));
  const count = changes.length;
  const flag = node('span',count+(count===1?' daily exception':' daily exceptions'));
  flag.className = count?'question':'matched';
  next.append(flag,node('h3',count?'Check the allocation.':'Daily totals agree.'),
    node('p',count?'Ask for the detail behind each date. No printed invoice total or settlement has been checked.':
      'Confirm coverage and the original invoice independently. Matching daily totals cannot verify payment.'),
    action('Prepare handoff →',()=>reveal('report')));
  split.append(figures,next);
  panel.append(node('h2',!count?'Review the daily totals.':delta==='0'?'Equal totals hide daily differences.':'Investigate the difference.'),split);
  if (!count) return;
  const grid = table(['Date','Usage row','Statement rows','Difference · USD'],'Daily exceptions');
  for (const r of changes) {
    const ref = (bill,numbers)=>{
      const links = node('span','');
      for (const number of String(numbers).split(', ')) {
        const record = bill.rows.find(row=>String(row.number)===number);
        const link = action(number+' ↗',()=>openSources(null,record));
        link.setAttribute('aria-label',bill.profile+', row '+number+', '+day(r.date));
        links.append(link);
      }
      return links;
    };
    line(grid,[day(r.date),ref(active.data.bills[0],r.usage),ref(detail.statement,r.statement),money(r.difference)]);
  }
  const view = scrollable(grid,'Daily exceptions by source row');
  view.classList.add('offsets');
  panel.append(view);
}

function brief(review, includeRows=true) {
  if (review.data.detail) return detailBrief(review.data,includeRows);
  const {data,request} = review;
  const {analysis:a,bills} = data;
  const lines = ['yawn.spend · Financial review · '+bills[0].currency,''];
  if (request.example) lines.unshift('Fictional example · Aster Studio');
  lines.push('Recorded charges · '+bills.at(-1).profile);
  for (const bill of bills) lines.push(period(bill)+' · '+money(bill.total)+' · '+control(bill));
  const copy = story(a,bills[0].currency,data.offset,data.peak);
  if (bills.length===2) lines.push('Change · '+money(a.change));
  for (const bill of bills) {
    if (bill.scopeInfo) lines.push('Coverage · '+period(bill)+' · '+bill.scopeInfo);
    if (scopeNote(bill)) lines.push('Check scope · '+period(bill)+' · '+scopeNote(bill));
  }
  lines.push('',...reviewStatus(data,request,review.rejected));
  if (data.invoice) {
    const inv = data.invoice;
    if (inv.repeated) lines.push('Same invoice file checked again.'+(inv.revision?' Comparison retained from the previous distinct file.':''));
    if (inv.withheld) lines.push(inv.withheld);
    if (inv.revision) {
      const story = revisionStory(inv);
      const context = inv.revision.directionChanged ? story.detail :
        inv.revision.outcome==='unchanged' ? 'Pretax difference unchanged.' : '';
      lines.push('',[story.title,context,story.totalNote].filter(Boolean).join(' '));
      if (review.rejected.has('invoice')) lines.push('Correct and resubmit the rejected invoice. The comparison still uses '+inv.check+'.');
    }
    lines.push('','Invoice before tax · USD '+money(data.invoice.before)+' · Tax '+money(data.invoice.tax)+
      ' · Total '+money(data.invoice.total));
    if (money(data.invoice.delta)!=='0') lines.push('Check the pretax difference with the issuer before approving.');
    lines.push('Next action · '+invoicePrompt(inv));
    lines.push(inv.reference);
    if (inv.revision) lines.push('Compared with '+inv.revision.baseline+' in this review.');
    lines.push('Compare only within this review. Higher check numbers are later. Formatting alone can change the file code.');
  }
  if (bills.length===2 || !data.invoice) lines.push('',copy.finding,copy.next);
  lines.push('Reported charges alone cannot establish cause, payment or savings.');
  lines.push('Local snapshot · Confirm the latest source before relying on this copy. No payment approval.');
  if (bills.length===2) lines.push((request.example?'Same fictional account.':'Scope matched by the reviewer.')+' Absent means no entry, not confirmed zero.');
  if (coverageNote(a)) lines.push(coverageNote(a));
  lines.push('','Evidence · '+references(data));
  const summary = lines.join('\n');
  if (!includeRows) return {summary};
  if (data.invoice?.revision) {
    const inv = data.invoice;
    lines.push('','Invoice comparison · USD','Previous '+inv.revision.baseline+' → Current '+inv.check,
      'Amount · Previous → Current · Signed change');
    for (const [name,from,to,change] of invoiceRows(inv)) lines.push(name+' · '+from+' → '+to+' · '+change);
    lines.push('Pretax difference = invoice before tax minus recorded charges.');
  }
  lines.push('','Provider evidence');
  for (const d of a.drivers) {
    lines.push('Provider · '+d.provider+' · '+(bills.length===2?money(d.before)+' → ':'')+money(d.after)+(d.change?' ('+movement(d)+')':''));
  }
  for (const bill of bills) {
    lines.push('',period(bill)+' · '+bill.profile+' · '+bill.format+' · '+bill.currency);
    for (const r of bill.rows) lines.push(position(bill)+' '+r.number+' · '+r.date+' · '+r.provider+' · '+money(r.amount)+(r.source?' · '+r.source:''));
  }
  return {summary, full:lines.join('\n')+'\n'};
}
function showSummary() {
  const lines = brief(active,false).summary.split('\n');
  const content = lines.map(line=>{
    const label = /^(Review status|Invoice ·|Budget ·|Earlier )/.test(line);
    return label ? node('strong',line) : line;
  });
  by('summary').replaceChildren(...content.flatMap((line,i)=>i ? ['\n',line] : [line]));
}
function showReview() {
  const {data,request:input} = active;
  const {bills,analysis:a} = data;
  const latest = bills.at(-1), currency = latest.currency;
  const example = Boolean(input.example);
  by('period').textContent = (example?'Fictional · Aster Studio':latest.profile)+' · '+period(latest);
  by('useOwn').hidden = !example;
  by('resumed').hidden = !active.reopened;
  by('resumed').textContent = 'Reopened from the original exports. '+(
    !data.invoice && latest.invoiceEligible && !data.budget && data.budgetEligible ? 'Recheck your invoice and budget separately.' :
    !data.invoice && latest.invoiceEligible ? 'Attach an invoice to check it.' :
    !data.budget && data.budgetEligible ? 'Enter a budget to check it.' : '');
  by('savedNote').replaceChildren();
  previousNotice();
  validation(active);
  const budgetFirst = active.intent==='budget' && data.budgetEligible && !data.budget;
  const invoiceFirst = latest.invoiceEligible && !budgetFirst && !data.invoice;
  by('checkInvoice').classList.toggle('primary',Boolean(invoiceFirst));
  by('setLimit').classList.toggle('primary',budgetFirst);
  by('another').classList.toggle('primary',bills.length===1 && !invoiceFirst && !budgetFirst && !data.invoice);
  by('prepare').classList.toggle('primary',!example && bills.length===2);
  for (const id of ['another','keep']) by(id).hidden = example || Boolean(latest.large);
  by('replace').hidden = example;
  by('print').textContent = latest.large ? 'Print summary' : 'Print full review';
  by('total').textContent = currency+' '+money(latest.total);
  by('total').setAttribute('aria-label',by('total').textContent);
  by('total').classList.toggle('long',by('total').textContent.length>12);
  const amount = money(latest.total);
  by('total').classList.toggle('precise',amount.length>15);
  // Break between units and the fractional part before splitting any digits.
  if (amount.length>15 && amount.includes('.')) {
    const [units,fraction] = amount.split('.');
    by('total').replaceChildren(currency+' '+units,document.createElement('wbr'),node('span','.'+fraction));
  }
  by('label').textContent = example?'Fictional spend':bills.length===1?'Recorded spend':'Latest spend';
  by('change').textContent = bills.length===2 ? money(a.change)+' vs '+money(bills[0].total)+' · '+period(bills[0]) : control(latest);
  const copy = story(a,currency,data.offset,data.peak);
  by('finding').textContent = copy.finding;
  by('next').textContent = copy.next;
  by('next').hidden = Boolean(data.invoice || data.budget);
  by('limitNote').hidden = bills.length===1;
  by('limitNote').textContent = coverageNote(a) || 'The bill shows the change. Check usage logs to confirm why.';
  by('another').textContent = bills.length===2 ? 'Compare next period →' :
    data.invoice ? 'Compare another period →' : 'Compare another bill →';
  by('checkInvoice').hidden = !latest.invoiceEligible;
  by('checkInvoice').textContent = (data.invoice?'Check revised ':'Check ')+latest.invoiceEligible+' invoice';
  by('invoice').hidden = !data.invoice;
  renderInvoice(data.invoice);
  if (data.detail) renderDetail(data.detail);
  by('trace').hidden = Boolean(data.detail);
  if (data.detail) {
    for (const id of ['another','keep','replace']) by(id).hidden = true;
    by('finding').textContent = 'Scope confirmed by reviewer';
    by('next').textContent = 'For a new check, clear the review and choose both originals again.';
  }
  by('setLimit').hidden = !data.budgetEligible;
  by('budgetForm').hidden = true;
  showBudget(data,input);
  by('charges').hidden = Boolean(data.detail);
  if (data.detail) by('charges').querySelector('div').replaceChildren();
  else providers(data);
  // Build large evidence tables on demand. Never retain the preceding bill.
  by('proof').querySelector('div').replaceChildren();
  showSummary();
  for (const section of by('accepted').querySelectorAll('details')) section.open = false;
}

function budgetTitle(data) {
  if (expired(data)) return expiryTitle;
  if (data.budget.status==='closed' && data.budget.excess_exact!=='0') {
    return data.budget.excess+' over budget at close.';
  }
  if (!data.decision?.title) return data.budget.headline;
  return data.budget.exhausted ? 'Budget exhausted.' : data.decision.title;
}
// Keep recorded exceptions and model estimates separate, even on return from a sleeping tab.
function decisions(data) {
  const list = by('exceptions');
  list.replaceChildren();
  if (data.invoice) {
    const text = money(data.invoice.delta)==='0' ? 'Pretax amounts agree.' : invoiceDirection(data.invoice);
    list.append(action(text,()=>focusOn(by('invoice'))));
  }
  if (data.budget) {
    list.append(action(budgetTitle(data),()=>focusOn(by('budgetForm').hidden ?
      by('projection') : by('budgetForm').querySelector('h2'))));
  }
  list.hidden = !list.childElementCount;
}
function showBudget(data,input) {
  decisions(data);
  by('budget').hidden = !data.budget;
  by('projection').hidden = !data.budget;
  by('projection').replaceChildren();
  if (data.budget) {
    const lines = projection(data,input.budget);
    const title = budgetTitle(data);
    const main = node('div',''), detail = node('div','');
    main.append(node('h2',title));
    main.append(node('p','Snapshot only · No alerts or automatic stop'));
    const live = !expired(data) && data.decision?.title;
    for (const text of lines) {
      if (text===title) continue;
      const context = live && (text===data.decision.why || text.startsWith('Recent daily average') ||
        text.startsWith('USD budget') || text.startsWith('Recorded ') || text.startsWith('Scenario range'));
      (context ? detail : main).append(node('p',text));
    }
    const tools = node('div','');
    tools.className = 'actions';
    tools.append(action('Edit budget',editBudget),action('Remove budget',removeBudget));
    main.append(tools);
    by('projection').append(main);
    if (detail.childElementCount) {
      detail.prepend(node('h3','Forecast basis'));
      by('projection').append(detail);
    }
  }
}

// A static snapshot can become stale while the laptop sleeps. Never export
// yesterday's advice as today's. The original accepted charges remain usable.
function checkDate() {
  if (active && !by('budgetForm').hidden) budgetGuidance(active.data.bills.at(-1));
  if (active && expired(active.data)) {
    if (by('invoiceBudget')) by('invoiceBudget').textContent = 'Budget · '+expiryTitle;
    if (by('budgetForm').hidden) showBudget(active.data,active.request);
    else decisions(active.data);
    showSummary();
  }
  if (by('scenario').dataset.checked && by('scenario').dataset.checked!==utcToday()) {
    by('scenario').replaceChildren(node('p','A new UTC day has started. Update the log and estimate again.'));
    by('capacityForm').hidden = false;
    delete by('scenario').dataset.checked;
  }
}
window.addEventListener('focus',checkDate);
document.addEventListener('visibilitychange',checkDate);
setInterval(checkDate,30000);
