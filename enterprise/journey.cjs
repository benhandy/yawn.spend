// Both local servers must be running. Creates unique .test accounts and empty
// workspaces. Only uploads the checked-in fiction to the newly created businesses.
const fs = require('node:fs'), assert = require('node:assert/strict');
const {chromium} = require('playwright');
const base = 'http://127.0.0.1:8771/', out = process.argv[2];
const mail = 'private/enterprise/mail/';
const id = Date.now(), pass = require('node:crypto').randomBytes(24).toString('hex');
const address = role => role + id + '@journey.test';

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
    const goto = route => page.goto(base+route);
    const logout = () => click('form[action="/logout/"] button');
    const check = async name => {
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
      await click('button.primary');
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
    async function preview(file) {
      await page.locator('#file').setInputFiles('examples/pilot/'+file);
      await click('#upload button');
    }
    async function save() {
      await page.check('[name=scope]');
      await click('form[action="/save/"] button');
    }
    await page.goto('http://localhost:8770/');
    await click('a.primary');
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
    await preview('aster.csv');
    await interrupted; await page.waitForTimeout(250); await goto('');
    assert.equal(await page.locator('#history').count(),0);
    await preview('disputed.csv');
    assert(await page.locator('[role=alert]').isVisible());
    await check('held');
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
    assert.match(await page.innerText('h1'),/80.*South.*100/);
    console.log('Second preview through confirmed comparison ms',Date.now()-start);
    await check('comparison');
    for(const summary of await page.locator('#evidence summary').all()) await summary.click();
    assert.match(await page.innerText('#evidence'),/189.75/);
    await check('evidence');
    await page.evaluate(()=>document.documentElement.style.fontSize='200%');
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const brief = await page.locator('a[href^="/brief/"]').getAttribute('href');
    const download = page.waitForEvent('download');
    await click('a[href^="/brief/"]');
    assert.match(fs.readFileSync(await (await download).path(),'utf8'),/Net change.*80/);
    await goto('team/');
    await fill('email',address('reader'));
    await click('[value=invite]');
    await check('team');
    await logout();
    await register('reader');
    await click('[value=join]');
    assert.equal(await page.locator('#upload').count(),0);
    assert.match(await page.innerText('h1'),/South/);
    assert.equal((await goto('delete/')).status(),403);
    await goto('choose/');
    await logout();
    await register('second');
    await create('Copper Studio');
    assert.equal((await goto(brief.slice(1))).status(),404);
    await goto('');
    for(const file of ['birch.csv','birch.xlsx']) {await preview(file);await save();}
    assert.match(await page.innerText('h1'),/fell.*EUR 30/);
    await logout();
    await open('owner');
    await goto('delete/');
    await check('delete');
    await page.check('[name=confirm]');
    await click('button.primary');
    await check('cleared');
    assert.equal((await goto(brief.slice(1))).status(),404);
    await goto('');
    await logout();
    await open('second');
    assert.match(await page.innerText('h1'),/fell.*EUR 30/);
    await goto('delete/');
    await page.check('[name=confirm]');
    await click('button.primary');
    await logout();
    console.log('Journey passed');
  } finally {server?.kill(); await browser.close();}
})();
