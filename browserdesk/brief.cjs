// Desktop financial acceptance. Exercise the released document and actual downloads.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {pathToFileURL} = require('node:url');
const [html='reports/distribution.html',engine='chromium',only] = process.argv.slice(2);
const aws = 'evaluation/invoice94/example/';
const broken = {name:'wrong.csv',mimeType:'text/csv',buffer:Buffer.from('invalid')};

async function test(browser,scenario) {
  const page = await browser.newPage({offline:engine!=='webkit',acceptDownloads:true,reducedMotion:'reduce'});
  const errors=[], downloads=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('download',d=>downloads.push(d));
  page.on('request',r=>{if (/^https?:/.test(r.url())) errors.push(r.url())});
  page.setDefaultTimeout(10000);
  if (engine==='chromium') await page.addInitScript({path:require.resolve('axe-core/axe.min.js')});
  await page.goto(pathToFileURL(html).href);
  // Observe the app print boundary separately from the native PDF checks.
  await page.evaluate(()=>{
    window.printed=[];
    window.print=()=>{
      window.dispatchEvent(new Event('beforeprint'));
      printed.push(document.getElementById('paper').textContent);
      window.dispatchEvent(new Event('afterprint'));
    };
  });
  const el=id=>page.locator('#'+id), click=id=>el(id).click(), show=id=>el(id).waitFor({state:'visible'});
  const pick=async(id,files)=>{
    const [picker]=await Promise.all([page.waitForEvent('filechooser'),click(id)]);
    await picker.setFiles(files);
  };
  const get=async(id,held=false)=>{
    const ready=page.waitForEvent('download');
    await click(id);
    if (held) await click('proceed');
    const item=await ready;
    return fs.readFileSync(await item.path(),'utf8');
  };
  const clear=async()=>{
    await click('clear');
    await page.click('[value=clear]');
    await show('choose');
  };
  const invoice=async()=>{
    await pick('checkInvoice',aws+'invoice.json');
    await show('invoice');
  };
  const budget=async()=>{
    await click('setLimit');
    await page.fill('[name=limit]','230000');
    await page.fill('[name=end]','2025-04-30');
    await page.check('#budgetForm [name=matched]');
    await page.click('#budgetForm .primary');
    await show('projection');
  };
  const reports=async(held=false)=>{
    await click('prepare');
    const short=await get('executive',held), full=await get('download',held);
    assert.equal(short.trimEnd(),await el('summary').textContent());
    assert(full.startsWith(short));
    await click('print');
    if (held) {
      assert.equal(await el('proceed').innerText(),'Print previous review');
      await click('proceed');
    }
    const printed=await page.evaluate(()=>window.printed.pop());
    assert(printed.endsWith(full));
    assert.equal(printed.startsWith('Previous review'),held);
    assert.equal(await el('paper').textContent(),'');
    assert.equal(short.trimEnd(),await el('summary').textContent());
    assert(!short.includes('Provider evidence') && full.includes('Provider evidence'));
    return {short,full};
  };
  await pick('choose',aws+'cost.csv');
  await show('total');
  assert.equal(await el('total').innerText(),'USD 240,000');
  if (scenario==='reopen') {
    await invoice();
    await budget();
    const checked=await reports();
    assert.match(checked.short,/242,400/);
    assert.match(checked.short,/2,400 higher/);
    assert.match(checked.short,/10,000 over/);
    await page.click('#keep summary');
    const raw=await get('save');
    assert.deepEqual(Object.keys(JSON.parse(raw)),['version','files']);
    await clear();
    await pick('reopen',{name:'sources.yawn',mimeType:'application/json',buffer:Buffer.from(raw)});
    await show('total');
    const restored=await reports();
    assert.match(restored.short,/Invoice · Not checked/);
    assert.match(restored.short,/Budget · Not checked/);
    assert.doesNotMatch(restored.full,/242,400|2,400 higher|230,000|10,000 over/);
    await invoice();
    const single=await reports();
    assert.match(single.short,/2,400 higher/);
    assert.match(single.short,/Budget · Not checked/);
    assert.doesNotMatch(single.full,/10,000 over|230,000/);
    await budget();
    // Reopening starts a new identity scope. All other bytes must match.
    const rechecked=await reports();
    const reference=/Review ([A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}) · Invoice file [A-HJ-NP-Z2-9]{4}/;
    const previous=checked.short.match(reference), fresh=rechecked.short.match(reference);
    assert(previous && fresh && previous[1]!==fresh[1]);
    for (const kind of ['short','full']) {
      assert.equal(rechecked[kind],checked[kind].replace(previous[0],fresh[0]));
    }
    await pick('replace','examples/enterprise-v1/previous.csv');
    await el('total').filter({hasText:'USD 248,000'}).waitFor();
    const different=await reports();
    assert.match(different.short,/Invoice · Not supported/);
    assert.doesNotMatch(different.full,/242,400|2,400 higher|230,000|10,000 over/);
  } else if (scenario==='checks') {
    await invoice();
    await budget();
    const accepted=await reports();
    await pick('checkInvoice','evaluation/multi95/example/azure.json');
    await show('problem');
    assert.match(await el('summary').textContent(),/Earlier AWS invoice/);
    await click('setLimit');
    await page.fill('[name=limit]','0');
    await page.check('#budgetForm [name=matched]');
    await page.click('#budgetForm .primary');
    await show('problem');
    await click('plan');
    await click('back');
    const held=await reports(true);
    assert.match(held.short,/Earlier budget/);
    assert.match(held.short,/10,000 over/);
    assert.match(held.short,/Earlier AWS invoice/);
    // A recipient must see which checks were retained. No other byte may change.
    for (const kind of ['short','full']) {
      const expected=accepted[kind].replace('Review status\n','Review status\nEarlier AWS invoice used. Replacement rejected.\n')
        .replace('Budget ·','Earlier budget used. Change rejected.\nBudget ·');
      assert.equal(held[kind],expected);
    }
    await page.evaluate(()=>{
      active.data.asOf='2000-01-01';
      window.dispatchEvent(new Event('focus'));
    });
    assert.match(await el('summary').textContent(),/Recheck the budget/);
    await invoice();
    const one=await reports(true);
    assert.doesNotMatch(one.short,/Earlier AWS/);
    assert.match(one.short,/Earlier budget/);
    assert.match(one.short,/Recheck the budget/);
    assert.doesNotMatch(one.short,/10,000 over/);
    await budget();
    assert.doesNotMatch((await reports()).short,/Earlier/);
  } else if (scenario==='scope') {
    const bills='examples/enterprise-v1/';
    await pick('replace',[bills+'previous.csv',bills+'current.xlsx']);
    await click('confirm');
    await show('total');
    const original=await reports();
    for (const file of [bills+'previous.csv',broken]) {
      await pick('another',file);
      await show('problem');
    }
    await pick('replace',broken);
    await show('problem');
    await click('prepare');
    await click('print');
    const warning=await el('previousNote').innerText();
    for (const fragment of ['replacement file','comparison period','Feb 2026 · USD 248,000','Mar 2026 · USD 312,000']) {
      assert(warning.includes(fragment),fragment);
    }
    await click('cancelExport');
    assert.deepEqual(await page.evaluate(()=>window.printed),[]);
    await pick('another',bills+'next.csv');
    await show('scope');
    await click('reject');
    assert.deepEqual(await reports(true),original);
    await pick('another',bills+'next.csv');
    await click('confirm');
    await show('total');
    assert.match((await reports()).short,/291,000/);
  } else if (scenario==='precision') {
    for (const [before,total,expected] of [
      ['240000.00','259392.00','Pretax amounts agree'],
      ['239999.99','259391.99','USD 0.01 lower before tax']
    ]) {
      const json=fs.readFileSync(aws+'invoice.json','utf8')
        .replaceAll('242400.00',before).replace('261792.00',total);
      await pick('checkInvoice',{name:'invoice.json',mimeType:'application/json',buffer:Buffer.from(json)});
      await el('summary').filter({hasText:expected}).waitFor({state:'attached'});
      assert((await reports()).short.includes(expected));
    }
    for (const [amount,currency] of [['2.101','USD'],['999999999999999.123456789012','USD'],['12','EUR']]) {
      await pick('replace',{name:'charges.csv',mimeType:'text/csv',
        buffer:Buffer.from('date,provider,amount,currency\n2025-01-01,North,'+amount+','+currency+'\n')});
      await page.locator('#work:not([inert])').waitFor();
      assert.equal((await el('total').textContent()).replaceAll(',',''),currency+' '+amount);
      assert(await el('setLimit').isHidden());
      assert.match((await reports()).short,/Budget · Not supported/);
    }
  } else {
    const original=await reports();
    await pick('replace',broken);
    await show('problem');
    await click('prepare');
    const count=downloads.length;
    await el('executive').press('Enter');
    assert(await el('previous').isVisible(),'Previous review needs confirmation');
    assert.equal(await page.evaluate(()=>document.activeElement.textContent),'Cancel');
    if (engine==='chromium') {
      const issues=await page.evaluate(async()=>(await axe.run(document,{
        runOnly:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']
      })).violations.map(v=>v.id));
      assert.deepEqual(issues,[]);
    }
    // On macOS WebKit the native full keyboard traversal shortcut is Option-Tab.
    const modifier=engine==='webkit' && process.platform==='darwin'?'Alt+':'';
    await page.keyboard.press(modifier+'Tab');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'proceed');
    await page.keyboard.press(modifier+'Shift+Tab');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'cancelExport');
    await page.keyboard.press('Escape');
    await el('previous').waitFor({state:'hidden'});
    assert.equal(await page.evaluate(()=>document.activeElement.id),'executive');
    assert.equal(downloads.length,count);
    assert.deepEqual(await reports(true),original);
    await click('executive');
    const before=downloads.length;
    // A delayed confirmation after a new request or Clear must do nothing.
    await page.evaluate(()=>{
      importFiles([new File(['invalid'],'late.csv')],task='open');
      by('proceed').click();
      clear();
      by('proceed').click();
    });
    await show('choose');
    assert.equal(await el('previousNote').textContent(),'');
    await pick('choose',broken);
    await show('problem');
    await pick('choose',aws+'cost.csv');
    await show('total');
    await pick('replace',[]);
    assert.equal(downloads.length,before);
    assert.deepEqual(await reports(),original);
  }
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(engine,scenario,'passed');
}

(async()=>{
  const browser=await require('playwright')[engine].launch();
  try {
    for (const scenario of only?[only]:['reopen','rejected','checks','scope','precision']) await test(browser,scenario);
  } finally { await browser.close() }
})().catch(e=>{console.error(e);process.exitCode=1});
