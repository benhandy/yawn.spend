// Cold import, revalidation, bounded source display and actual TXT downloads.
// From the checkout root use node browserdesk/scale.cjs reports/distribution.html chromium
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {pathToFileURL} = require('node:url');
const {performance} = require('node:perf_hooks');
const [html='reports/distribution.html',engine='chromium',large] = process.argv.slice(2);
const scenarios = [
  ['aws',10000,'USD 240,000','evaluation/invoice94/example/invoice.json','2,400'],
  ['azure',12000,'USD 180,000','evaluation/multi95/example/azure.json','9,000'],
  ['focus',10000,'USD 240,000',null,null]
];
const python = code=>execFileSync('python3',['-B','-c',code],{maxBuffer:5000000});
const csv = (name,buffer)=>({name,buffer,mimeType:'text/csv'});
const elapsed = t=>Math.round(performance.now()-t);
const results = [];
async function run(b,folder) {
  const page = await b.newPage({offline:engine!=='webkit',acceptDownloads:true,viewport:{width:1280,height:800}});
  const errors = [];
  page.setDefaultTimeout(30000);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())});
  if (engine==='chromium') await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  const audit = async()=>{
    if (engine!=='chromium') return;
    const violations = await page.evaluate(async()=>
      (await axe.run({runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']})).violations
        .map(v=>[v.id,v.nodes.map(n=>n.target)]));
    assert.deepEqual(violations,[]);
  };
  const click = id=>page.click('#'+id);
  const pick = async(id,file)=>{
    const [picker] = await Promise.all([page.waitForEvent('filechooser'),click(id)]);
    await picker.setFiles(file);
  };
  const ready = async selector=>{
    await page.waitForSelector(selector+',#problem:not([hidden])');
    if (await page.isVisible('#problem')) throw Error(await page.innerText('#problem'));
  };
  const screen = async width=>{
    await page.setViewportSize({width,height:800});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  };
  for (const [provider,count,total,invoice,gap] of scenarios) {
    const raw = python("from browserdesk.test_single_cost import month; import sys; sys.stdout.buffer.write(month('"+provider+"',"+count+"))");
    const metrics = {provider,count,bytes:raw.length};
    await page.goto(pathToFileURL(html).href);
    await screen(1280);
    let sample, timer, peak = 0;
    if (engine==='chromium' && ['darwin','linux'].includes(process.platform)) {
      const session = await b.newBrowserCDPSession();
      const info = await session.send('SystemInfo.getProcessInfo');
      const pids = info.processInfo.filter(p=>p.type==='renderer').map(p=>String(p.id));
      await session.detach();
      assert(pids.length>0);
      sample = ()=>{
        const rss = execFileSync('ps',['-o','rss=','-p',pids.join(',')],{encoding:'utf8'});
        peak = Math.max(peak,...rss.trim().split(/\s+/).map(Number));
      };
      sample();
      metrics.rendererBaselineKiB = peak;
      timer = setInterval(sample,125);
    }
    try {
      let t = performance.now();
      await pick('choose',csv(provider+'.csv',raw));
      await ready('#total');
      metrics.importMs = elapsed(t);
      assert.equal(await page.innerText('#total'),total);
      assert.equal(await page.isVisible('#another'),false);
      assert.equal(await page.isVisible('#keep'),false);
      assert.match(await page.innerText('#validation'),/Large CSV/);
      if (invoice) {
        t = performance.now();
        await pick('checkInvoice',invoice);
        await ready('#invoice');
        metrics.invoiceMs = elapsed(t);
        assert((await page.innerText('#invoice')).includes(gap));
      }
      t = performance.now();
      await click('cite');
      await ready('#proof .rowPages');
      assert.equal(await page.locator('#proof tbody tr').count(),200);
      metrics.firstPageMs = elapsed(t);
      await page.locator('.rowPages button').nth(1).press('Enter');
      assert.equal((await page.innerText('#proof tbody tr:first-child td:first-child')).trim(),'202');
      await screen(320);
      const field = page.getByLabel('Go to row');
      await field.fill(String(count+1));
      t = performance.now();
      await field.press('Enter');
      await ready('#proof .marked');
      metrics.jumpMs = elapsed(t);
      assert.equal(await page.innerText('#proof .marked td:first-child'),String(count+1));
      assert.equal(await page.locator('#proof tbody tr').count(),200);
      await audit();
      await screen(1280);
      await click('prepare');
      assert.equal(await page.innerText('#print'),'Print summary');
      t = performance.now();
      const [download] = await Promise.all([page.waitForEvent('download'),click('download')]);
      const report = fs.readFileSync(await download.path(),'utf8');
      metrics.txtMs = elapsed(t);
      metrics.txtBytes = Buffer.byteLength(report);
      const rows = report.split('\n').filter(r=>/^Row [0-9]+ · /.test(r));
      assert.equal(rows.length,count);
      for (const [i,r] of rows.entries()) {
        assert(r.startsWith('Row '+(i+2)+' · '));
        const expected = provider==='azure'?'15':i%2===0?'23.999':'24.001';
        assert.equal(r.split(' · ')[3],expected);
      }
      assert(!/aws-id-|meter-X|asset-|111111111111|METER-4/.test(report));
      if (gap) assert(report.includes(gap));
      const copy = await page.evaluate(()=>{
        window.dispatchEvent(new Event('beforeprint'));
        const s = document.querySelector('#paper').textContent;
        window.dispatchEvent(new Event('afterprint'));
        return s;
      });
      assert(copy.includes('Summary only') && !copy.includes('Row 1000 ·'));
      if (gap) assert(copy.includes(gap));
      if (process.env.DESK_SHOTS && engine==='chromium' && provider==='azure') {
        await page.pdf({path:path.join(process.env.DESK_SHOTS,'azure-summary.pdf'),format:'Letter'});
        await page.locator('#proof .rowPages').scrollIntoViewIfNeeded();
        await page.screenshot({path:path.join(process.env.DESK_SHOTS,'azure-browser.png')});
      }
      if (provider==='aws') {
        await pick('replace',csv('repeated.csv',Buffer.from(raw.toString().replace('aws-id-9999,','aws-id-0,'))));
        await page.waitForSelector('#problem');
        assert.match(await page.innerText('#problem'),/10001/);
        assert.equal(await page.innerText('#total'),total);
        assert((await page.innerText('#invoice')).includes(gap));
        await pick('replace',csv('cancel.csv',raw));
        await click('stop');
        assert.equal(await page.innerText('#total'),total);
      }
    } finally {
      clearInterval(timer);
      if (sample) metrics.sampledRendererPeakKiB=peak;
    }
    if (provider==='aws' && large==='probe') {
      // Generate complete, real-length CSVs one at a time. No padded or truncated file.
      for (const n of [100000,500000,1000000]) {
        const file=path.join(folder,'scale.csv');
        execFileSync('python3',['-B','-c',
          "from browserdesk.test_single_cost import month; import sys; f=open(sys.argv[1],'xb'); raw=month('aws',10000); h,rows=raw.split(b'\\n',1); f.write(h+b'\\n'); [f.write(rows.replace(b'aws-id-',('part%d-'%i).encode())) for i in range("+n/10000+")]",
          file]);
        try {
          const size=fs.statSync(file).size;
          const t=performance.now();
          await pick('replace',file);
          await page.waitForSelector('#problem');
          assert.match(await page.innerText('#problem'),/4 MB/);
          assert.equal(await page.innerText('#total'),total);
          results.push({count:n,bytes:size,preflightHoldMs:elapsed(t)});
        } finally { fs.unlinkSync(file); }
      }
    }
    results.push(metrics);
    await click('clear');
    await page.click('[value=clear]');
    await ready('#choose');
    assert.equal(await page.textContent('#proof div'),'');
  }
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({engine,version:b.version(),results},null,2));
}
(async()=>{
  const browser = await require('playwright')[engine].launch();
  const temp = fs.mkdtempSync(path.join(require('node:os').tmpdir(),'yawn-volume-'));
  try { await run(browser,temp); }
  finally { await browser.close(); fs.rmdirSync(temp); }
})().catch(e=>{ console.error(e); process.exitCode=1; });
