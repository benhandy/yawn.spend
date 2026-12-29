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
  el.scrollIntoView({block:'start'});
}
function reveal(id) {
  const group = by(id);
  group.open = true;
  focusOn(group.querySelector('summary'));
}
function money(value) {
  if (value === 'Absent') return 'Absent';
  const [units, fraction] = value.split('.');
  const decimals = fraction && !/^0+$/.test(fraction) ? '.'+fraction : '';
  return units.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + decimals;
}
const period = bill => bill.start === bill.end ? bill.end : bill.start+' – '+bill.end;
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
function line(table, values) {
  const row = table.insertRow();
  for (const value of values) row.insertCell().append(value);
}
function sources(filter) {
  const container = by('proof').querySelector('div');
  container.replaceChildren();
  if (filter) container.append(action('Show all providers', () => { sources(); reveal('proof'); }));
  for (const bill of active.data.bills) {
    const rows = bill.rows.filter(r => !filter || r.provider === filter);
    const title = bill.currency+' '+money(bill.total)+' · '+period(bill);
    container.append(node('h3',title),node('p',bill.profile+' · '+bill.format+(bill.compressed?' .gz':'')+
      ' · '+bill.rows.length+' charges. '+control(bill)+'.'));
    if (!rows.length) {
      container.append(node('p','Absent from this file. Activity is unknown.'));
      continue;
    }
    const grid = table([position(bill),'Date','Provider',bill.currency],title);
    for (const row of rows) line(grid,[String(row.number),row.date,row.provider,money(row.amount)]);
    container.append(grid);
  }
  container.append(node('p','Arithmetic cannot establish authenticity, payment or complete coverage. Dates and providers are as reported.'));
}
function providers({analysis,bills}) {
  const container = by('charges').querySelector('div');
  const pair = bills.length===2;
  const grid = table(pair ? ['Provider','Prior','Latest','Change'] : ['Provider','Spend'],'Recorded charges');
  for (const d of analysis.drivers) {
    const link = action(d.provider,()=>{sources(d.provider);reveal('proof');});
    line(grid,pair ? [link,money(d.before),money(d.after),money(d.change)] : [link,money(d.after)]);
  }
  container.replaceChildren(node('p',bills[0].currency+' · Choose a provider to inspect its records.'),grid);
  if (analysis.drivers.some(d=>d.before==='Absent'||d.after==='Absent')) {
    container.append(node('p','Absent means no matching entry in that file. It does not confirm zero activity.'));
  }
  if (analysis.match) {
    const m = analysis.match;
    const refs = m.rows.map((r,i)=>r.date+' · '+position(bills[i])+' '+r.number+' · '+money(r.amount));
    container.append(node('h3',m.provider+' · '+money(m.change)),...refs.map(text=>node('p',text)));
  }
}
function projection({budget:b,decision:d,asOf},request) {
  if (!b) return [];
  const lines = ['USD budget '+money(request.limit)+' through '+request.end+' · checked '+asOf+' UTC',
    'Recorded '+b.used+' through '+b.through+' · Balance '+b.remaining];
  if (d?.title) {
    lines.push(d.summary,d.label+' estimate '+b.outlook+(d.distinct?' · Recent pace '+b.projected:'')+'.');
    if (b.outlook_risk && b.outlook_crossing) lines.push(d.label+' may exceed budget on '+b.outlook_crossing+'.');
    if (b.projected_risk && b.crossing && d.distinct) lines.push('Recent pace may exceed budget on '+b.crossing+'.');
    lines.push(d.why);
    if (b.lower && b.upper) lines.push('Scenario range '+b.lower+' – '+b.upper+'. These are estimates, not guaranteed bounds.');
  } else {
    lines.push(b.headline,b.detail);
  }
  lines.push(b.action);
  return lines.filter(Boolean);
}
function invoiceCheck(invoice) {
  if (!invoice) return [];
  const delta = money(invoice.delta);
  return [delta==='0'?'Pretax amounts agree.':'Pretax difference · USD '+delta,
    'Invoice before tax '+money(invoice.before)+' · Export '+money(invoice.cost)+'.',
    'Tax '+money(invoice.tax)+' · Invoice total '+money(invoice.total)+'.',
    delta==='0'?'Agreement cannot verify payment or authenticity.':'Invoice less export. Check the difference with the issuer before approving.'];
}
function brief({data,request}) {
  const {analysis:a,bills} = data;
  const lines = ['yawn.spend · Financial review · '+bills[0].currency,''];
  for (const bill of bills) lines.push(period(bill)+' · '+money(bill.total)+' · '+control(bill));
  lines.push('',a.finding,a.next_step,'Reported charges alone cannot establish cause, payment or savings.');
  if (bills.length===2) lines.push('Scope matched by the reviewer. Absent means no entry, not confirmed zero.');
  if (data.invoice) lines.push('','Invoice check · USD',...invoiceCheck(data.invoice));
  if (data.budget) lines.push('','Budget review · estimates are separate from charges',...projection(data,request.budget));
  const summary = lines.join('\n');
  lines.push('','Provider evidence');
  for (const d of a.drivers) {
    lines.push('Provider · '+d.provider+' · '+(bills.length===2?money(d.before)+' → ':'')+money(d.after)+(d.change?' ('+money(d.change)+')':''));
  }
  for (const bill of bills) {
    lines.push('',period(bill)+' · '+bill.profile+' · '+bill.format+' · '+bill.currency);
    for (const r of bill.rows) lines.push(position(bill)+' '+r.number+' · '+r.date+' · '+r.provider+' · '+money(r.amount));
  }
  return {summary, full:lines.join('\n')+'\n'};
}
function showReview() {
  const {data,request:input} = active;
  const {bills,analysis:a} = data;
  const latest = bills.at(-1), currency = latest.currency;
  by('period').textContent = latest.profile+' · '+period(latest);
  by('total').textContent = currency+' '+money(latest.total);
  by('total').classList.toggle('long',by('total').textContent.length>12);
  by('label').textContent = bills.length===1?'Recorded spend':'Latest spend';
  by('change').textContent = bills.length===2 ? money(a.change)+' vs '+period(bills[0]) : control(latest);
  by('finding').textContent = a.finding;
  by('next').textContent = a.next_step;
  by('another').textContent = bills.length===1?'Compare another bill →':'Compare next period →';
  by('checkInvoice').hidden = !latest.invoiceEligible;
  by('checkInvoice').textContent = 'Check '+latest.invoiceEligible+' invoice';
  by('invoice').hidden = !data.invoice;
  by('invoice').replaceChildren(...invoiceCheck(data.invoice).map((x,i)=>node(i?'p':'h2',x)));
  by('setLimit').hidden = currency!=='USD';
  by('budget').hidden = !data.budget;
  by('projection').hidden = !data.budget;
  by('budgetForm').hidden = true;
  by('projection').replaceChildren();
  if (data.budget) {
    const lines = projection(data,input.budget);
    const title = data.decision?.title || data.budget.headline;
    by('projection').append(node('h2',title), ...lines.filter(x=>x!==title).map(x=>node('p',x)),
      action('Edit budget',editBudget),action('Remove budget',removeBudget));
  }
  providers(data);
  sources();
  by('summary').textContent = brief(active).summary;
  for (const section of by('accepted').querySelectorAll('details')) section.open = false;
}
