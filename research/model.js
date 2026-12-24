// Closed vocabulary. Export training records only, never the founder's files or contacts.
'use strict';
const dimensions=['Frequency','Consequence','Removable effort','Existing control gap','Access to evidence','Ability to intervene','Comprehension','Repeat use','Workflow fit','Security acceptance','Budget authority','Staff commitment','Willingness to pay'];
const hypotheses=['Administrative work','Provider visibility','Time to act','Accountability','Agent expenditure','Procurement','Financial assurance'];
const outcomes=['Untested','Opinion','Specific incident','Observed','Corroborated','Contrary','Conflicting'];
const phases=['Not started','Screened','Interviewed','Rehearsed','Incomplete','Refused','Excluded','Withdrawn'];
const roles=['Unassigned','Founder','CFO','Controller','Analyst','IT administrator','AI operations','Engineering','Procurement'];
const deadlines=['unknown','yes','no'];
const schemes=['SNBY','NYSB','YBNS','BSYN'];
const methods={S:'Spreadsheet',N:'Native reference',B:'Both controls',Y:'yawn.spend'};
const tasks=['Initial setup','Prepare the close','Explain change','Identify budget risk','Check duplicate and correction','Prepare decision brief','Retrieve evidence','Repeat the review'];
const ratings=['Unattempted','Correct','Assisted','Incorrect','Skipped','Unsupported'];
const measures=['Seconds','Manual steps','Entries','Switches','Reconciliation errors','Unsupported claims'];
const evidence=['Unknown','Opinion','Specific incident','Repeated behaviour','Observed','Corroborated','Committed time','Approved route','Commercial commitment','Payment'];
const reasons=['Unclassified','Product','Onboarding','Data','Qualification','Price','Procurement','Positioning','Low value'];
const schema='yawn.spend/training/1';
function empty(slot){
 return {slot,phase:0,roles:[],grades:'U'.repeat(13),hypotheses:Array(7).fill(0),
   deadline:'unknown',staff:false,route:false,blocker:false,stop:false,
   level:0,reason:0,minutes:null,results:{}};
}
function example(c,slot){
 const row=empty(slot);
 for(const key of ['grades','deadline','staff','route','blocker','stop'])row[key]=c[key];
 row.phase=3;
 row.hypotheses[c.hypothesis.charCodeAt(0)-65]=c.signal ?? 0;
 return row;
}
function evaluate(rows){
 const targets=rows.filter(r=>r.slot<8);
 const done=targets.filter(r=>[2,3].includes(r.phase));
 const positive=(r,ix)=>ix.every(i=>'MS'.includes(r.grades[i]));
 const warning=done.filter(r=>!r.stop && positive(r,[0,1,3,4,5]));
 const admin=done.filter(r=>positive(r,[0,1,2,4,8]) && r.grades[0]==='S' && r.grades[2]==='S');
 const lost=done.filter(r=>r.stop).length;
 const weak=done.filter(r=>[2,4,8].some(i=>r.grades[i]==='D')).length;
 const staff=group=>group.filter(r=>r.staff).length;
 const route=group=>group.some(r=>r.route);
 const deadlines=warning.filter(r=>r.deadline==='yes').length;
 const gate=(stop,go)=>rows.some(r=>r.blocker)?'Pause':done.length!==8?'Inconclusive':
   stop?'Stop':go?'Scope partners':'Revise';
 return {done:done.length,warning:warning.length,admin:admin.length,lost,weak,deadlines,
   staff:staff(warning),owners:staff(admin),route:route(done),adminRoute:route(admin),
   warnings:gate(lost>=6 || done.every(r=>r.deadline==='no'),
      warning.length>=4 && deadlines>=2 && staff(warning)>=2 && route(done)),
   work:gate(weak>=6,admin.length>=4 && staff(admin)>=2 && route(admin))};
}
const integer=(n,max)=>Number.isSafeInteger(n)&&n>=0&&n<=max;
const bounded=n=>n===null||integer(n,86400);
function requireValid(ok){if(!ok)throw Error('Invalid training file')}
const object=v=>v!==null && typeof v==='object' && !Array.isArray(v);
const exact=(v,sample)=>object(v)&&Object.keys(v).sort().join('|')===Object.keys(sample).sort().join('|')&&
 Object.keys(v).every(k=>Object.hasOwn(sample,k));
function validate(doc){
 requireValid(exact(doc,{schema,records:[]}) && doc.schema===schema && Array.isArray(doc.records) && doc.records.length===10);
 doc.records.forEach((r,i)=>{
  requireValid(exact(r,empty(i)) && r.slot===i && integer(r.phase,phases.length-1));
  if(r.phase===7)requireValid(JSON.stringify(r)===JSON.stringify({...empty(i),phase:7}));
  requireValid(Array.isArray(r.roles) && r.roles.length<=8 && new Set(r.roles).size===r.roles.length &&
    r.roles.every(n=>integer(n,8)&&n>0));
  requireValid(typeof r.grades==='string' && /^[UWMSD]{13}$/.test(r.grades) && r.grades.length===13);
  requireValid(Array.isArray(r.hypotheses) && r.hypotheses.length===7 && r.hypotheses.every(x=>integer(x,6)));
  requireValid(deadlines.includes(r.deadline)&&[r.staff,r.route,r.blocker,r.stop].every(x=>typeof x==='boolean'));
  requireValid(integer(r.level,evidence.length-1)&&integer(r.reason,reasons.length-1)&&bounded(r.minutes));
  requireValid(object(r.results));
  for(const [key,row] of Object.entries(r.results)){
   if(/^[SNBY]:(?:[0-9]|1[0-2])$/.test(key)&&key.trim()===key){
    requireValid(validStep(row));
    continue;
   }
   requireValid(/^[SNBY][0-7]$/.test(key)&&key.length===2 && Array.isArray(row)&&row.length===7&&
     integer(row[0],ratings.length-1)&&row.slice(1).every(bounded));
  }
 });
 return doc.records;
}
