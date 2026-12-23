// Scripted owners already have their own records. No file access, scorer or custodian.
const assert = require('node:assert/strict');
const {money,signed} = require('./panel.cjs');

function ledger(month, currency, ordinary, special, statement, index={}) {
  const entries = Array.from({length:31}, (_,i)=>{
    const [provider,cents] = i===11 ? special : ordinary;
    return {date:month+'-'+String(i+1).padStart(2,'0'),provider,cents,ref:'POST-'+month+'-'+(i+1)};
  });
  return {entries, currency, statement, index};
}

const books = {
  lake:ledger('2026-01','EUR',['Haze',800],['Oak',17000],41000),
  reed:ledger('2026-08','GBP',['Frost',1120],['Pine',9090],42690),
  opal:ledger('2024-08','USD',['Shore',525],['Lark',7000],22750,
              {13:'POST-2024-08-12',14:'POST-2024-08-12'})
};

function exported({entries,currency,statement}) {
  assert.equal(new Set(entries.map(e=>e.date)).size,31);
  assert.equal(entries.reduce((sum,e)=>sum+e.cents,0),statement);
  const lines = ['date,provider,amount,currency',
    ...entries.map(e=>[e.date,e.provider,money(e.cents),currency].join(',')),
    ',Total,'+money(statement)+','+currency];
  return {name:'period.csv',mimeType:'text/csv',buffer:Buffer.from(lines.join('\r\n')+'\r\n')};
}

function count(book,lines,day,label) {
  const references = new Set();
  for(const line of lines) {
    const ref=book.index[line];
    const posting=book.entries.find(e=>e.ref===ref);
    if(!posting || posting.date!==day ||
       label!==posting.provider+' · '+book.currency+' '+money(posting.cents)+' each') return null;
    references.add(ref);
  }
  return references.size;
}

async function recover(p,owner) {
  const book=books[owner];
  const guide=await p.innerText('#owner-guide');
  const alert=await p.innerText('[role=alert]');
  assert.equal(await p.locator('.fallback[open]').count(),0);
  let form='#fresh';
  if(alert.includes('Duplicate charge')) {
    assert.match(guide,/distinct postings/);
    const [,first,second,day]=(await p.innerText('.sheet')).match(/Rows (\d+) and (\d+) · (\S+)/);
    const label=await p.innerText('.sheet h2');
    const rows=[first,second];
    assert.equal(count({...book,index:{}},rows,day,label),null);
    assert.equal(count({...book,index:{...book.index,[first]:book.entries[0].ref}},rows,day,label),null);
    assert.equal(await p.inputValue('[name=decision]'),'');
    const n=count(book,rows,day,label);
    assert(n===1 || n===2);
    form='#repair';
    await p.selectOption('[name=decision]',n===1?'single':'separate');
    await p.check('[name=confirmed]');
  } else if(alert.includes('Missing charges')) {
    assert.match(guide,/full period again/);
    const day=alert.match(/\d{4}-\d{2}-\d{2}/)[0];
    assert(book.entries.some(e=>e.date===day));
    assert.throws(()=>exported({...book,entries:book.entries.filter(e=>e.date!==day)}));
  } else {
    assert.match(alert,/disagrees/);
    assert.match(guide,/printed Total/);
    assert.throws(()=>exported({...book,statement:book.statement+1}));
  }
  await p.setInputFiles(form+' [type=file]',exported(book));
  await p.locator(form+' button').press('Enter');
  await p.waitForSelector('#import-result',{timeout:30000});
  assert.equal(await p.innerText('h1'),book.currency+' '+money(book.statement)+' in charges');
}

// Read the two evidence tables. These fixtures use exact integer cents and
// two-sided provider coverage. Refuse unsupported cases instead of filling gaps.
async function answer(r) {
  const bills=[];
  for(const d of await r.locator('#evidence details').all()) {
    await d.locator('summary').click();
    const totals=new Map();
    const rows=await d.locator('tbody tr').evaluateAll(list=>list.map(tr=>[...tr.cells].map(c=>c.innerText)));
    for(const [row,,name,value] of rows) {
      assert.match(value,/^\d+\.\d{2}$/);
      const entry=totals.get(name)||{row,cents:0};
      entry.cents+=Number(value.replace('.',''));
      assert(Number.isSafeInteger(entry.cents));
      totals.set(name,entry);
    }
    bills.push(totals);
    await d.locator('summary').click();
  }
  const [a,b]=bills;
  assert.deepEqual([...a.keys()].sort(),[...b.keys()].sort());
  const changes=[...a.keys()].map(name=>({name,delta:b.get(name).cents-a.get(name).cents}));
  const net=changes.reduce((n,v)=>n+v.delta,0);
  assert(net);
  const leader=changes.sort((x,y)=>Math.sign(net)*(y.delta-x.delta))[0];
  return {provider:leader.name,amount:signed(leader.delta),earlier:a.get(leader.name).row,later:b.get(leader.name).row};
}

module.exports={recover,answer};

// The same ledgers as the owner study. Act on the visible signal, never the key.
async function select(p,file) {
  await p.setInputFiles('#file',file);
  await p.waitForSelector('#precheck[data-kind]');
  return p.getAttribute('#precheck','data-kind');
}

module.exports.prepare=async (p,owner,file,capture)=>{
  const signal=await select(p,'evaluation/cycles/'+file);
  const message=await p.innerText('#precheck');
  await capture(owner+'-before');
  const book=books[owner];
  if(signal==='repeat') {
    const [,first,second,day,provider,unit,amount]=message.match(
      /Rows (\d+) and (\d+) match\s+(\S+) · (\S+) · (\S+) ([\d.]+) each/);
    const label=provider+' · '+unit+' '+amount+' each';
    const rows=[first,second];
    assert.equal(count({...book,index:{}},rows,day,label),null);
    const n=count(book,rows,day,label);
    assert(n===1 || n===2);
    await p.locator('#upload a[href="#posting-count"]').press('Enter');
    assert.equal(await p.evaluate(()=>document.activeElement.id),'posting-count');
    assert.equal(await p.inputValue('#pair-check select'),'');
    await p.selectOption('#pair-check select',n===1?'single':'separate');
    await p.setInputFiles('#replacement',exported(book));
    await p.waitForSelector('#pair-check button:enabled');
    await p.check('#pair-check [name=confirmed]');
    await capture('confirmation');
  } else if(signal==='gap' || signal==='total') {
    if(signal==='gap') {
      const day=message.match(/\d{4}-\d{2}-\d{2}/)[0];
      assert(book.entries.some(e=>e.date===day));
    } else assert.match(message,/Never edit or remove/);
    await p.locator('#upload a[href="#file"]').press('Enter');
    assert.equal(await p.evaluate(()=>document.activeElement.id),'file');
    assert.equal(await select(p,exported(book)),'checked');
    assert.equal(await p.locator('#upload a[href="#file"]').count(),0);
    await capture(owner+'-prepared');
  } else assert(['checked','scope'].includes(signal));
  return {signal,regenerated:['gap','total','repeat'].includes(signal),paired:signal==='repeat'};
};

module.exports.edgeChecks=async p=>{
  const head='date,provider,amount,currency\n';
  const one='2024-01-01,Bay,0.000000000001,USD\n';
  const two='2024-01-02,Bay,0.2,USD\n';
  const csv=lines=>({name:'fiction.csv',mimeType:'text/csv',buffer:Buffer.from(head+lines)});
  for(const [lines,signal] of [
    [one+two+',Total,0.200000000001,USD','checked'],
    [one+two+',Total,0.200000000002,USD','total'],
    [one+two.replace('USD','EUR'),'currency'],
    [one+two.replace('01-02','01-04'),'gap'],
    [one.replace('Bay','"Bay"'),'checked'],
    [one.replace('Bay','"Bay'),'preview'],
    [one.replace('0.000000000001','"12,75"'),'separator'],
    [one.replace('Bay','Payment'),'role'],
    [one.replace('Bay','CreditMemo'),'role'],
    [one.replace('0.000000000001','01.01'),'precision'],
    [one.replace('2024','2999'),'calendar'],
    [one+one,'repeat']
  ]) assert.equal(await select(p,csv(lines)),signal);
  await p.setInputFiles('#replacement',csv(two));
  await p.waitForFunction(()=>document.querySelector('#fresh-result').textContent.includes('printed Total'));
  assert(await p.isDisabled('#pair-check button'));
  await select(p,csv(one));
  assert(await p.isHidden('#pair-check'));
  assert.equal(await p.inputValue('#replacement'),'');
  await p.setInputFiles('#file',[]);
  assert.equal(await p.innerText('#precheck'),'');
};
