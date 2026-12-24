// node public/discovery-check.cjs reports/discovery.html [engine] [screenshots]
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const [file,engine='chromium',out] = process.argv.slice(2);
(async()=>{
  const browser=await require('playwright')[engine].launch();
  try {
    const page=await browser.newPage({reducedMotion:'reduce',offline:engine!=='webkit'});
    const errors=[];
    // WebKit rejects file: navigation in emulated offline mode.
    await page.route(/^https?:/,route=>route.abort());
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(/^https?:/.test(r.url())) errors.push(r.url())});
    await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    const text=id=>page.innerText('#'+id);
    const select=(id,value)=>page.selectOption('#'+id,value);
    const shot=async(name,width)=>{
      if(out && [390,1440].includes(width)) await page.screenshot({path:out+'/'+name+width+'.png',fullPage:true});
    };
    for(const width of [320,390,768,1280,1440,1920]){
      await page.setViewportSize({width,height:width<500?844:960});
      await page.goto(pathToFileURL(file).href);
      await page.evaluate(()=>document.fonts.ready);
      console.log(engine,width,'ready ms',await page.evaluate(()=>Math.round(performance.now())));
      assert.match(await text('plot'),/8d 18h spare/);
      assert.match(await text('plot'),/25 Apr 06:00/);
      await shot('comparison',width);
      await page.evaluate(()=>document.querySelectorAll('details').forEach(d=>d.open=true));
      assert.equal(await page.locator('tbody tr').count(),30);
      assert.match(await text('estimate'),/\$600 to review/);
      assert.match(await text('estimate'),/12.5%/);
      assert.match(await text('benchmark'),/\$79,500 over 13 days/);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      if([390,1440].includes(width)){
        const issues=await page.evaluate(async()=> (await axe.run(document,{
          runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
        })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)]));
        assert.deepEqual(issues,[]);
        await page.locator('#cost').scrollIntoViewIfNeeded();
        if(out) await page.screenshot({path:out+'/calculator'+width+'.png'});
      }
      await page.fill('#retired','60');
      assert.match(await text('estimate'),/cannot exceed/);
      await page.fill('#sheetTime','120');
      await page.fill('#repeat','3');
      assert.match(await text('estimate'),/cost \$180/);
      assert.match(await text('estimate'),/11.5%/);
      await page.fill('#delayCost','120');
      assert.match(await text('estimate'),/12.5%/);
      await page.fill('#false','11');
      assert.match(await text('estimate'),/must fit/);
      await select('threshold','50');
      await select('case','Late surge');
      assert.match(await text('answer'),/provider leaves time/);
      assert.match(await text('plot'),/followed the overrun/);
      await shot('native',width);
      await select('case','Short spike');
      assert.match(await text('next'),/Both alerted/);
      await select('case','Hard cap');
      assert.match(await text('answer'),/cap holds/);
      await select('case','Steady');
      assert.match(await text('answer'),/No overrun/);
      await select('case','Growth');
      await select('delay','24');
      assert.match(await text('plot'),/too late/);
      await select('delay','0');
      await select('response','240');
      await page.fill('#s0','48');
      assert.match(await text('plot'),/No buffer/);
      await page.locator('#reset').press('Enter');
      assert(await page.locator('#case').evaluate(n=>n===document.activeElement));
      await page.locator('#switcher').press('Enter');
      assert.match(await text('desk'),/\$156,000/);
      assert.doesNotMatch(await text('desk'),/at close/);
      await shot('choice',width);
      for (const close of ['208,000','193,500','154,700','215,500','244,200','196,000']){
        await page.locator(close==='193,500'?'#wait':'#check').press('Enter');
        assert((await text('desk')).includes(close+' at close'));
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        if(close==='208,000'){
          assert.match(await text('desk'),/26 Apr 00:00 · 2 days late/);
          assert.match(await text('desk'),/start before 24 Apr 00:00 UTC/);
          await shot('outcome',width);
        }
        await page.locator('#may').press('Enter');
        assert.match(await text('desk'),/175,500/);
        await page.locator('#again').press('Enter');
      }
      await page.locator('#switcher').press('Enter');
      assert(await page.locator('#case').evaluate(n=>n===document.activeElement));
    }
    assert.deepEqual(errors,[]);
    console.log('Discovery passed',engine);
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
