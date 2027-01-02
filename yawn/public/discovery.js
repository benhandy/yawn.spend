'use strict';
const el = id => document.getElementById(id);
const number = id => Number(el(id).value);
const usd = dollars => '$' + dollars.toLocaleString('en-US');
const duration = hours => hours === 0 ? 'Immediate' :
  [Math.floor(hours / 24) ? Math.floor(hours / 24)+'d' : '', hours % 24 ? hours % 24+'h' : ''].join(' ').trim();
const stamp = hours => hours == null ? 'None' :
  new Date(Date.UTC(2026,3,1,hours)).toUTCString().slice(5,11)
  + ' ' + String(hours % 24).padStart(2,'0') + ':00';
const limit = 180000;
function choices(id, values, format) {
  for (const v of values) el(id).add(new Option(format(v),v));
}
choices('threshold',[50,75,80,90,95,100], v => v+'%');
choices('delay',[0,6,12,24,48,72,168],duration);
choices('response',[0,1,6,12,24,48,72,120,168,240,336],duration);
el('response').add(new Option('Custom','custom'));
const stages = ['Delivery','Human review','Investigation','Approval','Rollout','Takes effect'];
function field(parent,id,title,value,max) {
  el(parent).insertAdjacentHTML('beforeend','<label>'+title+'<input type="number" required min="0" max="'+max+'" id="'+id+'" value="'+value+'"></label>');
}
stages.forEach((name,i)=>field('stages','s'+i,name+' (h)',0,336));
function preset() {
  if(el('response').value==='custom'){
    el('stages').parentElement.open=true;
    el('s0').focus();
    return;
  }
  let left=number('response');
  [0,2,6,40,16,Infinity].forEach((amount,i)=>{
    el('s'+i).value=Math.min(left,amount);
    left-=number('s'+i);
  });
}
function valid(parent) {
  return [...el(parent).querySelectorAll('input')].every(node=>node.validity.valid);
}
function line(label,t,finish,end,boundary) {
  const x = n=>n*900/end;
  const mark=t==null ? '' : '<rect x="'+x(t)+'" y="3" height="4" width="'+x(finish-t)+'"/>'+
    '<circle cx="'+x(t)+'" cy="5" r="4"/><circle cx="'+x(finish)+'" cy="5" r="4"/>';
  const edge=boundary===null?'':'<line x1="'+x(boundary)+'" x2="'+x(boundary)+'" y1="0" y2="10"/>';
  return '<div class="pair"><b>'+label+'</b><span>'+stamp(t)+(t==null?'':' → '+stamp(finish))+'</span></div>'+
    '<svg aria-hidden="true" viewBox="-5 0 910 10" preserveAspectRatio="none" class="rail">'+edge+mark+'</svg>';
}
function draw(){
  const name=el('case').value;
  const {amounts,arrivals}=cases[name];
  const delay=number('delay'), threshold=number('threshold');
  const events=arrivals[[0,1,2,3,7].indexOf(Math.floor(delay/24))];
  const sums=[];
  for(const amount of amounts) sums.push((sums.at(-1)||0)+amount);
  const index=sums.findIndex(v=>v*100>=limit*threshold);
  const paceDay=sums.findIndex((v,i)=>i>=2 && v*30>=limit*(i+1));
  const pace=paceDay<0?null:(paceDay+1)*24+delay;
  const over=sums.findIndex(v=>v>limit);
  const boundary=over<0?null:over*24;
  const native=index<0?null:(index+1)*24;
  const equal=native===null?null:native+delay;
  const time=event=>event?event.day*24+delay:null;
  const action=time(events.action);
  const steps=stages.map((_,i)=>number('s'+i));
  const hours=steps.reduce((a,b)=>a+b);
  if(!valid('stages')){
    el('answer').textContent='Enter whole hours from 0 to 336 for each step.';
    for(const id of ['plot','next','workflow','trace','ledger','benchmark']) el(id).replaceChildren();
    return;
  }
  const timely=t=>t!==null && t+hours<boundary;
  let headline, decision;
  if(boundary===null){
    headline=name==='Hard cap'?'The cap holds.':'No overrun this month.';
    decision=name==='Hard cap'?'This ideal cap stops every extra dollar, including essential work. Keep it enabled. Review service continuity and committed costs.':
      action===null?'Keep the existing alert. Reconcile charges at close and revisit next month.':(native!==null?'Both alerted without an overrun. ':'')+'A temporary spike triggered a review. Verify whether the job has ended before cutting capacity.';
  }else{
    headline=timely(action)?(timely(native)?'Both leave time to act.':'Only the forecast leaves time.'):
      (timely(native)?'The provider leaves time.':'Neither leaves time to spare.');
    decision=events.hold?'The monitor holds projections while complete days are missing. Restore the export and check provider controls now.':
      timely(action)||timely(native)?'Ask the workload owner which jobs can move. Confirm rates and commitments before approving a change. Recheck tomorrow’s export.':
      'Check the provider console and existing limits now. Reconcile the spike and review controls before the next cycle.';
  }
  const spare=t=>t===null?'No signal':boundary===null?'No crossing':
    timely(t)?duration(boundary-t-hours)+' spare':t+hours===boundary?'No buffer':duration(t+hours-boundary)+' late';
  const closing=usd(sums.at(-1))+' at close';
  const outcome=boundary===null?closing:closing+' · '+usd(sums.at(-1)-limit)+' over · First over '+stamp(boundary).split(' 00')[0];
  el('answer').innerHTML='<h2>'+headline+'</h2><p>'+outcome+'</p>';
  const end=Math.max(720,...[native,equal,action,pace].filter(t=>t!==null).map(t=>t+hours));
  const bars=amounts.map((v,i)=>'<rect x="'+(i*30+2)+'" width="26" y="'+(98-v*90/Math.max(...amounts))+'" height="'+v*90/Math.max(...amounts)+'"/>').join('');
  el('plot').innerHTML='<figure><figcaption>Daily spend · Peak '+usd(Math.max(...amounts))+'</figcaption>'+
    '<svg aria-hidden="true" viewBox="0 0 900 100">'+bars+'</svg><div class="axis"><span>1 Apr</span><span>30 Apr</span></div></figure>'+
    '<p class="label">Alert → response complete · UTC · '+(hours?duration(hours):'Immediate')+' response'+(boundary===null?'':' · Vertical mark = first over day')+'</p>'+
    line('yawn.spend · '+spare(action),action,action+hours,end,boundary)+
    line('Provider at source · '+spare(native),native,native+hours,end,boundary)+
    line('Same alert after export · '+spare(equal),equal,equal+hours,end,boundary)+
    '<p><small>Simulated '+threshold+'% provider rule. '+(events.hold?'Export too late for a forecast. ':events.risk?'First risk visible '+stamp(time(events.risk))+'. ':boundary!==null?'No advance projection. '+(action!==null && action>=boundary?'The review followed the overrun. ':''):'No projected crossing. ')+
    (boundary===null?'':'Finish before '+stamp(boundary)+' to leave a buffer.')+'</small></p>';
  el('next').textContent=decision;
  let elapsed=0;
  el('workflow').textContent=action===null?'No financial review triggered.':stages.map((s,i)=>{elapsed+=steps[i];return s+' by '+stamp(action+elapsed)}).join(' · ');
  el('benchmark').innerHTML=line('Simple pace · '+spare(pace),pace,pace+hours,end,boundary)+
    '<p>After three days, divide cumulative charges by days seen and multiply by 30. Signal at or above budget. '+
    (pace===null?'This rule stays quiet.':'First signal on '+usd(sums[paceDay])+' over '+(paceDay+1)+' days.')+
    ' This comparison accepts delayed rows, so it may signal when the workspace holds its forecast. Check freshness before acting.</p>';
  const record=events.action||events.hold||events.forecast;
  el('trace').innerHTML='<p>First forecast · '+stamp(time(events.forecast))+'<br>First projected risk · '+stamp(time(events.risk))+
    '<br>First financial review · '+stamp(action)+'<br>Provider rule · '+usd(limit*threshold/100)+' · '+stamp(native)+'</p>'+
    '<p><b>Snapshot received '+stamp(time(record))+'</b><br>'+record.used+' through '+record.day+' Apr · '+record.percent+' used. '+
    record.detail+' '+record.reason+(record.outlook?' Conditional close · '+record.outlook+'.':'')+'</p>'+
    '<p>'+(boundary===null?'No overrun deadline.':'Start before '+(hours>boundary?'the cycle begins':stamp(boundary-hours))+' to finish with time to spare.')+'</p>';
  el('ledger').innerHTML='<table><caption>Northstar · Accepted daily totals in USD</caption><thead><tr><th>April</th><th>Charge</th><th>Total</th><th>Available UTC</th></tr></thead><tbody>'+
    sums.map((v,i)=>'<tr><td>'+(i+1)+'</td><td>'+usd(amounts[i])+'</td><td>'+usd(v)+'</td><td>'+stamp(24*(i+1)+delay)+'</td></tr>').join('')+'</tbody></table>';
}

// Bounded whole USD and whole minutes. Keep ratios as integer numerators until display.
const assumptions=[
  ['monthly','Monthly spend ($)',200000],['exposure','Timely exposure ($)',30000],
  ['material','Material per risk ($)',5000],['committed','Locked exposure ($)',18000],
  ['count','Alerts',10],['false','False alerts',4],['useful','Timely material risks',3],
  ['minutes','Minutes per alert',30],['rate','Labour ($/hour)',120],
  ['capacity','Hours available',6],['impact','Disruption cost ($)',900],['fee','Tool cost ($)',0],
  ['repeat','Repeat alerts',0],['sheetTime','Sheet upkeep (min)',0],
  ['retired','Upkeep removed (min)',0],['delayCost','Cost of delays ($)',0]
];
for(const [key,title,value] of assumptions) field('inputs',key,title,value,key==='minutes'?1440:key==='count'?10000:1000000);
function cost(){
  const result=el('estimate');
  const [monthly,total,minimum,locked,count,falseCount,useful,minutes,rate,capacity,impact,fee,repeat,sheetTime,retired,delayCost]=assumptions.map(([key])=>number(key));
  if(retired>sheetTime || repeat>count-useful){
    result.textContent='Removed work cannot exceed current spreadsheet upkeep. Exclude repeat alerts when counting new material risks.';
    return;
  }
  if(!valid('inputs') || total>monthly || locked>total || useful+falseCount>count ||
     minimum*useful>total || Boolean(total)!==Boolean(useful)){
    result.textContent='Use whole numbers within limits (1,440 minutes, 10,000 alerts, otherwise 1,000,000). Timely plus false reviews must fit the alert count. Timely exposure must cover all material risks, include locked costs and fit within spend. Use zero exposure for zero timely risks.';
    return;
  }
  const money=(n,d=60)=>usd(Math.floor((n*100+Math.floor(d/2))/d)/100);
  const burden=count*minutes*rate;
  const avoidedWork=retired*rate;
  const needed=Math.max(0,burden+60*(fee+impact+delayCost)-avoidedWork);
  const possible=total-locked;
  const gap=Math.max(0,count*minutes+sheetTime-retired-capacity*60);
  result.innerHTML='<h2>'+money(burden)+' to review</h2><p>'+usd(monthly*12)+' annualised spend · '+count*minutes+' minutes of review plus '+(sheetTime-retired)+' minutes of upkeep · '+
    (gap?gap+' minutes beyond capacity. Reassess how many alerts can be handled.':'Within the assumed review capacity.')+'</p>'+
    '<p>'+money(falseCount*minutes*rate)+' on false alerts · '+(useful?money(burden,60*useful)+' per timely material risk including all review time.':'No timely material risks.')+'</p>'+
    '<p>Spreadsheet upkeep costs '+money(sheetTime*rate)+' today. Removed work offsets '+money(avoidedWork)+
    ' in the model. Repeat reviews cost '+money(repeat*minutes*rate)+' and can overlap false alerts. Both are already included.</p>'+
    '<p>Of '+usd(total)+' flagged with time to act, '+usd(locked)+' is locked. Include prepaid, nonrefundable, contractual and essential workloads once each. At most '+usd(possible)+' remains potentially controllable.</p>'+
    '<p>Incremental break-even requires '+money(needed)+' of actual avoided cost after labour changes, tooling, disruption and delay. '+
    (needed>possible*60?'That exceeds the available pool.':possible?'That requires at least '+(Math.ceil(needed*1000/(60*possible))/10)+'% of the pool (rounded up).':'No controllable pool.')+
    ' No savings have been verified. Check lost business value before reducing use.</p>';
}
function reset(){
  el('case').value='Growth';
  el('threshold').value='90';
  el('delay').value='6';
  el('response').value='72';
  document.querySelectorAll('details').forEach(d=>d.open=false);
  for(const [key,,value] of assumptions) el(key).value=value;
  preset(); draw(); cost();
}
document.querySelectorAll('select').forEach(node=>node.onchange=()=>{
  if(node.id==='response') preset();
  draw();
});
el('stages').oninput=()=>{el('response').value='custom';draw()};
el('inputs').oninput=cost;
el('reset').onclick=()=>{reset();el('case').focus()};
reset();
