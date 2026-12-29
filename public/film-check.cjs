// Run beside public/check.cjs. Compare both heroes in the same browser/font environment.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const pw = require('playwright');
const engine = process.argv[2] || 'chromium';
const base = process.env.FILM_BASE || 'http://localhost:8770/';
const out = process.env.FILM_SHOTS;

(async () => {
  const browser = await pw[engine].launch({timeout:15000});
  try {
    const errors = [];
    let p;
    async function fresh(width) {
      if (p) await p.close();
      p = await browser.newPage({viewport:{width,height:900}});
      p.setDefaultTimeout(10000);
      p.on('pageerror', e => errors.push(e.message));
    }
    const original = fs.readFileSync('web/home/index.html','utf8');

    async function open(url) {
      // A replay click on mobile can sit inside the glass after a resize.
      // Capture a resting hero independently of the preceding interactions.
      await p.mouse.move(1, 1);
      await p.goto(url, {waitUntil:'domcontentloaded'});
      await p.waitForSelector('#explore:visible');
      await p.evaluate(async () => {
        scrollTo(0,0);
        await document.fonts.ready;
        await Promise.all(Array.from(document.querySelectorAll('header img, #art img'), img=>img.decode()));
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      });
      assert.equal(await p.locator('#art').getAttribute('data-mode'),null);
    }
    const shot = name => out && p.screenshot({path:out+'/'+name+'.png'});
    // Older WebKit drivers implement waitForFunction with eval, which the site forbids.
    async function until(predicate) {
      for (let attempt=0;attempt<160;attempt++) {
        if (await p.evaluate(predicate)) return;
        await p.waitForTimeout(60);
      }
      assert.fail(String(predicate));
    }
    const playing = () => until(()=> {
      const v = document.querySelector('video');
      return !v.paused && v.currentTime > .15;
    });
    const show = () => p.evaluate(()=>document.querySelector('video').scrollIntoView({block:'center'}));
    for (const width of [1440,390,320,430,768,1024,1280,1920]) {
      await fresh(width);
      await p.route(base, route => route.fulfill({contentType:'text/html',body:original}));
      const layout = () => p.evaluate(() => Array.from(document.querySelectorAll(
        'html, header, header *, #intro, #intro *:not(.echo)'
      ), el => {
        const {x,y,width,height} = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        return [el.tagName, el.id, el.className, x, y, width, el===document.documentElement ? null : height,
          style.color, style.backgroundColor, style.fontFamily, style.fontWeight, style.fontSize,
          style.lineHeight, style.letterSpacing, style.borderRadius, style.transform];
      }));
      const hero = async () => {
        // Budget entry belongs to the offline app. Mask only the paragraph's text.
        await p.evaluate(async () => {
          document.querySelector('.copy p:not(.label)').style.visibility='hidden';
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
        });
        assert.equal(await p.evaluate(()=>scrollY),0);
        return p.screenshot({clip:{x:0,y:0,width,height:895}});
      };
      await open(base);
      const metrics = await layout();
      const reference = await hero();
      await fresh(width);
      await open(base);
      await shot('restored'+width);
      assert.deepEqual(await layout(), metrics, "Hero geometry and styles at "+width);
      const actual = await hero();
      if (out && !reference.equals(actual)) {
        fs.writeFileSync(out+'/old.png',reference);
        fs.writeFileSync(out+'/new.png',actual);
      }
      if (!reference.equals(actual)) {
        // Different PNG encodings can represent identical pixels. Report the
        // bounds and magnitude independently of the exact layout and asset gates.
        const diff = await p.evaluate(async sources => {
          const pixels = await Promise.all(sources.map(async src => {
            const raw = Uint8Array.from(atob(src), c=>c.charCodeAt(0));
            const image = await createImageBitmap(new Blob([raw],{type:'image/png'}));
            const c = document.createElement('canvas');
            c.width=image.width;
            c.height=image.height;
            const ctx=c.getContext('2d');
            ctx.drawImage(image,0,0);
            return ctx.getImageData(0,0,c.width,c.height).data;
          }));
          const [a,b] = pixels;
          let count=0, max=0, left=innerWidth, right=0, top=innerHeight, bottom=0;
          for(let i=0;i<a.length;i++) {
            if(a[i]===b[i]) continue;
            const x=(i>>2)%innerWidth, y=Math.floor((i>>2)/innerWidth);
            left=Math.min(left,x);
            right=Math.max(right,x);
            top=Math.min(top,y);
            bottom=Math.max(bottom,y);
            max=Math.max(max,Math.abs(a[i]-b[i]));
            count++;
          }
          return {count,max,left,right,top,bottom};
        },[reference.toString('base64'),actual.toString('base64')]);
        // Linux Chromium can vary isolated colour samples on identical inputs.
        // Bound both the count (10 per million channels) and amplitude (12/255).
        console.log('Hero raster comparison', width, diff);
        assert(diff.count <= width*895*4/100000 && diff.max <= 12,
          'Historical hero mismatch at '+width+' '+JSON.stringify(diff));
      }
      assert.equal(await p.locator('video').getAttribute('src'), null);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await p.evaluate(()=>document.querySelector('.copy p:not(.label)').style.visibility='');
      if (width===1440) {
        await p.mouse.move(1000,380);
        await p.waitForSelector('#art[data-mode=mouse]');
        assert.equal(await p.locator('#explore').evaluate(e=>getComputedStyle(e).cursor),'none');
        await shot('restored-active');
        await p.keyboard.press('Escape');
        assert.equal(await p.locator('#art').getAttribute('data-mode'),null);
      }
      if (![390,1440].includes(width)) continue;
      // A partial encounter must not spend the opening seconds with captions below the fold.
      await p.locator('video').evaluate(v=>{
        const r = v.getBoundingClientRect();
        scrollBy(0, r.top-innerHeight+r.height*.62);
      });
      await p.waitForTimeout(200);
      assert.equal(await p.locator('video').getAttribute('src'),null);
      await p.evaluate(()=>scrollTo(0,0));
      await p.locator('a[href="#example"]').click();
      await playing();
      const v = p.locator('video');
      const info = await v.evaluate(el=>[el.muted,el.loop,el.hasAttribute('playsinline'),el.duration,el.videoWidth]);
      assert.deepEqual(info,[true,true,true,58,width===390?780:1600]);
      // Quiet playback keeps a full-sized pause target outside the caption rail.
      await p.mouse.move(1,1);
      await until(()=>getComputedStyle(document.querySelector('#seek')).opacity==='0');
      assert.equal(await p.locator('#play').getAttribute('aria-label'),'Pause');
      const length = p.locator('.transport .length');
      assert.equal(await length.innerText(), info[3]+'s');
      assert(await length.isVisible());
      const target = await p.locator('#play').boundingBox();
      const picture = await v.boundingBox();
      assert(target.width>=44 && target.height>=44 && target.y>=picture.y+picture.height-1);
      await shot('film'+width);
      await v.hover();
      await until(()=>getComputedStyle(document.querySelector('#seek')).opacity==='1');
      assert(await length.isHidden());
      await v.click();
      await until(()=>document.querySelector('#play').getAttribute('aria-label')==='Play');
      await p.locator('#play').press('Space');
      await playing();
      await p.evaluate(()=>scrollTo(0,0));
      await until(()=>document.querySelector('video').paused);
      await show();
      await playing();
      await p.locator('#play').click();
      await p.evaluate(()=>scrollTo(0,0));
      await p.waitForTimeout(140);
      await show();
      await p.waitForTimeout(180);
      assert(await v.evaluate(el=>el.paused));
      assert.equal(await p.locator('#film .inspect').getAttribute('href'),'/review.html');
      const seek = p.getByRole('slider', {name:'Seek in review'});
      await seek.press('End');
      assert.equal(await seek.evaluate(e=>getComputedStyle(e).opacity),'1');
      await until(()=>document.querySelector('video').currentTime===57);
      assert(await v.evaluate(el=>el.paused));
      await seek.press('Home');
      await until(()=>document.querySelector('video').currentTime<.15);
      await seek.press('ArrowRight');
      await until(()=>document.querySelector('video').currentTime>0);
      assert(await v.evaluate(el=>el.paused));
      await v.evaluate(el=>{el.currentTime=42;});
      await until(()=>document.querySelector('#seek').valueAsNumber===42);
      await p.locator('#replay').click();
      await playing();
      assert(await v.evaluate(el=>el.currentTime<3));
      await v.evaluate(el=>{el.currentTime=57.6;});
      await until(()=>document.querySelector('video').currentTime<2);
      await p.evaluate(()=>scrollTo(0,0));
    }
    if (engine==='chromium') {
      // No hover is available on a phone. A paused film must retain the controls.
      const phone = await browser.newPage({hasTouch:true,viewport:{width:320,height:568}});
      await phone.goto(base);
      await phone.locator('a[href="#example"]').tap();
      const picture = phone.locator('video');
      await phone.waitForFunction(()=>document.querySelector('video').currentTime>.1);
      await picture.tap();
      await phone.waitForSelector('#play[aria-label=Play]');
      const paused = await picture.evaluate(v=>v.currentTime);
      await phone.waitForTimeout(2100);
      assert.equal(await phone.locator('#seek').evaluate(e=>getComputedStyle(e).opacity),'1');
      assert.equal(await picture.evaluate(v=>v.currentTime),paused);
      await phone.locator('#play').tap();
      await phone.waitForSelector('#play[aria-label=Pause]');
      await phone.locator('#question a').tap();
      await phone.waitForSelector('#capacity:visible');
      await phone.evaluate(()=>document.fonts.ready);
      await phone.getByText('Try 900').tap();
      assert.match(await phone.innerText('#estimate'),/2,400.*29 Apr/);
      // The result and its assumptions need to fit alongside the controls, even on a short phone.
      const fits = () => phone.evaluate(()=>['#capacity h2','#estimate','#basis'].every(selector=>{
        const rect = document.querySelector(selector).getBoundingClientRect();
        return rect.top >= 0 && rect.bottom <= innerHeight;
      }));
      assert(await fits());
      await phone.getByText('750 · Fits').tap();
      assert.match(await phone.innerText('#balance'),/12,000 credits left/);
      assert.match(await phone.innerText('#estimate'),/Room for 200 more similar tasks/);
      assert(await fits());
      await phone.close();
    }
    await p.emulateMedia({reducedMotion:'reduce'});
    await open(base);
    await show();
    await p.waitForTimeout(250);
    assert.equal(await p.locator('video').getAttribute('src'),null);
    await p.locator('#play').press('Enter');
    await playing();
    await open(base);
    await p.locator('#film summary').press('Enter');
    await p.locator('[data-second="35"]').press('Enter');
    await until(()=>{
      const v = document.querySelector('video');
      return v.readyState>=2 && v.paused && !v.seeking && Math.abs(v.currentTime-35)<.1;
    });
    assert.equal(await p.evaluate(()=>document.activeElement.id),'play');
    await p.locator('#play').press('Enter');
    await playing();
    const bytes = await p.request.get(base+'mobile.mp4',{headers:{Range:'bytes=0-1'}});
    assert.equal(bytes.status(),206);
    assert.equal((await bytes.body()).length,2);
    if (engine === 'chromium') {
      // Check the alternate encoder even on machines with native H.264 support.
      await p.addInitScript(() => {
        HTMLMediaElement.prototype.canPlayType = () => '';
        const originalPlay = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = function() {
          if (!sessionStorage.getItem('blocked')) {
            sessionStorage.setItem('blocked','once');
            return Promise.reject(new DOMException('Blocked', 'NotAllowedError'));
          }
          return originalPlay.call(this);
        };
      });
      await p.emulateMedia({reducedMotion:'no-preference'});
      await open(base);
      await show();
      await p.getByText('Select Play to start the film.').waitFor();
      await p.locator('#play').click();
      await playing();
      assert.match(await p.locator('video').getAttribute('src'), /desktop.webm$/);
      await p.locator('#play').click();
      await p.locator('video').evaluate(v=>{v.currentTime=44;});
      await until(()=>!document.querySelector('video').seeking);
      await p.setViewportSize({width:390,height:844});
      await show();
      await until(()=>{
        const v = document.querySelector('video');
        return v.videoWidth===780 && v.paused && !v.seeking && Math.abs(v.currentTime-44)<.1;
      });
      await p.locator('#play').click();
      await playing();
      await p.route('**/mobile.webm',route=>route.abort());
      await open(base);
      await show();
      await p.getByText(/Film unavailable/).waitFor();
      await p.locator('summary').click();
      assert(await p.locator('#story').isVisible());
    }
    assert.deepEqual(errors,[]);
    console.log(engine, 'hero, controls, media and motion checks passed');
  } finally { await browser.close(); }
})();
