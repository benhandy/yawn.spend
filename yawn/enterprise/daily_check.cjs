// Run against a fresh disposable team demo. Leaves Cedar with a saved daily budget.
const assert = require('node:assert/strict');
const [base,engine='chromium'] = process.argv.slice(2);
assert.match(base,/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/);
const now = Date.now();
const date = n => new Date(now+n*86400000).toISOString().slice(0,10);
const lines = Array.from({length:14}, (_,i)=>[date(i-14),'Team / Support','USD',i<7?4500:8000].join(','));
const file = rows => ({name:'daily.csv',mimeType:'text/csv',
  buffer:Buffer.from(['date,scope,unit,amount',...rows].join('\n'))});

(async()=>{
  const browser = await require('playwright')[engine].launch();
  try {
    const p = await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
    p.setDefaultTimeout(8000);
    const errors = [];
    p.on('pageerror',e=>errors.push(e.message));
    await p.goto(base);
    await p.click('[value=cedar-owner]');
    const home = new URL('/',base).href;
    await p.goto(home);
    await p.waitForSelector('#route-daily',{state:'attached'});
    for (const provider of ['azure','aws']){
      await p.setInputFiles('#file','evaluation/full96/example/'+provider+'-full.csv');
      await p.click('#route-month button');
      await p.waitForSelector('[value=save]');
      await p.goto(home);
    }
    for(const [row,reason] of [[lines[2],date(-13)],[lines[1].replace('Team','Other'),'Different account'],
      [lines[1].replace('USD','credits'),'Different account'],[lines[1]+'9.123','original USD']]){
      await p.setInputFiles('#file',file([lines[0],row]));
      await p.locator("#precheck").getByText(reason,{exact:false}).first().waitFor();
      assert(!await p.isVisible('#route-daily'));
    }
    const alternate=file(lines);
    alternate.buffer=Buffer.from(['Cost;Account ID;Currency;Usage Date',...lines.map(line=>{
      const [day,account,unit,amount]=line.split(',');
      return [amount,account,unit,day].join(';');
    })].join('\n'));
    await p.setInputFiles('#file',alternate);
    await p.waitForSelector('#route-daily');
    assert.equal(await p.inputValue('#id_scope'),'Team / Support');
    assert.equal(await p.inputValue('#id_start'),date(-14));
    await p.setInputFiles('#file',file(lines));
    await p.waitForSelector('#route-daily');
    assert.equal(await p.inputValue('#id_scope'),'Team / Support');
    assert.equal(await p.inputValue('#id_start'),date(-14));
    await p.fill('#id_limit','180000');
    await p.fill('#id_end',date(15));
    await p.fill('#id_scope','Wrong');
    await p.check('#id_agree');
    await p.check('#route-daily [name=complete]');
    await p.locator('#route-daily button').press('Enter');
    await p.getByText(/Nothing saved/).first().waitFor();
    assert.equal(await p.inputValue('#id_limit'),'180000');
    await p.fill('#id_scope','Team / Support');
    await p.setInputFiles('form.terms [name=daily]',file(lines));
    await p.check('form.terms [name=complete]');
    await p.check('#id_agree');
    await p.click('[value=start-daily]');
    await p.waitForURL(home);
    assert.match(await p.innerText('.day'),/\$35,500 over/);
    await p.locator('.day a[href="/budget/#daily"]').press('Enter');
    await p.waitForSelector('#daily');
    assert.match(await p.innerText('#daily'),new RegExp(date(-14)));
    assert.deepEqual(errors,[]);
    console.log(engine,'monthly previews, daily holds, correction and evidence passed');
  } finally { await browser.close(); }
})();
