// Inspect a local fictional build. No live participants or network access.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const root = path.resolve(process.argv[2]);
const shots = process.argv[3];
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({reducedMotion: 'reduce'});
    const external = [];
    page.on('request', r => { if (!r.url().startsWith('file:')) external.push(r.url()); });
    await page.addInitScript({path: require.resolve('axe-core/axe.min.js')});
    let scans = 0;
    const inspect = async name => {
      for (const width of [320, 390, 768, 1440]) {
        await page.setViewportSize({width, height:900});
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name+width);
        if (width === 320 || width === 1440) {
          const issues = await page.evaluate(async () => (await axe.run(document, {
            runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
          })).violations.map(v => [v.id,v.nodes[0].target]));
          assert.deepEqual(issues, [], name+width+JSON.stringify(issues));
          if (shots) await page.screenshot({path:path.join(shots,name+width+'.png')});
          scans++;
        }
      }
    };
    for (const name of ['index','key-A','record']) {
      await page.goto(pathToFileURL(path.join(root,name+'.html')).href);
      if (name === 'index') {
        for (const href of await page.locator('[href]').evaluateAll(els => els.map(el => el.getAttribute('href')))) {
          if (href.startsWith('#')) assert.equal(await page.locator(href).count(), 1);
          else assert(fs.statSync(path.join(root,href)).isFile());
        }
        const disclosure = page.getByText('Form A · individual ZIP files',{exact:true});
        await disclosure.focus();
        await page.keyboard.press('Enter');
        await page.keyboard.press('Tab');
        assert.equal(await page.locator(':focus').getAttribute('href'), 'releases/A-start.zip');
        await page.evaluate(() => window.scrollTo(0,0));
      }
      if (shots && name === 'record') await page.pdf({path:path.join(shots,'record.pdf'),format:'A4'});
      await inspect(name);
    }
    const card = execFileSync('unzip',['-p', path.join(root,'releases/A-close.zip'),'Read first.html']);
    await page.setContent(card.toString());
    assert.equal(await page.locator('script,a,form,iframe').count(),0);
    await inspect('card');
    assert.deepEqual(external, []);
    console.log('4 pages × 4 widths, '+scans+' axe checks, keyboard, links and local-only requests passed');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode=1;});
