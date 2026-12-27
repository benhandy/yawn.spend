// Called only against a disposable checkout by scripts/check_demo.py.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [url,engine='chromium',out] = process.argv.slice(2);
const browserType = require('playwright')[engine];

(async () => {
  const browser = await browserType.launch();
  const page = await browser.newPage({reducedMotion:'reduce',acceptDownloads:true});
  const text = () => page.innerText('body');
  const go = route => page.goto(new URL(route,url).href);
  const signOut = async () => {
    await page.click('form[action="/logout/"] button');
    await page.waitForURL(url, {waitUntil:'load'});
  };
  const login = async seat => {
    const button = page.locator('button[value="'+seat+'"]');
    await button.focus();
    await page.keyboard.press('Enter');
    await page.waitForURL(new URL('/',url).href, {waitUntil:'load'});
    await page.waitForSelector('#history');
  };
  async function check(name) {
    for (const width of [320,390,768,1280,1920,1440]) {
      await page.setViewportSize({width,height:width<500?844:960});
      await page.evaluate(async()=>{
        await document.fonts.ready;
        // Complete responsive layout and paint before testing hit targets.
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      });
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
      if ([390,1440].includes(width)) {
        if(out) await page.screenshot({path:out+'/'+name+width+'.png'});
        const issues = await page.evaluate(async()=> (await axe.run(document,{
          runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
        })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
        assert.deepEqual(issues,[],name+' '+JSON.stringify(issues));
      }
    }
    console.log(engine,name,'6 widths and 2 axe scans passed');
  }
  try {
    page.setDefaultTimeout(12000);
    await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    await go('/demo/');
    if(process.env.CHECK_RESTART) {
      await login('aster-owner');
      assert.match(await text(),/Saved periods · 4/);
      return;
    }
    await go('/login/');
    assert.equal(await page.locator('main .primary').count(),1);
    assert.equal(await page.locator('form[action="/login/"] .primary').count(),1);
    await go('/demo/');
    await check('choose');
    await page.locator('[value=aster-bills]').press('Enter');
    await page.waitForURL('**/#finding');
    assert.match(await page.innerText('#finding'),/21,000/);
    await signOut();
    for (const [pair, delta] of [['12','64,000'], ['13','43,000'], ['23','21,000']]) {
      await go('/demo/?pair='+pair);
      await page.locator('[value=aster-reviewer]').press('Enter');
      await page.waitForURL('**/?earlier=*&later=*');
      assert((await page.innerText('h1')).includes(delta));
      assert.equal(await page.locator('#upload').count(),0);
      await signOut();
    }
    await go('/demo/?pair=invalid');
    assert.equal(await page.locator('input[name=pair]').count(),0);
    await login('aster-owner');
    assert.match(await text(),/Aster Studio[\s\S]*21,000[\s\S]*312,000[\s\S]*291,000/);
    await check('review');
    await page.setViewportSize({width:390,height:844});
    const replay = page.locator('.pair-switch a').first();
    assert.equal(await replay.innerText(),'Feb → Mar');
    assert.equal(await page.innerText('.pair-switch [aria-current]'),'Mar → Apr');
    assert(await replay.evaluate(el => el.getBoundingClientRect().bottom <= innerHeight));
    assert(await page.isVisible('.bill-pair'));
    assert.match(await page.innerText('.bill-pair'),/1 Mar 2026 – 28 Mar 2026[\s\S]*312,000[\s\S]*29 Mar 2026 – 25 Apr 2026[\s\S]*291,000/);
    for (const id of ['bill-totals','provider-charges','matched']) {
      await page.locator('#finding a[href="#'+id+'"]').press('Enter');
      await page.waitForSelector('#'+id+':focus');
      await page.locator('.back-finding').press('Enter');
      await page.waitForSelector('#finding:focus');
    }
    await go('/budget/');
    for (const width of [390,768,1024,1280]) {
      await page.setViewportSize({width,height:844});
      await page.evaluate(()=>document.fonts.ready);
      const link = page.locator('a[href="#terms"]');
      assert.equal(await link.isVisible(),width <= 820);
      if(width === 390) {
        assert(await page.evaluate(()=>document.querySelector('header').offsetHeight <= 108));
        await link.press('Enter');
        assert.equal(await page.evaluate(()=>document.activeElement.id),'terms');
      }
    }
    await go('/budget/providers/');
    assert.equal(await page.locator('header nav [aria-current]').getAttribute('href'),'/budget/');
    await go('/access/');
    assert.equal(await page.locator('header nav [aria-current]').getAttribute('href'),'/team/');
    await go('/');
    async function enlargedLedger() {
      await page.setViewportSize({width:390,height:844});
      await page.evaluate(()=>document.documentElement.style.fontSize='200%');
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.locator('.ledger-scroll').first().focus();
      await page.keyboard.press('ArrowRight');
      await page.evaluate(()=>document.documentElement.style.fontSize='');
    }
    await enlargedLedger();
    await page.getByText('Print report').press('Enter');
    await page.waitForSelector('.statement');
    assert.match(await text(),/291,000[\s\S]*Provider 1[\s\S]*23,000/);
    assert.doesNotMatch(await text(),/Aster Studio|South|North|Harbor/);
    await check('statement');
    await page.getByText('Back to review').click();
    await page.locator('.demo-tools summary').focus();
    await page.keyboard.press('Enter');
    assert.ok(await page.getByText('Cross-check the brief').isVisible());
    await page.locator('.pair-switch a').last().press('Enter');
    await page.waitForSelector('.pair-switch a:last-child[aria-current]');
    assert.match(await page.innerText('h1'),/rose by\s+USD 43,000/);
    await replay.click();
    await page.waitForSelector('.pair-switch a:first-child[aria-current]');
    assert.match(await page.innerText('h1'),/rose by\s+USD 64,000/);
    assert.match(await text(),/64,000[\s\S]*78,000/);
    const brief = await page.locator('a[href^="/brief/"]').getAttribute('href');
    const download = page.waitForEvent('download');
    await page.click('a[href^="/brief/"]');
    assert.match(fs.readFileSync(await (await download).path(),'utf8'),/64000|64,000/);
    await page.getByText('Trace the figures').click();
    assert.match(await page.innerText('#matched'),/50[\s\S]*5,200[\s\S]*50[\s\S]*23,200/);
    await check('trace');
    await page.getByText('Plan follow-up').click();
    await page.selectOption('#investigation [name=provider]','South');
    await page.fill('#investigation [name=limit]','290000');
    await page.click('#investigation button');
    await page.waitForSelector('#outcome');
    const question=page.url();
    await go('/capacity/?example=aster');
    await page.locator('#id_growth').focus();
    await page.keyboard.press('Home');
    for(let i=0;i<30;i++) await page.keyboard.press('ArrowRight');
    assert.match(await page.innerText('.capacity-head'),/Next 12 days · through 30 Apr 2026[\s\S]*9,200 tasks fit[\s\S]*10,800 projected[\s\S]*96,000 credits over[\s\S]*2,400.00/);
    assert.match(await page.innerText('label[for=id_growth]'), /900 tasks\/day/);
    await check('capacity');
    assert.match(await page.innerText('.timing'),/29 Apr 2026/);
    await page.locator('#cycle-table summary').press('Enter');
    assert.match(await page.innerText('#cycle-table table'), /29 Apr 2026/);
    const fit=page.locator('.capacity-work [data-growth]').first();
    await fit.press('Enter');
    assert.equal(await fit.getAttribute('aria-pressed'),'true');
    assert.match(await page.innerText('.timing'),/Within allowance/);
    await page.locator('.capacity-head .cite').press('Enter');
    await page.waitForSelector('#capacity-proof');
    assert.match(await page.innerText('#capacity-proof'), /9,200/);
    await signOut();
    await login('birch-owner');
    assert.match(await text(),/Birch Works[\s\S]*EUR[\s\S]*210/);
    await enlargedLedger();
    assert.doesNotMatch(await text(),/291,000/);
    assert.ok([403,404,409].includes((await page.request.get(new URL(brief,url).href)).status()));
    await signOut();
    await login('aster-reviewer');
    assert.match(await text(),/Read-only reviewer[\s\S]*291,000/);
    assert.equal(await page.locator('#upload').count(),0);
    assert.equal((await page.request.get(new URL('/demo/held.csv',url).href)).status(),403);
    await check('reviewer');
    assert.match(await page.innerText('.resume'),/200,000 → 177,000[\s\S]*291,000 · Above threshold of 290,000/);
    await page.getByText('Inspect follow-up').press('Enter');
    await page.waitForURL(question);
    assert.equal(await page.locator('#outcome').count(),0);
    await signOut();
    await login('aster-owner');
    await page.getByText('Resume follow-up').press('Enter');
    await page.waitForURL(question);
    await check('follow-up');
    assert.equal(await page.locator('#outcome [name=revision]:checked').count(),0);
    await page.check('#outcome [name=revision]');
    await page.check('#outcome [value=reviewed]');
    await page.click('#outcome button');
    await page.waitForSelector('#assessed');
    await go('/');
    assert.equal(await page.locator('.resume').count(),0);
    assert.match(await page.innerText('#followups'),/Source records reviewed/);
    for (const file of ['held','corrected']) {
      await go('/#upload');
      const pending = page.waitForEvent('download');
      await page.click('a[href="/demo/'+file+'.csv"]');
      const buffer = fs.readFileSync(await (await pending).path());
      await page.setInputFiles('#file',{name:file+'.csv',mimeType:'text/csv',buffer});
      await page.locator('#precheck .note').waitFor();
      await page.click('#upload button');
      await page.waitForURL(/\/imports\/[^/]+\/$/, {waitUntil:'domcontentloaded'});
      await page.waitForSelector('#import-result',{timeout:30000});
      if(file==='held') assert.match(await text(),/Saved periods are unchanged/);
      else assert.match(await text(),/291,000 in charges/);
      await check(file);
    }
    await page.check('[name=scope]');
    await page.click('form[action="/save/"] button');
    await go('/');
    assert.match(await text(),/Saved periods · 4/);
  } catch(e) {
    // A failed navigation may have no document. Preserve the original exception.
    console.error('Demo step failed at', new URL(page.url()).pathname);
    throw e;
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
