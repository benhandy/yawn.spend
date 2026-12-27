// Three consecutive four-week billing cycles imported after close. Never backdate an owner decision or a forecast.
const assert = require('node:assert/strict');
const fs = require('node:fs');

function fixture(cycle, rate, billed) {
  const days = 28;
  const dates = Array.from({length:days}, (_, i)=>
    new Date(Date.UTC(2025,0,1+days*(cycle-1)+i)).toISOString().slice(0,10));
  const start = dates[0], end = dates.at(-1);
  const unit = i => i===days-1 ? rate+2400 : rate;
  const providers = i => i%2===0 ? 'Pine' : 'Harbor';
  const daily = 'date,scope,unit,amount\n'+dates.map(d=>d+',Orbit / Production,USD,'+rate+'\n').join('');
  const bill = 'date,provider,amount,currency\n'+dates.map((d,i)=>
    [d,providers(i),unit(i),'USD'].join(',')+'\n').join('')+',Total,'+billed+',USD\n';
  const evidence = kind => 'source,document,account,scope,start,end,currency,basis,date,provider,line,amount\n'+
    dates.map((d,i)=>[kind,kind+cycle,'Orbit','Production',start,end,'USD','service',d,
      kind==='usage'?'ALL':providers(i),'L'+i,kind==='usage'?rate:unit(i)].join(',')+'\n').join('');
  return {start,end,daily,bill,evidence};
}

module.exports = async function closeQuarter(p,{base,press,open,view,action,until,deliver}){
  for (const row of [[1,6000,170400],[2,6500,184400],[3,7000,198400]]) {
    const {start,end,daily,bill,evidence}=fixture(...row);
    await p.goto(base+'/budget/');
    if(row[0]!==1){
      await (await open(p,'form:has(button[value=archive]) input[name=confirm]')).check();
      await press(p,action('archive'));
    }
    for (const [name,value] of Object.entries({scope:'Orbit / Production',limit:'210000',start,end}))
      await p.fill('form.terms [name='+name+']',value);
    await p.check('[name=agree]');
    await press(p,action('save'));
    await (await open(p,'#schedule-source [name=complete]')).check();
    await p.check('#schedule-source [name=automatic]');
    await press(p,action('source-connect'));
    const key = p.waitForEvent('download');
    await (await open(p,action('source-key'))).click();
    deliver(daily,1,0,fs.readFileSync(await (await key).path()));
    await until(p,/Private inbox · Accepted/i);
    await p.goto(base+'/#upload');
    await p.setInputFiles('#file',{name:'service.csv',mimeType:'text/csv',buffer:Buffer.from(bill)});
    await p.waitForSelector('#precheck .note');
    await press(p,'#upload button');
    await p.waitForSelector('#import-result',{timeout:30000});
    await p.check('form[action="/save/"] [name=scope]');
    await view(p,"statement");
    await press(p,'form[action="/save/"] button.primary');
    await p.goto(base+'/budget/close/');
    await p.selectOption('select[name=bill]',{index:1});
    for(const kind of ['usage','statement']){
      await p.setInputFiles('[data-kind='+kind+']',{name:kind+'.csv',mimeType:'text/csv',buffer:Buffer.from(evidence(kind))});
      await p.waitForFunction(k=>document.getElementById(k).value.length>0,kind);
    }
    await (await open(p,'[name=confirm]')).check();
    await press(p,action('bind'));
    assert.match(await p.innerText('main'),/2,400 unexplained/);
    const download=p.waitForEvent('download');
    await (await open(p,action('export'))).click();
    const brief=fs.readFileSync(await (await download).path(),'utf8');
    assert.match(brief,/Statement minus usage · USD \+2400/);
    assert.ok(brief.includes(end+' · USD +2400'));
    assert.match(brief,/No eligible forecast issued before close/);
    console.error('reconciled',end,'unexplained USD +2400');
    if(row[0]===3) {
      await p.evaluate(()=>scrollTo(0,0));
      await view(p,'close');
      await p.goto(base+'/');
      await view(p,'history');
      const facts=p.locator('.day-facts');
      assert.match(await facts.innerText(), /198,400[\s\S]+196,000/);
      await facts.locator('[href$="#bill-lines"]').press('Enter');
      await p.waitForSelector('#bill-lines:visible');
      await p.locator('.difference summary').press('Enter');
      assert.match(await p.locator('.difference').innerText(), /Recorded 7,000 · billed 9,400[\s\S]+Row 29 · L27 · Harbor · USD 9400/);
      await p.goto(base+'/');
    }
  }
};
