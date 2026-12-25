// Use only with a fresh disposable team demo. Supply URL, demo checkout and optional captures.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const [url, root, out] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(url));
const day = n => new Date(Date.now()+86400000*n).toISOString().slice(0,10);
const scope = 'Birch / compute';
const data = Array.from({length:14}, (_, i)=>day(i-14)+','+scope+',USD,'+(i<7?4500:8000));
const snapshot = 'date,scope,unit,amount\n'+data.join('\n')+'\n';

(async()=>{
 const browser = await chromium.launch();
 try {
  let p;
  async function open() {
   p = await browser.newPage({reducedMotion:'reduce'});
   p.setDefaultTimeout(5000);
   await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
   await p.goto(url);
   await p.locator('[value=birch-owner]').click();
   await p.goto(new URL('/budget/',url).href);
  }
  async function action(name) {
   const button = p.locator('button[value="'+name+'"]');
   if(name==='export')return button.press('Enter');
   // A keyboard press can resolve while the old document still shows a duplicate.
   const response=p.waitForResponse(r=>r.request().method()==='POST' && r.url().endsWith('/budget/'));
   const loaded=p.waitForEvent('load');
   const [posted] = await Promise.all([response, loaded, button.press('Enter')]);
   assert.equal(posted.status(),302,name);
  }
  async function inspect(name) {
   await p.waitForLoadState();
   for (const width of [320,390,768,1280,1440,1920]) {
    await p.setViewportSize({width,height:width<500?844:960});
    await p.evaluate(()=>document.fonts.ready);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
    if (![390,1440].includes(width)) continue;
    await p.locator('#source').evaluate(n=>n.scrollIntoView());
    if (out) await p.screenshot({path:path.join(out,name+width+'.png')});
    const violations = await p.evaluate(async()=> (await axe.run(document,{
     runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
    })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
    assert.deepEqual(violations,[]);
   }
   console.log(name,'six widths and two axe scans passed');
  }
  await open();
  await p.fill('#id_scope',scope);
  await p.fill('#id_limit','180000');
  await p.fill('#id_start',day(-14));
  await p.fill('#id_end',day(15));
  await p.selectOption('#id_interval','1');
  await p.check('#id_catch_up');
  await p.check('#id_agree');
  await action('save');
  await inspect('connect');
  await p.check('#source [name=complete]');
  await p.check('#source [name=automatic]');
  await action('source-connect');
  assert.match(await p.innerText('#source'),/Catch-up enabled/);
  const file = await p.textContent('#source-path');
  const parent = path.resolve(root,'private/team-demo/sources');
  assert.equal(path.dirname(path.dirname(file)),parent);
  assert.match(path.basename(path.dirname(file)),/^[a-f0-9]{32}$/);
  assert.equal(path.basename(file),'usage.csv');
  assert.equal(fs.realpathSync(path.dirname(file)),path.dirname(file));
  assert(!fs.existsSync(file));
  function publish(content) {
   const input=file+'.export.csv';
   fs.writeFileSync(input,content,{mode:0o600,flag:'wx'});
   try {
     execFileSync('python3',['-m','enterprise.publish',input,file],{cwd:root});
   } finally { fs.unlinkSync(input); }
  }
  await inspect('folder');
  await p.context().close();
  publish(snapshot);
  console.log('Browser context closed. Waiting for the minute worker.');
  await new Promise(resolve=>setTimeout(resolve,67000));
  await open();
  assert.match(await p.innerText('main'),/35,500/);
  await inspect('scheduled');
  await action('source-refresh');
  assert.match(await p.innerText('#source'),/No charges added/);
  // Bypass the producer to independently exercise the reader's truncated-file hold.
  fs.writeFileSync(file+'.tmp',snapshot.trim(),{mode:0o600,flag:'wx'});
  fs.renameSync(file+'.tmp',file);
  await action('source-refresh');
  assert.match(await p.innerText('#source'),/newline/);
  assert.equal(await p.locator('[value=export]').count(),0);
  await inspect('held');
  publish(snapshot.replace('4500','4550'));
  await action('source-refresh');
  await inspect('correction');
  await p.goto(new URL('/',url).href);
  assert.match(await p.innerText('.cycle'),/Correction awaiting review/);
  if(out) for (const width of [390,1440]) {
    await p.setViewportSize({width,height:width===390?844:940});
    await p.screenshot({path:path.join(out,'exception'+width+'.png')});
  }
  await p.locator('[href="/budget/#source-review"]').press('Enter');
  await p.waitForSelector('#source-review');
  assert.match(await p.innerText('#source'),/1 revised day · 0 new days/);
  await action('source-reject');
  await action('source-refresh');
  assert.equal(await p.locator('[value=source-accept]').count(),0);
  await action('source-reconsider');
  assert.equal(await p.locator('[value=export]').count(),0);
  await p.check('#source [name=corrected]');
  await action('source-accept');
  assert.match(await p.innerText('main'),/87,550/);
  await p.getByText(/File exceptions ·/).click();
  assert.match(await p.innerText('#source'),/Resolved/);
  await inspect('resolved');
  await action('source-pause');
  await action('source-resume');
  // Resume schedules an immediate worker read. Wait for its new source revision
  // before submitting a version-bound manual refresh and download.
  const status=p.locator('#source > [role=status]');
  for(let i=0;i<12 && !(await status.innerText()).includes('No charges added');i++){
    assert.match(await p.innerText('#source > h3'),/Waiting/);
    await p.waitForTimeout(500);
    await p.reload();
  }
  assert.match(await status.innerText(),/No charges added/);
  assert.match(await p.innerText('main'),/87,550/);
  await action('source-refresh');
  assert.match(await status.innerText(),/No charges added/);
  const download = p.waitForEvent('download');
  await action('export');
  const text = fs.readFileSync(await (await download).path(),'utf8');
  assert.match(text,/Source digest · [a-f0-9]{64}/);
  assert.match(text,/Source corrected · True/);
  if(out) fs.writeFileSync(path.join(out,'scheduled.txt'),text);
  await p.getByText('Disconnect source',{exact:true}).click();
  await action('source-disconnect');
  assert.equal(await p.locator('#source-path').count(),0);
  assert.match(await p.innerText('main'),/87,550/);
  fs.unlinkSync(file);
  console.log('Source journey passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
