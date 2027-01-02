// Exercise the actual preflight script without sending any source to a server.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require('playwright');

(async()=>{
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('request',()=>errors.push('Unexpected network request'));
    const folder = path.resolve(__dirname,'../enterprise/templates');
    const form = fs.readFileSync(path.join(folder,'preflight.html'),'utf8').split('<script')[0];
    await page.setContent('<form id="upload"><input id="file" type="file"><div id="precheck"></div><button>Preview</button></form>'+form);
    const {files,rules} = JSON.parse(fs.readFileSync(0,'utf8'));
    await page.locator('#precheck').evaluate((el,value)=>{el.dataset.rules=value;}, rules);
    await page.addScriptTag({path:path.join(folder,'preflight.js')});
    const signals = [];
    for(const {ext,body} of files) {
      await page.setInputFiles('#file',{name:'source.'+ext,mimeType:'application/octet-stream',buffer:Buffer.from(body,'base64')});
      await page.waitForSelector('#precheck[data-kind]',{timeout:4000});
      signals.push(await page.getAttribute('#precheck','data-kind'));
    }
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify(signals));
  } finally {await browser.close();}
})().catch(error=>{console.error(error); process.exitCode=1;});
