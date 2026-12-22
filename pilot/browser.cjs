// Starts its own disposable fixture. Never point this suite at an existing workspace.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { createInterface } = require('node:readline');

const root = path.resolve(__dirname, '..');
const shots = process.env.SHOTS;
const state = fs.mkdtempSync(path.join(os.tmpdir(), 'yawn-test-'));
const examples = path.join(root, 'examples/pilot');
let server, url, credentials;
async function start() {
  server = spawn(process.env.PYTHON || 'python3', ['-m', 'pilot', '--port', '0'], {
    cwd: root, env: { ...process.env, YAWN_PILOT_DIR: state }, stdio: ['ignore', 'pipe', 'inherit']
  });
  for await (const line of createInterface({input: server.stdout})) {
    const match = line.match(/Local pilot at (http:\/\/127\.0\.0\.1:\d+\/)/);
    if (match) {
      url = match[1];
      credentials = JSON.parse(fs.readFileSync(path.join(state, 'credentials.json')));
      return;
    }
  }
  throw new Error('Local pilot failed to start');
}
async function stop() {
  if (!server || server.exitCode !== null || server.signalCode) return;
  const done = once(server, 'exit');
  server.kill('SIGTERM');
  await done;
}

async function visit(browser, width, slug, role = 'owner') {
  const mobile = width < 600;
  const page = await browser.newPage({viewport: {width, height: mobile ? 844 : 960},
    hasTouch: mobile, isMobile: mobile});
  page.setDefaultTimeout(5000);
  await page.goto(url);
  assert.match(page.url(), /login/);
  const name = slug + '-' + role;
  try {
    await page.getByLabel('Username').fill(name);
    await page.getByLabel('Password').fill(credentials[name]);
    await page.getByLabel('Password').press('Enter');
  } catch {
    throw new Error('Could not complete the sign-in form');
  }
  await page.waitForURL(url);
  await page.getByText(slug === 'aster' ? /Aster Studio/ : /Birch Works/).first().waitFor();
  return page;
}
async function check(page, stage) {
  const { width } = page.viewportSize();
  await page.evaluate(() => document.fonts.ready);
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), stage);
  if (shots) {
    fs.mkdirSync(shots, {recursive:true});
    await page.screenshot({path:path.join(shots, width + '-' + stage + '.png'), fullPage:true});
  }
}
async function download(page, href) {
  const file = page.waitForEvent('download');
  await page.locator(href).click();
  const result = await file;
  return fs.readFileSync(await result.path());
}
async function preview(page, file) {
  await page.getByLabel('Billing export').setInputFiles(file);
  await page.getByRole('button', {name:'Preview export'}).click();
}
async function save(page) {
  await page.locator('[name=scope]').check();
  await page.getByRole('button', {name:'Save period'}).click();
  await page.waitForURL(url);
}
async function signOut(page) {
  await page.getByRole('button', {name:'Sign out'}).click();
  await page.waitForURL(url + 'login/');
  await page.goto(url + 'brief/');
  assert.match(page.url(), /login/);
  await page.close();
}
async function remove(page) {
  await page.getByRole('link', {name:'Delete workspace data'}).click();
  await page.locator('[name=confirm]').check();
  await page.getByRole('button', {name:'Delete workspace data'}).click();
  await page.waitForURL(url);
  assert.equal(await page.locator('#history').count(), 0);
  assert.equal((await page.request.get(url + 'brief/')).status(), 404);
}
async function run(browser, width) {
  await start();
  let a = await visit(browser, width, 'aster');
  await check(a, 'empty');
  assert.equal(await a.locator('#history').count(), 0);
  for (const ext of ['csv', 'xlsx']) {
    const file = await download(a, 'a[href="/example.'+ext+'"]');
    assert(file.equals(fs.readFileSync(path.join(examples, 'aster.' + ext))));
  }
  await preview(a, path.join(examples, 'disputed.csv'));
  assert.match(await a.getByRole('alert').innerText(), /disagrees/);
  assert.equal(await a.locator('[name=scope]').count(), 0);
  await check(a, 'hold');
  await preview(a, path.join(examples, 'aster.csv'));
  await check(a, 'preview');
  await save(a);
  await a.reload();
  assert.match(await a.locator('main').innerText(), /522\.00/);
  await check(a, 'single');
  await signOut(a);
  // Restart with the same state directory. Log in again and reopen saved evidence.
  await stop();
  await start();
  a = await visit(browser, width, 'aster');
  await a.locator('#history a').first().click();
  const first = a.url().slice(url.length);
  assert.match(await a.locator('main').innerText(), /Arithmetic verified/);
  await preview(a, path.join(examples, 'aster.csv'));
  assert.match(await a.locator('main').innerText(), /already saved/);
  await a.goto(url);
  await preview(a, path.join(examples, 'aster.xlsx'));
  await save(a);
  await a.reload();
  const text = await a.locator('main').innerText();
  for (const amount of ['+80.00', '+100.00', '-15.00', '-5.00', '89.75']) assert(text.includes(amount));
  await check(a, 'comparison');
  await a.getByText('Trace the figures').click();
  for (const line of await a.locator('#evidence summary').all()) await line.click();
  assert.match(await a.locator('#evidence').innerText(), /2026-02-03\s+South\s+189.75/);
  await check(a, 'evidence');
  const brief = (await download(a, 'a[href*="brief"]')).toString();
  assert.match(brief, /USD \+80\.00/);
  assert(!/South|North|Harbor|Aster/.test(brief));
  const b = await visit(browser, width, 'birch');
  for (const target of [first, first+'brief/']) assert.equal((await b.request.get(url+target)).status(), 404);
  await preview(b, path.join(examples,'birch.xlsx'));
  await save(b);
  await preview(b, path.join(examples,'birch.csv'));
  assert.match(await b.locator('main').innerText(), /Reported charges only/);
  await save(b);
  await b.reload();
  assert.match(await b.locator('h1').innerText(), /EUR 30.00/);
  assert(!/South|USD/.test(await b.locator('main').innerText()));
  await check(b, 'birch');
  const bPath = await b.locator('#history a').first().getAttribute('href');
  for (const target of [bPath,bPath+'brief/']) assert.equal((await a.request.get(url.slice(0,-1)+target)).status(),404);
  for (const slug of ['aster','birch']) {
    const r = await visit(browser, width, slug, 'reviewer');
    assert.equal(await r.locator('input[type=file],a[href="/delete/"]').count(), 0);
    assert.equal((await r.request.get(url + 'delete/')).status(), 403);
    const handoff = (await download(r, 'a[href*="brief"]')).toString();
    if (slug === 'aster') assert.equal(handoff,brief);
    else assert(handoff.includes('EUR -30.00') && !handoff.includes('USD'));
    await signOut(r);
  }
  await remove(a);
  await b.reload();
  assert.equal(await b.locator('#history a').count(),2);
  await remove(b);
  await signOut(a);
  await signOut(b);
  await stop();
  console.log('PASS · '+width+'px · two businesses, four roles, hold, retry, restart, both orders, trace, brief and deletion');
}

(async () => {
  let browser;
  try {
    browser = await chromium.launch();
    for (const width of [1440, 390, 320]) await run(browser,width);
  } finally {
    if (browser) await browser.close();
    await stop();
    fs.rmSync(state,{recursive:true,force:true});
  }
})().catch(error => {console.error(error);process.exitCode=1});
