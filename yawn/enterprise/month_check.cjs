// Disposable Cedar only, after reset. Browser timings measure availability, never comprehension.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const [base,out] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
(async()=>{
  const browser = await require('playwright').chromium.launch();
  const context = await browser.newContext({reducedMotion:'reduce',hasTouch:true});
  const p = await context.newPage();
  try {
    p.setDefaultTimeout(10000);
    await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    const act = x => p.locator('button[value="'+x+'"]').press('Enter');
    const main = () => p.innerText('main');
    const snap = async name => {
      await p.waitForLoadState('load');
      for (const width of [320,390,768,1280,1440,1920]) {
        await p.setViewportSize({width,height:width<500?844:950});
        // Wait for the responsive header and scroll anchor to settle before
        // measuring controls. Leave the open evidence dialog at its reading position.
        const targets = await p.evaluate(async()=>{
          const frame = ()=>new Promise(resolve=>requestAnimationFrame(resolve));
          await document.fonts.ready;
          await frame();
          if (!document.querySelector('dialog[open]')) window.scrollTo({top:0,behavior:'instant'});
          await frame();
          await frame();
          return [...document.querySelectorAll('header nav a')].map(a=>{
            const {width,height}=a.getBoundingClientRect();
            return [a.textContent.trim(),width,height];
          });
        });
        assert(targets.length && targets.every(([,w,h])=>w>=44 && h>=44),
          name+' '+width+' navigation targets '+JSON.stringify(targets));
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth), name+' '+width);
        if (![390,1440].includes(width)) continue;
        if(out)await p.screenshot({path:out+'/'+name+width+'.png',fullPage:!await p.isVisible('dialog')});
        const issues = await p.evaluate(async()=> (await axe.run(document,{
          runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
        })).violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]));
        assert.deepEqual(issues,[],name+' '+width+' '+JSON.stringify(issues));
      }
      console.log(name,'six widths and two axe scans passed');
    };
    const add = async stage => {
      if(!await p.isVisible('#upload'))await p.click('a[href="#another"]');
      const t=performance.now();
      await p.click('[data-sample='+stage+']');
      await p.waitForSelector('[value=save]');
      await p.check('[name=confirm]');
      await act('save');
      await p.waitForSelector('.journal');
      console.log(stage,'sample through save (ms)',Math.round(performance.now()-t));
    };
    await p.goto(base);
    await act('cedar-monthly');
    await p.waitForSelector('#upload');
    await snap('empty');
    await add('march');
    await p.click('a[href="#another"]');
    const dir=process.env.DELIVERY;
    assert(dir);
    await p.setInputFiles('#upload input[type=file]',['manifest.json','part0.csv.gz','part1.csv.gz'].map(x=>dir+'/'+x));
    await act('preview');
    await p.waitForSelector('[role=alert]');
    assert.match(await main(),/Saved evidence is unchanged/);
    await snap('missing');
    assert.equal(await p.locator('#selection li').count(),3);
    assert.doesNotMatch(await main(),/139,500/);
    const append = async path => {
      const chooser = p.waitForEvent('filechooser');
      await p.getByRole('button',{name:'Add files'}).press('Enter');
      await (await chooser).setFiles(path);
    };
    await append(dir+'/part2.csv.gz');
    const invoicePath=__dirname+'/../evaluation/multi95/example/azure.json';
    await append({name:'wrong.json',mimeType:'application/json',
      buffer:Buffer.from(fs.readFileSync(invoicePath,'utf8').replaceAll('BP-444','BP-445'))});
    await act('preview');
    await p.getByText(/Different billing profile/).waitFor();
    assert.equal(await p.locator('#selection li').count(),5);
    assert.equal(await p.locator('[value=save]').count(),0);
    await snap('profile');
    await p.getByRole('button',{name:'Remove wrong.json from selection'}).press('Enter');
    await append(invoicePath);
    await act('preview');
    await p.waitForSelector('[value=save]');
    assert.match(await main(),/Billing identity matches/);
    assert.match(await main(),/0 USD difference/);
    await snap('paired');
    await p.getByText('Discard preview').press('Enter');
    await p.waitForSelector('.journal');
    assert.match(await main(),/March 2025/);
    await add('april');
    assert.match(await main(),/7,240 USD difference/);
    assert.match(await main(),/April 16/);
    await snap('gap');
    await p.locator('.chapters').press('ArrowRight');
    assert.equal(await p.locator(".journal .spread:visible").count(),1);
    assert(await p.isVisible("#ai"));
    await snap('direct');
    await p.locator('#next').press('Enter');
    assert.match(await p.innerText('#change'),/45.2% higher/);
    assert.match(p.url(),/#change$/);
    const linked=await p.context().newPage();
    await linked.goto(await p.locator('#inspect').evaluate(a=>a.href));
    assert.equal(await linked.locator('#proof .charge').count(),30);
    await linked.close();
    await snap('movement');
    const t=performance.now();
    await p.locator('#inspect').press('Enter');
    await p.waitForSelector('#proof .charge');
    console.log('first row ms',Math.round(performance.now()-t));
    assert.equal(await p.locator('#proof .charge').count(),30);
    assert.equal(await p.locator('#proof .charge:visible').count(),2);
    await snap('drawer');
    await p.locator('#proof .other-rows > summary').press('Enter');
    assert.equal(await p.locator('#proof .charge:visible').count(),30);
    await p.locator('a[href*="side=prior"]').first().press('Enter');
    await p.getByText(/march.csv.gz · CSV row 32/).waitFor();
    assert.equal(await p.locator('#proof .charge').count(),31);
    await p.keyboard.press('Escape');
    await p.waitForFunction(()=>!document.querySelector("dialog").open && !history.state?.evidence);
    console.log("after Escape",p.url(),await p.evaluate(()=>document.activeElement.id));
    await p.locator("#inspect:focus").waitFor();
    assert(await p.locator('#inspect').evaluate(e=>e===document.activeElement));
    await p.locator('#next').press('Enter');
    assert.equal(await p.locator('#driver .run rect').count(),30);
    await snap('shift');
    await p.click('#inspect');
    await p.waitForSelector('#proof');
    await p.goBack();
    await p.waitForSelector('dialog',{state:'hidden'});
    assert(await p.isVisible('#driver'));
    await p.setViewportSize({width:390,height:844});
    await p.locator('.chapters').scrollIntoViewIfNeeded();
    const cdp=await p.context().newCDPSession(p);
    for(const [type,x] of [['touchStart',300],['touchMove',65],['touchEnd',0]]){
      await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:x?[{x,y:390}]:[]});
    }
    assert(await p.isVisible('#infrastructure'));
    await p.click('a[href="#overview"]');
    assert(await p.locator('#overview .entry').first().isVisible());
    await p.emulateMedia({media:'print'});
    assert.equal(await p.locator('.spread:visible').count(),7);
    await p.emulateMedia({media:'screen'});
    await p.getByText('Correct invoice',{exact:true}).press('Enter');
    await p.setInputFiles('form:has([value=invoice]) input[type=file]',__dirname+'/../evaluation/multi95/example/azure.json');
    await act('invoice');
    await p.check('[name=corrected]');
    await p.check('[name=confirm]');
    await act('match');
    await p.waitForSelector('.journal');
    assert.match(await main(),/0 USD difference/);
    await snap('resolved');
    await add('may');
    assert.match(await main(),/6,500 USD/);
    await snap('following');
    const file = p.waitForEvent('download');
    await act('export');
    const brief = fs.readFileSync(await (await file).path(),'utf8');
    assert.match(brief,/Cedar Research.*Fictional/);
    assert.match(brief,/Prior direct AI.*180000 USD · v2/);
    assert.match(brief,/Pretax less report 0/);
    if(out)fs.writeFileSync(out+'/following.txt',brief);
    console.log('paired workflow passed');
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
