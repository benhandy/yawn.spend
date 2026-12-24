const get=id=>document.getElementById(id);
const content=get('content');
const button=(action,label,primary=false)=>'<button data-action="'+action+'"'+(primary?' class="dark"':'')+'>'+label+'</button>';
const line=(label,value)=>'<div class="line"><span>'+label+'</span><strong>'+value+'</strong></div>';
const title=(eyebrow,heading,lead='')=>'<p class="label">'+eyebrow+'</p><h1>'+heading+'</h1>'+(lead?'<p class="intro">'+lead+'</p>':'');
function select(id,label,values,n){
 return '<label>'+label+'<select id="'+id+'">'+values.map((v,i)=>'<option value="'+i+'"'+(i===n?' selected':'')+'>'+v+'</option>').join('')+'</select></label>';
}
function check(id,label,on){
 return '<label class="check"><input type="checkbox" id="'+id+'"'+(on?' checked':'')+'>'+label+'</label>';
}
function numeric(id,label,n,max=86400,min=0){
 return '<label>'+label+'<input type="number" autocomplete="off" step="1" min="'+min+'" max="'+max+'" id="'+id+'" value="'+(n??'')+'"></label>';
}
const blank=()=>cases.map((_,i)=>empty(i));
let records=blank(),slot=0,view='start',method=0,task=0,topic=0,preset=1,model=freshModel(preset);
let since=null,elapsed=0,pending=null,epoch=0;
const codes='UWMSD';
const labels=['U · Unknown','W · Opinion','M · Specific','S · Strong','D · Contrary'];
const tabs=Array.from(document.querySelectorAll('nav button'));
const current=()=>records[slot];
const asNumber=id=>Number(get(id).value);
const on=(id,fn)=>get(id).onchange=fn;
const say=message=>get('status').textContent=message;
function confirmAction(message,fn){
 get('confirm').textContent=message;
 pending=fn;
 document.querySelector('dialog').showModal();
}
get('cancel').onclick=()=>document.querySelector('dialog').close();
get('proceed').onclick=()=>{
 const fn=pending;pending=null;
 document.querySelector('dialog').close();
 fn();
};
document.querySelector('dialog').onclose=()=>{pending=null};
function time(){
 return elapsed+(since===null?0:performance.now()-since);
}
function clock(){
 if(get('clock')){
  const seconds=Math.floor(time()/1000);
  get('clock').textContent=Math.floor(seconds/60)+'m '+String(seconds%60).padStart(2,'0')+'s';
 }
}
setInterval(clock,1000);
function timer(){
 return '<div class="row"><time id="clock"></time>'+button('tick',since===null?'Start timer':'Pause')+button('zero','Reset timer')+'</div><small>Local stopwatch · resets when changing case or task. Enter task seconds explicitly.</small>';
}
function section(key,n){
 const part=guide[key].split('<h2>')[n+1];
 return part?'<details><summary>'+part.replace('</h2>','</summary>')+'</details>':'';
}
function activeCase(){
 const c=cases[slot];
 return select('case','Fictional business · fixed screening order',cases.map((x,i)=>(i+1)+' · '+x.name),slot)+
 '<div class="flag"><b>'+(slot<8?'Target rehearsal':'Satisfied comparison')+' · '+phases[current().phase]+'</b><p>'+c.profile+'</p></div>';
}
function overview(){
 const count=records.filter(r=>r.phase>0).length;
 return '<div class="split"><div>'+title('01　/　Supervised discovery','What takes work every month?','Reconstruct the last AI bill before showing the product. Find the step a finance owner would actually replace.')+
 '<div class="row">'+button('session','Begin interview →',true)+button('practice','Time a review')+button('seed','Load ten examples')+'</div></div>'+
 '<div><p class="label">Practice only　/　8 targets + 2 comparisons</p>'+
 records.map((r,i)=>'<button class="caseLink" data-action="case'+i+'"><span>'+cases[i].name+'</span><small>'+phases[r.phase]+'</small></button>').join('')+
 '<small>'+count+' of 10 slots touched · no live research</small></div></div>'+
 '<section class="split"><div><h2>Real commercial evidence</h2><p>This rehearsal accepts no genuine interview records. These counts cover this study only. They never change when you load examples.</p></div><div>'+
 ['Completed interviews','Businesses represented','Observed live workflows','Confirmed recurring problems','Confirmed budget owners','Partner commitments','Approved trials','Signed agreements','Paying customers'].map(label=>line(label,0)).join('')+
 line('Recurring revenue','Unknown')+line('Willingness to pay','Unknown')+'</div></section>';
}
function interview(){
 const r=current(),c=cases[slot];
 return '<div class="split"><div>'+title('02　/　Interview · 25 minutes','The last bill','“Walk me through the last time you checked AI expenditure. What happened next?”')+timer()+
 '<div class="flag"><p>“'+c.question+'”</p><small>Case-specific follow-up. Ask after the unaided account.</small></div>'+
 [0,1,2,3,4,5].map(i=>section('interview',i)).join('')+'</div><div>'+activeCase()+
 select('phase','Interview status',phases,r.phase)+
 '<h3>Roles in this organisation</h3>'+roles.slice(1).map((x,i)=>check('role'+(i+1),x,r.roles.includes(i+1))).join('')+
 numeric('minutes','Current effort · staff minutes per month',r.minutes)+
 '<details><summary>Facilitator notes</summary><p>'+c.objection+'</p><p>'+c.expected+'</p></details>'+
 '<div class="row">'+button('trial','Compare workflows →',true)+button('evidence','Grade evidence')+'</div></div></div>';
}
function trial(){
 const order=schemes[slot%4],key=order[method]+task;
 const result=current().results[key]??[0,...measures.map(()=>null)];
 return title('03　/　Independent task · fictional','Test the same work','Finish independent tasks before the guided tour. Record failed attempts. Leave unmeasured effort blank.')+
 '<div class="split"><div>'+activeCase()+'<h3>Assigned order</h3><p>'+[...order].map(k=>methods[k]).join(' → ')+'</p>'+
 [0,1,2,3,4,5].map(i=>section('tasks',i)).join('')+'</div><div>'+
 select('method','Workflow',[...order].map(k=>methods[k]),method)+select('task','Task',tasks,task)+timer()+
 '<div class="grid">'+measures.map((label,i)=>numeric('m'+i,label,result[i+1])).join('')+'</div>'+
 select('rating','Outcome',ratings,result[0])+'<p id="progress" role="status"></p>'+button('next','Next task →',true)+'</div></div>';
}
function gateText(g){
 const result=(s)=>s==='Scope partners'&&records.slice(8).some(r=>![2,3].includes(r.phase))?'Await comparisons':s;
 return '<p class="label">Simulated decisions · '+g.done+' of 8 targets interviewed</p>'+
 line('Recurring work',result(g.work))+line('Earlier warning',result(g.warnings))+
 '<p>Recurring work · '+g.admin+' meet the evidence threshold, '+g.owners+' allocated staff, '+g.weak+' contrary. Confirmed route · '+(g.adminRoute?'yes':'unconfirmed')+'.</p>'+
 '<p>Warnings · '+g.warning+' qualify, '+g.deadlines+' missed decisions, '+g.staff+' allocated staff, '+g.lost+' disqualified. Target route · '+(g.route?'yes':'unconfirmed')+'.</p>';
}
function evidenceView(){
 const r=current();
 return title('04　/　Fictional cases only','What holds up?','One business counts once. Keep contrary observations visible. The two decisions have different requirements.')+
 '<div class="split"><div>'+activeCase()+select('level','Strongest evidence channel',evidence,r.level)+
 select('reason','Primary obstacle',reasons,r.reason)+
 select('deadline','Missed decision with a feasible earlier path',deadlines,deadlines.indexOf(r.deadline))+
 ['staff','route','stop','blocker'].map((key,i)=>check(key,['Staff assigned','Purchasing route confirmed by budget holder','Warning disqualified','Critical trust issue · pause'][i],r[key])).join('')+
 '</div><div><div class="flag" role="status" id="gate"></div>'+section('scorecard',0)+section('scorecard',1)+section('scorecard',2)+
 '<p>Only interviewed or rehearsed targets contribute. Zero means none recorded. Expand the rules to check each gate.</p></div></div>'+
 '<section><h2>Grade the evidence</h2><p>Use U for unresolved conflicts. Keep the conflicting signal below. S requires independent support appropriate to the claim.</p><div class="grid">'+
 dimensions.map((d,i)=>select('g'+i,d,labels,codes.indexOf(r.grades[i]))).join('')+'</div></section>'+
 '<section><h2>Test seven hypotheses</h2><div class="grid">'+hypotheses.map((h,i)=>select('h'+i,'ABCDEFG'[i]+' · '+h,outcomes,r.hypotheses[i])).join('')+'</div><div id="signals"></div></section>';
}
function updateEvidence(){
 get('gate').innerHTML=gateText(evaluate(records));
 get('signals').innerHTML=hypotheses.map((h,i)=>{
  const facts=records.flatMap((r,j)=>r.hypotheses[i]?[cases[j].name+' · '+outcomes[r.hypotheses[i]]+' · '+phases[r.phase]]:[]);
  return '<details><summary>'+h+' · '+facts.length+' coded</summary><p>'+(facts.join('<br>')||'No observations')+'</p></details>';
 }).join('');
}
function economics(){
 return title('05　/　Hypothetical USD','What work disappears?','Start with person-minutes each month. Include ongoing oversight. Each minute and dollar belongs in one category only.')+
 '<div class="split"><div>'+select('preset','Replace assumptions',['Low complexity','Medium complexity','High complexity'],preset)+
 '<h3>Current and retained work</h3><p>Enter total time across all staff. The second column can exceed the first.</p>'+
 work.map((w,i)=>'<div class="duo">'+numeric('n0-'+i,w+' · now',model[0][i],10000)+numeric('n1-'+i,w+' · after',model[1][i],10000)+'</div>').join('')+
 '</div><div id="model" role="status"></div></div>'+
 '<section><h2>Inputs and limits</h2><p>Use whole units. Counts of providers, accounts, departments and staff describe scale only. Do not multiply time by them again. Enter extra review counts separately from routine work. Count each repeat once even if false.</p>'+
 '<p>Use only opportunities missed by existing controls. Exclude prepaid, nonrefundable or essential costs once. The initial avoided share is zero. Tool costs are monthly. Include switching, security and procurement hours in setup. Include ongoing maintenance and integration labour in admin. Training and setup use the blended labour rate. Count each cost once.</p>'+
 '<div class="grid">'+other.map((name,i)=>numeric('n2-'+i,name,model[2][i],
 i===10?60:i===19?100:[12,13].includes(i)?1000:[5,8,9,11,14].includes(i)?10000:10000000,i===10?1:0)).join('')+'</div>'+
 '<details><summary>Check the calculation</summary><p>Net monthly value equals labour removed less additional time, plus retired fees and assumed avoided costs, less disruption, software and the monthly share of setup and training. Each fee ceiling is the value before the software fee, floored at zero. Reducing spend can destroy business value.</p></details></section>';
}
function library(){
 return title('06　/　Field guide','Run the session')+'<div class="row">'+select('topic','Local document',Object.values(titles),topic)+button('print','Print sheet')+'</div><article>'+guide[Object.keys(titles)[topic]]+'</article>';
}
function resetTime(){since=null;elapsed=0}
function refreshTask(){
 const r=current();
 get('progress').textContent=Object.values(r.results).filter(row=>row[0]).length+' of 32 outcomes recorded for this case.';
}
function show(next=view,focus=true){
 interrupt();
 view=next;
 for(const tab of tabs){
  if(tab.dataset.view===view)tab.setAttribute('aria-current','page');
  else tab.removeAttribute('aria-current');
 }
 content.innerHTML=({start:overview,practice,pairs,session:interview,trial,evidence:evidenceView,value:economics,library})[view]();
 if(get('case'))on('case',()=>{interrupt();resetPractice();slot=asNumber('case');method=task=0;resetTime();show()});
 const r=current();
 if(view==='session'){
  on('phase',()=>{
   const phase=asNumber('phase');
   if(phase===7){
    get('phase').value=r.phase;
    confirmAction('Withdraw this case and erase its observations?',()=>{
     records[slot]={...empty(slot),phase:7};resetTime();show();
    });
   }else{r.phase=phase;show(view,false);get('phase').focus()}
  });
  roles.slice(1).forEach((_,i)=>on('role'+(i+1),()=>{
   r.roles=roles.flatMap((_,n)=>n&&get('role'+n).checked?[n]:[]);
  }));
  get('minutes').oninput=e=>{r.minutes=e.target.validity.valid&&e.target.value?Number(e.target.value):null};
 }
 if(view==='trial'){
  for(const id of ['method','task'])on(id,()=>{
   method=asNumber('method');task=id==='method'?0:asNumber('task');
   resetTime();show(view,false);get(id).focus();
  });
  const update=()=>{
   const fields=measures.map((_,i)=>get('m'+i));
   const key=schemes[slot%4][method]+task;
   r.results[key]=[asNumber('rating'),...fields.map(f=>f.validity.valid&&f.value?Number(f.value):null)];
   refreshTask();
   if(fields.some(f=>!f.validity.valid))get('progress').textContent='Use 0–86,400 whole units. Invalid entries are omitted.';
  };
  measures.forEach((_,i)=>get('m'+i).oninput=update);
  on('rating',update);
  refreshTask();
 }
 if(view==='evidence'){
  for(const id of ['staff','route','stop','blocker'])on(id,()=>{r[id]=get(id).checked;updateEvidence()});
  for(const id of ['level','reason'])on(id,()=>{r[id]=asNumber(id)});
  on('deadline',()=>{r.deadline=deadlines[asNumber('deadline')];updateEvidence()});
  dimensions.forEach((_,i)=>on('g'+i,()=>{
   const letters=[...r.grades];letters[i]=codes[asNumber('g'+i)];r.grades=letters.join('');updateEvidence();
  }));
  hypotheses.forEach((_,i)=>on('h'+i,()=>{r.hypotheses[i]=asNumber('h'+i);updateEvidence()}));
  updateEvidence();
 }
 if(view==='practice')bindPractice();
 if(r.phase===7 && ['practice','session','trial','evidence'].includes(view)){
  content.querySelectorAll('input,select').forEach(f=>{if(f.id!=='case')f.disabled=true});
  get('case').parentElement.insertAdjacentHTML('afterend','<p>Withdrawn. Observations removed. Clear this fictional case to restart.</p>');
 }
 if(view==='library')on('topic',()=>{topic=asNumber('topic');show(view,false);get('topic').focus()});
 if(view==='value'){
  on('preset',()=>{preset=asNumber('preset');model=freshModel(preset);show(view,false);get('preset').focus()});
  model.forEach((row,i)=>row.forEach((_,j)=>{
   get('n'+i+'-'+j).oninput=e=>{
    row[j]=e.target.validity.valid&&e.target.value?Number(e.target.value):null;
    get('model').innerHTML=scenarioText(model);
   };
  }));
  get('model').innerHTML=scenarioText(model);
 }
 clock();
 if(focus){content.focus();window.scrollTo(0,0)}
}
function restore(rows){
 resetPractice();epoch++;records=rows;slot=method=task=0;resetTime();show('start');
}
for(const tab of tabs)tab.onclick=()=>show(tab.dataset.view);
content.onclick=e=>{
 const key=e.target.closest('button')?.dataset.action;
 if(!key)return;
 if(['measure','finish','resetStep','advance'].includes(key))practiceAction(key);
 else if(key==='timedExamples')confirmAction('Replace all ten slots with invented times and outcomes?',()=>{
  restore(sampleTimes(cases.map(example)));show('pairs');
 });
 else if(key.startsWith('case')){resetPractice();slot=Number(key.slice(4));task=method=0;resetTime();show('session')}
 else if(key==='seed')confirmAction('Replace all training slots with ten fictional examples?',()=>{
  restore(cases.map(example));show('evidence');
 });
 else if(key==='print')window.print();
 else if(key==='zero'){resetTime();clock();content.querySelector('[data-action=tick]').textContent='Start timer'}
 else if(key==='tick'){
  elapsed=time();since=since===null?performance.now():null;
  e.target.textContent=since===null?'Resume':'Pause';clock();
 }
 else if(key==='next'){
  resetTime();
  if(task===7&&method===3){show('evidence');return}
  task=(task+1)%8;if(!task)method++;show();
 }
 else show(key);
};
get('erase').onclick=()=>confirmAction('Erase all training records, timer and model changes?',()=>{
 preset=1;model=freshModel(preset);restore(blank());say('Cleared this tab. Remove exported copies separately.');
});
get('clear').onclick=()=>confirmAction('Clear '+cases[slot].name+' from this rehearsal?',()=>{
 resetPractice();epoch++;records[slot]=empty(slot);resetTime();show();say('Case reset.');
});
get('export').onclick=()=>{
 if(watch){say('Stop the practice clock before exporting.');return}
 const doc={schema,records};
 validate(doc);
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([JSON.stringify(doc)],{type:'application/json'}));
 link.download='fictional-rehearsal.json';link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),2000);
 say('Training export requested. Model and timer excluded.');
};
get('import').onclick=()=>get('file').click();
get('file').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';
 if(!file)return;
 const id=++epoch;
 try{
  requireValid(file.size<=131072&&/\.json$/i.test(file.name));
  const text=await file.text();
  if(epoch!==id)return;
  const doc=JSON.parse(text);
  requireValid(JSON.stringify(doc)===text);
  const rows=validate(doc);
  confirmAction('Replace the entire rehearsal with these fictional records?',()=>{
   if(id===epoch){restore(rows);say('Ten fictional slots restored.')}
  });
 }catch{say('File rejected. Choose an original, unchanged training JSON export under 128 KiB. Records preserved.')}
};
window.addEventListener('pagehide',()=>{
 document.querySelector('dialog').close();pending=null;topic=0;preset=1;model=freshModel(1);
 restore(blank());say('');
});
show('start',false);
