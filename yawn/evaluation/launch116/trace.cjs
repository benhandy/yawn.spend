// Run on the fictional loopback stage, once on each revision. No external account.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');

async function run(p) {
  const base='http://127.0.0.1:8771/';
  p.setDefaultTimeout(6000);
  await p.goto(base+'login/');
  await p.locator('[href="/oidc/start/login/"]').click();
  await p.getByRole('button',{name:'owner@orbit.test',exact:true}).click();
  await p.getByRole('button',{name:'Verify and continue'}).click();
  await p.getByRole('button',{name:/Open Orbit Production/}).click();
  const measurements=[];
  for(const width of [390,1440]) {
    await p.setViewportSize({width,height:width===390?844:900});
    const samples=[];
    for(let i=0;i<9;i++){
      await p.goto(base);
      await p.evaluate(()=>document.fonts.ready);
      assert.match(await p.innerText('h1'),/2,400 unexplained/);
      const row=p.locator('.difference summary');
      const direct=await row.count()===1;
      const start=performance.now();
      if(!direct) await p.locator('.day-action').press('Enter');
      await row.press('Enter');
      assert.match(await p.innerText('.difference'),/Recorded 7,000 · billed 9,400[\s\S]+All providers[\s\S]+7000[\s\S]+Harbor · USD 9400/);
      assert.match(await p.innerText('.difference'),/cannot tell us which provider/);
      await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
      samples.push(Math.round(performance.now()-start));
      if(process.argv.includes('--require-inline'))assert.ok(direct);
      assert.ok(await row.evaluate(el=>el===document.activeElement));
    }
    measurements.push({width,activations:p.url()===base?1:2,ms:samples,median:[...samples].sort((a,b)=>a-b)[4]});
  }
  await p.locator('form[action="/logout/"] button').first().click();
  console.log(JSON.stringify(measurements));
}
(async()=>{
  const browser=await chromium.launch();
  try{await run(await browser.newPage({reducedMotion:'reduce'}))}
  finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
