// These fictional records ship with the document. Reveal the close only after a choice.
const desk = el('desk');
const switcher = el('switcher');
let index=0, decision='';
const money = value=>'$'+value.toLocaleString('en-US');
function amounts(days){
  const ranges=[];
  days.forEach((v,i)=>{
    if(i===0 || days[i-1]!==v) ranges.push({from:i+1,to:i+1,value:v});
    else ranges.at(-1).to++;
  });
  return ranges.map(r=>r.from+(r.to>r.from?'–'+r.to:'')+' Apr · '+money(r.value)+' per day').join('<br>');
}
function metric(label,value){
  return '<div class="pair"><span>'+label+'</span><b>'+value+'</b></div>';
}
function focusStep(){
  desk.querySelector('h1').focus();
}
function exercise(){
  decision='';
  const r=stories[index].snapshot;
  desk.innerHTML='<p class="label">Fictional · Northstar · Case '+(index+1)+' of '+stories.length+' · '+(r.through+1)+' April 2026 · UTC</p>'+
    '<h1 tabindex="-1">Would you investigate?</h1>'+
    '<p class="intro">Your team needs three days to act. Decide using only complete days through '+r.through+' April. The cycle ends 30 April.</p>'+
    '<section><h2>'+r.used+' of $180,000</h2><p>'+amounts(r.recorded)+'</p>'+
    metric('Spreadsheet at current average',r.sheet)+metric('Workspace outlook',r.outlook)+
    '<p class="verdict"><strong>'+r.priority+'</strong> · '+r.message+'</p>'+
    '<details><summary>Check the arithmetic</summary><p>'+r.math+' = '+r.sheet+'.</p><p>'+r.method+'</p><p>'+r.assumption+'</p>'+
    '<p>Workspace review policy · '+r.rationale+' The recent pace can also trigger review.</p></details>'+
    '<p>Signals so far · '+(r.signals.join(', ')||'None')+'. The provider reference triggers at '+r.threshold+'% of actual spend.</p>'+
    '<div class="actions"><button id="check">Investigate now</button><button class="light" id="wait">Recheck tomorrow</button></div>'+
    '<p><small>This rehearsal keeps your decision in this tab. It cannot change charges or enforce a limit.</small></p></section>';
  for(const id of ['check','wait']) el(id).onclick=()=>{decision=el(id).textContent;closeReview()};
  focusStep();
}
function margin(days){
  if(days===0) return 'Exactly at the boundary · no buffer';
  return Math.abs(days)+(Math.abs(days)===1?' day':' days')+(days>0?' spare':' late');
}
function closeReview(){
  const r=stories[index], s=r.snapshot;
  const buffer=r.crossing===null?null:r.crossing-s.through-3-(decision==='Recheck tomorrow'?1:0);
  const verdict=buffer===null?'No overrun. A review still takes staff time.':
    margin(buffer)+' if the team starts as planned. For a positive buffer, start before '+stamp((r.crossing-3)*24)+' UTC.';
  const timing=['Workspace','Spreadsheet','Provider'].map(k=>{
    const day=r.first[k];
    const delta=r.crossing-day-3;
    return metric(k,day===undefined?'No signal':stamp(day*24)+(r.crossing===null?'':' · '+margin(delta)));
  }).join('');
  desk.innerHTML='<p class="label">Fictional · Northstar · Case '+(index+1)+' · 1 May 2026 · UTC</p>'+
    '<h1 tabindex="-1">'+r.close+' at close</h1><p class="intro">'+r.summary+(r.crossing===null?'':' First over on '+(r.crossing+1)+' April.')+'</p>'+
    '<p class="verdict"><strong>'+decision+'</strong> · '+verdict+' This measures time, not savings.</p>'+
    '<section><h2>Which estimate was closer?</h2>'+
    '<p>Absolute error from the '+(s.through+1)+' April review.</p>'+
    metric('Spreadsheet · '+s.sheet,r.sheetError)+metric('Workspace · '+s.outlook,r.outlookError)+
    '<h3>First signal and time to spare</h3>'+timing+
    '<p><small>Each method sees full days at midnight with instant delivery. We subtract three days from the time to the start of the crossing day. Spreadsheet pace signals at 100% after three days. The workspace also checks a 95% actual threshold. Provider reference · '+s.threshold+'%.</small></p>'+
    '<details><summary>Check the complete ledger</summary><p>'+amounts(r.daily)+'</p></details>'+
    '<div class="actions"><button id="may">Open next cycle →</button><button class="light" id="again">Next case</button></div></section>';
  el('again').onclick=nextCase;
  el('may').onclick=()=>{
    desk.innerHTML='<p class="label">Fictional · Northstar · 2 May 2026 · UTC</p><h1 tabindex="-1">A new cycle.</h1>'+
      '<p class="intro">May starts with its own $180,000 budget. Only one complete day is available. Wait for two more before forecasting.</p>'+
      metric('1 May · Recorded','$4,500')+metric('May · Remaining','$175,500')+
      '<section><h2>Follow up</h2><p>April closed at '+r.close+'. Your decision was “'+decision+'”. Reconcile the statement and ask the workload owner what changed. Keep April charges out of May.</p>'+
      '<button id="again">Next case →</button></section>';
    el('again').onclick=nextCase;
    focusStep();
  };
  focusStep();
}
function nextCase(){index=(index+1)%stories.length;exercise()}
switcher.onclick=()=>{
  const entering=desk.hidden;
  desk.hidden=!entering;
  el('timeline').hidden=entering;
  switcher.textContent=entering?'← Compare alerts':'Rehearse a decision →';
  if(entering) exercise();
  else el('case').focus();
};
