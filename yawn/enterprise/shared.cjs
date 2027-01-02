// Ordinary first-party navigation between two loopback replicas of the same app.
const assert = require('node:assert/strict');
const fs = require('node:fs');
assert.equal(process.env.YAWN_DISPOSABLE, fs.realpathSync('.'));
assert(!fs.existsSync('.git') && !fs.existsSync('../.git'));
const [a,b] = process.argv.slice(2).map(port => {
  assert(/^\d+$/.test(port));
  return 'http://127.0.0.1:'+port;
});
const password = require('node:crypto').randomBytes(22).toString('hex')+'X!';
async function register(page) {
  await page.goto(a+'/signup/');
  await page.click('#sample-address button');
  await page.goto(b+'/mail/');
  const address = await page.innerText('#sample-email');
  await page.click('#verify-sample');
  await page.fill('[name=new_password1]',password);
  await page.fill('[name=new_password2]',password);
  await page.click('.sheet button');
  return address;
}
(async()=>{
  const browser = await require('playwright').chromium.launch();
  try {
    const p = await browser.newPage();
    const address = await register(p);
    await p.waitForURL(b+'/choose/');
    await p.goto(a+'/choose/');
    await p.fill('[name=name]','Studio');
    await p.click('[value=create]');
    await p.waitForURL(a+'/');
    await p.waitForLoadState('domcontentloaded');
    await p.setInputFiles('#file','examples/enterprise-v1/previous.csv');
    await p.waitForSelector('#precheck[data-kind]');
    assert.equal(await p.getAttribute('#precheck','data-kind'),'checked');
    await p.click('#upload button');
    await p.waitForSelector('#import-result');
    await p.check('[name=scope]');
    await p.click('form[action="/save/"] button');
    await p.waitForSelector('#history');
    await p.goto(b+'/');
    assert.match(await p.innerText('main'),/248,000/);
    const q = await browser.newPage();
    assert.equal((await q.goto(b+'/signup/')).status(),503);
    assert.equal(await q.locator('#sample-address').count(),0);
    assert.match(await q.innerText('h1'), /Registration is paused/);
    await q.goto(b+'/login/');
    await q.fill('#username',address);
    await q.fill('#password',password);
    await q.click('button.primary');
    await q.waitForURL(b+'/choose/');
    await p.goto(a+'/account/');
    await p.fill('#revoke [name=password]',password);
    await p.click('#revoke button');
    await p.waitForURL(a+'/account/');
    await q.goto(b+'/account/');
    assert(q.url().startsWith(b+'/login/'));
    await p.goto(b+'/account/');
    assert.equal(p.url(),b+'/account/');
    console.log('Two web processes passed verification, import, cohort cap and revocation');
  } finally {await browser.close();}
})().catch(e=>{ console.error(e); process.exitCode=1; });
