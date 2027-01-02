// Capture real screens and CSS-pixel choreography targets. No customer sessions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const output = process.env.FILM_OUTPUT;
assert.equal(process.env.YAWN_DISPOSABLE, fs.realpathSync('.'));
assert(!fs.existsSync('.git') && !fs.existsSync('../.git') && /^\d+$/.test(process.argv[2]));
const base = 'http://127.0.0.1:' + process.argv[2];

const targets = {
  billPair:'.bill-pair', providerLink:'a[href="#provider-charges"]', contribution:'.contribution',
  fits:'.capacity-shortcuts button[data-growth="25"]', cost:'#capacity-outlook [data-value="cost"]',
  keyLine:'.planning-link', capacityLink:'.planning-link a',
  header:'header', brand:'.brand', label:'main .label', headline:'h1', lead:'.lead',
  sheet:'.sheet', upload:'#upload', file:'#file', precheck:'#precheck', submit:'#upload button',
  choose:'a[href="#file"]', status:'main .note', scope:'[name=scope]', save:'form[action="/save/"] button',
  actions:'main .actions', add:'a[href="#upload"]', brief:'a[href^="/brief/"]', trace:'a[href="#matched"]',
  drivers:'.drivers', total:'.drivers tfoot', evidence:'#evidence', firstSummary:'#evidence summary',
  secondSummary:'#evidence details:nth-of-type(2) summary', firstTable:'#evidence table',
  secondTable:'#evidence details:nth-of-type(2) table', history:'#history', matched:'#matched', pair:'#matched table', key:'#brief-key',
  form:'form[action="/save/"]', growth:'#id_growth', outlook:'#capacity-outlook',
  balance:'.credit-balance', legend:'.capacity-key', plan:'.capacity-spread section', sliderLabel:'label[for=id_growth]', forecast:'#cycle-table table'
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
    for (const [ext,total] of [['csv','248000'],['xlsx','312000']]) {
      await p.setInputFiles(targets.file,'examples/enterprise-v1/'+(ext==='csv'?'previous.csv':'current.xlsx'));
      await p.waitForSelector('#precheck[data-kind]');
      await capture(ext==='csv'?'selected':'returning');
      await p.click(targets.submit);
      await p.waitForSelector('#import-result',{timeout:30000});
      assert((await p.innerText('h1')).replaceAll(',','').includes(total));
      await capture(ext==='csv'?'preview':'second');
      await p.check(targets.scope);
      await capture(ext==='csv'?'confirmed':'secondConfirmed');
      await p.click(targets.save);
      await p.waitForSelector(targets.brief);
      await capture(ext==='csv'?'saved':'comparison');
    }
    assert.match((await p.innerText('main')).replaceAll(',',''),/64000[\s\S]*78000/);
    await p.click(targets.providerLink);
    await p.waitForSelector('#provider-charges:visible');
    await p.click(targets.trace);
    await capture('matched');
    for (const summary of await p.locator('#evidence summary').all()) await summary.click();
    assert.match((await p.innerText('#evidence')).replaceAll(',',''),/23200/);
    await capture('evidence');
    const [brief] = await Promise.all([p.waitForEvent('download'),p.click(targets.brief)]);
    assert.match(fs.readFileSync(await brief.path(),'utf8'),/Net change.*64000/);
    await brief.saveAs(output+'/brief.txt');
    await p.click(targets.capacityLink);
    await p.waitForSelector(targets.growth);
    await p.locator('#cycle-table summary').click();
    await capture('capacity');
    for (let growth=5;growth<=50;growth+=5) {
      await p.locator(targets.growth).press('ArrowRight');
      assert.equal(await p.inputValue(targets.growth),String(growth));
      await p.locator(targets.growth).blur();
      await capture('growth'+growth);
    }
    assert.match(await p.innerText(targets.outlook),/2,400/);
    await p.click(targets.fits);
    assert.equal(await p.inputValue(targets.growth),'25');
    assert.match(await p.innerText(targets.outlook),/12,000 credits left/);
    await capture('fit');
  } finally {
    await browser.close();
  }
})();
