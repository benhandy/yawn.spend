// Only the local stage supervisor invokes this synthetic browser acceptance.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {spawnSync} = require('node:child_process');
const {createInterface} = require('node:readline');
const {chromium} = require('playwright');
const env = process.env, demo = process.argv[2] === 'demo';
assert.equal(env.YAWN_ENV, 'local');
assert.equal(env.YAWN_RUNTIME, 'stage-test');
assert.equal(env.YAWN_FRESH_CHECK, demo ? '0' : '1');
const base = 'http://127.0.0.1:' + Number(env.YAWN_WEB_PORT);
const state = demo ? 'private/stage' : 'private/stage-check';
const input = createInterface({input:process.stdin})[Symbol.asyncIterator]();
async function fault(step) {
  console.log(step);
  assert.equal((await input.next()).value, 'ok');
}
const action = name => 'button[value="'+name+'"]';
const today = new Date().toISOString().slice(0,10);
const day = n => new Date(Date.parse(today)+n*86400000).toISOString().slice(0,10);
const scope = 'Orbit / Research';
const csv = (days, first=4500) => 'date,scope,unit,amount\n'+days.map(i =>
  [day(i-14),scope,'USD',i===0?first:i<7?4500:8000].join(',')+'\n').join('');
const days = Array.from({length:14},(_,i)=>i);
const text = p => p.locator('body').innerText();
async function until(p, pattern) {
  const start = Date.now();
  for (let i=0; i<35; i++) {
    await p.goto(base+'/budget/');
    if (pattern.test(await text(p))) {
      console.error('visible after',Date.now()-start,'ms');
      return;
    }
    await p.waitForTimeout(450);
  }
  throw Error('Missing '+pattern);
}
async function open(p, selector) {
  const item = p.locator(selector).first();
  for(let i=0; i<6 && !await item.isVisible(); i++){
    const closed = item.locator('xpath=ancestor::details[not(@open)]').first();
    await closed.locator(':scope > summary').click();
  }
  await item.scrollIntoViewIfNeeded();
  return item;
}
async function press(p, selector) {
  const item = await open(p, selector);
  await Promise.all([p.waitForNavigation(),item.click()]);
}
async function keyboard(p, locator) {
  await locator.waitFor({state:'visible'});
  for(let tab=0; tab<40; tab++) {
    if(await locator.evaluate(el=>document.activeElement===el)) {
      await Promise.all([p.waitForNavigation(),p.keyboard.press('Enter')]);
      return;
    }
    await p.keyboard.press('Tab');
  }
  throw Error('Control was not in the keyboard order');
}
async function register(p, address, signup=true) {
  await p.goto(base+(signup?'/signup/':'/login/'));
  await view(p,signup?'signup':'login');
  await keyboard(p,p.getByText('Continue with identity provider'));
  await view(p,'identity');
  await keyboard(p,p.getByRole('button',{name:address,exact:true}));
  await view(p,'verify');
  await keyboard(p,p.getByRole('button',{name:'Verify and continue'}));
  await p.waitForURL(base+'/choose/');
}
async function create(p, name) {
  await p.fill('input[name=name]',name);
  await press(p,action('create'));
  assert.ok((await text(p)).includes(name));
}
const seen = new Set();
async function view(p, label) {
  if (seen.has(label)) return;
  seen.add(label);
  console.error('screen',label);
  if (env.STAGE_CAPTURE) await require("./stage_views.cjs")(p,label);
}
(async()=>{
  const b = await chromium.launch();
  let current;
  try {
    const page = async width => {
      const p = await b.newPage({viewport:{width,height:900},reducedMotion:'reduce'});
      if (env.STAGE_CAPTURE) await p.addInitScript({path:require.resolve("axe-core/axe.min.js")});
      p.setDefaultTimeout(7000);
      current = p;
      return p;
    };
    const p = await page(1440);
    await fault('outage');
    await p.goto(base+'/oidc/start/signup/');
    assert.match(await text(p),/provider is unavailable/);
    await view(p,'offline');
    await fault('resume');
    const start = Date.now();
    await p.goto(base+'/login/');
    await view(p,'login');
    await register(p,'owner@orbit.test');
    await view(p,'new');
    await create(p,'Orbit Research');
    await view(p,'empty');
    await p.goto(base+'/budget/');
    for (const [name,value] of Object.entries({scope,limit:'180000',start:day(-14),end:day(15)}))
      await p.fill('form.terms [name='+name+']',value);
    await p.check('[name=agree]');
    await press(p,action('save'));
    await (await open(p,'#schedule-source [name=complete]')).check();
    await p.check('#schedule-source [name=automatic]');
    await view(p,'schedule');
    await press(p,action('source-connect'));
    const download = p.waitForEvent('download');
    await (await open(p,action('source-key'))).click();
    const key = fs.readFileSync(await (await download).path());
    await p.reload();
    await press(p,action('delivery-enable'));
    await open(p,'#source h3');
    await view(p,'inbox');
    function deliver(raw, number, expected=0, credential=key) {
      const file = state+'/demo.csv';
      fs.writeFileSync(file,raw,{mode:0o600});
      const r=spawnSync('python',['-m','enterprise.inbox_publish',file,String(number)],{input:credential});
      assert.equal(r.status,expected,r.stderr.toString());
      return r.stdout.toString();
    }
    await fault('pause');
    deliver(csv(days.slice(0,7)).trimEnd(),1,1);
    assert.match(deliver(csv(days.slice(0,7)),1),/Queued/);
    assert.match(deliver(csv(days.slice(0,7)),1),/Already delivered/);
    await fault('recover');
    await until(p,/31,500/);
    console.error('first result ms',Date.now()-start);
    await view(p,'first');
    deliver(csv([...days.slice(0,7),8]),2);
    await until(p,/Expected |gap or repeated/);
    assert.match(await text(p),/31,500/);
    await open(p,'#source h3');
    assert.match(await p.innerText('.facts'),/Remaining at /);
    assert.doesNotMatch(await p.innerText('.facts'), /Estimated close/);
    await view(p,'late');
    deliver(csv(days),3);
    await until(p,/87,500/);
    await view(p,'warning');
    await (await open(p,'#note')).fill('Check batch volume before the next run.');
    await view(p,'decision');
    await press(p,action('note'));
    await open(p,'#copies ol');
    const receipts = () => p.locator('#copies li').filter({hasText:'Local copy saved'}).allTextContents();
    const issued = await receipts();
    assert.equal(issued.length,2); // reporting gap, then forecast risk
    assert.equal(new Set(issued.map(v=>v.split('Review ')[1].split('\n')[0])).size,2);
    await view(p,'receipt');
    deliver(csv(days,4100),4);
    await until(p,/Review changes|Review before saving|revised day|correction to review/i);
    await (await open(p,'#source [name=corrected]')).check();
    await open(p,'#source-review');
    await view(p,'correction');
    await keyboard(p,p.locator(action('source-accept')));
    await until(p,/87,100/);
    await p.goto(base+'/');
    assert.match(await p.innerText('.day-facts'), /Estimated close[\s\S]+Trend[\s\S]+264,500/);
    assert.match(await p.innerText('.day-reason'), /Daily average .*→ .8,000/);
    assert.match(await p.innerText('.since-summary'), /Correction since review · Recorded spend fell .400\. Forecast method changed/);
    await view(p,'return');
    const evidence = p.locator('.day-facts summary');
    await evidence.first().press('Enter');
    assert.match(await p.innerText('.day-rows'), /4,100/);
    await evidence.first().press('Enter');
    await p.locator('.decision-delta summary').press('Enter');
    assert.match(await p.innerText('.decision-delta'), /4,500 → 4,100/);
    assert.match(await p.innerText('.decision-delta'), /14 days fit a trend[\s\S]+8,000 a day[\s\S]+215,500 to .215,100/);
    await p.locator('.projections a').first().press('Enter');
    await p.waitForSelector('#outlook-proof:visible');
    assert.match(await p.innerText('#outlook-proof'), /264,500[\s\S]+215,100/);
    await p.goto(base+'/');
    await keyboard(p,p.locator('form[action="/logout/"] button').first());
    await p.goto(base+'/login/');
    await keyboard(p,p.getByText('Recover access'));
    await view(p,'recovery');
    await keyboard(p,p.getByText('Continue with identity provider'));
    await keyboard(p,p.getByRole('button',{name:'owner@orbit.test',exact:true}));
    await keyboard(p,p.getByRole('button',{name:'Verify and continue'}));
    await keyboard(p,p.locator(action('open')));
    assert.match(await text(p),/87,100/);
    console.error('keyboard recovery reopened accepted evidence');
    await p.goto(base+'/team/');
    await p.selectOption('select[name=email]', 'reviewer@orbit.test');
    await view(p,'team');
    await press(p,action('invite'));
    const r = await page(390);
    await register(r,'reviewer@orbit.test');
    await view(r,'join');
    await keyboard(r,r.locator(action('join')));
    await r.goto(base+'/budget/');
    assert.match(await text(r),/87,100/);
    assert.equal(await r.locator('#copies, #source button, #note').count(),0);
    await view(r,'reviewer');
    const other = await page(320);
    await register(other,'owner@other.test');
    await create(other,'Horizon Labs');
    await other.goto(base+'/budget/');
    assert.doesNotMatch(await text(other),/Orbit|87,100/);
    current=p;
    await p.goto(base+'/choose/');
    await create(p,'Orbit Production');
    await require('./stage_cycles.cjs')(p,{base,press,open,view,action,until,deliver});
    await p.goto(base+'/choose/');
    assert.match(await text(p),/USD \+2,400 unexplained/);
    await view(p,'portfolio');
    await keyboard(p,p.locator(action('service')));
    assert.match(await text(p),/2,400 unexplained/);
    await p.goto(base+'/choose/');
    await press(p,'form:has-text("Orbit Research") '+action('open'));
    if (demo) return;
    await until(p,/Warning copies · On/);
    await open(p,'#copies ol');
    const before = await receipts();
    assert.deepEqual(before.slice(-2), issued);
    assert.equal(before.length,3); // accepted historical correction
    await fault('restart');
    await p.goto(base+'/budget/');
    assert.match(await text(p),/87,100/);
    await open(p,'#copies ol');
    assert.deepEqual(await receipts(),before);
    await p.goto(base+'/team/');
    await press(p,action('remove'));
    await r.goto(base+'/budget/');
    assert.doesNotMatch(await text(r),/87,100/);
    await p.goto(base+'/delete/');
    await p.check('[name=confirm]');
    await view(p,'delete');
    await press(p,'form[action="/delete/"] button');
    assert.match(await text(p), /Budget monitoring stopped. Accounts, access settings and activity history remain/);
    await view(p,'erased');
    await fault('deleted');
    deliver(csv(days),5,1);
    await p.goto(base+'/budget/');
    assert.doesNotMatch(await text(p),/87,100|Orbit \/ Research/);
    assert.equal(await p.locator('form.terms').count(),1);
    await view(p,'deleted');
  } catch(error) {
    if(env.STAGE_CAPTURE && current) await require("./stage_views.cjs")(current,'failed');
    throw error;
  } finally {
    await b.close();
    process.stdin.destroy();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
