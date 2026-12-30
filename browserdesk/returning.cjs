// Keep one Chromium context open while the parent swaps the loopback inventory.
// Only the parent can change state. No HTTP control route or code inside the app.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {createInterface} = require('node:readline');
const [origin,pin] = process.argv.slice(2);
assert(/^https:\/\/127\.0\.0\.1:\d+$/.test(origin));

(async()=>{
  const browser = await chromium.launch({args:['--ignore-certificate-errors-spki-list='+pin]});
  try {
    const context = await browser.newContext({acceptDownloads:false});
    const failures = [];
    context.on('request',req=>{
      if (/^https?:/.test(req.url()) && (!req.url().startsWith(origin+'/') || req.method()!=='GET'))
        failures.push('unexpected traffic');
    });
    context.on('page',p=>p.on('download',()=>failures.push('download')));
    const pages = await Promise.all(['/', '/?prior=1'].map(async path=>[await context.newPage(),path]));
    const commands = createInterface({input:process.stdin});
    let step = 0;
    for await (const line of commands) {
      const {paused,digest,missing} = JSON.parse(line);
      assert.equal(paused,step%2===1);
      const verify = async (response,status,hash)=>{
        assert.equal(response.status(),status);
        assert.match(response.headers()['cache-control'],/no-store/);
        assert.equal(createHash('sha256').update(await response.body()).digest('hex'),hash);
      };
      for (const [page,path] of pages) {
        // An already loaded page is outside the host's control until navigation.
        if (paused) assert(await page.isVisible('#choose'));
        const response = step ? await page.reload() : await page.goto(origin+path);
        await verify(response,200,digest);
        assert.equal(page.url(),origin+path);
        if (paused) {
          assert.equal(await page.innerText('h1'),'Review paused');
          assert.equal(await page.locator('script,input,a,button').count(),0);
        } else await page.waitForSelector('#choose');
      }
      const fresh = await context.newPage();
      await verify(await fresh.goto(origin+'/'),200,digest);
      for (const suffix of ['', '?prior=1'])
        await verify(await fresh.goto(origin+'/yawn-spend-offline.zip'+suffix),404,missing);
      await fresh.close();
      assert.deepEqual(failures,[]);
      assert.deepEqual(await context.cookies(),[]);
      console.log('verified',++step);
    }
    assert.equal(step,5);
  } finally { await browser.close() }
})().catch(error=>{console.error(error);process.exitCode=1});
