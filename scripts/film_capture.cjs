// Capture real screens and CSS-pixel choreography targets. No customer sessions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const output = process.env.FILM_OUTPUT;
assert.equal(process.env.YAWN_DISPOSABLE, fs.realpathSync('.'));
assert(!fs.existsSync('.git') && /^\d+$/.test(process.argv[2]));
const base = 'http://127.0.0.1:' + process.argv[2];

const targets = {
  header:'header', brand:'.brand', label:'main .label', headline:'h1', lead:'.lead',
  sheet:'.sheet', upload:'#upload', file:'#file', precheck:'#precheck', submit:'#upload button',
  choose:'a[href="#file"]', status:'main .note', scope:'[name=scope]', save:'form[action="/save/"] button',
  actions:'main .actions', add:'a[href="#upload"]', brief:'a[href^="/brief/"]', trace:'a[href="#evidence"]',
  drivers:'.drivers', total:'.drivers tfoot', evidence:'#evidence', firstSummary:'#evidence summary',
  secondSummary:'#evidence details:nth-of-type(2) summary', firstTable:'#evidence table',
  secondTable:'#evidence details:nth-of-type(2) table', history:'#history'
};

(async () => {
  const browser = await chromium.launch();
  const scenes = {desktop:{},mobile:{}};
  const scale = 2;
  try {
    const p = await browser.newPage({deviceScaleFactor:scale, reducedMotion:'reduce'});
    p.setDefaultTimeout(10000);
    const capture = async name => {
      for (const [variant,width] of [['desktop',1280],['mobile',390]]) {
        const folder = output+'/'+variant;
        fs.mkdirSync(folder,{recursive:true});
        const viewport = {width,height:800};
        await p.setViewportSize(viewport);
        const scene = await p.evaluate(async selectors => {
          await document.fonts.ready;
          window.scrollTo(0,0);
          const rects = {};
          function record(key,el) {
            if (!el || !el.offsetHeight) return;
            const {x,y,width,height} = el.getBoundingClientRect();
            rects[key] = {x,y,width,height};
          }
          for (const [key,selector] of Object.entries(selectors)) record(key,document.querySelector(selector));
          for (const tr of document.querySelectorAll('.drivers tbody tr')) {
            for (const name of ['South','North','Harbor']) {
              if (tr.cells[0].textContent.includes(name)) record(name.toLowerCase(),tr);
            }
          }
          for (const tr of document.querySelectorAll('#evidence tbody tr')) {
            const date = tr.cells[1].textContent;
            if (date==='2026-01-27') record('firstTues',tr);
            if (date==='2026-02-03') record('secondTues',tr);
          }
          const {scrollWidth,scrollHeight} = document.documentElement;
          return {width:scrollWidth,height:scrollHeight,rects};
        },targets);
        assert.equal(scene.width,width);
        scenes[variant][name] = {...scene,viewport,scale};
        await p.screenshot({fullPage:true,path:folder+'/'+name+'.png',animations:'disabled'});
        fs.writeFileSync(folder+'/scene.json',JSON.stringify(scenes[variant],null,2)+'\n');
      }
    };
    const user = 'owner@aster.test';
    const credentials = JSON.parse(fs.readFileSync('private/enterprise/credentials.json','utf8'));
    await p.goto(base+'/login/');
    await p.fill('[name=username]',user);
    await p.fill('[name=password]',credentials[user]);
    await p.click('button.primary');
    await p.click('[value=open]');
    assert.match(await p.innerText('main'),/Aster Studio/i);
    await capture('empty');
    for (const [ext,total] of [['csv','522.00'],['xlsx','602.00']]) {
      await p.setInputFiles(targets.file,'examples/pilot/aster.'+ext);
      await p.waitForSelector('#precheck[data-kind]');
      await capture(ext==='csv'?'selected':'returning');
      await p.click(targets.submit);
      await p.waitForSelector('#import-result',{timeout:30000});
      assert.equal(await p.innerText('h1'),'USD '+total+' in charges');
      await capture(ext==='csv'?'preview':'second');
      await p.check(targets.scope);
      await capture(ext==='csv'?'confirmed':'secondConfirmed');
      await p.click(targets.save);
      await p.waitForSelector(targets.brief);
      await capture(ext==='csv'?'saved':'comparison');
    }
    assert.match(await p.innerText('h1'),/80.*South.*100/);
    assert.match(await p.innerText('.lead'),/89\.75/);
    for (const summary of await p.locator('#evidence summary').all()) await summary.click();
    assert.match(await p.innerText('#evidence'),/189\.75/);
    await capture('evidence');
    assert(scenes.mobile.evidence.rects.secondTues);
    const [brief] = await Promise.all([p.waitForEvent('download'),p.click(targets.brief)]);
    assert.match(fs.readFileSync(await brief.path(),'utf8'),/Net change.*80/);
    await brief.saveAs(output+'/brief.txt');
  } finally {
    await browser.close();
  }
})();
