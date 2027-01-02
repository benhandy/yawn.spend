// Disposable billing custodian. No filesystem, app, scorer or exported bill inputs.
// Values are fixed by docs/workspace/responsive-source.md. The index stays with the custodian.
const assert = require('node:assert/strict');

function respond(request) {
  const entries = Array.from({length:31}, (_,i) => ({
    reference:'POST-AUG-'+(i+1),
    date:'2024-08-'+String(i+1).padStart(2,'0'),
    provider:i===11?'Lark':'Shore',
    cents:i===11?7000:525
  }));
  const index = new Map([[13,entries[11]], [14,entries[11]]]);
  const rows = [...request.matchAll(/Rows (\d+) and (\d+) · (\S+) · (\S+) · USD (\d+\.\d\d)/g)];
  assert.equal(rows.length,1);
  const [,a,b,day,provider,amount] = rows[0];
  assert.notEqual(a,b);
  const references = new Set();
  for(const line of [a,b]) {
    const posting = index.get(Number(line));
    assert(posting);
    assert.equal(posting.date,day);
    assert.equal(posting.provider,provider);
    assert.equal(String(posting.cents),amount.replace('.',''));
    references.add(posting.reference);
  }
  assert.match(request,/distinct postings/);
  assert.match(request,/printed Total/);
  const control = 22750;
  assert.equal(entries.reduce((n,e)=>n+e.cents,0),control);
  const decimal = n => Math.floor(n/100)+'.'+String(n%100).padStart(2,'0');
  const lines = ['date,provider,amount,currency',
    ...entries.map(e=>[e.date,e.provider,decimal(e.cents),'USD'].join(',')),
    ',Total,'+decimal(control)+',USD'];
  return {count:references.size, file:{name:'regenerated.csv',mimeType:'text/csv',
    buffer:Buffer.from(lines.join('\r\n')+'\r\n')}};
}
module.exports={respond};
