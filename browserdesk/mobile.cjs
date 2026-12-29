// Run against the exact single file distributed inside the offline ZIP.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const engine = process.argv[2] || 'chromium';
const url = pathToFileURL(path.resolve(process.argv[3] || 'reports/analyzer-release/on-device.html')).href;

async function review(browser, width) {
  const p = await browser.newPage({
    viewport:{width,height:width===320?568:860},isMobile:true,hasTouch:true,
    deviceScaleFactor:2,reducedMotion:'reduce',offline:engine!=='webkit'
  });
  const faults = [];
  p.on('pageerror',()=>faults.push('page error'));
  p.on('request',r=>{if (!/^(file|blob|data):/.test(r.url())) faults.push('unexpected request')});
  async function check(id) {
    await p.locator('#'+id).waitFor();
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),id);
  }
  await p.goto(url);
  await check('choose');
  await p.setInputFiles('#files',['examples/enterprise-v1/previous.csv','examples/enterprise-v1/current.xlsx']);
  await check('confirm');
  await p.tap('#confirm');
  await check('total');
  assert.equal(await p.innerText('#total'),'USD 312,000');
  await p.tap('#cite');
  await p.locator('#proof td').first().waitFor();
  await check('proof');
  assert.equal(await p.locator('#proof tr:has(td)').count(),168);
  await p.setInputFiles('#files',{name:'incomplete.xlsx',mimeType:'application/octet-stream',buffer:Buffer.from('PK')});
  await check('problem');
  assert.match(await p.innerText('#problem'),/values-only XLSX/);
  assert.equal(await p.innerText('#total'),'USD 312,000');
  const [next] = await Promise.all([p.waitForEvent('filechooser'),p.tap('#another')]);
  await next.setFiles('examples/enterprise-v1/next.csv');
  await check('confirm');
  await p.tap('#confirm');
  await check('total');
  assert.equal(await p.innerText('#total'),'USD 291,000');
  assert.match(await p.innerText('#change'),/312,000/);
  await p.tap('#clear');
  await p.tap('button[value=clear]');
  await check('start');
  assert(await p.evaluate(()=>!active && !pending && !worker));
  assert.deepEqual(faults,[]);
  await p.close();
  console.log(engine,width,'touch, comparison, sources, archive hold, third period and Clear passed');
}

(async()=>{
  const browser = await require('playwright')[engine].launch();
  try {
    for (const width of [320,390,430,768]) await review(browser,width);
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
