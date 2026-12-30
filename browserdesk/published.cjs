// Exercise the same local, checksum-pinned published examples through the real file picker.
// No URLs are opened apart from the local analyzer. No downloaded content executes as code.
const {execFileSync} = require('node:child_process');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const [html, folder] = process.argv.slice(2);
const examples = JSON.parse(execFileSync('python3',['-B','-c',`
from browserdesk.published_examples import examples
from pathlib import Path
import json, sys
print(json.dumps({n:b.decode() for n,b,_,_ in examples(Path(sys.argv[1]))}))
`,folder],{encoding:'utf8'}));
async function check(browser) {
  const page = await browser.newPage({offline:true,reducedMotion:'reduce'});
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())});
  await page.goto(pathToFileURL(html).href);
  const pick = async(id,file)=>{
    const [chooser] = await Promise.all([page.waitForEvent('filechooser'),page.click('#'+id)]);
    await chooser.setFiles(file);
    await page.waitForSelector('#work:not([inert])');
  };
  const load = (id,name)=>pick(id,{name:'original.json',mimeType:'application/json',buffer:Buffer.from(examples[name])});
  for (const name of ['daily','daily-api']) {
    await load(name==='daily'?'choose':'replace',name);
    assert.equal(await page.innerText('#total'),'USD 0.054');
    assert.equal(await page.isVisible('#checkInvoice'),false);
    assert.equal(await page.isVisible('#setLimit'),false);
    assert.match(await page.innerText('#period'),/17 Dec 2026/);
    console.log(name,'USD 0.054, invoice and budget controls unavailable');
  }
  for (const [name,reason] of [['grouped',/ungrouped/],['manifest-only',/manifest/],['usage-page',/another page/]]) {
    await load('replace',name);
    assert.match(await page.innerText('#problem'),reason);
    assert.equal(await page.innerText('#total'),'USD 0.054');
    console.log(name,'held without replacing accepted source');
  }
  // This local fixture is unrelated to the published example. The example must fail
  // on its own unsupported shape, before any values are matched.
  await pick('replace','evaluation/multi95/example/azure.csv');
  for (const [name,reason] of [['api-wrapper',/wrapper/],['rebill',/Rebilling/]]) {
    await load('checkInvoice',name);
    assert.match(await page.innerText('#problem'),reason);
    assert.equal(await page.isVisible('#invoice'),false);
    assert.equal(await page.innerText('#total'),'USD 180,000');
    console.log(name,'held before a comparison');
  }
  assert.deepEqual(errors,[]);
}
(async()=>{
  const browser = await require('playwright').chromium.launch();
  try {await check(browser);} finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
