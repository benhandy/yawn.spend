// Disposable end-to-end rehearsal. No access to the operator's workspace.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const pw = require('playwright');
const dir = process.env.FILM_OUTPUT;
assert.equal(process.env.YAWN_DISPOSABLE, fs.realpathSync('.'));
assert(!fs.existsSync('.git') && !fs.existsSync('../.git') && /^\d+$/.test(process.argv[2]));
const base = 'http://127.0.0.1:'+process.argv[2];
const site = 'http://localhost:'+(process.env.DEMO_PORT || '8770')+'/';
const users = JSON.parse(fs.readFileSync('private/enterprise/credentials.json','utf8'));
const engine = process.env.DEMO_BROWSER || 'chromium';
const record = process.env.DEMO_RECORD === '1';
const sizes = [[320,568],[375,667],[390,844],[430,932],[768,1024],[1024,768],[1280,800],[1440,900],[1920,1080],[2560,1440]];

async function run(browser, width, height) {
  const viewport = {width,height};
  const p = await browser.newPage({viewport, hasTouch:width<500,
    ...(record ? {recordVideo:{dir,size:viewport}} : {reducedMotion:'reduce'})});
  const video = p.video();
  p.setDefaultTimeout(20000);
  const get = selector => p.locator(selector).first();
  const click = selector => get(selector).click();
  const go = route => p.goto(base+route);
  const errors = [];
  p.on('pageerror', e=>errors.push(e.message));
  if (!record) await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  const view = async name => {
    await p.waitForLoadState('load');
    await p.evaluate(()=>document.fonts.ready);
    if (record) {
      await p.waitForTimeout(1250);
      await p.screenshot({path:path.join(dir,name+width+'.png')});
    } else {
      for (const [w,h] of sizes) {
        await p.setViewportSize({width:w,height:h});
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' overflows at '+w);
        if ([390,1440].includes(w)) {
          const issues = await p.evaluate(async()=> (await axe.run(document,{
            runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
          })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
          assert.deepEqual(issues,[],name+JSON.stringify(issues));
        }
      }
      await p.setViewportSize(viewport);
    }
    console.log(engine,width,name);
  };
  const password = () => require('node:crypto').randomBytes(18).toString('hex')+'G!';
  const reviewer = 'reading'+width+'@practice.test';
  let owner;
  const setPassword = async who => {
    users[who] = password();
    for (const field of ['new_password1','new_password2']) await p.fill('[name='+field+']',users[who]);
    await click('button.primary');
  };
  // Test-only file mailbox inside the disposable archive. Never log a link.
  const followMail = async (address, purpose) => {
    const folder = 'private/enterprise/mail';
    const message = fs.readdirSync(folder).map(f=>fs.readFileSync(path.join(folder,f),'utf8'))
      .find(m=>m.includes(address) && m.includes(base+'/'+purpose+'/'));
    assert(message, 'Expected a simulated message');
    const link = message.split(/\s+/).find(word=>word.startsWith(base+'/'+purpose+'/'));
    assert(link);
    await p.goto(link);
  };
  const login = async (who=owner) => {
    if (!p.url().includes('/login/')) await go('/login/');
    await p.fill('#username',who);
    await p.fill('#password',users[who]);
    await click('button.primary');
    await click('[value=open]');
  };
  const logout = () => click('form[action="/logout/"] button');
  const preview = async file => {
    await p.setInputFiles('#file',file);
    await p.waitForSelector('#precheck[data-kind]');
    if(record) await p.waitForTimeout(850);
    await click('#upload button');
    await p.waitForSelector('#import-result',{timeout:30000});
  };
  const accept = async file => {
    await preview('examples/enterprise-v1/'+file);
    await p.check('[name=scope]');
    await view('preview-'+file.split('.')[0]);
    await click('form[action="/save/"] button');
    await p.waitForSelector('#history');
  };
  await p.goto(site);
  if (width<500) await get('#explore').tap();
  else await p.mouse.move(960,410,{steps:25});
  await click('a[href="#example"]');
  if(record) {
    await p.waitForFunction(()=>document.querySelector('video').currentTime>57,null,{timeout:95000});
  }
  await click('#film .inspect');
  await click('summary');
  assert(await get('.peak').isVisible());
  if(record) await p.waitForTimeout(1200);
  assert.equal(await get('#capacity').isVisible(),false);
  await click('#plans a[href="#capacity"]');
  assert(await get('#capacity').isVisible());
  await click('[data-pace="900"]');
  assert.match(await p.innerText('#estimate'),/2,400/);
  await view('public-estimate');
  // Verify the production link before substituting this disposable port.
  assert.equal(await get(".login").getAttribute("href"), "http://127.0.0.1:8771/login/");
  await get(".login").evaluate((link,href)=>link.href=href,base+"/login/");
  await click('.login');
  await p.waitForURL(base+'/login/');
  await view('signin');
  await click('a[href="/signup/"]');
  await view('signup');
  await click('#sample-address button');
  owner = await p.innerText('#sample-email');
  assert(owner.endsWith('.test'));
  if (engine === 'chromium') {
    // Keep the operating system clipboard untouched.
    await p.evaluate(() => Object.defineProperty(navigator.clipboard, 'writeText', {
      value: async text => { window.copiedAddress = text; }
    }));
    await click('#copy-address');
    assert.equal(await p.evaluate(() => window.copiedAddress),owner);
    assert.equal(await p.innerText('#copy-status'),'Address copied.');
  }
  await view('mail');
  await click('#verify-sample');
  await view('verify');
  await setPassword(owner);
  await view('onboarding');
  await p.fill('[name=name]','Aster Studio');
  await click('[value=create]');
  assert.equal(await p.locator('#history,.drivers').count(),0);
  await view('new');
  // Leave the header and every charge intact. A one-cent discrepancy must hold.
  const bytes=fs.readFileSync('examples/enterprise-v1/previous.csv','utf8');
  assert(bytes.includes('248000.00'));
  await preview({name:'held.csv',mimeType:'text/csv',buffer:Buffer.from(bytes.replace('248000.00','248000.01'))});
  assert(await get('[role=alert]').isVisible());
  await view('held');
  await go('/');
  await accept('previous.csv');
  await accept('current.xlsx');
  assert.match(await p.innerText('#finding h1'),/Spend rose by\s+USD 64,000/);
  assert.match(await p.innerText('#finding .contribution'),/South rose by USD 78,000/);
  assert.match(await p.innerText('#brief-key'),/Provider 1 is South[\s\S]*row 50/);
  const ledger = p.locator('#provider-charges');
  assert.match(await ledger.innerText(), /What changed · USD/);
  for (const [name, delta] of [['South','+78,000'], ['North','-9,000'], ['Harbor','-5,000']]) {
    const row = ledger.locator('tbody tr').filter({hasText:name});
    assert.equal(await row.locator('td:last-child').innerText(), delta);
  }
  await view('review');
  await click('a[href="#matched"]');
  assert.match(await p.innerText('#matched'),/5,200[\s\S]*23,200/);
  await view('source');
  const brief = await get('a[href^="/brief/"]').getAttribute('href');
  await click('a[href="/capacity/"]');
  await view('capacity-empty');
  await click('a[href="/capacity/?example=aster"]');
  await view('capacity');
  for(let i=0;i<10;i++) await get('#id_growth').press('ArrowRight',{delay:record?90:0});
  await get('#capacity-outlook').scrollIntoViewIfNeeded();
  assert.match(await p.innerText('#capacity-outlook'),/2,400.00/);
  assert.match(await p.innerText('#capacity-outlook'),/Projected at 30 Apr 2026[\s\S]*96,000 credits over/);
  const outlook = await p.innerText('#capacity-outlook');
  assert.match(outlook,/If permitted at USD 0.025 per excess credit/);
  assert.doesNotMatch(outlook,/[×÷]/);
  // Preserve the exact rate check behind the private evidence control.
  const audit = p.getByText('Check the exact balance and rate', {exact:true});
  const evidence = p.getByText('Evidence and assumptions', {exact:true});
  assert(!await audit.isVisible());
  await evidence.press('Enter');
  await audit.press('Enter');
  const rate = p.locator('details[open] > p').filter({hasText:'96,000 excess credits'});
  assert(await rate.isVisible());
  assert.match(await rate.innerText(),/96,000 excess credits × USD 0.025 if allowed/);
  await audit.press('Enter');
  await evidence.press('Enter');
  await get('#capacity-outlook').scrollIntoViewIfNeeded();
  await view('forecast');
  await click('[value=save]');
  await p.waitForURL(base+"/capacity/");
  await go('/');
  const [download] = await Promise.all([p.waitForEvent('download'),click('a[href^="/brief/"]')]);
  assert.match(fs.readFileSync(await download.path(),'utf8'),/Net change.*64000.00/);
  await logout();
  await login();
  await go('/capacity/');
  assert.equal(await p.inputValue('#id_growth'),'50');
  await go('/');
  await accept('next.csv');
  assert.match(await p.innerText('h1'),/21,000/);
  await view('return');
  await go('/team/');
  await p.fill('[name=email]',reviewer);
  await click('[value=invite]');
  await view('invited');
  await logout();
  await go('/signup/');
  await p.fill('[name=email]',reviewer);
  await click('.sheet button');
  await followMail(reviewer,'verify');
  await setPassword(reviewer);
  await click('[value=join]');
  assert.match(await p.innerText('h1'),/21,000/);
  assert.equal(await p.locator('#file').count(),0);
  await go('/capacity/');
  assert.equal(await p.inputValue('#id_growth'),'50');
  assert.equal(await p.locator('[value=save]').count(),0);
  await click('[data-growth="25"]');
  assert.match(await p.innerText('#capacity-outlook'),/12,000 credits left/);
  await p.reload();
  assert.equal(await p.inputValue('#id_growth'),'50');
  await view('readonly');
  await logout();
  await login('owner@birch.test');
  assert.equal((await p.request.get(base+brief)).status(),404);
  await go('/capacity/');
  assert.equal(await p.locator('#id_growth').count(),0);
  await logout();
  await login();
  await go('/team/');
  await click('details:has([value=remove]) summary');
  await click('[value=remove]');
  assert.equal(await p.locator('[value=remove]').count(),0);
  await logout();
  await go('/reset/');
  await view('recovery');
  await p.fill('[name=email]',owner);
  await click('button.primary');
  await followMail(owner,'reset');
  await setPassword(owner);
  await login();
  await go('/account/');
  await p.fill('#profile [name=first_name]', 'Alex');
  await click('#profile button');
  await view('account');
  const exported = await (await p.request.get(base+'/account/export/')).json();
  assert.equal(exported.address,owner);
  assert.equal(exported.workspaces.length,1);
  assert.equal(exported.display_name,'Alex');
  await p.fill('#revoke [name=password]',users[owner]);
  await click('#revoke button');
  await go('/delete/');
  await view('delete');
  await p.check('[name=confirm]');
  await click('button.primary');
  await view('cleared');
  assert.equal((await p.request.get(base+brief)).status(),404);
  await go('/capacity/');
  assert.equal(await p.locator('#id_growth').count(),0);
  await go('/workspace/close/');
  await view('workspace-close');
  for (const form of ['#workspace-closure','#closure']) {
    if (form==='#closure') {
      await go('/closure/');
      await view('account-close');
    }
    await p.fill(form+' [name=password]',users[owner]);
    await p.check(form+' [name=confirm]');
    await click(form+' button');
  }
  await p.waitForURL(base+'/login/');
  await p.fill('#username',owner);
  await p.fill('#password',users[owner]);
  await click('button.primary');
  assert(await get('[role=alert]').isVisible());
  assert.deepEqual(errors,[]);
  await p.close();
  if (video) fs.renameSync(await video.path(),path.join(dir,'review-'+width+'.webm'));
}
(async()=>{
  const browser=await pw[engine].launch();
  try {
    if (record && process.env.DEMO_DEVICE === 'mobile') await run(browser,390,844);
    else await run(browser,1440,900);
  } finally {await browser.close();}
})();
