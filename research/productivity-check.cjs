const assert=require('node:assert/strict'),fs=require('node:fs');
const {orderFor,allocation,comparison,aggregate,empty,validate,schema,stopwatch}=
 new Function(['model','productivity'].map(f=>fs.readFileSync(__dirname+'/'+f+'.js','utf8')).join('\n')+
 '\nreturn {orderFor,allocation,comparison,aggregate,empty,validate,schema,stopwatch}')();
const records=Array.from({length:10},(_,i)=>empty(i));
const counts={};
for(let i=0;i<8;i++)for(const [j,m] of [...orderFor(i)].entries()){
 for(const k of [m+allocation[i][j],'order'+m+j,'form'+allocation[i][j]+j])counts[k]=(counts[k]||0)+1;
}
assert.equal(Object.keys(counts).length,48);
assert(Object.values(counts).every(n=>n===2));
let t=0;
const timer=stopwatch(()=>t);
timer.toggle();t=7000;timer.toggle();t+=5000;
assert.deepEqual(timer.read(),[7,12]);
timer.toggle();t+=2000;assert.deepEqual(timer.read(),[9,14]);
assert.equal(comparison(records).center,null);
for(const [i,r] of records.entries())for(let n=7;n<=12;n++){
 for(const [m,v] of [['S',[400,800,600,100][i]??500],['Y',[200,500,900,50][i]??100]]){
  r.results[m+':'+n]=[1,v/10,v/10+3,0,0,0,0,0,0,m==='Y'?10:0,4];
 }
}
const doc={schema,records};
validate(doc);
assert.equal(comparison(records).eligible.length,8);
assert.equal(comparison(records,'S','Y',2,'chain').center,null);
for(const r of records.slice(4,8))r.results['Y:7'][0]=7;
const c=comparison(records);
assert.equal(c.center,75);
assert.equal(c.percent,43.75);
assert.equal(c.all[2].delta,-180);
assert.equal(comparison(records,'S','Y',2,'staff').center,15);
const row=records[0].results['Y:7'];
for(const j of [6,7,8]){
 row[j]=1;assert(!aggregate(records[0],'Y',2).ok);row[j]=0;
}
row[1]=null;assert(!aggregate(records[0],'Y',2).timed);
row[1]=0;assert(!aggregate(records[0],'Y',2).timed);
row[1]=24;assert.throws(()=>validate(doc));
row[1]=20;row[2]=1985;
assert(aggregate(records[0],'Y',2).ok);
row[2]++;assert(!aggregate(records[0],'Y',2).ok);
records[0].results['S:0']=[1,300,300,0,0,0,0,0,0,0,1];
assert(aggregate(records[0],'S',0).ok);
records[0].results['S:0'][2]++;
assert(!aggregate(records[0],'S',0).ok);
row[10]=6;assert.throws(()=>validate(doc));
row[10]=4;records[0].results['S:13']=row;assert.throws(()=>validate(doc));
console.log('Allocation, waits, medians, missing observations, negatives and failed attempts passed');
