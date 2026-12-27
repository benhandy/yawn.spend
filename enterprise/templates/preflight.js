// Advisory only. This file never makes a network request or writes browser storage.
(() => {
  const byId = id => document.getElementById(id);
  const input = byId('file'), note = byId('precheck'), pair = byId('pair-check');
  const replacement = byId('replacement'), submit = pair.querySelector('button');
  const scale = 10n ** 12n;
  const limit = 1000000;
  const fallback = {kind:'preview', title:'Use the full preview',
    detail:'This browser check covers daily CSV files with one record per line. Preview checks supported CSV and XLSX formats.'};

  function amount(value) {
    const [whole, fraction=''] = value.split('.');
    return BigInt(whole)*scale + BigInt(fraction.padEnd(12,'0'));
  }
  function display(value) {
    const fraction = String(value%scale).padStart(12,'0').replace(/0+$/, '');
    return String(value/scale)+'.'+fraction.padEnd(2,'0');
  }

  const rules = JSON.parse(note.dataset.rules);
  const reserved = new RegExp(rules.reserved,'i');
  const compact = new RegExp('^(?:'+rules.compact+')$','i');
  const headers = {kind:'headers',title:'Check the four headings',
    detail:'Use one column each for date, provider, amount and currency. Request a daily charges CSV. Check coverage and units before changing columns.'};
  const calendar = {kind:'calendar',title:'Check the billing dates',
    detail:'Use real dates in YYYY-MM-DD format. Include only completed UTC days.'};
  const separator = {kind:'separator',title:'Check the number format',
    detail:'A comma inside an amount can mean different things. Export from the source with a decimal point and no grouping marks. Never guess the conversion.'};
  const precision = {kind:'precision',title:'Check the amounts',
    detail:'Use plain nonnegative decimals in major units, with up to 15 whole digits per charge and 12 fractional digits. Keep the original precision.'};
  const role = {kind:'role',title:'Separate charges from adjustments',
    detail:'Keep payments, credits, taxes and summaries out of daily charges. Do not relabel them as providers.'};
  const alias = {kind:'alias',title:'Check provider aliases',
    detail:'Use consistent, short nonpersonal names. Keep capitalization and spacing identical across rows.'};

  // Only one physical line per row. Do not repair malformed quotes or
  // interpret regional number separators as decimal or grouping marks.
  function columns(line,max=510,separator=',') {
    if (line.length>max) throw Error();
    const fields=[];
    let start=0;
    while (start<=line.length) {
      let end=start;
      if (line[start]==='"') {
        end++;
        while (end<line.length) {
          if (line[end]!=='"') end++;
          else if (line[end+1]==='"') end+=2;
          else break;
        }
        if (end===line.length) throw Error();
        fields.push(line.slice(start+1,end).replace(/""/g,'"'));
        end++;
        if (end<line.length && line[end]!==separator) throw Error();
      } else {
        while (end<line.length && line[end]!==separator) end++;
        const value=line.slice(start,end);
        if (value.includes('"')) throw Error();
        fields.push(value);
      }
      start=end+1;
    }
    return fields;
  }

  function checkDaily(file,lines,delimiter,order,names) {
    const hold=detail=>({kind:'daily-help',title:'Check the daily export',detail});
    if(file.size>65536 || lines.length>366 || !lines.length)
      return hold('Use 1 to 366 complete days and at most 64 KiB. Open Budget for the daily format.');
    let first, expected;
    for(const [i,line] of lines.entries()){
      let row;
      try{ row=columns(line,510,delimiter); }catch{ return hold('Check CSV quoting on row '+(i+2)+'.'); }
      if(row.length===4)row=order.map(index=>row[index]);
      const [day,scope,unit,value]=row;
      const where='Row '+(i+2)+' · ';
      if(row.length!==4)return hold(where+'Include date, scope, unit and amount.');
      if(!i){
        first=row;
        if(!['USD','credits'].includes(unit) || !scope.trim() || scope.length>72)
          return hold(where+'Use one account reference and the unit USD or credits.');
        expected=new Date(day+'T00:00:00Z');
        if(!/^\d{4}-\d\d-\d\d$/.test(day) || !Number.isFinite(expected.getTime()))
          return hold(where+'Use the first UTC date in YYYY-MM-DD format.');
      }
      if(scope!==first[1] || unit!==first[2])
        return hold(where+'Different account or unit. Export one account in one unit.');
      const next=expected.toISOString().slice(0,10);
      if(day!==next)return hold(where+'Expected '+next+'. Check the source for a gap or duplicate. Never fill a missing day with zero.');
      const valid=unit==='USD'?/^\d{1,12}(?:\.\d{1,2})?$/:/^\d{1,12}(?:\.\d{1,6})?$/;
      if(!valid.test(value))return hold(where+'Check the original '+unit+' amount. Use unsigned decimals with up to '+(unit==='USD'?2:6)+' places.');
      expected.setUTCDate(expected.getUTCDate()+1);
    }
    return {kind:'daily',title:'Daily usage',first,
      detail:'Date, account, unit and amount from '+names.join(' · ')+'. '+lines.length+' UTC '+(lines.length===1?'date':'dates')+' listed. Confirm coverage before using these totals for a budget.'};
  }

  async function inspect(file) {
    if (/\.(gz|zip)$/i.test(file.name) || (file.size > limit && /\.csv$/i.test(file.name)))
      return {kind:'delivery',title:'Check the original delivery',
        detail:'Use the monthly review for a supported AWS or Azure delivery. Keep every part together. Other statement files must fit the 1 MB limit.'};
    if (file.size > limit) return {kind:'limit',title:'File exceeds 1 MB',detail:'Request a smaller complete export.'};
    if (/\.xlsx$/i.test(file.name)) return {...fallback,title:'Workbook needs the full preview',
      detail:'Use a single values-only sheet named Charges, Daily charges or Sheet1. Include one header row and no formulas. The isolated reader will check the workbook.'};
    if (!/\.csv$/i.test(file.name)) return fallback;
    const text = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
    const lines = text.replace(/(?:\r\n|\r|\n)$/,'').split(/\r\n|\r|\n/,rules.rows+4);
    const header=lines.shift();
    for(const delimiter of [',',';','\\t']){
      let fields;
      try{fields=columns(header,510,delimiter)}catch{continue}
      if(fields.length!==4 || fields.some(h=>!/^[A-Za-z_ ]{1,64}$/.test(h)))continue;
      const keys=fields.map(h=>h.trim().toLowerCase().replaceAll('_',' '));
      const order=Object.values(rules.daily).map(words=>keys.findIndex(key=>words.includes(key)));
      if(order.every(i=>i>=0)&&new Set(order).size===4)
        return checkDaily(file,lines,delimiter,order,order.map(i=>fields[i]));
    }
    const source = columns(header,16384);
    const fields=new Set(source.map(x=>x.toLowerCase()));
    const azure=['invoiceid','billingaccountid','costinbillingcurrency','metercategory'].every(x=>fields.has(x));
    const aws=['bill/InvoiceId','lineItem/UnblendedCost','lineItem/ProductCode'].every(x=>source.includes(x));
    if(azure || aws)
      return {kind:'month',title:(azure?'Azure':'AWS')+' cost export',
        detail:'Preview one closed USD month. The review checks account boundaries and separates direct AI charges from other services.'};
    if(source.join(',')==='source,document,account,scope,start,end,currency,basis,date,provider,line,amount')
      return {kind:'preview',title:'Service statement',detail:'Preview will check every line and the printed USD Total. Keep the independent cost export in Budget.'};
    if(source.includes('lineItem/UnblendedCost') || source.includes('BilledCost'))
      return {kind:'cost',title:'This looks like a cost report',detail:'Use Budget to review recorded costs. Spending needs a separate statement.'};
    const labels = source.map(label=>{
      const name=label.replace(/^ +| +$/g,'');
      if (name.length>64 || !/^[A-Za-z][ A-Za-z0-9_.-]*$/.test(name)) return null;
      const key=name.toLowerCase().replace(/[ _-]+/g,' ');
      return Object.hasOwn(rules.aliases,key) ? rules.aliases[key] : null;
    });
    const order=['date','provider','amount','currency'].map(key=>labels.indexOf(key));
    if (labels.length!==4 || order.includes(-1)) {
      if (source.length===1) return source[0].includes(';') ? rules.layout.regional : rules.layout.first;
      if (labels.filter(label=>label==='currency').length>1) return rules.layout.currency;
      const words = new Set(source.slice(0,64).flatMap(name =>
        name.slice(0,128).replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase().match(/[a-z]+/g) || []));
      return rules.guides.find(guide => guide.words.split(' ').some(word => words.has(word))) || headers;
    }
    const rows=lines.map(line=>{
      const values=columns(line);
      if (values.length!==4) throw Error();
      return order.map(index=>values[index]);
    });
    const control = rows.length && rows.at(-1)[0]==='' && rows.at(-1)[1]==='Total' ? rows.pop() : null;
    if (!rows.length || rows.length>rules.rows) return {kind:'rows',title:'Check the charge rows',
      detail:'Include 1 to '+rules.rows+' daily charges. A printed total by itself is not evidence of individual charges.'};
    const dates = new Set(), seen = new Map(), repeats = [], providers = new Map();
    const today=new Date().toISOString().slice(0,10);
    let unit, sum=0n;
    for (const [index,[day,provider,value,currency]] of rows.entries()) {
      if (reserved.test(provider) || compact.test(provider.replace(/[ ._-]/g,''))) return role;
      if (!/^[A-Za-z0-9][ A-Za-z0-9_.-]{0,63}$/.test(provider) || provider.endsWith(' ') ||
          provider.includes('  ') || /(^|[ ._-])(sk[-_]|bearer[ ._-]|gh[pousr]_|github_pat_|akia|xox[baprs]-)/i.test(provider)) return alias;
      const keyName=provider.toLowerCase();
      if (providers.has(keyName) && providers.get(keyName)!==provider) return alias;
      providers.set(keyName,provider);
      if (providers.size>rules.providers) return {kind:'providers',title:'Too many providers',
        detail:'Review the export scope. The workspace supports up to '+rules.providers+' aliases.'};
      if (!/^\d{4}-\d\d-\d\d$/.test(day) || day<'0001-01-01' || day>=today) return calendar;
      const time=Date.parse(day+'T00:00:00Z');
      if (!Number.isFinite(time) || new Date(time).toISOString().slice(0,10)!==day) return calendar;
      if (!/^[A-Z]{3}$/.test(currency)) return {kind:'currency',title:'Check the currency code',
        detail:'Use one three-letter uppercase currency throughout the export.'};
      if (unit && unit!==currency) return {kind:'currency',title:'Different currencies',detail:'Get one currency per bill. Never add these amounts together.'};
      unit=currency;
      dates.add(time);
      if (value.includes(',')) return separator;
      if (!/^(?:0|[1-9]\d{0,14})(?:\.\d{1,12})?$/.test(value)) return precision;
      const valueUnits=amount(value), key=JSON.stringify([day,provider,String(valueUnits)]);
      if (seen.has(key)) repeats.push({first:seen.get(key),second:index+2,day,provider,valueUnits});
      else seen.set(key,index+2);
      sum+=valueUnits;
    }
    if (control && control[3]!==unit) return {kind:'currency',title:'Check the printed currency',
      detail:'The Total row must use the same currency as the charges. Check the source statement.'};
    if (control && control[2].includes(',')) return separator;
    if (control && !/^(?:0|[1-9]\d{0,19})(?:\.\d{1,12})?$/.test(control[2])) return precision;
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
      detail:days.length+(days.length===1?' day':' days')+' · '+rows.length+(rows.length===1?' charge':' charges')+
        ' · '+unit+' '+display(sum).replace(/\B(?=(\d{3})+\.)/g, ',')+
        (printed===null?' · No printed total.':' · Printed total matches.')+' Check dates, accounts and filters.'};
  }

  const preview=byId('upload').querySelector('button'), previewTime=byId('preview-time');
  const action=document.createElement('a');
  action.className='primary';
  // Keep the selected file in this page until the owner chooses a specific review.
  const daily=byId('route-daily'), month=byId('route-month');
  let original, fresh, selected;
  for(const [form,key] of [[daily,'daily'],[month,'source']]){
    if(!form)continue;
    form.addEventListener('submit',event=>{
      if(form.hidden || !selected || input.files[0]!==selected)event.preventDefault();
    });
    form.addEventListener('formdata',event=>{
      if(!form.hidden && selected && input.files[0]===selected)event.formData.set(key,selected);
    });
  }
  async function check() {
    const file=input.files[0];
    original=fresh=selected=null;
    if(previewTime)previewTime.hidden=false;
    preview.hidden=false;
    for(const form of [daily,month])if(form){ form.hidden=true; form.reset(); }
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
    label.textContent='Browser check only · Nothing submitted yet.';
    note.replaceChildren(title,detail,label);
    note.dataset.kind=result.kind;
    if(['daily','month','daily-help','delivery'].includes(result.kind)){
      const route=result.kind==='month'?month:result.kind==='daily'?daily:null;
      if(previewTime)previewTime.hidden=true;
      preview.hidden=true;
      if(route && 'FormDataEvent' in window){
        selected=file;
        if(route===daily){
          const [start,scope,unit]=result.first;
          daily.elements.start.value=start;
          daily.elements.scope.value=scope;
          daily.elements.kind.value=unit;
        }
        route.hidden=false;
      }else{
        action.href=result.kind==='delivery'||result.kind==='month'?'/budget/full/':'/budget/';
        action.textContent=result.kind==='delivery'||result.kind==='month'?'Open monthly review →':'Review in Budget →';
        preview.before(action);
      }
      return;
    }
    if(result.kind==='cost'){
      action.href='/budget/native/';
      action.textContent='Review in Budget →';
      preview.before(action);
      preview.classList.remove('primary');
      return;
    }
    const paired=result.kind==='repeat' && 'FormDataEvent' in window;
    if (paired || !['preview','checked','scope','groups','repeat'].includes(result.kind)) {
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
  byId('upload').addEventListener('submit',event=>{
    if(preview.hidden)event.preventDefault();
  });
  input.addEventListener('change',check);
  // The file field can be interactive while the rest of the page is arriving.
  if (input.files.length) check();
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
      status.textContent=result.detail+' Use a complete CSV with a printed Total or preview the original separately.';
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
