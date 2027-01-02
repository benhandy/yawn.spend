// Exercise the finished file without a server. Run from the project root.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const engine = process.argv[2] || 'chromium';
const url = pathToFileURL(path.resolve(process.argv[3] || 'reports/on-device.html')).href;
const samples = JSON.parse(execFileSync('python3',['-m','browserdesk.parity']));
const folder = 'examples/enterprise-v1/';
const pair = [folder+'current.xlsx',folder+'previous.csv'];
const held = {name:'sensitive.csv',mimeType:'text/csv',
  buffer:Buffer.from('date,provider,amount,currency\n2025-02-01,Confidential,127.65,USD\n,Total,1234.56,USD\n')};

async function parity(p) {
  // Use the actual, already started worker. No input switches or test APIs in the app.
  // The distributed reader and CPython can prescribe different recovery
  // steps. Both must withhold all results on these broken sources.
  const gzip = require('node:zlib').gzipSync(fs.readFileSync(folder+'previous.csv'));
  const workbook = fs.readFileSync(folder+'current.xlsx');
  const wrongCRC = Buffer.from(gzip);
  wrongCRC[wrongCRC.length-8] ^= 1;
  const damaged = [
    ['csv.gz', wrongCRC], ['csv.gz', gzip.subarray(0,-2)],
    ['csv.gz', Buffer.concat([gzip,Buffer.alloc(1)])],
    ['csv.gz', require('node:zlib').gzipSync(Buffer.alloc(1000001,32))],
    ['xlsx', workbook.subarray(0,-5)], ['csv', workbook], ['json', gzip]
  ].flatMap(([format,bytes])=>{
    const files = [{format,data:bytes.toString('base64')}];
    return [{op:'review',files},{op:'reopen',saved:JSON.stringify({version:1,files})}];
  });
  const actual = await p.evaluate(async requests => {
    const out = [];
    for (const input of requests) {
      out.push(await new Promise((resolve,reject)=>{
        const deadline = setTimeout(()=>reject(new Error('Worker timed out')),10000);
        worker.addEventListener('message',({data})=>{
          clearTimeout(deadline);
          resolve(data);
        },{once:true});
        worker.postMessage(input);
      }));
    }
    return out;
  },samples.map(([input])=>input).concat(damaged));
  for (const item of actual.slice(samples.length)) {
    assert.equal(item.ok,false);
    assert.equal(typeof item.error,'string');
    assert.deepEqual(Object.keys(item).sort(),['error','ok']);
  }
  for (const [i,[,expected]] of samples.entries()) assert.deepEqual(actual[i],expected,'Runtime case '+i);
}

async function run(browser) {
  const context = await browser.newContext({offline:engine!=='webkit',reducedMotion:'reduce'});
  const errors = [], outside = [];
  context.on('request',r=>{if (!/^(file|blob|data):/.test(r.url())) outside.push(r.method())});
  // Playwright WebKit intercepts the local worker itself when routing is
  // enabled for file: origins. Keep the CSP and the context observer in all engines.
  if (engine!=='webkit') await context.route(/^https?:/, r=>{outside.push('blocked');return r.abort()});
  const p = await context.newPage();
  p.on('pageerror',e=>errors.push(e.message));
  p.setDefaultTimeout(25000);
  await p.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  await p.addInitScript(()=>{
    window.violations = [];
    document.addEventListener('securitypolicyviolation',e=>violations.push(e.violatedDirective));
  });
  const show = id=>p.locator('#'+id).waitFor({state:'visible'});
  const enter = id=>p.locator('#'+id).press('Enter');
  const input = files=>p.setInputFiles('#files',files);
  const text = id=>p.innerText('#'+id);
  const idle = ()=>p.locator('#stop').waitFor({state:'hidden'});
  const clear = async()=>{
    await enter('clear');
    await p.getByRole('dialog',{name:'Clear this review?'}).waitFor();
    await p.locator('button[value=clear]').click();
    await show('start');
    assert(await p.evaluate(()=>!worker && !pending && !active && !document.querySelector('#files').files.length));
    assert.doesNotMatch(await p.textContent('main'),/312,000|1,234|1234\.56|127\.65|Confidential|240,000/);
  };
  const download = async id=>{
    const ready = p.waitForEvent('download');
    await enter(id);
    const file = await ready;
    assert(!file.suggestedFilename().includes('sensitive'));
    return fs.readFileSync(await file.path(),'utf8');
  };
  const shot = async name=>{
    if (process.env.DESK_SHOTS) await p.screenshot({path:path.join(process.env.DESK_SHOTS,name+'.png')});
  };
  let layouts=0, scans=0;
  const inspect = async (name,all=false)=>{
    for (const [width,height] of [[320,568],[390,844],[1440,900],[375,667],[430,932],[768,1024],
      [1024,768],[1280,800],[1920,1080],[2560,1080]].slice(0,all?10:3)) {
      await p.setViewportSize({width,height});
      if (name==='review') {
        await p.locator('#review').evaluate(el=>el.scrollIntoView());
        assert(await p.evaluate(()=>['#period','#total','#change'].every(s=>{
          const box=document.querySelector(s).getBoundingClientRect();
          return box.top>=0 && box.bottom<=innerHeight;
        })));
      }
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' '+width);
      layouts++;
      if ([320,390,1440].includes(width)) {
        await shot(name+width);
        if (engine==='chromium' && width!==390) {
          const issues=await p.evaluate(async()=>(await axe.run({runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}))
            .violations.map(v=>[v.id,v.nodes[0].target]));
          assert.deepEqual(issues,[],name+' '+width+' '+JSON.stringify(issues));
          if (['charges','proof'].includes(name)) {
            const order = await p.evaluate(async()=>(await axe.run({
              runOnly:{type:'rule',values:['heading-order']}
            })).violations.map(v=>v.id));
            assert.deepEqual(order,[]);
          }
          scans++;
        }
      }
    }
    await p.setViewportSize({width:1280,height:800});
  };
  await p.goto(url);
  await inspect('start',true);
  await enter('example');
  await show('total');
  assert.equal(await text('total'),'USD 312,000');
  assert.match(await text('period'),/Fictional/);
  assert.match(await text('change'),/64,000/);
  assert.match(await p.textContent('#summary'),/Fictional example/);
  assert(await p.isHidden('#keep') && await p.isHidden('#another'));
  await enter('setLimit');
  assert.match(await text('latest'),/28 Mar 2026/);
  await enter('cancelBudget');
  const own = p.waitForEvent('filechooser');
  await enter('useOwn');
  await (await own).setFiles(pair);
  await show('scope');
  assert(await p.isHidden('#total'));
  await clear();
  await input(pair);
  await show('stop');
  await enter('stop');
  await show('start');
  const begin=Date.now();
  await input(held);
  await show('problem');
  assert.match(await text('problem'),/1234\.56/);
  assert(await p.evaluate(()=>!worker.onmessage && !document.querySelector('#clear').hidden));
  await parity(p);
  await input(pair);
  await show('scope');
  assert(await p.isHidden('#total'));
  await enter('reject');
  assert.equal(await p.textContent('#scopeBills'),'');
  assert.equal(await p.textContent('#problem p'),'');
  await input(pair);
  await show('scope');
  await inspect('scope');
  assert.equal(await p.getByRole('heading',{level:1}).count(),1);
  await enter('confirm');
  await show('total');
  assert.equal(await text('total'),'USD 312,000');
  assert.match(await text('change'),/\+64,000/);
  assert.match(await text('next'),/18,000 higher/);
  assert.match(await text('finding'),/offset USD 14,000/);
  assert.match(await text('change'),/248,000/);
  await inspect('review',true);
  // Reclaim idle Wasm without losing the review or mixing old and new jobs.
  assert(await p.evaluate(()=>{
    const old = worker;
    const summary = brief(active,false);
    if ('full' in summary || summary.summary!==brief(active).summary) return false;
    releaseIdle(old);
    return Boolean(old && !worker && active && !ready && brief(active).full.includes('312,000'));
  }));
  await enter('trace');
  assert.match(await text('charges'),/Row 50/);
  await inspect('charges');
  await p.locator('#charges button').first().click();
  await show('proof');
  assert.match(await text('proof'),/South/);
  assert.equal(await p.getByRole('table',{name:/South · USD 122,000/}).count(),1);
  assert.match(await text('proof'),/28 of 84 charges shown/);
  assert.equal(await p.locator('#proof time').first().innerText(),'2026-02-01');
  await inspect('proof');
  await p.getByRole('button',{name:'Latest rows'}).click();
  assert.match(await p.evaluate(()=>document.activeElement.textContent),/South · USD 200,000/);
  await p.getByText('Back to summary',{exact:true}).last().click();
  assert.equal(await p.evaluate(()=>document.activeElement.id),'total');
  await enter('prepare');
  await inspect('brief');
  let saved;
  if (engine==='chromium') {
    assert.match(await download('download'),/Row 50 · 2026-03-17 · South/);
    await p.getByText('Save for next month',{exact:true}).click();
    saved = JSON.parse(await download('save'));
    assert.deepEqual(Object.keys(saved),['version','files']);
  }
  await input(held);
  await show('problem');
  assert.equal(await text('total'),'USD 312,000');
  await inspect('hold');
  const previous = p.waitForEvent('filechooser');
  await enter('another');
  await (await previous).setFiles(folder+'previous.csv');
  await show('problem');
  assert.match(await text('problem'),/after 28 Mar 2026/);
  assert.equal(await text('total'),'USD 312,000');
  assert(await p.isHidden('#scope'));
  const add = p.waitForEvent('filechooser');
  await enter('another');
  await (await add).setFiles(folder+'next.csv');
  await show('scope');
  await enter('confirm');
  await show('total');
  assert.match(await text('change'),/1–28 Mar 2026/);
  await clear();
  if (saved) {
    const file = ()=>({name:'sources.yawn',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
    saved.analysis={total:'1'};
    await input(file());
    await show('scope');
    await enter('confirm');
    await show('total');
    assert.equal(await text('total'),'USD 312,000');
    saved.files[0]={format:'csv',data:held.buffer.toString('base64')};
    await input(file());
    await show('problem');
    await clear();
  }
  for (const [directory,a,b,delta] of [['invoice94','cost','invoice','2,400'],['multi95','azure','azure','9,000']]) {
    const prefix='evaluation/'+directory+'/example/';
    await input(prefix+a+'.csv');
    await show('checkInvoice');
    const chooser=p.waitForEvent('filechooser');
    await enter('checkInvoice');
    await (await chooser).setFiles(prefix+b+'.json');
    await show('invoice');
    assert((await text('invoice')).includes('difference · USD '+delta));
    await inspect(directory);
    await clear();
  }
  // The delta comes from the engine as an exact signed string. Approval and
  // authenticity limits survive both the concise and detailed outputs.
  assert.deepEqual(await p.evaluate(()=>['0','3','-3.000000000001'].map(delta=>
    invoiceCheck({before:'10',cost:'10',total:'10',tax:'0',delta}).at(-1))),[
    'Agreement cannot verify payment or authenticity.',
    'The invoice is USD 3 higher before tax. Check the difference with the issuer before approving.',
    'The invoice is USD 3.000000000001 lower before tax. Check the difference with the issuer before approving.'
  ]);
  const budgets=samples.filter(([job])=>job.budget);
  for (const [i,title] of ['Projected over budget.','Budget exhausted.','95% of budget reached.'].entries()) {
    const [{files,budget}]=budgets[i];
    await input({name:'daily.csv',mimeType:'text/csv',buffer:Buffer.from(files[0].data,'base64')});
    await idle();
    await enter('setLimit');
    await p.fill('#budgetForm [name=limit]',budget.limit);
    await p.fill('#budgetForm [name=end]',budget.end);
    await p.check('#budgetForm [name=matched]');
    await p.click('#budgetForm .primary');
    await show('projection');
    assert((await text('projection')).includes(title));
    assert((await p.textContent('#summary')).includes(title));
    if (i===0) {
      assert.match(await text('projection'),/Estimated cycle total · \$3,000/);
      assert.match(await text('exceptions'),/Projected over budget/);
      await inspect('forecast');
      // Simulate yesterday's still-open tab without changing the OS clock.
      await p.evaluate(()=>{active.data.asOf='2001-01-01';window.dispatchEvent(new Event('focus'))});
      assert.match(await text('projection'),/Recheck the budget/);
      assert.match(await text('exceptions'),/Recheck the budget/);
      assert.doesNotMatch(await p.textContent('#summary'),/Estimated cycle total/);
      assert.doesNotMatch(await p.evaluate(()=>brief(active).full),/Stay at or below/);
    }
  }
  const [[fractional]]=samples.filter(([job])=>job.files?.[0].format==='json');
  await input({name:'exact.json',mimeType:'application/json',buffer:Buffer.from(fractional.files[0].data,'base64')});
  await idle();
  const amount='USD 999,999,999,999,999.123456789012';
  assert.equal(await p.textContent('#total'),amount);
  await p.getByRole('heading',{name:amount,exact:true}).waitFor();
  await inspect('precision');
  await enter('plan');
  const [{plan}]=samples.find(([job])=>job.op==='capacity');
  for (const key of ['start','end','through','allowance','used','completed','price'])
    await p.fill('#capacityForm [name='+key+']',plan[key]);
  await p.selectOption('#growth','50');
  await p.check('#capacityForm [name=matched]');
  await p.click('#capacityForm .primary');
  await show('scenario');
  assert.match(await text('scenario'),/96,000 credits/);
  await inspect('plan');
  await clear();
  assert.equal(p.url(),url);
  assert.deepEqual(await context.cookies(),[]);
  assert.deepEqual(await p.evaluate(()=>violations),[]);
  if (engine==='chromium')
    assert.deepEqual(await p.evaluate(async()=>[localStorage.length,sessionStorage.length,(await indexedDB.databases()).length]),[0,0,0]);
  assert.deepEqual(errors,[]);
  assert.deepEqual(outside,[]);
  console.log(engine,samples.length+' parity cases, '+layouts+' layouts, '+scans+' axe scans, no nonlocal requests',Date.now()-begin+' ms');
}

(async()=>{
  const browser=await require('playwright')[engine].launch();
  try {await run(browser)} finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
