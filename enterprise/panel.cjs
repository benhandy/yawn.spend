// Shared by the two disposable Chromium panels.
const fs = require('node:fs');
const assert = require('node:assert/strict');
assert.equal(process.cwd(), process.env.YAWN_DISPOSABLE);
const passwords = require('../private/enterprise/credentials.json');
const base = 'http://127.0.0.1:' + Number(process.argv[2]) + '/';
const out = process.env.CYCLE_OUTPUT;
const money = n => (n<0?'-':'') + Math.floor(Math.abs(n)/100) + '.' + String(Math.abs(n)%100).padStart(2,'0');
const signed = n => (n>0?'+':'') + money(n);


async function login(browser,b,role) {
  const p = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  p.setDefaultTimeout(10000);
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  const email = role+'@'+b.id+'.test';
  await p.goto(base+'login/');
  await p.fill('[name=username]',email);
  await p.fill('[name=password]',passwords[email]);
  await p.click('button.primary');
  await p.click('[value=open]');
  assert((await p.innerText('footer')).includes(b.name));
  assert.equal(await p.locator('#upload').count(),role==='owner'?1:0);
  return p;
}
async function close(p) {
  await p.click('form[action="/logout/"] button');
  await p.context().close();
}
async function inspect(p,name) {
  await p.waitForLoadState("load");
  for(const width of [320,390,768,1280,1920,1440]) {
    await p.setViewportSize({width,height:900});
    await p.evaluate(()=>document.fonts.ready);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+width);
    if([390,1440].includes(width)) {
      if(out) await p.screenshot({path:out+'/'+name+width+'.png',fullPage:true});
      assert.deepEqual(await p.evaluate(async()=> (await axe.run(document,{
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])),[],name+width);
    }
  }
}
async function submit(p,file,folder='cycles') {
  await p.setInputFiles('#file','evaluation/'+folder+'/'+file);
  await p.click('#upload button');
  await p.waitForSelector('#import-result',{timeout:30000});
}
async function save(p) {
  await p.check('[name=scope]');
  await p.click('form[action="/save/"] button');
}
module.exports = {base,out,money,signed,login,close,inspect,submit,save};
