function sampleTimes(rows){
 // Designed to exercise both positive and negative differences, not plausible observations.
 for(const r of rows)for(const arm of 'SNYB')for(let n=0;n<=12;n++){
  const i=r.slot;
  const base=arm==='Y'?[125,180,330,80,250,170,150,190,50,50][i]:
    {S:300,B:240,N:260}[arm];
  const t=n===0?240:base+(n%3)*10;
  const failure=i===6&&arm==='Y'&&n===9;
  r.results[arm+':'+n]=[failure?3:1,t,t+5,5,2,1,failure?1:0,0,0,20,3];
 }
 return rows;
}
const fmt=(v,unit=' s')=>v===null?'—':Number(v.toFixed(2)).toLocaleString('en-US')+unit;
function grid(label,heads,rows){
 const tr=(r,tag)=>'<tr>'+r.map(v=>'<'+tag+'>'+v+'</'+tag+'>').join('')+'</tr>';
 return '<div class="scroll" tabindex="0" role="region" aria-label="'+label+'"><table><caption>'+label+'</caption><thead>'+
 tr(heads,'th')+'</thead><tbody>'+rows.map(r=>tr(r,'td')).join('')+'</tbody></table></div>';
}
function pairs(){
 const c=comparison(records),n=c.eligible.length;
 const deltas=c.eligible.map(x=>x.delta);
 const split=first=>median(c.eligible.filter(x=>{
  const order=orderFor(x.i);
  return (order.indexOf('Y')<order.indexOf('S'))===first;
 }).map(x=>x.delta));
 const label=r=>r.reason+' · '+secondsText(r.active)+' / '+secondsText(r.elapsed);
 const armRows=(arm,p)=>records.slice(0,8).map(r=>aggregate(r,arm,p));
 const correct=(arm,p)=>armRows(arm,p).filter(r=>r.ok).length;
 const count=(arm,p)=>correct(arm,p)+' / 8';
 const misses=[];
 if(n<7)misses.push('fewer than seven comparable repeats');
 if(n&&c.center<1200)misses.push('below 1,200 seconds');
 if(n&&c.percent<30)misses.push('below 30%');
 if([1,2].some(p=>correct('Y',p)<7))misses.push('fewer than seven correct in a period');
 if([1,2].some(p=>correct('Y',p)<correct('S',p)))misses.push('lower completion');
 if([1,2].some(p=>armRows('Y',p).some(a=>a.rows.some(r=>r[6]>0||r[7]>0||[3,4].includes(r[0])))))
  misses.push('financial or unsupported answers to check');
 const sensitivity=(label,...args)=>{
  const x=comparison(records,...args);
  return [label,x.eligible.length,fmt(x.center),fmt(x.percent,'%')];
 };
 return title('Fictional timing only　/　No participant data','Was the repeat faster?',
 'Compare the same operator across two independently correct repeat reviews. Positive differences favour yawn.spend. No customer time saving has been measured.')+
 '<div class="split"><div class="flag"><h2>'+fmt(c.center)+'</h2><p>Median active seconds removed · '+fmt(c.percent,'%')+' median relative change</p>'+
 line('Timed pairs',n+' / 8')+line('Range',n?fmt(Math.min(...deltas))+' to '+fmt(Math.max(...deltas)):'—')+
 line('Sign changes if one is omitted',c.reverses===null?'—':c.reverses?'Yes':'No')+
 '</div><div><h3>Check the denominator</h3>'+line('Sheet · correct repeats',count('S',2))+line('Product · correct repeats',count('Y',2))+
 '<p><b>Rehearsal only</b> · '+(misses.join(' · ')||'Review every pair manually. No automatic approval.')+'</p>'+
 '<p>Test 1,200 seconds and 30% separately. Inspect every error, missing observation and preparation cost before any decision. A dash means unknown or ineligible.</p>'+
 button('practice','Time another step',true)+button('timedExamples','Load timing example')+'</div></div>'+
 '<section><h2>Each target, including failures</h2><p>Active / elapsed seconds include recorded attempts. Incomplete time stays blank. S spreadsheet, Y product, N native reference, B combined.</p>'+
 grid('Repeat by assigned slot',['Slot · order / forms','Spreadsheet','Product','S − Y','Relative'],c.all.map(x=>[
 (x.i+1)+' · '+orderFor(x.i)+' / '+allocation[x.i],label(x.a),label(x.b),fmt(x.delta),fmt(x.pct,'%')]))+
 '<h3>Work by step</h3><p>Median paired difference among eligible repeats. Medians need not add up to the total.</p>'+
 steps.map((name,i)=>line(name,fmt(median(c.eligible.map(x=>x.a.rows[i][1]-x.b.rows[i][1]))))).join('')+'</section>'+
 '<section><h2>Does order matter?</h2>'+line('Y before S · median',fmt(split(true)))+line('S before Y · median',fmt(split(false)))+
 grid('Paired sensitivities',['Contrast','Pairs','Median','Relative'],[
 sensitivity('S − Y · setup','S','Y',0),sensitivity('S − Y · first','S','Y',1),
 sensitivity('S − Y · correct throughout','S','Y',2,'chain'),sensitivity('S − Y · include other staff','S','Y',2,'staff'),
 sensitivity('S − B','S','B'),sensitivity('N − B','N','B'),sensitivity('N − Y · diagnostic','N','Y')])+
 grid('Independent correct completion',['Method',...periods,'First position · repeat'],[...'SNYB'].map(k=>[methods[k],...[0,1,2].map(p=>count(k,p)),
 records.slice(0,8).filter(r=>orderFor(r.slot)[0]===k&&aggregate(r,k,2).ok).length+' / 2']))+'</section>'+
 '<h2>Every attempt</h2><p>Totals across each period. Counts remain unknown if any step is missing. A recorded zero differs from an empty field.</p>'+
 records.map(r=>'<details><summary>'+(r.slot<8?'Target ':'Comparison ')+(r.slot+1)+' · '+cases[r.slot].name+' · '+phases[r.phase]+'</summary>'+
 grid('Slot '+(r.slot+1)+' · '+orderFor(r.slot)+' / '+allocation[r.slot],['Method','Stage','Outcome · active / elapsed',...columns.slice(2,9)],
 [...orderFor(r.slot)].flatMap(k=>periods.map((period,p)=>{
  const a=aggregate(r,k,p);
  return [k,period,label(a),...a.counts.map(v=>v??'—'),secondsText(a.other)];
 })))+'</details>').join('');
}
