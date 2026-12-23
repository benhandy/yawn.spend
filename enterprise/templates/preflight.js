// Advisory only. This file never makes a network request or writes browser storage.
(() => {
  const byId = id => document.getElementById(id);
  const input = byId('file'), note = byId('precheck'), pair = byId('pair-check');
  const replacement = byId('replacement'), submit = pair.querySelector('button');
  const scale = 10n ** 12n;
  const limit = 1000000;
  const fallback = {kind:'preview', title:'Use the full preview',
    detail:'This browser check covers simple, unquoted daily CSV files only. Preview checks supported CSV and XLSX formats.'};

  function amount(value) {
    if (!/^\d{1,18}(?:\.\d{1,12})?$/.test(value)) throw Error();
    const [whole, fraction=''] = value.split('.');
    return BigInt(whole)*scale + BigInt(fraction.padEnd(12,'0'));
  }
  function display(value) {
    const fraction = String(value%scale).padStart(12,'0').replace(/0+$/, '');
    return String(value/scale)+'.'+fraction.padEnd(2,'0');
  }

  async function inspect(file) {
    if (file.size > limit) return {kind:'limit',title:'File exceeds 1 MB',detail:'Request a smaller complete export.'};
    if (!/\.csv$/i.test(file.name)) return fallback;
    const text = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
    if (text.includes('"')) return fallback;
    const lines = text.replace(/\r?\n$/,'').split(/\r?\n/,504);
    if (lines.shift() !== 'date,provider,amount,currency' || lines.length > 501) return fallback;
    const control = lines.at(-1)?.startsWith(',Total,') ? lines.pop().split(',') : null;
    if (!lines.length || lines.length > 500) return fallback;
    const dates = new Set(), seen = new Map(), repeats = [];
    let unit, sum=0n;
    for (const [index,line] of lines.entries()) {
      const fields = line.split(',');
      const [day,provider,value,currency] = fields;
      if (fields.length!==4 || !provider || provider.length>80 || !/^[A-Z]{3}$/.test(currency)
          || !/^\d{4}-\d\d-\d\d$/.test(day)) return fallback;
      const time = Date.parse(day+'T00:00:00Z');
      if (new Date(time).toISOString().slice(0,10)!==day) return fallback;
      if (unit && unit!==currency) return {kind:'currency',title:'Different currencies',detail:'Get one currency per bill. Never add these amounts together.'};
      unit=currency;
      dates.add(time);
      const valueUnits=amount(value), key=JSON.stringify([day,provider,String(valueUnits)]);
      if (seen.has(key)) repeats.push({first:seen.get(key),second:index+2,day,provider,valueUnits});
      else seen.set(key,index+2);
      sum+=valueUnits;
    }
    if (control && (control.length!==4 || control[3]!==unit)) return fallback;
    const printed=control ? amount(control[2]) : null;
    const days=[...dates].sort((a,b)=>a-b);
    for (let i=1;i<days.length;i++) {
      const next=days[i-1]+86400000;
      if (next!==days[i]) return {kind:'gap',title:'Missing '+new Date(next).toISOString().slice(0,10),
        detail:'Find this day in the ledger. Export the full period again and choose the new file above. Never assume a missing day was zero.'};
    }
    if (repeats.length>1) return {kind:'groups',title:'Several matching rows',detail:'Preview the original to check each group against posting references.'};
    if (repeats.length) {
      const {first,second,day,provider,valueUnits}=repeats[0];
      if (!valueUnits) return fallback;
      return {kind:'repeat',title:'Rows '+first+' and '+second+' match',
        detail:day+' · '+provider+' · '+unit+' '+display(valueUnits)+' each. Check both posting references. List one repeated posting once, or combine two genuine charges into one line. If uncertain, keep the original for review.'};
    }
    if (printed!==null && printed!==sum) return {kind:'total',title:'The printed total differs',
      detail:'Rows add to '+unit+' '+display(sum)+'. The statement shows '+unit+' '+display(printed)+'. Reconcile the source, then choose a fresh export above. Never edit or remove the total.'};
    if (note.dataset.unit && (unit!==note.dataset.unit || days.length!==Number(note.dataset.days)))
      return {kind:'scope',title:'Check comparison scope',detail:'This file covers '+days.length+' days in '+unit+'. Your saved series uses '+note.dataset.days+' days in '+note.dataset.unit+'. Keep full periods intact.'};
    return {kind:'checked',title:'Ready for the full preview',controlled:printed!==null,
      detail:days.length+' days · '+lines.length+' charges · '+unit+' '+display(sum)+(printed===null?' · No printed total.':' · Printed total matches.')+' Confirm the dates, accounts and filters against the source.'};
  }

  const preview=byId('upload').querySelector('button');
  const action=document.createElement('a');
  action.className='primary';
  let original, fresh;
  async function check() {
    const file=input.files[0];
    original=fresh=null;
    pair.hidden=true;
    pair.reset();
    submit.disabled=true;
    byId('fresh-result').textContent='';
    action.remove();
    preview.classList.add('primary');
    preview.textContent='Preview export →';
    note.replaceChildren();
    delete note.dataset.kind;
    if (!file) return;
    note.textContent='Checking this file in your browser…';
    const result=await inspect(file).catch(()=>fallback);
    if (file!==input.files[0]) return;
    const title=document.createElement('strong'), detail=document.createElement('p');
    title.textContent=result.title;
    detail.textContent=result.detail;
    const label=document.createElement('p');
    label.className='note';
    label.textContent='Browser check only · Nothing submitted. Preview runs all checks.';
    note.replaceChildren(title,detail,label);
    note.dataset.kind=result.kind;
    const paired=result.kind==='repeat' && 'FormDataEvent' in window;
    if (paired || ['total','gap','currency','limit'].includes(result.kind)) {
      action.href=paired?'#posting-count':'#file';
      action.textContent=paired?'Check both postings ↓':'Choose a fresh file ↑';
      preview.before(action);
      preview.classList.remove('primary');
      preview.textContent='Preview original alone';
    }
    if (paired) {
      original=file;
      pair.hidden=false;
      pair.elements.source_bytes.value=String(file.size);
    }
  }
  input.addEventListener('change',check);
  replacement.addEventListener('change',async()=>{
    fresh=null;
    submit.disabled=true;
    pair.elements.confirmed.checked=false;
    const file=replacement.files[0], status=byId('fresh-result');
    status.textContent='';
    if (!file || !original) return;
    if (file.size+original.size>limit) {
      status.textContent='Over 1 MB combined. Preview the original alone, then check its replacement separately.';
      return;
    }
    status.textContent='Checking the replacement…';
    const result=await inspect(file).catch(()=>fallback);
    if (file!==replacement.files[0] || !original) return;
    if (!result.controlled) {
      status.textContent=result.detail+' Use a complete, unquoted CSV with a printed Total or preview the original separately.';
      return;
    }
    status.textContent=result.detail;
    fresh=file;
    submit.disabled=false;
  });
  pair.addEventListener('submit',event=>{
    if (!original || !fresh || original!==input.files[0] || fresh!==replacement.files[0]) event.preventDefault();
  });
  pair.addEventListener('formdata',event=>{
    if (original && fresh) event.formData.set('file',new Blob([original,fresh]),'pair.csv');
  });
  window.addEventListener('pageshow',event=>{if(event.persisted) check();});
})();
