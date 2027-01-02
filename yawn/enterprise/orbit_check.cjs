// Run only in a disposable, freshly provisioned fictional team demo.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {chromium} = require('playwright');

async function check(url, capture = async () => {}) {
  const base = new URL(url);
  assert.equal(base.hostname, '127.0.0.1');
  assert.equal(base.protocol, 'http:');
  assert.equal(base.pathname, '/demo/');
  assert.equal(process.env.YAWN_DISPOSABLE, fs.realpathSync('.'));
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'fictional-day-'));
  const b = await chromium.launch();
  try {
    const context = await b.newContext({viewport:{width:1280,height:806}, reducedMotion:'reduce'});
    const p = await context.newPage();
    p.setDefaultTimeout(9000);
    const go = part => p.goto(new URL(part, base).href);
    const press = value => p.click('button[value="'+value+'"]');
    const snap = async (i, selector) => {
      if (selector) await p.locator(selector).first().evaluate(el=>el.scrollIntoView({block:'start'}));
      else await p.evaluate(()=>scrollTo(0,0));
      await p.evaluate(()=>document.fonts.ready);
      await capture(p, i);
    };
    await go('/demo/');
    await press('orbit-owner');
    await p.getByText('Needs review · 2 of 3.').waitFor();
    await snap(0);
    // Reach the first exception via keyboard alone.
    for (let i=0;i<18 && !(await p.locator('button[value=open]').first().evaluate(el=>el===document.activeElement));i++)
      await p.keyboard.press('Tab');
    assert.equal(await p.locator(':focus').textContent(), 'Open Orbit Production →');
    await p.keyboard.press('Enter');
    await p.locator('.day-try').waitFor();
    await snap(1);
    await p.click('a[href="/budget/#daily"]');
    await p.locator('#daily').waitFor();
    await snap(2,'#daily');
    await p.click('a[href="/choose/"]');
    await p.getByText('Open Orbit Research').click();
    await p.getByText('Evidence overdue',{exact:true}).first().waitFor();
    await snap(3);
    await p.click('a[href="/budget/#schedule-source"]');
    const form = p.locator('#schedule-source');
    await form.locator('select').selectOption('days');
    await form.locator('[name=complete]').check();
    await form.locator('[name=automatic]').check();
    await snap(4,'#schedule-source');
    await press('source-connect');
    const folder = await p.locator('#source-path').textContent();
    assert.equal(path.dirname(folder), fs.realpathSync('private/team-demo/sources'));
    assert.match(path.basename(folder), /^[a-f0-9]{32}$/);
    assert.deepEqual(fs.readdirSync(folder), []);
    const start = (await p.locator('#source').innerText()).match(/from (\d{4}-\d\d-\d\d) in the folder/)[1];
    const deliver = (i, value = i < 7 ? 4500 : 8000) => {
      const day = new Date(Date.parse(start)+86400000*i).toISOString().slice(0,10);
      const name = path.join(temp,day+'.csv');
      fs.writeFileSync(name,'date,scope,unit,amount\n'+day+',Training,USD,'+value+'\n',{mode:0o600});
      execFileSync('python3',['-m','enterprise.publish',name,folder],{cwd:'yawn',stdio:'pipe'});
    };
    const read = async page => {
      const [response] = await Promise.all([
        page.waitForResponse(r=>r.request().method()==='POST' && new URL(r.url()).pathname==='/budget/'),
        page.click('[value=source-refresh]')
      ]);
      await page.locator('#source').waitFor();
      return response.status();
    };
    // An automatic poll can happen between atomic files. Force that interleaving
    // even when the worker is idle, leaving the original tab on the old revision.
    deliver(0);
    const other = await context.newPage();
    await other.goto(new URL('/budget/', base).href);
    let status = await read(other);
    if (status===409) {
      // The real worker may already have seen the first file.
      await other.getByText('Check current source').click();
      status = await read(other);
    }
    assert.equal(status,302);
    assert.match(await other.innerText('#source'),/Include every previously accepted day/);
    await other.close();
    for(let i=1;i<14;i++) if(i!==12) deliver(i);
    assert.equal(await read(p),409);
    await p.getByText('Check current source').click();
    assert.match(await p.innerText('#source'),/Include every previously accepted day/);
    const refresh = async () => {
      // Navigating to the same fragment does not fetch a new signed form.
      if (!await p.locator('#source').count()) await go('/budget/#source');
      assert.equal(await read(p),302);
    };
    await refresh();
    const source = p.locator('#source');
    const missing = new Date(Date.parse(start)+12*86400000).toISOString().slice(0,10);
    assert.ok((await source.innerText()).includes('Expected '+missing+'.csv'));
    await source.getByText('Where to publish',{exact:true}).click();
    await snap(5,'#source');
    deliver(12);
    await refresh();
    await go('/');
    assert.match(await p.innerText('main'), /\$87,500/);
    await snap(6);
    deliver(3, 3800);
    await refresh();
    await p.locator('#source-review').waitFor();
    assert.match(await source.innerText(),/1 revised day · 0 new days/);
    assert.doesNotMatch(await p.innerText('main'),/Ask the owner/);
    await snap(7,'#source-review');
    await source.locator('[name=corrected]').check();
    await press('source-accept');
    await go('/');
    assert.match(await p.innerText('main'), /\$86,800/);
    await snap(8);
    await p.context().clearCookies();
    await go('/demo/');
    await press('orbit-reviewer');
    assert.doesNotMatch(await p.innerText('main'),/Operations|Assistants/);
    assert.equal(await p.locator('[value=open]').count(),2);
    await snap(9);
    await p.getByText('Open Orbit Research').click();
    assert.match(await p.innerText('main'), /\$86,800/);
    await go('/budget/#source');
    assert.equal(await p.locator('#source-path,[value=source-refresh],[value=source-accept]').count(),0);
    await p.context().clearCookies();
    await go('/demo/');
    await press('juniper-reviewer');
    await p.getByText('Trace the decision to the bill').click();
    const bridge = await p.locator('.decision-check').innerText();
    for(const phrase of ['$240,000','+$100','−$200','$239,900','USD +2,500','USD 19,392','USD 261,792','cannot prove'])
      assert.ok(bridge.includes(phrase),phrase);
    console.log('Owner, missing day, automatic recovery, held correction and scoped reviewer passed.');
  } finally {
    await b.close();
    fs.rmSync(temp,{recursive:true,force:true});
  }
}
module.exports=check;
if (require.main===module) check(process.argv[2]).catch(error=>{console.error(error);process.exitCode=1;});
