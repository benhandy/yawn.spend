const assert=require('node:assert/strict');
const fs=require('node:fs');
const fixtures=JSON.parse(fs.readFileSync(__dirname+'/scenarios.json'));
const tested=new Function(fs.readFileSync(__dirname+'/model.js','utf8')+
 '\nreturn {schema,validate,empty,example,evaluate}')();
const {evaluate,empty,validate,example,schema}=tested;
const records=fixtures.map(example), doc={schema,records};
assert.deepEqual(validate(JSON.parse(JSON.stringify(doc))),records);
const trial=evaluate(records);
console.log(trial);
assert.equal(trial.warnings,'Revise');
assert.equal(trial.work,'Revise');
assert.equal(trial.warning,3);
assert.equal(trial.admin,1);
assert.equal(trial.lost,5);
assert.equal(trial.weak,4);
assert.equal(evaluate(records.map((_,i)=>empty(i))).work,'Inconclusive');
const good=records.map((r,i)=>({...empty(i),phase:2,grades:'S'.repeat(13),deadline:'yes',staff:true,route:true}));
assert.equal(evaluate(good).work,'Scope partners');
assert.equal(evaluate(good).warnings,'Scope partners');
assert.equal(evaluate(good.map(r=>({...r,deadline:'no'}))).warnings,'Stop');
assert.equal(evaluate(good.map(r=>({...r,grades:'D'.repeat(13)}))).work,'Stop');
good[9].blocker=true;
assert.equal(evaluate(good).work,'Pause');
for(const change of [{phase:7},{slot:1},{roles:[1,1]},{note:'text'},{grades:'U'},{minutes:-1},{hypotheses:[9]},
 {results:{S0:[0,-1,null,null,null,null,null]}},{staff:1},{results:{toString:[]}}]){
 assert.throws(()=>validate({schema,records:[{...records[0],...change},...records.slice(1)]}));
}
assert.throws(()=>validate({...doc,schema:'customer'}));
assert.throws(()=>validate({schema,records:records.slice(1)}));
