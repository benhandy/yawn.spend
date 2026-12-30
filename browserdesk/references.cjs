// Synthetic black-box checks. Expected identity follows the input bytes, never a computed product label.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const [html='reports/distribution.html', engine='chromium'] = process.argv.slice(2);
const aws = 'evaluation/invoice94/example/';
const pattern = /Review ([A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}) · Invoice file ([A-HJ-NP-Z2-9]{4})/;
function fixture(first,second) {
  const doc = JSON.parse(fs.readFileSync(aws+'invoice.json'));
  doc.InvoiceSummaries[0].BaseCurrencyAmount.AmountBreakdown.Taxes.Breakdown = [
    {Description:'Private North',Amount:first}, {Description:'Private South',Amount:second}
  ];
  return JSON.stringify(doc);
}
const a = fixture('12000.00','7392.00'), b = fixture('10000.00','9392.00');
const invalid = fixture('9999.00','9392.00');
const blob = (data,name='private-name.json')=>({name,mimeType:'application/json',buffer:Buffer.from(data)});
async function run(browser) {
  const context = await browser.newContext({acceptDownloads:true,reducedMotion:'reduce',offline:engine!=='webkit'});
  const p = await context.newPage();
  const errors=[], downloads=[];
  p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('external request')});
  p.on('pageerror',e=>errors.push(e.message));
  p.on('download',d=>downloads.push(d));
  p.setDefaultTimeout(15000);
  const el=id=>p.locator('#'+id), click=id=>el(id).click();
  const pick=async(id,files)=>{
    const [picker]=await Promise.all([p.waitForEvent('filechooser'),click(id)]);
    await picker.setFiles(files);
    await p.locator('#work:not([inert])').waitFor();
  };
  const get=async(id,held=false)=>{
    const ready=p.waitForEvent('download');
    await click(id);
    if (held) await click('proceed');
    return fs.readFileSync(await (await ready).path(),'utf8');
  };
  const identify=text=>{
    const match=text.match(pattern);
    assert(match,'Missing scoped invoice reference');
    return match.slice(0,3);
  };
  const reading=async(data,name)=>{
    await pick('checkInvoice',blob(data,name));
    assert(!await el('problem').isVisible());
    const ref=identify(await el('invoice').textContent());
    assert.deepEqual(identify(await el('summary').textContent()),ref);
    return ref;
  };
  await p.goto(pathToFileURL(html).href);
  await pick('choose',aws+'cost.csv');
  const first=await reading(a);
  assert.match(await el('summary').textContent(),/· Check 1\n/);
  assert.deepEqual(await reading(a,'renamed.json'),first);
  assert.match(await el('invoice').textContent(),/Same invoice file checked again/);
  const second=await reading(b);
  assert.match(await el('invoice').textContent(),/Pretax difference unchanged/);
  assert.match(await el('summary').textContent(),/· Check 3\n/);
  assert.equal(first[1],second[1]);
  assert.notEqual(first[2],second[2]);
  assert.deepEqual(await reading(a),first);
  const seen=new Set([first[2],second[2]]);
  const reordered=JSON.parse(a);
  reordered.InvoiceSummaries[0].BaseCurrencyAmount.AmountBreakdown.Taxes.Breakdown.reverse();
  const corrected=JSON.parse(a);
  corrected.InvoiceSummaries[0].PurchaseOrderNumber='PRIVATE-PO';
  for (const bytes of [JSON.stringify(reordered),JSON.stringify(corrected),a+'\n','\uFEFF'+a,JSON.stringify(JSON.parse(a),null,2)]) {
    const [,review,code]=await reading(bytes);
    assert.equal(review,first[1]);
    assert(!seen.has(code));
    seen.add(code);
  }
  assert.deepEqual(await reading(a),first);
  console.log(engine,'same totals, rename, allocation, metadata, order, whitespace, encoding and return passed');
  const retained=await el('invoice').textContent();
  for (const bad of [invalid,a.replace('9000000425','9000000426'),a.replace('111111111111','222222222222'),
                     a.replace('"Month":4','"Month":3'),a.replace('USD','EUR'),'{}']) {
    await pick('checkInvoice',blob(bad));
    assert(await el('problem').isVisible());
    if (bad===invalid) assert.match(await el('problem').textContent(),/tax lines don’t add up/);
    assert(retained.endsWith(await el('invoice').textContent()));
    assert.deepEqual(identify(await el('invoice').textContent()),first);
  }
  await click('prepare');
  await click('executive');
  assert.deepEqual(identify(await el('previousNote').textContent()),first);
  await p.keyboard.press('Escape');
  assert.equal(downloads.length,0);
  const summary=await get('executive',true), ledger=await get('download',true);
  assert(ledger.startsWith(summary));
  assert.deepEqual(identify(summary),first);
  assert.match(summary,/Earlier AWS invoice/);
  assert.doesNotMatch(ledger,/111111111111|9000000425|private-name|Private North|PRIVATE-PO/);
  const print=await p.evaluate(()=>{
    window.dispatchEvent(new Event('beforeprint'));
    const text=document.getElementById('paper').textContent;
    window.dispatchEvent(new Event('afterprint'));
    return text;
  });
  assert(print.endsWith(ledger) && print.startsWith('Previous review'));
  assert.deepEqual(await reading(b),second);
  assert(!(await p.textContent('body')).includes(first[0]));
  assert.doesNotMatch(await el('summary').textContent(),/Earlier AWS/);
  console.log(engine,'six holds, cancellation, TXT pair, native print content, correction and redaction passed');
  await p.click('#keep summary');
  const saved=await get('save');
  assert.deepEqual(JSON.parse(saved),{version:1,files:[{format:'csv',data:fs.readFileSync(aws+'cost.csv','base64')}]});
  await click('clear');await p.click('[value=clear]');
  assert.doesNotMatch(await p.textContent('body'),pattern);
  await pick('reopen',blob(saved,'source.yawn'));
  assert.doesNotMatch(await p.textContent('body'),pattern);
  const fresh=await reading(b);
  assert.notEqual(fresh[1],second[1]);
  await pick('replace',aws+'cost.csv');
  assert.doesNotMatch(await p.textContent('body'),pattern);
  assert.notEqual((await reading(a))[1],fresh[1]);

  console.log(engine,'source-only save, clear, reopen and replacement passed');
  const independent=await p.context().newPage();
  await independent.goto(pathToFileURL(html).href);
  for (const [id,file] of [['choose',aws+'cost.csv'],['checkInvoice',blob(a)]]) {
    const [dialog]=await Promise.all([independent.waitForEvent('filechooser'),independent.click('#'+id)]);
    await dialog.setFiles(file);
  }
  await independent.waitForSelector('#invoice');
  assert.notEqual(identify(await independent.textContent('#invoice'))[1],identify(await el('invoice').textContent())[1]);
  await independent.close();
  console.log(engine,'independent review isolation passed');
  // Simulate platform failures without changing the release or disabling its policy.
  if (engine==='chromium') {
    const previous=identify(await el('summary').textContent());
    await p.evaluate(()=>{
      window.cryptoSign=crypto.subtle.sign.bind(crypto.subtle);
      window.randomBytes=crypto.getRandomValues.bind(crypto);
      crypto.subtle.sign=async()=>{throw Error('simulated unavailable operation')};
    });
    await pick('checkInvoice',blob(b));
    assert.match(await el('problem').innerText(),/private invoice reference/);
    await click('prepare');
    assert.deepEqual(identify(await get('executive',true)),previous);
    await p.evaluate(()=>{
      crypto.subtle.sign=window.cryptoSign;
      // This is the currently occupied file code. Force one collision, then a new code.
      window.randomCalls=0;
      const occupied=active.data.invoice.reference.split('Invoice file ')[1].slice(0,4);
      const bytes=Array.from(occupied,c=>'23456789ABCDEFGHJKLMNPQRSTUVWXYZ'.indexOf(c));
      crypto.getRandomValues=out=>{
        ++window.randomCalls;
        out.set(bytes);
        if (window.randomCalls>1) out[0]^=1;
        return out;
      };
    });
    const next=await reading(b);
    assert.notEqual(next[2],previous[2]);
    assert.equal(await p.evaluate(()=>window.randomCalls),2);
    await pick('checkInvoice',blob(a+' '));
    assert.match(await el('problem').innerText(),/private invoice reference/);
    assert.equal(await p.evaluate(()=>window.randomCalls),10);
    assert.deepEqual(identify(await el('summary').textContent()),next);
    assert.deepEqual(await p.evaluate(()=>[active.index.files.size,active.index.checks,active.index.key.extractable]),[2,2,false]);
    console.log(engine,'unavailable signing, retry, exhausted collisions, nonextractable key and atomic hold passed');
    await p.evaluate(()=>{
      crypto.getRandomValues=window.randomBytes;
      crypto.subtle.sign=(...args)=>new Promise(resolve=>{window.finish=()=>resolve(window.cryptoSign(...args))});
    });
    const [picker]=await Promise.all([p.waitForEvent('filechooser'),click('checkInvoice')]);
    await picker.setFiles(blob(a));
    await p.waitForFunction(()=>Boolean(window.finish));
    assert.equal(await p.evaluate(()=>{
      window.dispatchEvent(new Event('beforeprint'));
      const text=document.getElementById('paper').textContent;
      window.dispatchEvent(new Event('afterprint'));
      return text;
    }),'');
    await click('clear');await p.click('[value=clear]');
    await p.evaluate(async()=>{
      crypto.subtle.sign=window.cryptoSign;
      window.finish();
      await new Promise(done=>setTimeout(done,100));
    });
    assert(await el('choose').isVisible());
    assert.doesNotMatch(await p.textContent('body'),pattern);
    assert(await p.evaluate(()=>active===null && !by('paper').textContent));
    console.log(engine,'interrupted signing, pending print and delayed result after clear passed');
  }
  assert.deepEqual(errors,[]);
  await context.close();
}
(async()=>{
  const browser=await require('playwright')[engine].launch();
  try { await run(browser) } finally { await browser.close() }
})().catch(e=>{console.error(e);process.exitCode=1});
