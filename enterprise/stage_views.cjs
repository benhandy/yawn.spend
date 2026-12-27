// Optional synthetic screenshots. Never record issuer URLs, session state or file downloads.
const fs = require('node:fs'), path = require('node:path');
const stats = {};
module.exports = async function capture(page, name) {
  const dir = process.env.STAGE_CAPTURE;
  if (!path.isAbsolute(dir)) throw Error('Use an absolute screenshot directory');
  fs.mkdirSync(dir,{recursive:true, mode:0o700});
  const prior = page.viewportSize(), scroll = await page.evaluate(()=>scrollY);
  await page.evaluate(()=>document.fonts.ready);
  if (!await page.evaluate(()=>!!window.axe))
    await page.addScriptTag({path:require.resolve('axe-core/axe.min.js')});
  for (const width of [320,390,768,1024,1280,1440,1920]) {
    await page.setViewportSize({width,height:width<700?844:900});
    const anchor = {correction:'#source-review',inbox:'#source',late:'#source',receipt:'#copies',
      decision:'#decision-form', schedule:'#schedule-source'}[name];
    if (anchor) await page.locator(anchor).evaluate(el=>el.scrollIntoView({block:'start'}));
    await page.waitForTimeout(75);
    const result = await page.evaluate(()=>[document.documentElement.scrollWidth-innerWidth]);
    if ([390,1440].includes(width)) {
      result.push(await page.evaluate(async()=>(await axe.run({
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v=>[v.id,v.nodes[0].target])));
    }
    stats[name+width]=result;
    if(result[0]||result[1]?.length) console.error(name,width,result);
    await page.screenshot({path:path.join(dir,name+width+'.png')});
    if (width===390) await page.screenshot({path:path.join(dir,name+'-long.png'),fullPage:true});
  }
  fs.writeFileSync(path.join(dir,'stats.json'),JSON.stringify(stats));
  await page.setViewportSize(prior);
  await page.evaluate(y=>scrollTo(0,y),scroll);
};
