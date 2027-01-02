// Synthetic OIDC stage in an isolated checkout. Never point this at a live workspace.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {env} = process;
assert.equal(env.YAWN_DISPOSABLE, process.cwd());
assert.equal(fs.existsSync('.git') || fs.existsSync('../.git'), false);
assert.equal(fs.existsSync('private/stage/supervisor'), true);
const base = 'http://127.0.0.1:' + Number(env.YAWN_WEB_PORT);
const engine = process.argv[2] || 'chromium';
assert(['chromium', 'firefox', 'webkit'].includes(engine));
const signup = process.argv.includes('--new');
const role = 'reviewer@orbit.test';
const open = async (page, link) => {
  await Promise.all([page.waitForNavigation(), link.press('Enter')]);
};
async function authenticate(page, email) {
  await page.goto(base + (signup ? '/signup/' : '/login/'));
  await open(page, page.getByText('Continue with identity provider'));
  await open(page, page.getByRole('button', {name:email, exact:true}));
  await open(page, page.getByRole('button', {name:'Verify and continue'}));
  await page.waitForURL(base + '/choose/');
}
async function inspect(page, name) {
  for (const width of [1440, 1024, 768, 390, 320]) {
    await page.setViewportSize({width, height:920});
    await page.evaluate(() => document.fonts.ready);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      'Overflow at ' + width);
    if ([1440,390].includes(width)) {
      if (env.STAGE_CAPTURE) {
        await page.screenshot({path:env.STAGE_CAPTURE+'/'+engine+'-'+name+width+'.png', fullPage:true});
      }
      const violations = await page.evaluate(async () => (await axe.run(document, {
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v => [v.id,v.nodes.map(n => n.target)]));
      assert.deepEqual(violations, []);
    }
  }
  await page.setViewportSize({width:1440,height:920});
}
async function run(browser) {
  const start = Date.now();
  const owner = await browser.newPage({reducedMotion:'reduce'});
  const reviewer = await browser.newPage();
  owner.setDefaultTimeout(9000);
  reviewer.setDefaultTimeout(9000);
  await owner.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  await authenticate(owner,'owner@orbit.test');
  if (signup) await owner.fill('input[name=name]','Orbit Research');
  await open(owner, owner.locator(signup ? '[value=create]' : '[value=open]').first());
  await open(owner, owner.getByRole('link',{name:'Team',exact:true}));
  await owner.selectOption('[name=email]',role);
  await open(owner, owner.locator('button[value=invite]'));
  await authenticate(reviewer,role);
  await open(reviewer, reviewer.locator('button[value=join]'));
  assert.equal((await reviewer.goto(base+'/administration/')).status(),403);
  await open(owner, owner.getByText('Review access and audit history', {exact:false}));
  await owner.reload();
  assert.match(await owner.innerText('.seat:has(details)'),/Downloads blocked/);
  await inspect(owner,'initial');
  const change = async action => {
    await owner.locator('.seat summary').press('Enter');
    await owner.selectOption('.seat select',action);
    await owner.locator('.seat [name=confirm]').press('Space');
    await open(owner, owner.locator('.seat button'));
  };
  await change('allow');
  await owner.locator('.check-access input[type=checkbox]').press('Space');
  await open(owner, owner.locator('[value=review]'));
  assert.match(await owner.innerText('.check-access'),/Review recorded/);
  await change('block');
  await owner.selectOption('[name=group]','Access');
  await open(owner, owner.locator('.audit-filters button'));
  await inspect(owner,'filtered');
  const result = owner.waitForEvent('download');
  await owner.getByText('Download matching JSON',{exact:false}).press('Enter');
  const body = fs.readFileSync(await (await result).path(),'utf8');
  assert.doesNotMatch(body,/@|Orbit|password|token/);
  const data = JSON.parse(body);
  assert.equal(data.schema,'yawn.activity.v1');
  assert(data.events.some(e=>e.action==='Brief downloads blocked' && e.actor && e.subject));
  await change('remove');
  assert.equal((await reviewer.goto(base+'/cases/')).status(),403);
  console.log(JSON.stringify({engine,signup,elapsed_ms:Date.now()-start,exported:data.events.length,removed:true}));
}
(async () => {
  const launch = engine === 'webkit' ? {executablePath:env.YAWN_TEST_WEBKIT} : {};
  const browser = await require('playwright')[engine].launch(launch);
  try { await run(browser); } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode=1;});
