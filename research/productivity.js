// One fictional operator per slot. Keep PR81 result keys completely separate.
const allocation=['ABDC','BCAD','DACB','ABDC','CDBA','DACB','BCAD','CDBA','ABDC','BCAD'];
const orderFor=i=>i===9?'YBNS':schemes[i%4];
const steps=['Prepare exports','Explain the change','Assess budget','Reconcile revisions','Issue the brief','Retrieve and hand off'];
const caps=[300,2100,2100];
const periods=['Setup','First review','Repeat review'];
const attempts=['Unscored','Correct unaided','Assisted','Incorrect','Unsupported','Abandoned','Skipped','Interrupted'];
const columns=['Active seconds','Elapsed seconds','Actions','Entries','Switches','Errors','Unsupported claims','Help requests','Other staff seconds','Confidence · 1–5'];
const numbers=()=>Array(columns.length).fill(null);
const emptyStep=()=>[0,...numbers()];
const ids=p=>p===0?[0]:steps.map((_,i)=>i+1+6*(p-1));
function validStep(row){
 return Array.isArray(row)&&row.length===11&&integer(row[0],7)&&row.slice(1).every(bounded)&&
   (row[10]===null||row[10]>=1&&row[10]<=5)&&
   (row[1]===null||row[2]===null||row[1]<=row[2]);
}
function aggregate(r,arm,period){
 const rows=ids(period).map(n=>r.results[arm+':'+n]??emptyStep());
 const sum=j=>rows.some(row=>row[j]===null)?null:rows.reduce((v,row)=>v+row[j],0);
 const failures=rows.filter(row=>row[0]!==1).map(row=>attempts[row[0]]);
 const over=rows.reduce((s,row)=>s+(row[2]??0),0)>caps[period];
 const ok=!over&&sum(2)!==null&&failures.length===0&&[6,7,8].every(j=>sum(j)===0);
 const timed=rows.every(row=>row[1]>0&&row[2]>=row[1]);
 const reason=over?'Over time':ok?(timed?'Correct':'Timing missing'):([...new Set(failures)].join(', ')||'Check time, errors or help');
 return {ok,timed,reason,active:sum(1),elapsed:sum(2),other:sum(9),counts:[3,4,5,6,7,8].map(sum),rows};
}
function median(values){
 if(!values.length)return null;
 const a=values.slice().sort((x,y)=>x-y),i=Math.floor(a.length/2);
 return a.length%2?a[i]:(a[i-1]+a[i])/2;
}
function comparison(rows,left='S',right='Y',period=2,mode='operator'){
 const all=rows.filter(r=>r.slot<8).map(r=>{
  const arm=k=>aggregate(r,k,period);
  const a=arm(left),b=arm(right);
  const chain=mode!=='chain'||[left,right].every(k=>[0,1].every(p=>aggregate(r,k,p).ok));
  const use=chain&&a.ok&&b.ok&&a.timed&&b.timed&&
    (mode!=='staff'||(a.other!==null&&b.other!==null));
  const seconds=x=>x.active+(mode==='staff'?x.other:0);
  const delta=use?seconds(a)-seconds(b):null;
  return {i:r.slot,a,b,delta,pct:use?100*delta/seconds(a):null};
 });
 const eligible=all.filter(x=>x.delta!==null);
 const diffs=eligible.map(x=>x.delta);
 const center=median(diffs);
 const reverses=diffs.length<2?null:diffs.some((_,i)=>
  Math.sign(median(diffs.filter((_,j)=>j!==i)))!==Math.sign(center));
 return {all,eligible,center,percent:median(eligible.map(x=>x.pct)),reverses};
}
// Monotonic stopwatch. Waiting pauses labour only. No timestamp enters an export.
function stopwatch(now){
 let start=null,resumed=null,worked=0;
 return {
  get started(){return start!==null},
  get running(){return resumed!==null},
  toggle(){
   const t=now();
   if(start===null)start=t;
   if(resumed===null)resumed=t;
   else{worked+=t-resumed;resumed=null}
  },
  read(){
   const t=now();
   return [worked+(resumed===null?0:t-resumed),start===null?0:t-start].map(x=>Math.round(x/1000));
  }
 };
}
