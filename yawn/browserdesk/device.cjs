// Exercise the operator file twice, without a network or permission to save a bill.
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

(async () => {
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({offline:true, acceptDownloads:false,
      viewport:{width:320,height:650}, hasTouch:true});
    const unexpected = [];
    context.on('request', request => {
      if (!/^(file|blob|data):/.test(request.url())) unexpected.push('network');
    });
    const page = await context.newPage();
    page.on('pageerror', error => unexpected.push(error.message));
    page.on('download', () => unexpected.push('download'));
    await page.goto(pathToFileURL(process.argv[2] || 'reports/device-check.html').href);
    assert.equal(await page.locator('input:visible').count(),0);
    for (let i = 0; i < 2; i++) {
      await page.tap('#run');
      await page.waitForFunction(() => !document.getElementById('run').disabled);
      assert.equal(await page.innerText('#outcome'),'All checks passed',await page.innerText('#explanation'));
      assert.equal(await page.locator('#stepsDone li').count(),7);
      assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth &&
        !localStorage.length && !sessionStorage.length));
      assert.deepEqual(unexpected,[]);
    }
    assert.deepEqual(await context.cookies(),[]);
    console.log('Offline synthetic device diagnostic passed twice without network or downloads');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
