// Isolated browser profile. Only the local rehearsal certificate is self-signed.
const assert = require('node:assert/strict');
const engine = process.env.DEMO_BROWSER || 'chromium';
const origin = 'https://127.0.0.1:' + process.argv[2];
assert(/^\d+$/.test(process.argv[2]));
async function film(p) {
  const raw = await p.request.get(origin+'/mobile.mp4',{headers:{Range:'bytes=0-1'}});
  assert.equal(raw.status(),200);
  assert((await raw.body()).length>2);
  const clips = [];
  p.on('request', request => {
    const path = new URL(request.url()).pathname;
    if (/^\/(desktop|mobile)\.(mp4|webm)(\.js)?$/.test(path)) clips.push(path);
  });
  const picture = p.locator('#film video');
  // WebKit's waitForFunction evaluates strings, forbidden by this CSP.
  const until = async (test,arg) => {
    for (let i=0; i<100; ++i) {
      if (await picture.evaluate(test,arg)) return;
      await p.waitForTimeout(50);
    }
    assert.fail('Unexpected playback state at '+(arg || 'Play'));
  };
  const playing = () => until(v=>v.currentTime>.05 && !v.paused);
  const at = (width,second) => until((v,[w,t])=>
    v.videoWidth===w && v.paused && !v.seeking && Math.abs(v.currentTime-t)<.1,[width,second]);
  await p.setViewportSize({width:1440,height:900});
  await p.goto(origin+'/');
  assert.deepEqual(clips,[]);
  await p.locator('a[href="#example"]').click();
  await playing();
  assert.match(await picture.getAttribute('src'),/^blob:/);
  await p.locator('#play').click();
  await p.locator('#seek').press('End');
  await at(1600,57);
  await p.locator('#seek').press('Home');
  await at(1600,0);
  await p.locator('#film summary').press('Enter');
  await p.locator('[data-second="35"]').press('Enter');
  await at(1600,35);
  await p.setViewportSize({width:390,height:844});
  await at(780,35);
  await p.locator('#replay').click();
  await playing();
  assert(await picture.evaluate(v=>v.currentTime<3));
  assert.equal(clips.length,2);
  assert.match(clips[0],/^\/desktop\.(mp4|webm)\.js$/);
  assert.equal(clips[1],clips[0].replace('desktop','mobile'));

  if (engine==='chromium') {
    await p.emulateMedia({reducedMotion:'reduce'});
    await p.route(origin+clips[1],route=>route.abort(),{times:1});
    await p.goto(origin+'/');
    await p.locator('a[href="#example"]').click();
    assert.equal(clips.length,2);
    await p.locator('#play').click();
    await p.getByText(/Film unavailable/).waitFor();
    await p.locator('#play').click();
    await playing();
  }
}

(async () => {
  const browser = await require('playwright')[engine].launch();
  try {
    const p = await browser.newPage({ignoreHTTPSErrors:true});
    const errors = [];
    p.on('pageerror', e => errors.push(e.message));
    await p.route('**/*', route => {
      const request = route.request();
      if (request.url().startsWith(origin + '/') && request.method() === 'GET') return route.continue();
      // WebKit intercepts even local media blobs as requests.
      if (request.url().startsWith('blob:' + origin + '/') && ['media','other'].includes(request.resourceType()) &&
          request.method() === 'GET') return route.continue();
      errors.push('Unexpected request');
      return route.abort();
    });
    await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
    for (const [width,height] of [[320,568],[375,667],[390,844],[430,932],[768,1024],
        [1024,768],[1280,800],[1440,900],[1920,1080],[2560,1440]]) {
      await p.setViewportSize({width,height});
      for (const path of ['/', '/access', '/review','/guide','/trust','/pilot','/original','/missing']) {
        const res = await p.goto(origin+path);
        assert.equal(res.status(), path==='/missing'?404:200);
        assert.match(res.headers()['content-security-policy'],/form-action 'none'/);
        assert.equal(await p.locator('form,input:not([type=range]),iframe').count(),0);
        await p.evaluate(()=>document.fonts.ready);
        if(path==='/review') {
          await p.locator('#next summary').press('Enter');
          assert.match(await p.innerText('#next'), /177,000/);
          await p.locator('[href="#capacity"]').click();
          await p.getByText('Try 900').click();
          assert.match(await p.innerText('#estimate'),/2,400/);
          await p.locator('.ledger summary').first().press('Enter');
          assert(await p.locator('.peak').isVisible());
          const gap = await p.locator('.ledger summary').first().evaluate(el=>
            el.nextElementSibling.getBoundingClientRect().top - el.getBoundingClientRect().bottom);
          assert(gap>=8,'The evidence touches the keyboard focus ring');
        }
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),width+' '+path);
        if ([390,1440].includes(width)) {
          const issues = await p.evaluate(async()=> (await axe.run(document,{
            runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
          })).violations.map(v=>[v.id,v.nodes[0].target]));
          assert.deepEqual(issues,[],path+JSON.stringify(issues));
          if (process.env.DEMO_SHOTS && ['/','/access','/review','/trust'].includes(path)) {
            await p.screenshot({path:process.env.DEMO_SHOTS+'/'+(path.slice(1)||'home')+width+'.png',fullPage:path!=='/'});
          }
        }
      }
    }
    await p.goto(origin+'/');
    await p.locator('#intro .primary').press('Enter');
    await p.waitForURL(origin+'/review');
    await p.locator('.login').click();
    await p.waitForURL(origin+'/access');
    await p.locator('article .primary').click();
    await p.waitForURL(origin+'/review');
    await p.locator('#more .primary').press('Enter');
    await p.waitForURL(origin+'/access#local');
    assert.match(await p.innerText('#local'), /python3 demo.py/);
    await p.locator('a[href="/review#south-12"]').press('Enter');
    await p.waitForURL(origin+'/review#south-12');
    assert(await p.isVisible('.peak'));
    await p.goBack();
    await p.locator('a[href="/review#next"]').press('Enter');
    await p.waitForURL(origin+'/review#next');
    assert(await p.isVisible('#next table'));
    await p.goto(origin+'/pilot');
    assert.doesNotMatch(await p.innerText('article'),/sign in|local preview/i);
    await p.locator('[href="/review#next"]').press('Enter');
    await p.waitForSelector('#next table');
    await p.goto(origin+'/access');
    await p.locator('[href="/review#orbit"]').press('Enter');
    // The semantic fallback is visible before deferred scripts initialise.
    await p.waitForURL(origin+'/review#orbit');
    await p.waitForSelector('#orbit:visible');
    await p.waitForSelector('#orbit:focus');
    assert.equal(await p.evaluate(()=>document.activeElement.id),'orbit');
    await p.locator('#orbit summary').first().press('Enter');
    await p.locator('#orbit summary').last().press('Enter');
    assert.match(await p.innerText('#orbit'), /2,400 unexplained.*198,400.*196,000.*row 29.*L27.*9,400.*7,000/s);
    assert.match(await p.innerText('#orbit'), /87,500.*87,100.*4,500.*4,100.*215,500.*215,100.*264,500/s);
    assert.doesNotMatch(await p.textContent('#copy'),/Orbit|198400|215100/);
    await p.reload();
    assert(await p.isVisible('#orbit'));
    await p.locator('[href="#warning"]').press('Enter');
    assert.equal(await p.isVisible('#orbit'),false);
    await p.goBack();
    assert(await p.isVisible('#orbit'));
    await film(p);
    assert.deepEqual(await p.context().cookies(),[]);
    assert.deepEqual(errors,[]);
    console.log(engine,'80 layouts, 16 axe scans and both account destinations passed');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
