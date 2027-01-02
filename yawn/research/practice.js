// The observation clock belongs to one task. Leaving it records an interruption.
let position=0,round=0,part=0,watch=null;
const practiceKey=()=>orderFor(slot)[position]+':'+ids(round)[part];
const secondsText=n=>n===null?'—':n+' s';
function practice(){
 const order=orderFor(slot),k=practiceKey(),r=current();
 const row=r.results[k]??emptyStep();
 const choices=[...order].map((m,i)=>(i+1)+' · '+methods[m]+' / Form '+allocation[slot][i]);
 const names=round?steps:['Set up the method'];
 const consumed=ids(round).filter(i=>order[position]+':'+i!==k).reduce((s,i)=>s+(r.results[order[position]+':'+i]?.[2]??0),0);
 const done=Object.keys(r.results).filter(key=>key.includes(':')&&r.results[key][0]).length;
 return title('Practice　/　Fictional operator only','Time the whole review',
  'Use one form per method. Pause only for passive waits. Leaving this task while timing records an interruption.')+
 '<div class="split"><div>'+activeCase()+select('position','Assigned method',choices,position)+
 select('round','Period',periods,round)+select('part','Step',names,part)+
 '<p class="label">'+done+' of 52 outcomes · blank means unknown</p>'+
 '<details><summary>Instructions and limits</summary><p>Use the numbered cards in the field guide. Keep the facilitator key hidden. The old Tasks exercise stays separate. Use a fresh tab for each round of training and export before leaving. Reload discards all records. No real observations.</p></details>'+
 button('pairs','See paired results →')+'</div><div>'+
 '<div class="flag"><p class="label">'+methods[k[0]]+'　/　'+periods[round]+'</p><h2>'+names[part]+'</h2>'+
 '<p id="cap" data-remaining="'+(caps[round]-consumed)+'">Limit '+caps[round]/60+' min · '+consumed+' s recorded on other steps. Passive waits count. Exclude moderator breaks.</p>'+
 '<p id="duration"  role="timer">Active —　Elapsed —</p><div class="row">'+button('measure','Start clock',true)+button('finish','Stop & enter times')+'</div></div>'+
 '<p id="timing" role="status">Enter seconds manually or use the clock. Record zero when you observed none.</p>'+
 '<div class="grid">'+columns.map((label,j)=>numeric('s'+j,label,row[j+1],j===9?5:86400,j===9?1:0)).join('')+'</div>'+
 select('attempt','First submission',attempts,row[0])+
 '<div class="row">'+button('advance','Next step →',true)+button('resetStep','Clear step')+'</div></div></div>';
}
function bindPractice(){
 for(const id of ['position','round','part'])on(id,()=>{
  interrupt();
  if(id==='position'){position=asNumber(id);round=part=0}
  if(id==='round'){round=asNumber(id);part=0}
  if(id==='part')part=asNumber(id);
  show(view,false);get(id).focus();
 });
 const fields=columns.map((_,j)=>get('s'+j));
 const update=()=>{
  const row=[asNumber('attempt'),...fields.map(f=>f.validity.valid&&f.value!==''?Number(f.value):null)];
  const invalid=fields.some(f=>!f.validity.valid)||!validStep(row);
  if(!validStep(row))row[1]=row[2]=null;
  current().results[practiceKey()]=row;
  get('timing').textContent=invalid?'Check limits and elapsed ≥ active. Invalid values are omitted.':
    row[0]===1&&[6,7,8].some(i=>row[i]!==0)?'Record errors, unsupported claims and help. Only three verified zeros qualify.':
    'Recorded in this tab. Blank fields remain unknown.';
 };
 fields.forEach(f=>f.oninput=update);
 on('attempt',update);
 content.querySelector('[data-action=finish]').disabled=true;
 if(current().phase===7){
  content.querySelectorAll('button').forEach(b=>b.disabled=true);
 }
}
function resetPractice(){position=round=part=0;watch=null}
function interrupt(){
 if(!watch)return;
 const {row,timer}=watch;
 [row[1],row[2]]=timer.read();
 row[0]=7;
 watch=null;
}
function displayTime(){
 if(!watch)return;
 const [active,elapsed]=watch.timer.read();
 const left=Number(get('cap').dataset.remaining)-elapsed;
 get('duration').textContent='Active '+active+' s　Elapsed '+elapsed+' s　'+(left>0?left+' s left':'Stop · time reached');
}
setInterval(displayTime,250);
function practiceAction(key){
 const id=practiceKey(),data=current().results;
 const start=content.querySelector('[data-action=measure]');
 if(key==='measure'){
  if(!watch){
   const row=data[id]??emptyStep();
   if(row[0]||row[1]!==null||row[2]!==null){
    get('timing').textContent='Existing attempt retained. Clear this step explicitly before timing again.';return;
   }
   data[id]=row;
   watch={row,timer:stopwatch(()=>performance.now())};
   // Until stopped, even an explicit export must not treat this as complete.
   row[0]=7;
   content.querySelectorAll('input,#attempt').forEach(f=>f.disabled=true);
   content.querySelector('[data-action=finish]').disabled=false;
  }
  watch.timer.toggle();
  start.textContent=watch.timer.running?'Pause for wait':'Resume work';
  get('timing').textContent=watch.timer.running?'Active and elapsed time running.':'Waiting. Only elapsed time is running.';
  displayTime();
 }else if(key==='finish'){
  if(!watch)return;
  const row=watch.row;
  [row[1],row[2]]=watch.timer.read();row[0]=0;watch=null;
  show(view,false);get('s2').focus();
  get('timing').textContent='Clock stopped. Check times and record the first outcome.';
 }else if(key==='resetStep'){
  confirmAction('Remove this fictional attempt, including its time and outcome?',()=>{
   watch=null;delete data[id];show();
  });
 }else if(key==='advance'){
  interrupt();
  if(++part>=ids(round).length){
   part=0;
   if(++round===3){
    round=0;
    if(++position===4){position=0;show('pairs');return}
   }
  }
  show();
 }
}
