// Exercise the distributed document using actual browser chooser and download events.
// No page-side test hooks or server. OS picker dialogs are not automated.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const channels = process.argv.slice(3);
const location = path.resolve(process.argv[2] || 'reports/distribution.html');
const root = 'examples/enterprise-v1/';
const feb = {name:'previous.csv.gz',mimeType:'application/gzip',
  buffer:require('node:zlib').gzipSync(fs.readFileSync(root+'previous.csv'))};
const mar = {name:'current.xlsx',mimeType:'application/octet-stream',buffer:fs.readFileSync(root+'current.xlsx')};
const next = root+'next.csv';
const sizes = [[1024,768],[1280,720],[1366,768],[1440,900],[1512,982],[1920,1080],[2560,1440]];

async function verify(browser) {
  const page = await browser.newPage({offline:true,acceptDownloads:true,reducedMotion:'reduce'});
  const unexpected = [];
  page.on('request',r=>{if(!/^(file|blob|data):/.test(r.url()))unexpected.push('network')});
  page.on('pageerror',e=>unexpected.push(e.message));
  const find = id=>page.locator('#'+id);
  const enter = id=>find(id).press('Enter');
  const pick = async (id,...files)=>{
    const chooser = page.waitForEvent('filechooser');
    await enter(id);
    await (await chooser).setFiles(files);
  };
  const download = async (id,held=false)=>{
    const pending = page.waitForEvent('download');
    await enter(id);
    if (held) {
      assert.equal(await page.evaluate(()=>document.activeElement.id),'cancelExport');
      await enter('proceed');
    }
    const item = await pending;
    return {name:item.suggestedFilename(),mimeType:'text/plain',buffer:fs.readFileSync(await item.path())};
  };
  const confirm = async total=>{
    await find('confirm').waitFor();
    assert(!await find('total').isVisible());
    await enter('confirm');
    await find('total').waitFor();
    assert.equal(await find('total').innerText(),'USD '+total);
  };
  const clear = async ()=>{
    await enter('clear');
    await page.locator('[value=clear]').press('Enter');
    await find('choose').waitFor();
    assert.doesNotMatch(await page.textContent('main'),/312,000|291,000|248,000/);
  };
  const capture = async (name,all=false)=>{
    for(const [width,height] of (all?sizes:[[1366,768]])){
      await page.setViewportSize({width,height});
      await page.evaluate(()=>document.fonts.ready);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
      if(process.env.DESKTOP_SHOTS) await page.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok()))));
      if(process.env.DESKTOP_SHOTS) await page.screenshot({path:path.join(process.env.DESKTOP_SHOTS,name+width+'.png')});
    }
    await page.setViewportSize({width:1366,height:768});
  };
  await page.goto(pathToFileURL(location).href);
  await capture('entry',true);
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'skip');
  await page.keyboard.press('Enter');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'choose');
  await pick('choose',mar,feb);
  await find('confirm').waitFor();
  await capture('scope');
  await confirm('312,000');
  await capture('result',true);
  await page.setViewportSize({width:1280,height:720});
  await enter('plan');
  assert(await find('back').evaluate(el=>el.getBoundingClientRect().top>=0));
  assert(await page.locator('#planner h1').evaluate(el=>el===document.activeElement));
  if(process.env.DESKTOP_SHOTS) await page.screenshot({path:path.join(process.env.DESKTOP_SHOTS,'capacity1280.png')});
  await enter('back');
  assert.equal(await find('total').innerText(),'USD 312,000');
  await page.setViewportSize({width:1366,height:768});
  await enter('trace');
  await capture('providers');
  await page.getByRole('button',{name:/17 Mar 2026 .*Row 50/}).press('Enter');
  assert.match(await page.locator('#proof .marked').innerText(),/2026-03-17.*South.*23,200/);
  assert(await page.locator('#proof .marked').evaluate(el=>{
    const view=el.closest('.ledger'), header=view.querySelector('thead th');
    return el.getBoundingClientRect().top>=header.getBoundingClientRect().bottom-1 &&
      el.getBoundingClientRect().bottom<=view.getBoundingClientRect().bottom+1;
  }));
  await capture('reference');
  await enter('cite');
  assert.match(await page.evaluate(()=>document.activeElement.textContent),/312,000/);
  await capture('rows');
  assert.equal(await page.locator('#proof td').count(),672);
  await enter('prepare');
  await capture('brief');
  // A controller can cross-check the brief against the evidence they opened.
  assert.equal(await page.locator('#proof tr:visible').count(),170);
  const short = (await download('executive')).buffer.toString();
  assert.match(short,/17 Mar 2026 · Row 50/);
  assert.match(short,/matched by the reviewer/);
  assert.doesNotMatch(short,/2026-03-17 · South|Provider evidence/);
  const original = await download('download');
  assert.match(original.buffer.toString(),/Row 50 · 2026-03-17 · South/);
  await page.locator('#keep summary').press('Enter');
  await capture('save');
  const saved = await download('save');
  assert.equal(saved.name,'billing-sources.yawn');
  await clear();
  await page.reload();
  await pick('reopen',saved);
  await confirm('312,000');
  await capture('return');
  await pick('another',feb);
  await find('problem').waitFor();
  await capture('recovery');
  assert.equal(await find('total').innerText(),'USD 312,000');
  await enter('prepare');
  assert.deepEqual((await download('download',true)).buffer,original.buffer);
  await pick('recover',next);
  await confirm('291,000');
  await capture('third');
  await enter('prepare');
  const last=(await download('download')).buffer.toString();
  assert.match(last,/291,000/);
  assert.match(last,/312,000/);
  assert.doesNotMatch(last,/248,000/);
  await clear();
  assert.deepEqual(unexpected,[]);
  assert.deepEqual(await page.context().cookies(),[]);
}
(async()=>{
  console.log(process.platform,createHash('sha256').update(fs.readFileSync(location)).digest('hex'));
  for (const channel of channels.length?channels:['chromium']){
    const browser=await chromium.launch(channel==='chromium'?{}:{channel});
    try {
      await verify(browser);
      console.log(channel,browser.version(),'offline desktop return, downloads and recovery passed');
    } finally { await browser.close(); }
  }
})().catch(e=>{console.error(e);process.exitCode=1});
