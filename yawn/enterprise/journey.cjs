// Both local servers must be running. Creates unique .test accounts and empty
// workspaces. Only uploads the checked-in fiction to the newly created businesses.
const fs = require('node:fs'), assert = require('node:assert/strict');
const {chromium} = require('playwright');
const base = 'http://127.0.0.1:8771/', out = process.argv[2];
const mail = 'private/enterprise/mail/';
const id = Date.now(), pass = require('node:crypto').randomBytes(24).toString('hex');
const address = role => role + '.financial-review.' + id + '@journey.test';

// The clean verification harness owns its child server. Interactive runs leave
// the operator's server untouched.
let server;
async function startServer() {
  server = require('node:child_process').spawn('python',['-m','enterprise']);
  server.stderr.pipe(process.stderr);
  await new Promise((resolve,reject)=>{
    server.stdout.once('data',resolve);
    server.once('exit',()=>reject(Error('Workspace failed to start')));
  });
}

(async () => {
  const browser = await chromium.launch();
  try {
    if (process.env.OWN_WORKSPACE_SERVER) await startServer();
    const page = await browser.newPage({viewport:{width:1440,height:900}, reducedMotion:'reduce'});
    page.setDefaultTimeout(5000);
    await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    const click = selector => page.locator(selector).first().click();
    const fill = (name, value) => page.locator('[name='+name+']').fill(value);
    // The headline and its provider contribution are separate, independently cited findings.
    const verifyChange = async (direction, total, south) => {
      const visible = async selector => (await page.innerText(selector)).replace(/\s+/g, ' ').trim();
      assert.equal(await visible('#finding h1'), 'Spend '+direction+' by USD '+total+'.00 [1]');
      assert.equal(await visible('#finding .contribution'), 'South '+direction+' by USD '+south+'.00. [2]');
    };
    const goto = route => page.goto(base+route);
    const logout = () => click('form[action="/logout/"] button');
    const check = async name => {
      await page.waitForLoadState("load");
      for (const width of [320,390,768,1280,1920,1440]) {
        await page.setViewportSize({width,height:900});
        await page.evaluate(()=>document.fonts.ready);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
        if ([390,1440].includes(width)) {
          if(out) await page.screenshot({path:out+'/'+name+width+'.png',fullPage:true});
          const issues = await page.evaluate(async()=> (await axe.run(document,{
            runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
          })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
          assert.deepEqual(issues,[],name+JSON.stringify(issues));
        }
      }
      console.log(name,'passed');
    };
    async function register(role) {
      await goto('signup/');
      await fill('email',address(role));
      await click('.sheet button');
      const message = fs.readdirSync(mail).map(f=>fs.readFileSync(mail+f,'utf8'))
        .find(m=>m.includes(address(role)));
      const link = message.match(/http:\/\/127\.0\.0\.1:8771\/verify\/[^\s]+/)[0];
      await page.goto(link);
      await fill('new_password1',pass);
      await fill('new_password2',pass);
      await click('button.primary');
    }
    async function create(name) {
      await fill('name',name);
      await click('[value=create]');
    }
    async function open(role) {
      await goto('login/');
      await fill('username',address(role));
      await fill('password',pass);
      await click('button.primary');
      await click('[value=open]');
    }
    async function submit(file) {
      await page.locator('#file').setInputFiles(typeof file==='string' ? 'examples/pilot/'+file : file);
      await click('#upload button');
    }
    async function preview(file) {
      await submit(file);
      await page.waitForSelector('#import-result',{timeout:30000});
    }
    const briefLink = 'a[href^="/brief/"]';
    const briefURL = () => page.locator(briefLink).getAttribute('href');
    async function downloadBrief() {
      // An attachment need not emit another page load. Check layout on the
      // rendered review before downloading, then verify we stayed on it.
      const reviewURL = page.url();
      const link = await briefURL();
      const download = page.waitForEvent('download');
      await click(briefLink);
      const file = await download;
      const text = fs.readFileSync(await file.path(),'utf8');
      assert.equal(page.url(),reviewURL);
      assert.equal(await briefURL(),link);
      return text;
    }
    async function compare(earlier, later) {
      await page.selectOption('#compare select[name=earlier]',earlier);
      await page.selectOption('#compare select[name=later]',later);
      await click('#compare button');
    }
    async function save() {
      await page.check('[name=scope]');
      await click('form[action="/save/"] button');
    }
    await page.goto('http://localhost:8770/');
    assert.equal(await page.locator('#intro .primary').getAttribute('href'), 'http://127.0.0.1:8771/login/');
    await click('a[href="/review.html"]');
    await click('summary');
    await click('.login');
    await check('signin');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'main');
    await register('owner');
    await check('onboarding');
    await create('Copper Studio');
    await check('empty');
    const interrupted = page.waitForEvent('requestfailed',r=>r.url().endsWith('/preview/'));
    await page.route('**/preview/',route=>route.abort(),{times:1});
    await submit('aster.csv');
    await interrupted; await page.waitForTimeout(250); await goto('');
    assert.equal(await page.locator('#history').count(),0);
    await preview('disputed.csv');
    assert(await page.locator('[role=alert]').isVisible());
    await check('held');
    await goto('');
    let start = Date.now();
    await preview('aster.csv');
    assert.match(await page.innerText('h1'),/522/);
    console.log('Corrected preview ms',Date.now()-start);
    await check('preview');
    await save();
    if (server) {
      const stopped = require('node:events').once(server,'exit');
      server.kill();
      await stopped;
      await startServer();
      await goto('');
      assert.match(page.url(),/login/);
      console.log('Restart invalidated session');
    } else await logout();
    await open('owner');
    await click('#evidence summary');
    assert.match(await page.innerText('#evidence'),/100.00/);
    await preview('aster.csv');
    assert.match(await page.innerText('main'),/already saved/);
    await goto('');
    start=Date.now();
    await preview('aster.xlsx');
    await save();
    await verifyChange('rose',80,100);
    console.log('Second preview through confirmed comparison ms',Date.now()-start);
    await check('comparison');
    for(const summary of await page.locator('#evidence summary').all()) await summary.click();
    assert.match(await page.innerText('#evidence'),/189.75/);
    await check('evidence');
    await page.evaluate(()=>document.documentElement.style.fontSize='200%');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const brief = await briefURL();
    const original = await downloadBrief();
    assert.match(original,/Net change.*80/);

    // A third bill reverses part of the increase. Keep all three periods.
    await logout();
    await open('owner');
    await preview('aster-third.csv');
    assert.match(await page.innerText('h1'),/570/);
    await save();
    assert.equal(await page.locator('#history a').count(),3);
    await verifyChange('fell',32,50);
    await check('history');
    const latest = await briefURL();
    assert.match(await downloadBrief(),/Net change.*USD -32\.00/);
    const ids = await page.locator('#compare select[name=earlier] option')
      .evaluateAll(options=>options.map(o=>o.value).filter(Boolean));
    assert.equal(ids.length,3);
    const [third,second,first] = ids;
    await compare(first,third);
    await verifyChange('rose',48,50);
    for(const summary of await page.locator('#evidence summary').all()) await summary.click();
    const rows = await page.innerText('#evidence');
    assert.match(rows,/2026-01-27.*South.*100\.00/);
    assert.match(rows,/2026-02-10.*South.*139\.75/);
    assert.doesNotMatch(rows,/2026-02-03/);
    await check('nonadjacent');
    const selected = await briefURL();
    const crossPeriod = await downloadBrief();
    assert.match(crossPeriod,/Net change.*USD \+48\.00/);
    assert.match(crossPeriod,/2026-01-26[\s\S]*2026-02-09/);
    assert.match(crossPeriod,/161\.25.*211\.25.*\+50\.00/);
    assert.doesNotMatch(crossPeriod,/2026-02-02|South|North|Harbor/);
    await compare(first,second);
    assert.equal(await briefURL(),brief);
    assert.equal(await downloadBrief(),original);

    // A held correction must not invalidate previously accepted evidence.
    await preview('disputed.csv');
    assert(await page.locator('[role=alert]').isVisible());
    assert.equal(await (await page.request.get(base+brief.slice(1))).text(),original);
    await goto('team/');
    await fill('email',address('reader'));
    await click('[value=invite]');
    await check('team');
    await logout();
    await register('reader');
    await click('[value=join]');
    // Invitations permit inspection. A separate, current owner grant enables downloads.
    await verifyChange('fell',32,50);
    assert.equal(await page.locator('#upload').count(),0);
    assert.equal(await page.locator(briefLink).count(),0);
    for (const url of [brief,latest,selected]) {
      assert.equal((await page.request.get(base+url.slice(1))).status(),403);
    }
    await logout();
    await open('owner');
    await goto('governance/');
    const grant = page.locator('#reviews form').filter({hasText:address('reader')});
    await grant.locator('[value=allow]').click();
    assert.equal(await grant.locator('[value=block]').count(),1);
    await logout();
    await open('reader');
    assert.equal(await page.locator('#upload').count(),0);
    await verifyChange('fell',32,50);
    assert.equal(await briefURL(),latest);
    await compare(first,third);
    assert.equal(await briefURL(),selected);
    assert.equal(await downloadBrief(),crossPeriod);
    assert.equal(await page.locator('#upload').count(),0);
    await logout();
    await open('reader');
    assert.equal(await briefURL(),latest);
    assert.equal((await goto('delete/')).status(),403);
    await goto('choose/');
    await logout();
    await register('second');
    await create('Copper Studio');
    assert.equal((await goto(brief.slice(1))).status(),404);
    await goto('');
    for(const file of ['birch.csv','birch.xlsx']) {await preview(file);await save();}
    assert.match(await page.innerText('h1'),/fell by\s+EUR 30\.00/);
    assert.equal((await page.request.get(base+selected.slice(1))).status(),409);
    await logout();
    await open('owner');
    assert.equal(await page.locator('#history a').count(),3);
    // Correct the middle bill only. Replacing it must not turn it into the
    // latest billing period or invalidate a pair that doesn't use this bill.
    await preview({
      name:'corrected.csv', mimeType:'text/csv',
      buffer:Buffer.from([
        'date,provider,amount,currency',
        '2026-02-02,North,141.28,USD',
        '2026-02-03,South,190.75,USD',
        '2026-02-04,North,123.87,USD',
        '2026-02-05,Harbor,75.60,USD',
        '2026-02-06,South,71.50,USD',
        ',Total,603.00,USD',
      ].join('\n')),
    });
    await check('correction');
    await save();
    assert.equal(await page.locator('#history a').count(),3);
    await verifyChange('fell',33,51);
    const corrected = await briefURL();
    const newBrief = await downloadBrief();
    assert.match(newBrief,/2026-02-02.*revision 2/);
    assert.match(newBrief,/Net change.*USD -33\.00/);
    for (const path of [brief,latest]) {
      assert.equal((await page.request.get(base+path.slice(1))).status(),409);
    }
    assert.equal(await (await page.request.get(base+selected.slice(1))).text(),crossPeriod);
    await goto('delete/');
    await check('delete');
    await page.check('[name=confirm]');
    await click('button.primary');
    await check('cleared');
    for (const path of [latest,selected,corrected]) {
      assert.equal((await page.request.get(base+path.slice(1))).status(),404);
    }
    assert.equal((await goto(brief.slice(1))).status(),404);
    await goto('');
    await logout();
    await open('second');
    assert.match(await page.innerText('h1'),/fell by\s+EUR 30\.00/);
    await goto('delete/');
    await page.check('[name=confirm]');
    await click('button.primary');
    await logout();
    console.log('Journey passed');
  } finally {server?.kill(); await browser.close();}
})();
