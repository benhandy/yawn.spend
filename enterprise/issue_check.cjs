// Use only on a fresh, disposable Cedar demo. No production endpoints or test hooks.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [base, out, engine = 'chromium'] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
const test = async () => {
  const browser = await require('playwright')[engine].launch();
  const errors = [], issues = [];
  try {
    const open = async seat => {
      const context = await browser.newContext({reducedMotion:'reduce', acceptDownloads:true});
      const p = await context.newPage();
      p.setDefaultTimeout(12000);
      await p.addInitScript({path: require.resolve('axe-core/axe.min.js')});
      p.on('pageerror', err => errors.push(err.message));
      await p.goto(base);
      await p.locator('button[value='+seat+']').press('Enter');
      return p;
    };
    const p = await open('cedar-desk');
    const act = value => p.locator('button[value='+value+']').press('Enter');
    const go = path => p.goto(new URL(path, base).href);
    const inspect = async name => {
      await p.waitForFunction(() => document.readyState === 'complete');
      await p.evaluate(() => window.scrollTo(0,0));
      for (const width of [320,390,768,1280,1440]) {
        await p.setViewportSize({width, height:width<500 ? 844 : 960});
        await p.evaluate(() => document.fonts.ready);
        if (!await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
          issues.push([name, width, 'horizontal overflow']);
        if (![390,1440].includes(width)) continue;
        if (out) await p.screenshot({path:out+'/'+name+width+'.png'});
        const violations = await p.evaluate(async () => (await axe.run(document, {
          runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
        })).violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]));
        if (violations.length) issues.push([name, width, violations]);
      }
      console.log(name, 'checked', issues.length, 'problems');
    };
    const download = async () => {
      const [f] = await Promise.all([p.waitForEvent('download'),p.locator('a[download],a[href="?download=1"]').first().press('Enter')]);
      const content = fs.readFileSync(await f.path(), 'utf8');
      if (out) fs.writeFileSync(out+'/'+f.suggestedFilename(),content);
      return [f.suggestedFilename(),content];
    };
    const sample = async name => {
      await p.waitForLoadState();
      if (!await p.isVisible('#upload')) await p.locator('a[href="#another"]').press('Enter');
      await p.locator('[data-sample='+name+']').press('Enter');
      await p.waitForSelector('button[value=save]').catch(async e => { console.log((await p.innerText('main')).slice(0,800),errors); throw e; });
      await p.check('[name=confirm]');
      await act('save');
      await p.waitForSelector('.journal');
    };
    await p.waitForSelector('#identify');
    await inspect('empty');
    await p.setInputFiles('#identify',__dirname+'/../evaluation/full96/example/azure-full.csv');
    await p.waitForSelector('#destination:visible');
    assert.match(await p.innerText('#hint'),/Azure MCA/);
    await p.locator('#destination').press('Enter');
    await sample('march');
    await sample('april');
    const april=p.url();
    assert.match(await p.innerText('.blackbook'),/7,240/);
    await inspect('open');
    await p.getByRole('link',{name:'Investigate →',exact:true}).press('Enter');
    await p.selectOption('select[name=topic]','invoice');
    await p.fill('[name=question]','Which charges explain the April gap of $7,240?');
    const peer = await p.locator('select[name=assignee] option').filter({hasText:'Reviewer'}).first().getAttribute('value');
    await p.selectOption('select[name=assignee]',peer);
    await p.check('input[name=respond]');
    await act('create');
    await p.waitForSelector('.case-panel');
    const path = p.url();
    const reviewer = await open('cedar-read-monthly');
    await reviewer.waitForSelector('.journal');
    assert.equal(await reviewer.locator('[value=issue]').count(),0);
    await reviewer.goto(path);
    await reviewer.selectOption('[name=finding]','disputed');
    await reviewer.fill('[name=note]','The pretax subtotal differs. Request the corrected invoice.');
    await reviewer.check('input[name=confirm]');
    await reviewer.locator('button[value=respond]').press('Enter');
    await reviewer.getByText('Response recorded',{exact:true}).waitFor();
    await reviewer.close();
    await p.reload();
    await p.getByText('Resolve investigation',{exact:true}).press('Enter');
    const resolve = p.locator('form:has(button[value=resolve])');
    await resolve.locator('[name=note]').fill('The provider confirms a reissue. Keep the gap open on the brief.');
    await resolve.locator('input[name=confirm]').check();
    await act('resolve');
    await p.getByText('Investigation resolved',{exact:true}).waitFor();
    await go(april);
    await sample('may');
    const may = p.url();
    await act('issue');
    await p.waitForSelector('.issued-body');
    const firstURL = p.url();
    await inspect('issued');
    const [file1, first] = await download();
    for(const expected of ['Issue 1','186,500 USD','+6,500 USD','7,240 USD','Amount disputed'])assert(first.includes(expected),expected);
    const stale = await p.context().newPage();
    await stale.goto(may);
    await go(april);
    await p.getByText('Correct invoice',{exact:true}).press('Enter');
    await p.setInputFiles('form:has([value=invoice]) input[type=file]',__dirname+'/../evaluation/multi95/example/azure.json');
    await act('invoice');
    await p.check('[name=corrected]');
    await p.check('[name=confirm]');
    await act('match');
    await p.waitForSelector('p.revised');
    await inspect('corrected');
    const [held] = await Promise.all([stale.waitForResponse(r=>r.request().method()==='POST'), stale.locator('[value=export]').press('Enter')]);
    assert.equal(held.status(),409);
    await stale.close();
    await go(path);
    assert.match(await p.innerText('main'),/Reopened/);
    await inspect('reopened');
    await go('/desk/');
    assert.match(await p.innerText('main'),/Comparison revised/);
    await inspect('desk');
    await p.locator('.blackbook .primary').press('Enter');
    await p.waitForSelector('.basis-grid');
    await inspect('reissue');
    await act('issue');
    await p.waitForSelector('.issued-body');
    await p.reload();
    await inspect('second');
    const [file2, second] = await download();
    assert.notEqual(file1,file2);
    for(const expected of ['Issue 2','186,500 USD','+6,500 USD','Difference cleared arithmetically','Reopened'])assert(second.includes(expected),expected);
    assert(!second.includes('Amount disputed'));
    if (engine==='chromium' && out) await p.pdf({path:out+'/issue2.pdf',format:'A4',margin:{top:'14mm',right:'14mm',bottom:'14mm',left:'14mm'}});
    await go(firstURL);
    assert.match(await p.innerText('main'),/Superseded/);
    assert.deepEqual(await download(),[file1,first]);
    await inspect('superseded');
    console.log('Issued, corrected, reopened and reissued', file1, file2);
    assert.deepEqual(errors,[]);
    assert.deepEqual(issues,[]);
  } finally {
    if (issues.length) console.error(JSON.stringify(issues));
    await browser.close();
  }
};
test().catch(e => { console.error(e); process.exitCode=1; });
