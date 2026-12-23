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
