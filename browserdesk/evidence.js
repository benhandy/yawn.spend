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
  const anchor = el.id==='total' || el.closest('#scope') ? by('review') : el;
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
  const {bills,analysis} = active.data;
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
    const title = shown+' · '+period(bill);
    const heading = node('h2',title);
    heading.tabIndex = -1;
    const go = ()=>{
      const ledger = heading.nextElementSibling.nextElementSibling;
      if (ledger?.classList.contains('ledger')) ledger.scrollTop = 0;
      focusOn(heading);
    };
    if (bills.length===2) jumps.append(action(last?'Latest rows':'Prior rows',go));
    const detail = (selected ? rows.length+' of '+bill.rows.length+' charges shown. Full export · '+whole :
      bill.rows.length+' charges')+' · '+bill.profile+' · '+bill.format+(bill.compressed?' .gz':'')+'. '+control(bill)+'.';
    container.append(heading,node('p',detail+(rows.length>10?' Scroll the table for more rows.':'')));
    if (!rows.length) {
      container.append(node('p','Absent from this file. Activity is unknown.'));
      continue;
    }
    const grid = table([position(bill),'Date','Provider',bill.currency],title);
    for (const row of rows) {
      // Keep full ISO dates when a reviewer copies individual source rows.
      const date = node('time',row.date);
      date.dateTime = row.date;
      date.setAttribute('aria-label',day(row.date));
      line(grid,[String(row.number),date,row.provider,money(row.amount)]);
    }
    const view = scrollable(grid,'Source charges · '+period(bill));
    container.append(view);
    view.onfocus = ()=>focusLedger(heading,view);
    if (reference===bill) target = {heading};
    const index = rows.indexOf(reference);
    if (index!==-1) target = {heading,grid,row:grid.rows[index+1]};
  }
  jumps.append(action('Back to summary',()=>focusOn(by('total'))));
  container.append(node('p','Arithmetic cannot establish authenticity, payment or complete coverage. Dates and providers are as reported.'),
    action('Back to summary',()=>focusOn(by('total'))));
  return target;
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
function renderInvoice(invoice) {
  const panel = by('invoice');
  panel.replaceChildren();
  if (!invoice) return;
  if (invoice.repeated) panel.append(node('p','Same invoice file checked again.'+
    (invoice.revision?' Still comparing with the previous distinct file.':'')));
  if (invoice.withheld) panel.append(node('p',invoice.withheld));
  if (!invoice.revision) {
    panel.append(...invoiceCheck(invoice).map((x,i)=>node(i?'p':'h2',x)));
    const reference = node('p',invoice.reference);
    reference.className = 'quiet';
    panel.append(reference);
    return;
  }
  const story = revisionStory(invoice);
  const unchanged = invoice.revision.outcome==='unchanged';
  const note = unchanged ? 'Pretax difference unchanged. '+story.detail : story.detail;
  panel.append(node('h2',story.title),node('p',[note,story.totalNote].filter(Boolean).join(' ')),node('p',story.action));
  const reference = node('p',invoice.reference);
  reference.className = 'quiet';
  panel.append(reference);
  const details = node('details','');
  const table = node('table','');
  table.createCaption().textContent = 'USD · Recorded charges '+money(invoice.cost);
  const header = table.createTHead().insertRow();
  for (const title of ['Amount','Previous','Current','Change']) {
    const th = node('th',title);
    th.scope = 'col';
    header.append(th);
  }
  const body = table.createTBody();
  for (const [label,...values] of invoiceRows(invoice)) {
    const row = body.insertRow();
    const th = node('th',label);
    th.scope = 'row';
    row.append(th);
    for (const text of values) row.insertCell().textContent = text;
  }
  const source = node('p','Previous '+invoice.revision.baseline+'   →   Current '+invoice.check);
  const help = node('p','Pretax difference is the invoice minus recorded charges. File codes can change with formatting alone.');
  source.className = help.className = 'quiet';
  details.append(node('summary','Compare invoices'),source,table,help);
  panel.append(details);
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

function brief(review, includeRows=true) {
  const {data,request} = review;
  const {analysis:a,bills} = data;
  const lines = ['yawn.spend · Financial review · '+bills[0].currency,''];
  if (request.example) lines.unshift('Fictional example · Aster Studio');
  lines.push('Recorded charges · '+bills.at(-1).profile);
  for (const bill of bills) lines.push(period(bill)+' · '+money(bill.total)+' · '+control(bill));
  const copy = story(a,bills[0].currency,data.offset,data.peak);
  if (bills.length===2) lines.push('Change · '+money(a.change));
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
    lines.push(inv.reference);
    if (inv.revision) lines.push('Compared with '+inv.revision.baseline+' in this review.');
    lines.push('Compare only within this review. Higher check numbers are later. Formatting alone can change the file code.');
  }
  if (bills.length===2 || !data.invoice) lines.push('',copy.finding,copy.next);
  lines.push('Reported charges alone cannot establish cause, payment or savings.');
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
    for (const r of bill.rows) lines.push(position(bill)+' '+r.number+' · '+r.date+' · '+r.provider+' · '+money(r.amount));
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
  by('another').classList.toggle('primary',bills.length===1);
  by('prepare').classList.toggle('primary',!example && bills.length===2);
  for (const id of ['another','keep','replace']) by(id).hidden = example;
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
  by('setLimit').hidden = !data.budgetEligible;
  by('budgetForm').hidden = true;
  showBudget(data,input);
  providers(data);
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
