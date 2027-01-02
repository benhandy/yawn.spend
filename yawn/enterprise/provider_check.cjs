// Called only after the fictional Cedar AWS check in a disposable demo.
const assert = require('node:assert/strict');
const fs = require('node:fs');

module.exports = async function providers(p, inspect, out, reader) {
  const path = '/budget/providers/';
  const go = () => p.goto(new URL(path,p.url()).href);
  const main = () => p.innerText('main');
  const press = async value => {
    await p.locator('button[value="'+value+'"]').press('Enter');
    await p.waitForLoadState();
  };
  const upload = async file => {
    await p.setInputFiles('[name=document]',file);
    await press('preview');
  };
  const sample = name => __dirname+'/../evaluation/multi95/example/'+name;
  if (reader) {
    await go();
    assert.equal(await p.locator('input[type=file]').count(),0);
    assert.match(await main(),/9,000 USD/);
    await inspect('azure-reader');
    return;
  }
  await p.goto(new URL('/budget/',p.url()).href);
  await p.locator('a[href="'+path+'"]').press('Enter');
  await p.waitForURL('**'+path);
  await inspect('providers');
  assert.match(await main(),/242,400/);
  for (const [name,value] of [['openai','6,400.25'],['claude','7,880.1223']]) {
    const file = await p.request.get(new URL('/demo/invoice/'+name+'.json',p.url()).href);
    assert.deepEqual(await file.body(),fs.readFileSync(sample(name+'.json')));
    await upload(sample(name+'.json'));
    assert((await main()).includes(value));
    await inspect(name);
    await go();
  }
  const invoice = sample('azure.json'), costs = sample('azure.csv');
  await upload(invoice);
  await p.waitForSelector('text=Add the actual costs.');
  await inspect('azure-invoice');
  await upload({name:'other.csv',mimeType:'text/csv',
    buffer:Buffer.from(fs.readFileSync(costs,'utf8').replaceAll('BP-444','BP-333'))});
  await p.getByRole('alert').waitFor();
  await inspect('azure-hold');
  await upload(costs);
  await p.waitForSelector('[name=confirm]');
  await inspect('azure-pair');
  await p.locator('[name=confirm]').press('Space');
  await press('save');
  await p.waitForSelector('[value=export]');
  await inspect('azure-saved');
  await p.locator('summary').first().press('Enter');
  await inspect('azure-source');
  const download=p.waitForEvent('download');
  await press('export');
  const brief=fs.readFileSync(await (await download).path(),'utf8');
  assert.match(brief,/minus exported charges 9000/);
  assert.match(brief,/Row 31/);
  if(out)fs.writeFileSync(out+'/azure.txt',brief);
};
