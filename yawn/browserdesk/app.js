// Hold new inputs separately until both revision and comparison checks succeed.
let active = null, pending = null, task = 'open', retry = null;
class InputError extends Error {}
const links = new Set();
// Track attempts separately from the accepted financial facts and transient error banner.
let confirmation = null;
const tasks = {
  open:['Drop daily exports here',by('fileHint').textContent],
  gap:['Find daily differences','Choose two 12-column CSVs together, one usage file and one statement for the same dates. See the file guide for headings. Up to 500 rows and 200 KB per file.'],
  compare:['Compare two exports','Choose two equal-length periods in one currency. Keep every day. For unequal calendar months use the team monthly review.'],
  invoice:['Start with reported costs','Choose one full month of legacy AWS CUR or Azure MCA actual costs. You’ll add the issuer’s invoice JSON after previewing the export.'],
  budget:['Preview your spending','Choose one USD export with every day from the cycle start. After checking the dates, enter your limit and cycle end.']
};
let intent = 'open';
function chooseTask(name) {
  intent = name;
  for (const option of by('intent').querySelectorAll('button')) {
    option.setAttribute('aria-pressed',String(option.dataset.intent===name));
  }
  [by('dropTitle').textContent,by('fileHint').textContent] = tasks[name];
}
for (const option of by('intent').querySelectorAll('button')) {
  option.onclick = ()=>chooseTask(option.dataset.intent);
}

function dismissProblem() {
  by('problem').hidden = true;
  by('problem').querySelector('p').textContent = '';
}
function busy(text) {
  dismissProblem();
  if (text) {
    cancelExport();
    by('clear').hidden = false;
  }
  by('skip').disabled = Boolean(text);
  by('status').firstElementChild.textContent = text;
  by('work').inert = Boolean(text);
  by('plan').disabled = by('back').disabled = Boolean(text);
  by('stop').hidden = !text;
  if (text) focusOn(by('status'));
}
function problem(message) {
  if (active && ['open','compare','saved','invoice','budget'].includes(task)) {
    if (task==='invoice' && message==='Taxes detail differs from its control. Check the issuer’s breakdown.') {
      message = 'The tax lines don’t add up to the invoice tax total. Check the breakdown and try the invoice again.';
    }
    active.rejected.add(task==='saved'?'open':task);
    showSummary();
    previousNotice();
  }
  busy('');
  by('problem').hidden = false;
  by('problem').firstElementChild.textContent = active ? 'Your existing review is unchanged.' : 'Check this before continuing.';
  if (message==='Choose two periods with the same number of calendar days.') {
    message += ' Review different-length months separately or request comparable periods. Never trim or pad the records.';
  }
  by('problem').querySelector('p').textContent = message;
  by('recover').textContent = task==='example' ? 'Back to example' : retry ? 'Try another file' : 'Review inputs';
  focusOn(by('problem'));
}
function screen(id) {
  for (const page of ['start','review','planner']) by(page).hidden = page!==id;
  by('skip').hidden = id!=='start';
  by('back').hidden = id!=='planner';
  by('plan').hidden = id==='planner' || Boolean(pending);
  if (id!=='start') by('clear').hidden = false;
  if (!pending) {
    by('scopeBills').replaceChildren();
    by('scopeSources').replaceChildren();
    by('scopeNote').replaceChildren();
    by('period').replaceChildren();
    by('budgetForm').reset();
    by('budgetForm').elements.end.removeAttribute('min');
    by('latest').replaceChildren();
  }
  by('scope').hidden = !pending;
  by('accepted').hidden = Boolean(pending);
  by('replace').hidden = Boolean(pending);
  dismissProblem();
}
function returnToReview() {
  pending = null;
  screen(active?'review':'start');
  if (active) showReview();
  else if (by('scenario').hidden && !by('capacityForm').querySelector('input:checked') &&
           !Array.from(by('capacityForm').querySelectorAll('input:not([type=checkbox])')).some(field=>field.value)) {
    by('clear').hidden = true;
  }
  focusOn(active ? by('total') : by('start').querySelector('h1'));
}
function download(text,name,type='text/plain') {
  const url = URL.createObjectURL(new Blob([text], {type:type+';charset=utf-8'}));
  links.add(url);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(()=>{ URL.revokeObjectURL(url); links.delete(url); },10000);
}
const acceptedFiles = by('files').accept;
function select(mode) {
  task = mode;
  const input = by('files');
  input.value = '';
  input.multiple = mode==='open';
  input.accept = mode==='invoice'?'.json':mode==='saved'?'.yawn':acceptedFiles;
  input.click();
}
async function read(file,singleNative=false) {
  const format = file.name.toLowerCase().match(/\.(csv\.gz|tsv\.gz|json\.gz|csv|tsv|json|xlsx)$/)?.[1];
  if (!format) throw new InputError('Check the supported formats below and choose an original export.');
  const expanded = singleNative && format==='csv';
  if (!file.size) throw new InputError('Choose a nonempty export.');
  if (file.size>(expanded?4000000:1000000)) {
    throw new InputError(expanded ?
      'This CSV is over 4 MB. Keep it intact. Use a larger review tool for the complete delivery.' :
      'Choose a file up to 1 MB. Larger structured costs need one uncompressed CSV opened separately.');
  }
  // Omit the filename, MIME hint, timestamps and filesystem details.
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = '';
  for (let i=0;i<bytes.length;i+=8192) binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return {format,data:btoa(binary)};
}
async function reopen(file) {
  if (file.size && file.size<=2750000) {
    const bytes = await file.arrayBuffer();
    try { return {op:'reopen',saved:new TextDecoder('utf-8',{fatal:true}).decode(bytes)}; } catch {}
  }
  throw new InputError('This saved file could not be opened. Choose the original billing exports.');
}
// The equality tag never leaves this review. Public labels are independent
// random draws, so the report cannot be used to test guesses about a file.
function referencePart() {
  const alphabet = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';
  return Array.from(crypto.getRandomValues(new Uint8Array(4)),n=>alphabet[n & 31]).join('');
}
async function prepareReference(book,invoice) {
  const key = book?.key ?? await crypto.subtle.generateKey(
    {name:'HMAC',hash:'SHA-256',length:256},false,['sign']);
  const tag = await crypto.subtle.sign('HMAC',key,decodeBytes(invoice.data));
  const id = new Uint8Array(tag).join('.');
  // The request generation check and all financial holds precede this commit.
  // Keep neither rejected files nor former invoice bytes in the index.
  return ()=>{
    const index = book ?? {key,review:referencePart()+'-'+referencePart(),files:new Map(),checks:0};
    let code = index.files.get(id);
    if (!code) {
      if (index.files.size>=1024) throw new Error();
      const used = new Set(index.files.values());
      for (let i=0;i<8 && !code;i++) {
        const candidate = referencePart();
        if (!used.has(candidate)) code = candidate;
      }
      if (!code) throw new Error();
      index.files.set(id,code);
    }
    index.checks++;
    return {index,check:'Check '+index.checks+' · File '+code,
      label:'Review '+index.review+' · Invoice file '+code+' · Check '+index.checks};
  };
}
function importFiles(selected,mode) {
  retry = mode;
  let issue;
  const unavailable = 'Could not assign a private invoice reference. Open the billing export in a fresh tab in a current browser and try again.';
  request(async()=>{
    if (mode==='invoice') {
      if (selected.length!==1 || selected[0].size>200000) throw new InputError('Choose a single invoice JSON up to 200 KB.');
      const review = active;
      const invoice = await read(selected[0]);
      try { issue = await prepareReference(review.index,invoice); }
      catch { throw new InputError(unavailable); }
      return {...review.request,invoice};
    }
    if (!selected.length || selected.length>(mode==='open'?2:1)) throw new InputError('Choose one file per period, up to two periods.');
    if (selected.length===1 && /\.yawn$/i.test(selected[0].name)) {
      if (mode==='compare') throw new InputError('Choose the new billing export, not a saved review.');
      return reopen(selected[0]);
    }
    if (mode==='saved') throw new InputError('Choose a .yawn file, or use Choose files for original exports.');
    if (mode==='open' && !active && intent==='compare' && selected.length!==2) {
      throw new InputError('Select both exports together, one complete file per period.');
    }
    if (mode==='open' && !active && ['invoice','budget'].includes(intent) && selected.length!==1) {
      throw new InputError('Start with a single cost export. Add the invoice or budget after reviewing it.');
    }
    const dailyPair = mode==='open' && !active && intent==='gap';
    const singleNative = mode==='open' && !dailyPair && selected.length===1;
    const files = await Promise.all(selected.map(file=>read(file,singleNative)));
    if (mode==='compare') files.unshift(active.request.files[active.data.order.at(-1)]);
    return {op:'review',files,dailyPair,singleNative};
  }, (data,input)=>{
    // The picker accepts either order for the initial pair. On return, the
    // selected file must advance the latest period. Inspect checked chronology,
    // never filenames, and keep the prior accepted pair until confirmation.
    if (mode==='compare' && active.data.bills.length===2 && data.order.at(-1)!==1) {
      return problem('Choose a period after '+day(active.data.bills.at(-1).end)+
        '. To review earlier dates, use Replace files.');
    }
    if (mode==='invoice') {
      if (!data.invoice) return problem(unavailable);
      // Each attachment was matched by the worker to the same original source.
      // Never infer compatibility from matching totals, filenames or file codes.
      const prior = active.data.invoice;
      if (prior) {
        const sameSource = active.request.files===input.files;
        const repeat = active.request.invoice.data===input.invoice.data;
        try {
          const issuerBound = data.bills.at(-1).invoiceIssuerBound;
          data.invoice.revision = sameSource && issuerBound &&
            (repeat ? prior.revision : compareInvoices(prior,data.invoice));
          data.invoice.repeated = sameSource && repeat;
          if (!issuerBound) {
            data.invoice.withheld = 'No comparison. The export does not identify the invoice issuer. Request an export with the invoicing entity.';
          } else if (!sameSource || (repeat ? prior.withheld : !data.invoice.revision)) {
            data.invoice.withheld = 'Invoice checked separately. No safe comparison available.';
          }
        } catch {
          return problem('Could not compare these amounts safely. Check the original invoice.');
        }
      }
      let reference;
      try { reference = issue(); }
      catch { return problem(unavailable); }
      data.invoice.reference = reference.label;
      data.invoice.check = reference.check;
      return accept(data,input,reference.index);
    }
    accept(data,input);
  });
}
function accept(data,input,index) {
  if (data.restored) {
    task = 'saved';
    input = {op:'review',files:data.restored};
    delete data.restored;
  }
  const preview = task==='open' && !active && !input.sameScope &&
    ['budget','invoice'].includes(intent) && data.bills.length===1;
  if (data.needsScope || preview) {
    pending = input;
    screen('review');
    by('period').textContent = 'Check coverage · '+data.bills[0].profile;
    const sources = data.detail ? [...data.bills,data.detail.statement] : data.bills;
    by('scope').querySelector('h1').textContent = preview ? 'Check the export.' :
      data.detail ? 'Do the records cover the same service?' : 'Do these cover the same accounts?';
    by('scope').classList.toggle('daily',Boolean(data.detail));
    by('scope').classList.toggle('single',preview);
    by('confirmScope').textContent = preview ? 'Check the period, account and services against the original. No evidence is saved.' :
      data.detail ? 'Check that the usage and statement came from independent sources. This compares detail only. No printed invoice total is verified.' :
      'Confirm the same accounts, services and charge types. Matching dates or totals alone cannot verify coverage.';
    by('confirm').textContent = preview ? 'Review these charges →' : data.detail ? 'Compare daily amounts →' : 'Yes, compare bills →';
    by('reject').textContent = preview ? 'Choose another source' : 'Cancel comparison';
    by('scopeBills').replaceChildren(...sources.map(b=>node('p',period(b)+' · '+b.currency+' '+money(b.total))));
    by('scopeSources').replaceChildren(...sources.map(evidenceCard));
    const count = new Set(data.bills[0].rows.map(row=>row.date)).size;
    const advance = task==='compare' && active.data.bills.length===2;
    by('scopeNote').textContent = count+(count===1?' day':' days')+' in each file. '+
      (advance?'This moves the comparison forward. Cancel to keep the current pair.':
       task==='saved'?'Reopened from source files. Confirm coverage again.':'');
    if (preview) by('scopeNote').textContent = intent==='invoice' ?
      (data.bills[0].invoiceEligible ? 'Next, attach the matching invoice JSON.' : 'This file supports a charge review only. Choose an eligible AWS or Azure CSV to check a monthly invoice.') :
      data.budgetEligible ? 'Next, confirm your limit and cycle end.' : 'A budget needs each daily total in exact USD cents. Keep original values unchanged.';
    focusOn(by('scope').querySelector('h1'));
    return;
  }
  if (data.budgetError && task==='budget') return problem(data.budgetError);
  const recheck = ['budget','removeBudget','invoice'].includes(task);
  const rejected = new Set(recheck ? active.rejected : []);
  if (task==='invoice') {
    rejected.delete('invoice');
    // A new invoice cannot refresh the date or advice of an old budget check.
    if (active.data.budget) {
      const {budget,asOf,decision} = active.data;
      Object.assign(data,{budget,asOf,decision});
    }
  } else if (recheck) {
    rejected.delete('budget');
    if (data.invoice) {
      index = active.index;
      // The same invoice was revalidated. A budget edit is not an invoice check.
      data.invoice = active.data.invoice;
    }
  }
  const reopened = Boolean(task==='saved' || (active?.reopened && recheck));
  active = {request:input,data,reopened,rejected,index,
    intent:recheck ? active.intent : task==='open' && !active ? intent : 'open'};
  pending = null;
  screen('review');
  showReview();
  if (task==='budget') focusOn(by('projection'));
  else if (task==='invoice' || data.detail) focusOn(by('invoice'));
  else if (data.budgetError) problem(data.budgetError);
  else focusOn(by('total'));
}
// Only this fixed pair has known common scope. Never append to it, save it
// as a user's review, or restore its scope from a file.
by('example').onclick = ()=>{
  task = 'example';
  retry = null;
  const files = @fictionalBills.map(data=>({format:'csv',data}));
  request(()=>({op:'review',files,sameScope:true,example:true}),accept);
};
by('useOwn').onclick = ()=>{
  clear();
  focusOn(by('choose'));
  select('open');
};
by('skip').onclick = ()=>focusOn(by('choose'));
by('files').onchange = e=>{
  const files = [...e.target.files];
  e.target.value = '';
  if (files.length) importFiles(files,task);
};
for (const [id,mode] of Object.entries({choose:'open',replace:'open',reopen:'saved',another:'compare',checkInvoice:'invoice'})) {
  by(id).onclick = ()=>select(mode);
}
document.ondragover = document.ondrop = event=>event.preventDefault();
by('drop').ondragover = ()=>by('drop').classList.add('hover');
by('drop').ondragleave = ()=>by('drop').classList.remove('hover');
by('drop').ondrop = event=>{
  event.preventDefault();
  by('drop').classList.remove('hover');
  if (!by('start').hidden && !by('work').inert) importFiles([...event.dataTransfer.files],task='open');
};
by('confirm').onclick = ()=>{
  retry = null;
  request(()=>({...pending,sameScope:true}),accept);
};
by('reject').onclick = returnToReview;
by('stop').onclick = ()=>{
  discardWorker();
  busy('');
  if (task==='capacity') focusOn(by('planner').querySelector('h1'));
  else returnToReview();
};
by('recover').onclick = ()=>{
  dismissProblem();
  if (retry) select(retry);
  else if (task==='example') focusOn(by('example'));
  else if (pending) focusOn(by('scope').querySelector('h1'));
  else if (task==='capacity') focusOn(by('planner').querySelector('h1'));
  else focusOn(by('budgetForm').querySelector('h2'));
};
// A collapsed panel yields its place to its original citation.
for (const button of document.querySelectorAll('#accepted button[aria-controls]')) {
  const panel = by(button.getAttribute('aria-controls'));
  panel.querySelector('summary').addEventListener('click',event=>{
    if (panel.open) {
      event.preventDefault();
      panel.open = false;
      button.focus();
    }
  });
  panel.addEventListener('toggle',()=>button.setAttribute('aria-expanded',String(panel.open)));
}
by('proof').ontoggle = ()=>{
  if (active && !pending && by('proof').open && !by('proof').querySelector('div').childElementCount) sources();
};
by('cite').onclick = ()=>openSources(null,active.data.bills.at(-1));
by('trace').onclick = ()=>reveal('charges');
by('prepare').onclick = ()=>reveal('report');
by('template').onclick = ()=>download(by('formats').querySelector('pre').textContent+'\n','example.csv','text/csv');
function warning(review) {
  const {bills,invoice} = review.data;
  const {rejected} = review;
  const lines = [];
  if (rejected.has('open')) lines.push('The replacement file was not accepted.');
  if (rejected.has('compare')) lines.push('The new comparison period was not accepted.');
  if (rejected.has('invoice')) lines.push('The new invoice was not accepted. '+(invoice ?
    'This report uses the earlier invoice (USD '+money(invoice.before)+' before tax).' : 'No invoice was checked.'));
  if (rejected.has('budget')) lines.push('The budget change was not accepted. '+(review.data.budget ?
    'This report uses the earlier budget.' : 'No budget was checked.'));
  const periods = bills.map(b=>period(b)+' · '+b.currency+' '+money(b.total));
  if (invoice) periods.push(invoice.reference);
  if (invoice?.revision) periods.push('Compared with '+invoice.revision.baseline+'.');
  return [lines.join(' '),...periods];
}
function available() {
  return active && !pending && !by('review').hidden && !by('work').inert;
}
function output(id) {
  const {bills,invoice} = active.data;
  const suffix = bills.at(-1).end + (invoice ? '-'+active.index.review+'-check-'+active.index.checks : '');
  if (id==='print') window.print();
  else if (id==='executive') download(brief(active,false).summary+'\n','spend-summary-'+suffix+'.txt');
  else download(brief(active).full,'spend-review-'+suffix+'.txt');
}
function cancelExport() {
  confirmation = null;
  if (by('previous').open) by('previous').close();
  by('previousNote').replaceChildren();
}
for (const id of ['executive','download','print']) {
  by(id).onclick = ()=>{
    if (!available() || confirmation) return;
    if (!active.rejected.size) return output(id);
    confirmation = {id,review:active};
    by('previousTitle').textContent = {executive:'Export the previous summary?',download:'Export the previous evidence?',
      print:'Print the previous review?'}[id];
    by('previousNote').replaceChildren(...warning(active).map(line=>node('p',line)));
    by('proceed').textContent = (id==='print'?'Print':'Export')+' previous review';
    by('previous').showModal();
  };
}
by('previous').oncancel = event=>{
  event.preventDefault();
  cancelExport();
};
by('cancelExport').onclick = cancelExport;
by('proceed').onclick = ()=>{
  const accepted = confirmation;
  cancelExport();
  if (accepted && available() && accepted.review===active) output(accepted.id);
};
by('save').onclick = ()=>{
  download(JSON.stringify({version:1,files:active.request.files}),'billing-sources.yawn','application/json');
  const latest = active.data.bills.at(-1);
  const count = new Set(latest.rows.map(row=>row.date)).size;
  const step = by('another').textContent.replace(' →','');
  by('savedNote').textContent = 'Check your downloads for billing-sources.yawn. Next time, open the saved review and choose '+
    step+'. Use '+count+(count===1?' complete day':' complete days')+' for the same accounts and services.';
};
// Native print bypasses application buttons. Render a separate, disposable copy
// without opening panels or disturbing the reader's place on screen.
window.onbeforeprint = ()=>{
  const paper = by('paper');
  paper.replaceChildren();
  if (!available()) return;
  if (active.rejected.size) {
    paper.append(node('strong','Previous review'),node('p',warning(active)[0]));
  }
  if (active.data.bills.some(bill=>bill.large)) {
    const article = node('article','');
    const [title,...sections] = brief(active,false).summary.split('\n\n');
    const heading = node('h1',title);
    heading.prepend(document.querySelector('header img').cloneNode());
    article.append(heading);
    for (const section of sections) {
      const block = node('section','');
      for (const line of section.split('\n')) {
        const item = node('div',line);
        if (/^Invoice · /.test(line)) item.className = 'conclusion';
        if (/^(Next action |Review status|Budget ·|Evidence ·|Earlier )/.test(line)) item.className = 'attention';
        block.append(item);
      }
      article.append(block);
    }
    article.append(node('aside','Summary only · Download the full evidence TXT for all source rows.'));
    paper.append(article);
    return;
  }
  const content = node('pre','');
  const lines = brief(active).full.split('\n');
  for (const [i,line] of lines.entries()) {
    if (i) content.append('\n');
    const key = /^(yawn.spend|Review status|Invoice ·|Budget ·|Invoice comparison|Provider evidence|Evidence ·|Reported charges alone|Earlier )/.test(line);
    content.append(key ? node('b',line) : line);
  }
  paper.append(content);
};
window.onafterprint = ()=>by('paper').replaceChildren();

function budgetGuidance(bill) {
  const yesterday = new Date(Date.now()-86400000).toISOString().slice(0,10);
  const guidance = bill.cycleEnd===bill.end ? 'This cycle is complete. Check actual spend against your budget.'
    : bill.end<yesterday ? 'You can check recorded spend. A current forecast needs charges through '+day(yesterday)+' UTC.'
    : 'Use the actual cycle end. Estimates use completed UTC days and your device clock.';
  by('latest').textContent = 'Reported through '+day(bill.end)+'. '+guidance;
}
function editBudget() {
  dismissProblem();
  const bill = active.data.bills.at(-1);
  const form = by('budgetForm');
  form.reset();
  form.elements.limit.value = active.request.budget?.limit || '';
  form.elements.end.value = bill.cycleEnd || active.request.budget?.end || '';
  form.elements.end.min = bill.end;
  budgetGuidance(bill);
  by('projection').hidden = true;
  by('budget').hidden = form.hidden = false;
  focusOn(form.querySelector('h2'));
}
function removeBudget() {
  const {budget,...rest} = active.request;
  task = 'removeBudget';
  retry = null;
  request(()=>rest,accept);
}
by('setLimit').onclick = editBudget;
by('cancelBudget').onclick = returnToReview;
by('budgetForm').onsubmit = e=>{
  e.preventDefault();
  task = 'budget';
  retry = null;
  const budget = {...Object.fromEntries(new FormData(e.target)),matched:true};
  request(()=>({...active.request,budget}),accept);
};

for (let i=-100; i<=100; i+=5) {
  by('growth').add(new Option(i===0?'Current pace':(i>0?'+':'')+i+'%', String(i), i===0, i===0));
}
by('plan').onclick = ()=>{
  screen('planner');
  focusOn(by('planner').querySelector('h1'));
};
by('back').onclick = returnToReview;
by('capacityForm').onsubmit = e=>{
  e.preventDefault();
  task = 'capacity';
  retry = null;
  const {growth,...plan} = Object.fromEntries(new FormData(e.target));
  request(()=>({op:'capacity',growth:Number(growth),plan:{...plan,matched:true}}),({capacity:c})=>{
    const s = c.scenario;
    const lines = [c.basis,c.tasks_left+' similar tasks fit in the remaining allowance.',
      s.tasks_day+' tasks a day for '+c.days_left+' days. '+s.timing,
      s.cost===null ? 'No overage price supplied.' : 'Estimated overage if permitted · USD '+s.cost+'.',
      'At 25% more credits per task, the plan would finish '+s.stress_balance_display+' credits '+s.stress_direction+'.',
      'Based on '+c.used+' credits for '+c.completed+' tasks through '+c.through+' UTC. Assumes the same task mix.'];
    const result = by('scenario');
    result.dataset.checked = utcToday();
    result.replaceChildren(node('h2',s.balance+' credits '+s.direction),
      ...lines.filter(Boolean).map(x=>node('p',x)),action('Adjust workload',()=>{
        result.hidden = true;
        by('capacityForm').hidden = false;
        by('growth').focus();
      }));
    result.hidden = false;
    by('capacityForm').hidden = true;
    focusOn(result);
  });
};
function clear() {
  cancelExport();
  by('paper').replaceChildren();
  discardWorker();
  for (const url of links) URL.revokeObjectURL(url);
  links.clear();
  active = pending = retry = null;
  task = 'open';
  chooseTask('open');
  busy('');
  for (const id of ['scopeBills','scopeSources','scopeNote','period','total','label','change','finding','next','projection','invoice','scenario','summary','latest','savedNote','resumed','exceptions','limitNote','retained','validation']) by(id).replaceChildren();
  for (const id of ['charges','proof']) by(id).querySelector('div').replaceChildren();
  for (const form of document.forms) form.reset();
  for (const detail of document.querySelectorAll('details')) detail.open = false;
  by('checkInvoice').textContent = 'Check invoice';
  by('clear').hidden = true;
  by('total').removeAttribute('aria-label');
  by('files').value = '';
  by('drop').classList.remove('hover');
  delete by('scenario').dataset.checked;
  by('scenario').hidden = true;
  by('capacityForm').hidden = false;
  screen('start');
}
by('clear').onclick = ()=>by('erase').showModal();
// Cancel a pending import before the next task can deliver its result.
// The dialog close event fires later, even if the start screen is visible.
by('erase').querySelector('form').onsubmit = event=>{
  if (event.submitter?.value!=='clear') return;
  event.preventDefault();
  clear();
  by('erase').close();
  focusOn(by('choose'));
};
window.addEventListener('pagehide',clear);

// A blocked or incomplete script must not leave a file picker that cannot work.
if (window.Worker && window.WebAssembly && window.DecompressionStream && 'inert' in HTMLElement.prototype) {
  by('startup').hidden = true;
  document.querySelector('nav').hidden = by('work').hidden = by('skip').hidden = false;
} else {
  by('startup').textContent = 'This browser cannot run the private analyzer. Try a current desktop browser with WebAssembly enabled.';
}
