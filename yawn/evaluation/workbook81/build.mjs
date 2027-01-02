// Run the copy in a temporary directory with the bundled @oai/artifact-tool.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { Workbook, SpreadsheetFile, FileBlob } from '@oai/artifact-tool';

const folder = 'evaluation/workbook81';
const key = JSON.parse(await fs.readFile(folder + '/controls.json', 'utf8'));
const dest = resolve(process.argv[2]);
const asOf = process.argv[3] || key.cedar.asOf;
const serial = iso => Date.parse(iso + 'T00:00:00Z') / 86400000 + 25569;
const iso = day => new Date((day - 25569) * 86400000).toISOString().slice(0, 10);
const today = serial(asOf);
assert.equal(iso(today), asOf);
await fs.mkdir(dest + '/.xlsx', {recursive:true});
await fs.mkdir(dest + '/packet/blind', {recursive:true});

const stages = ['close','delayed','current','duplicate','corrected'];
const start = today - 14;
const cedar = [];
for (const stage of stages) {
  const rows = [];
  const days = stage === 'close' ? 30 : stage === 'delayed' ? 12 : 14;
  for (let d = 0; d < days; d++) {
    const prior = stage === 'close';
    const amount = prior ? 5400 : d < 7 ? 4500 : stage === 'corrected' && d === 7 ? 7000 : 8000;
    rows.push([start + d - (prior ? 30 : 0), 'Cedar / compute', 'USD', amount]);
  }
  if (stage === 'duplicate') rows.push([...rows[7]]);
  const csv = 'date,scope,unit,amount\n' + rows.map(([day,...rest]) => [iso(day),...rest].join(',') + '\n').join('');
  const file = `cedar-${stage}.csv`;
  if (asOf === key.cedar.asOf)
    assert.equal(csv, await fs.readFile(folder + '/' + file, 'utf8'));
  await fs.writeFile(dest + '/packet/' + file, csv);
  await fs.writeFile(dest + '/packet/blind/cedar-' + (cedar.length+1) + '.csv', csv);
  cedar.push(rows);
}
const sources = ['previous.csv','current.xlsx','next.csv'];
const charges = [];
for (const file of sources) {
  const path = 'examples/enterprise-v1/' + file;
  await fs.copyFile(path, dest + '/packet/' + file);
  const raw = file.endsWith('.xlsx')
    ? await SpreadsheetFile.importXlsx(await FileBlob.load(path))
    : await Workbook.fromCSV(await fs.readFile(path,'utf8'), {sheetName:'Charges'});
  const rows = raw.worksheets.getItem('Charges').getRange('A2:D86').values;
  charges.push(rows.map(([date,provider,value,unit]) =>
    [date ? serial(date) : null, provider, Number(value), unit]));
}

const usd = '"$"#,##0.00;("$"#,##0.00);"-"';
const amount = '#,##0.00;(#,##0.00);"-"';
const pct = '0.0%;(0.0%);0.0%';
const dt = 'dd mmm yy';
const ink = '#22221E', light = '#E4E2DA', green = '#14623E';
const rule = {style:'thin',color:'#CDCBC2'};
const names = ['Summary','Forecast','Providers','Decisions','Cedar','Aster','START.HERE'];
const blocks = [8,41,74,107,140];
const periods = [8,96,184];
const col = i => String.fromCharCode(66+i);
const a1 = (i,n) => col(i)+n;
const range = (s,r) => s.getRange(r);
const put = (s,r,v) => { range(s,r).values = [[v]]; };
function fx(s,r,v) {
  const cell = range(s,r);
  cell.formulas = [['='+v]];
  cell.format.font.color = s.name === 'Summary' ? ink : v.includes('!') ? green : '#000000';
}
function format(s,r,f) {
  const a = range(s,r);
  a.setNumberFormat(f);
  a.format.horizontalAlignment = 'right';
  if (f===pct) a.format.font.italic = true;
}
function input(s,r) {
  const a = range(s,r);
  a.format.fill = '#FFF4D5';
  a.format.font.color = '#1545A1';
}
function alert(s,r,formula) {
  range(s,r).conditionalFormats.addCustom('='+formula, {
    fill:'#FCE1D5',font:{color:'#8F291D',bold:true}
  });
}
function row(s,n,values) {
  s.getRangeByIndexes(n-1,1,1,values.length).values = [values];
}
function header(s,n,values) {
  row(s,n,values);
  const f = range(s,`B${n}:${a1(values.length-1,n)}`).format;
  f.fill='#F2F2F2';
  f.font.bold=true;
  f.horizontalAlignment='center';
  f.rowHeight=21;
}
function band(s,n,title,end) {
  put(s,'A'+n,'x');
  range(s,'A'+n).format.font.color='#BAB8AF';
  put(s,'B'+n,title);
  const f=range(s,`B${n}:${end}${n}`).format;
  f.fill=light; f.font.bold=true; f.rowHeight=22;
  f.borders={preset:'outside',...rule};
  range(s,'B'+(n+1)).format.rowHeight=6;
}
function note(s,n,text) {
  put(s,'B'+n,text);
  const f=range(s,'B'+n).format;
  f.font.italic=true; f.font.color='#52524B'; f.rowHeight=20;
}
function total(s,r) {
  const f=range(s,r).format;
  f.borders={top:rule}; f.font.bold=true; f.rowHeight=20;
}
function layout(s,title,widths,rows,freeze=0) {
  s.showGridLines=false;
  const last=col(widths.length-1);
  const f=range(s,'A1:'+last+rows).format;
  f.font={name:'Helvetica Neue',size:10,color:ink};
  f.rowHeight=17; f.verticalAlignment='center';
  range(s,'A1').format.columnWidth=2;
  widths.forEach((w,i)=>{range(s,col(i)+'1').format.columnWidth=w;});
  put(s,'B2',title);
  const h=range(s,'B2:'+last+'2').format;
  h.rowHeight=27; h.borders={bottom:rule};
  range(s,'B2').format.font={name:'Helvetica Neue',size:14,bold:true,color:ink};
  put(s,'B3',s.name);
  range(s,'B3').format.font.color='#625F56';
  range(s,'B4').format.rowHeight=10;
  if (freeze) {
    s.freezePanes.freezeRows(freeze);
    s.freezePanes.freezeColumns(2);
  }
}

function build(participant) {
  const exportNames = stages.map((stage,i)=>'cedar-'+(participant?i+1:stage)+'.csv');
  const versions = participant ? ['File 1','File 2','File 3','File 4','File 5']
    : ['Close','Delayed','Current','Duplicate','Corrected'];
  const book = Workbook.create({defaultFont:'Helvetica Neue'});
  const [summary,f,p,d,c,a,g] = names.map(name=>book.worksheets.add(name));
  summary.tabColor=ink;
  g.tabColor='#9B8867';
  layout(c,'Cedar Research daily exports in USD',[23,23,15,19,21,20],170,7);
  note(c,5,'One complete export per block, oldest date first. Keep each version separate and leave unused days empty.');
  header(c,7,['date','scope','unit','amount','Expected date','Row check']);
  for (const [i,r] of blocks.entries()) {
    const last=r+30;
    if(i) band(c,r-2,exportNames[i],'G');
    else put(c,'C3',exportNames[i]);
    if (!participant || !i) range(c,`B${r}:E${r+cedar[i].length-1}`).values=cedar[i];
    input(c,`B${r}:E${last-1}`);
    range(c,`C${r}:D${last-1}`).format.horizontalAlignment='center';
    range(c,`G${r}:G${last}`).format.horizontalAlignment='center';
    format(c,`B${r}:B${last}`,dt);
    format(c,`E${r}:E${last}`,amount);
    format(c,`F${r}:F${last-1}`,dt);
    const checks=[];
    for(let j=r;j<last;j++) {
      const gap = j===r?'FALSE':`B${j-1}=""`;
      checks.push([
        j===r ? `=Forecast!$C$${i?8:9}` : `=F${j-1}+1`,
        `=IF(COUNTA(B${j}:E${j})=0,"",IF(COUNTIFS(B$${r}:B$${last-1},B${j})>1,"Duplicate",`+
        `IF(OR(${gap},B${j}<>F${j}),"Date gap",IF(OR(C${j}<>"Cedar / compute",D${j}<>"USD"),"Scope or unit",`+
        `IF(COUNT(E${j})<>1,"Amount",IF(OR(E${j}<0,ROUND(E${j},2)<>E${j}),"Amount","OK"))))))`
      ]);
    }
    range(c,`F${r}:G${last-1}`).formulas=checks;
    range(c,`F${r}:G${last-1}`).format.font.color='#000000';
    range(c,'F'+r).format.font.color=green;
    fx(c,'G'+last,`IF(COUNTA(B${last}:E${last})>0,"Extra row","")`);
    alert(c,`G${r}:G${last}`,`AND(G${r}<>"",G${r}<>"OK")`);
  }
  layout(a,'Aster Studio daily provider charges in USD',[20,20,19,16,18,19,18],269,7);
  note(a,5,'Paste each file in its original order with the printed Total. Copy the four fields only. Keep the date column as dates.');
  header(a,7,['date','provider','amount','currency','Source row','Expected date','Row check']);
  for (const [i,r] of periods.entries()) {
    if(i) band(a,r-2,sources[i],'H');
    else put(a,'C3',sources[0]);
    const end=r+84;
    if(!participant || !i) range(a,`B${r}:E${end}`).values=charges[i];
    input(a,`B${r}:E${end}`);
    for(const x of 'CEH') range(a,`${x}${r}:${x}${end}`).format.horizontalAlignment='center';
    format(a,`B${r}:B${end}`,dt);
    format(a,`D${r}:D${end}`,amount);
    format(a,`G${r}:G${end-1}`,dt);
    const checks=[];
    for(let j=r;j<end;j++) {
      checks.push([
        `=ROW()-ROW($B$${r})+2`,
        `=Providers!${col(i+1)}$8+INT((F${j}-2)/3)`,
        `=IF(COUNTA(B${j}:E${j})=0,"Missing",IF(OR(AND(B${j}<>G${j},B${j}<>TEXT(G${j},"yyyy-mm-dd")),C${j}<>Providers!$B$${10+(j-r)%3}),"Check order",`+
        `IF(OR(E${j}<>"USD",COUNT(D${j})<>1),"Unit or amount",IF(OR(D${j}<0,ROUND(D${j},2)<>D${j}),"Amount","OK"))))`
      ]);
    }
    range(a,`F${r}:H${end-1}`).formulas=checks;
    range(a,`G${r}:H${end-1}`).format.font.color=green;
    fx(a,'H'+end,`IF(AND(B${end}="",C${end}="Total",E${end}="USD",COUNT(D${end})=1,COUNTA(B${end+1}:E${end+1})=0),IF(ROUND(D${end},2)=D${end},"OK","Check cents"),"Check total")`);
    alert(a,`H${r}:H${end}`,`AND(COUNTA($B$${r}:$E$${end})>0,H${r}<>"OK")`);
    total(a,`B${end}:H${end}`);
  }

  layout(f,'Cedar Research budget and close estimates',[29,18,18,18,18,18],69,13);
  band(f,5,'Cedar / compute   (USD, 30-day billing cycles)','G');
  row(f,7,['Review date (UTC)',today,'Budget',180000,'Alert share',0.90]);
  row(f,8,['Current start',start,'Cycle days',30]);
  range(f,'D7:D8').format.horizontalAlignment='center';
  range(f,'F7').format.horizontalAlignment='center';
  row(f,9,['Prior start']);
  fx(f,'C9','C8-E8');
  input(f,'C7:C8'); input(f,'E7'); input(f,'G7');
  format(f,'C7:C9',dt); format(f,'E7',usd); format(f,'G7',pct);
  note(f,10,'Cedar practice terms and daily CSVs supply the inputs. The alert applies to charges. A projection does not enforce a limit.');
  band(f,11,'Each column stands alone. Compare versions without adding them.','G');
  header(f,13,['Export',...versions]);
  const metrics = [
    'Days supplied','Through','Days overdue','Evidence','Recorded charges','Remaining budget','Budget used',
    'Actual threshold','Days left to model','Mean per day','Last 7 days, mean','Close at mean pace',
    'Close at recent pace','Recent close less budget','Outlook at recent pace',participant?'File 5 less file 3':'Change from current'
  ];
  metrics.forEach((m,i)=>put(f,'B'+(14+i),m));
  for(const [i,r] of blocks.entries()) {
    const x=col(i+1), end=r+29, src=`Cedar!E${r}:E${end}`;
    const first=i?'$C$8':'$C$9';
    const expr = [
      `COUNT(Cedar!B${r}:B${end})`,
      `IF(OR(${x}14=0,${x}17="Hold"),"n.a.",${first}+${x}14-1)`,
      `IF(OR(${x}17="Hold",${x}14=0),"n.a.",MAX(0,MIN($C$7-${first},$E$8)-${x}14))`,
      `IF(OR(COUNT($C$7:$C$8)<>2,$C$7<=$C$8,COUNTIFS(Cedar!G${r}:G${end},"OK")<>${x}14,`+
      `COUNTA(Cedar!B${r}:E${end})<>4*${x}14,Cedar!G${end+1}<>"",${first}+${x}14>$C$7),"Hold",`+
      `IF(${x}14=0,"No file",IF(${x}14=$E$8,"Closed",IF(${first}+${x}14<$C$7,"Stale","Fresh"))))`,
      `IF(OR(${x}17="Hold",${x}14=0),"n.a.",ROUND(SUM(${src}),2))`,
      `IF(OR(${x}18="n.a.",COUNT($E$7)<>1,$E$7<=0),"n.a.",IF(ROUND($E$7,2)=$E$7,ROUND($E$7-${x}18,2),"n.a."))`,
      `IF(${x}19="n.a.","n.a.",${x}18/$E$7)`,
      `IF(OR(${x}20="n.a.",COUNT($G$7)<>1,$G$7<=0,$G$7>1),"n.a.",IF(${x}20>=$G$7,"Reached","Below"))`,
      `IF(AND(${x}17="Fresh",${x}14>=7),$E$8-${x}14,"n.a.")`,
      `IF(${x}22="n.a.","n.a.",${x}18/${x}14)`,
      `IF(${x}22="n.a.","n.a.",SUMIFS(${src},Cedar!B${r}:B${end},">"&${x}15-7)/7)`,
      `IF(${x}22="n.a.","n.a.",ROUND(${x}18+${x}22*${x}23,2))`,
      `IF(${x}22="n.a.","n.a.",ROUND(${x}18+${x}22*${x}24,2))`,
      `IF(OR(${x}26="n.a.",${x}19="n.a."),"n.a.",ROUND(${x}26-$E$7,2))`,
      `IF(${x}17<>"Fresh",${x}17,IF(${x}19="n.a.","Check budget",IF(${x}14<7,"Need 7 days",IF(${x}27>0,"At risk","Within budget"))))`
    ];
    expr.forEach((v,j)=>fx(f,x+(14+j),v));
  }
  fx(f,'G29','IF(OR(G18="n.a.",E18="n.a.",G15<>E15),"n.a.",ROUND(G18-E18,2))');
  format(f,'C15:G15',dt); format(f,'C18:G19',usd); format(f,'C20:G20',pct);
  format(f,'C23:G24',amount); format(f,'C25:G27',usd); format(f,'G29',usd);
  range(f,'C14:G29').format.horizontalAlignment='right';
  total(f,'B18:G18'); total(f,'B26:G26');
  alert(f,'C17:G17','OR(C17="Hold",C17="Stale")'); alert(f,'C28:G28','C28="At risk"');
  alert(f,'C21:G21','C21="Reached"');
  note(f,31,'Add remaining days at the cycle mean or the latest seven-day mean. Both estimates require seven days through yesterday.');
  note(f,32,'A positive variance means the projected close exceeds budget. Missing or duplicate dates stop the estimate.');
  note(f,33,'Compare the two files below. Record which version you accept and its source on Decisions.');
  band(f,35,'Daily differences for the same reporting window in USD','G');
  header(f,37,['Date',versions[2],versions[4],'Change','Source row','Action']);
  for(let j=0;j<30;j++) {
    const t=j+38;
    fx(f,'B'+t,`IF(OR($G$29="n.a.",${j+1}>$G$14),"",Cedar!B${74+j})`);
    fx(f,'C'+t,`IF($B${t}="","",Cedar!E${74+j})`);
    fx(f,'D'+t,`IF($B${t}="","",Cedar!E${140+j})`);
    fx(f,'E'+t,`IF($B${t}="","",ROUND(D${t}-C${t},2))`);
    fx(f,'F'+t,`IF($B${t}="","",ROW()-ROW($B$37)+1)`);
    fx(f,'G'+t,`IF($B${t}="","",IF(E${t}=0,"","Review"))`);
  }
  format(f,'B38:B67',dt); format(f,'C38:E67',amount);
  range(f,'G38:G67').format.horizontalAlignment='center';
  alert(f,'B38:G67','$G38="Review"');
  put(f,'B68','Revision total');
  fx(f,'E68','IF($G$29="n.a.","n.a.",ROUND(SUM(E38:E67),2))');
  format(f,'E68',usd); total(f,'B68:G68');
  alert(f,'E68','E68<>$G$29');

  layout(p,'Aster Studio comparison of 28-day bills in USD',[26,18,18,18,18,18],57,7);
  band(p,5,'One daily charge per provider in each file','G');
  header(p,7,['Billing cycle','Previous','Current','Next','Current less prior','Next less current']);
  ['Starts','Ends','South','North','Harbor','Total charges','Printed total','Difference','Reconciliation','Total change (%)'].forEach((v,j)=>put(p,'B'+(8+j),v));
  band(p,19,'Largest increase by provider and weekday from previous to current','G');
  header(p,21,['Source row','Previous','Current','Next','Current less prior','Next less current']);
  band(p,32,'Four weeks of reported charges by provider and weekday','G');
  header(p,34,['Provider and day','Previous','Current','Next','Current less prior','Next less current']);
  const weekdays=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  for(let k=0;k<21;k++) {
    const t=k+35;
    fx(p,'B'+t,`$B$${10+k%3}&" "&"${weekdays[Math.floor(k/3)]}"`);
    for(const [i,r] of periods.entries()) {
      const x=col(i+1);
      const refs=[0,21,42,63].map(delta=>'Aster!D'+(r+k+delta));
      fx(p,x+t,`IF(${x}$16="Agrees",ROUND(SUM(${refs.join(',')}),2),"n.a.")`);
      if(i) fx(p,col(i+3)+t,`IF(${col(i+3)}$13="n.a.","n.a.",ROUND(${x}${t}-${col(i)}${t},2))`);
    }
  }
  format(p,'C35:G55',usd);
  put(p,'B28','First matching row');
  fx(p,'C28','IF(MAX(F35:F55)>0,MATCH(MAX(F35:F55),F35:F55,0)+1,"n.a.")');
  fx(p,'B26','IF(C28="n.a.",IF(F13="n.a.","Awaiting comparison","No increase"),INDEX(B35:B55,C28-1))');
  for(let j=0;j<4;j++) fx(p,'B'+(22+j),`IF($C$28="n.a.","n.a.",$C$28+${21*j})`);
  put(p,'B27','Other days, same provider');
  alert(p,'F35:F55','AND(F35>0,F35=MAX($F$35:$F$55))');
  for(const [i,r] of periods.entries()) {
    const x=col(i+1), end=r+83;
    put(p,x+8,serial(['2026-02-01','2026-03-01','2026-03-29'][i]));
    fx(p,x+9,x+'8+27');
    for(let j=10;j<13;j++)
      fx(p,x+j,`IF(COUNTIFS(Aster!H${r}:H${end},"OK")=84,ROUND(SUMIFS(Aster!D${r}:D${end},Aster!C${r}:C${end},$B${j}),2),"n.a.")`);
    fx(p,x+13,`IF(COUNT(${x}10:${x}12)=3,ROUND(SUM(${x}10:${x}12),2),"n.a.")`);
    fx(p,x+14,`IF(Aster!H${end+1}="OK",Aster!D${end+1},"n.a.")`);
    fx(p,x+15,`IF(COUNT(${x}13:${x}14)=2,ROUND(${x}13-${x}14,2),"n.a.")`);
    fx(p,x+16,`IF(COUNTA(Aster!B${r}:E${end+1})=0,"No file",IF(${x}15=0,"Agrees","Hold"))`);
    for(let j=22;j<=25;j++)
      fx(p,x+j,`IF(OR(${x}$16<>"Agrees",$C$28="n.a."),"n.a.",INDEX(Aster!D${r}:D${end},$B${j}-1))`);
    fx(p,x+26,`IF(COUNT(${x}22:${x}25)=4,ROUND(SUM(${x}22:${x}25),2),"n.a.")`);
    fx(p,x+27,`IF(${x}26="n.a.","n.a.",ROUND(INDEX(${x}10:${x}12,MOD($C$28-2,3)+1)-${x}26,2))`);
    if(i) {
      const y=col(i), z=col(i+3);
      for(const j of [10,11,12,13,22,23,24,25,26,27])
        fx(p,z+j,`IF(AND(${y}$16="Agrees",${x}$16="Agrees",COUNT(${y}${j}:${x}${j})=2),ROUND(${x}${j}-${y}${j},2),"n.a.")`);
      fx(p,z+17,`IF(OR(${z}13="n.a.",${y}13=0),"n.a.",${z}13/${y}13)`);
    }
  }
  format(p,'C8:E9',dt); format(p,'C10:G14',usd); format(p,'C15:E15','#,##0.00;(#,##0.00);0.00');
  range(p,'C16:E16').format.horizontalAlignment='right';
  format(p,'F17:G17',pct); format(p,'C22:G27',usd);
  total(p,'B13:G13'); total(p,'B26:G26');
  alert(p,'C16:E16','C16="Hold"'); alert(p,'C15:E15','AND(C16="Hold",C15<>0)');
  range(p,'B22:B25').format.horizontalAlignment='right';
  range(p,'C28').format.horizontalAlignment='right';
  note(p,29,'The files show which charges changed. Ask for usage and effective rates before attributing the change to a workload.');
  note(p,30,'Check Aster for missing or reordered lines. Agrees means the rows add up to the printed total.');

  layout(summary,'AI spend review for two fictional businesses in USD',[26,19,19,19,19,19],32);
  band(summary,5,'Aster Studio reported charges by billing cycle','G');
  header(summary,7,['Provider','Previous','Current','Next','Current less prior','Next less current']);
  for (const [i,label] of ['Cycle ends','South','North','Harbor','Total','Change (%)',null].entries()) {
    if(label) put(summary,'B'+(8+i),label);
    else fx(summary,'B14','Providers!B26');
    for(const x of 'CDEFG') {
      if ((!i && 'FG'.includes(x)) || (i===5 && !'FG'.includes(x))) continue;
      const ref = [9,10,11,12,13,17,26][i];
      if ('CDE'.includes(x) && i>=1 && i<=4)
        fx(summary,x+(8+i),`IF(Providers!${x}$16="Agrees",Providers!${x}${ref},"n.a.")`);
      else fx(summary,x+(8+i),'Providers!'+x+ref);
    }
  }
  format(summary,'C8:E8',dt); format(summary,'C9:G12',usd); format(summary,'F13:G13',pct);
  format(summary,'C14:G14',usd); total(summary,'B12:G12');
  note(summary,15,'Use Providers to compare source rows and check totals. A decrease alone cannot establish savings.');
  band(summary,17,'Cedar Research budget risk by export version','G');
  header(summary,19,['Cedar / compute',...versions]);
  for(const [i,label] of ['Evidence','Through','Recorded charges','Budget left','Close at mean pace','Close at recent pace','Over / (under) budget','Recent pace outlook'].entries()) {
    put(summary,'B'+(20+i),label);
    for(const x of 'CDEFG') fx(summary,x+(20+i),'Forecast!'+x+[17,15,18,19,25,26,27,28][i]);
  }
  range(summary,'C20:G27').format.horizontalAlignment='right';
  format(summary,'C21:G21',dt); format(summary,'C22:G26',usd);
  total(summary,'B25:G25');
  alert(summary,'C20:G20','OR(C20="Stale",C20="Hold")');
  alert(summary,'C27:G27','C27="At risk"');
  note(summary,29,'Read each column separately. Forecast uses the last seven days for the recent pace and all reported days for the mean.');
  note(summary,30,'Record the investigation on Decisions. See START.HERE for file locations and the next review.');

  layout(d,'Investigation notes and decision history',[17,18,24,19,46,17],21,6);
  note(d,5,'Fictional decisions stay with the original file. Append a new row when evidence changes.');
  header(d,6,['Date','Business','Source','Owner','Decision and next step','Review by']);
  if(!participant) {
    range(d,'B7:G10').values=[
      [serial('2026-03-29'),'Aster Studio','current.xlsx, row 50','Finance lead','Ask IT for South usage and rates for 17 March and 17 February.',serial('2026-04-01')],
      [serial('2026-04-26'),'Aster Studio','next.csv, row 86','Finance lead','Keep the earlier question open until IT confirms why charges changed.',serial('2026-04-29')],
      [today,'Cedar Research','cedar-duplicate.csv','Controller','Hold the repeated date. Keep the last complete file while requesting a replacement.',today+1],
      [today,'Cedar Research','cedar-corrected.csv','Controller','Accept the day 8 revision. Check the next complete day before changing the budget.',today+1]
    ];
  }
  const table=d.tables.add('B6:G20',true,'DecisionHistory');
  table.showFilterButton=true;
  table.style='TableStyleLight1';
  input(d,'B7:G20'); format(d,'B7:B20',dt); format(d,'G7:G20',dt);
  range(d,'C7:C20').format.horizontalAlignment='center';
  range(d,'B7:G20').format.rowHeight=46;
  range(d,'B7:G20').format.wrapText=true;
  range(d,'C7:C20').dataValidation={rule:{type:'list',values:['Aster Studio','Cedar Research']}};
  alert(d,'B7:G20','AND(COUNTA($B7:$G7)>0,COUNTBLANK($B7:$G7)>0)');

  layout(g,'Start here | For your agent (and you)',[27,37,66],26);
  g.tabColor='#827F72';
  band(g,5,'Aster Studio closes three 28-day periods','D');
  header(g,7,['File','Paste values into Aster','What to check']);
  [
    ['previous.csv','B8:E92','Keep the 84 charges and the printed Total. Omit headers.'],
    ['current.xlsx','B96:E180','Copy Charges A2:D86. ISO dates can remain in text format.'],
    ['next.csv','B184:E268','On Providers, check for zero differences before reporting.']
  ].forEach((v,i)=>row(g,8+i,v));
  note(g,11,'Aster uses a fixed date and provider order. Restore the original export if a row fails validation.');
  band(g,13,'Cedar Research reviews one compute account over two 30-day cycles','D');
  header(g,15,['File','Start on Cedar','What to check']);
  const hints=[
    'Compare the prior close with the approved budget.',
    'Check the last date against yesterday before estimating.',
    'Check recent and full-cycle pace against the budget.',
    'Inspect repeated dates before accepting a replacement.',
    'Verify the change on Forecast and log your decision.'
  ];
  exportNames.forEach((file,i)=>row(g,16+i,[file,'B'+blocks[i],participant
    ? (i===0?'Prior close. Check the budget terms on Forecast.':'Use the matching file column on Forecast.') : hints[i]]));
  note(g,22,'Paste dated rows only, up to 30 per block. Clear the old block first. Never stack revisions or fill gaps with zero.');
  note(g,23,'For another 30-day cycle, save a copy. Set Forecast C7, C8, E7 and G7 to the new review date, start, budget and alert share.');
  note(g,24,'Move the accepted 30-day close to Cedar B8:E37. Clear the later blocks and load new files in order. Keep dated decisions.');
  note(g,25,'Keep each business separate. A hold means inspect the source rows. A stale export needs a fresh file before forecasting.');
  book.worksheets.setActiveWorksheet("Summary");
  return book;
}

const get = (book,name,addr) => book.worksheets.getItem(name).getRange(addr);
const read = (book,name,addr) => get(book,name,addr).values[0][0];
function check(book,name,addr,expected) {
  const value=read(book,name,addr);
  assert.equal(value,expected,`${name}!${addr} got ${value}, expected ${expected}`);
}
function verify(book,participant) {
  for(const [idx,name] of names.entries()) {
    assert.equal(book.worksheets.getItemAt(idx).name,name);
    check(book,name,'B3',name);
  }
  for(const [i,x] of [...'CDE'].entries()) {
    check(book,'Providers',x+16,participant&&i?'No file':'Agrees');
    if(participant&&i) {
      check(book,'Summary',x+12,'n.a.');
      continue;
    }
    for(const [j,label] of ['South','North','Harbor','totals'].entries()) {
      check(book,'Summary',x+(9+j),key.aster[label][i]);
      if(i) check(book,'Summary',col(i+3)+(9+j),key.aster.changes[i-1][j]);
    }
    check(book,'Providers',x+15,0);
    if(participant) {
      check(book,'Summary','B14','Awaiting comparison');
      check(book,'Summary','C14','n.a.');
      continue;
    }
    for(const [j,v] of key.aster.southTuesdays[i].entries()) check(book,'Providers',x+(22+j),v);
    check(book,'Summary',x+14,key.aster.southTuesdaySums[i]);
  }
  for(const [i,x] of [...'CDEFG'].entries()) {
    if(participant&&i) {
      check(book,'Summary',x+20,'No file');
      check(book,'Summary',x+22,'n.a.');
      continue;
    }
    const record=key.cedar[stages[i]];
    check(book,'Forecast',x+14,record.days);
    for(const [j,metric] of ['actual','remaining','paceClose','recentClose'].entries())
      check(book,'Summary',x+(22+j),record[metric]??'n.a.');
    check(book,'Summary',x+27,record.state);
  }
  if(!participant) {
    check(book,'Summary','B14','South Tuesday');
    key.aster.southTuesdaySourceRows.forEach((v,j)=>check(book,'Providers','B'+(22+j),v));
    check(book,'Forecast','D16',key.cedar.delayed.missing);
    check(book,'Forecast','G29',key.cedar.corrected.revision);
    check(book,'Forecast','E68',key.cedar.corrected.revision);
    check(book,'Forecast','E45',key.cedar.corrected.revision);
    check(book,'Forecast','G45','Review');
    check(book,'Forecast','F45',9);
    check(book,'Providers','F24',key.aster.largestMatchedIncrease.amount);
    check(book,'Forecast','C21','Reached');
    check(book,'Summary','F20','Hold');
    check(book,'Cedar','G114','Duplicate');
  }
}
async function inspect(book,tag) {
  const log=[];
  for (const [name,addr] of [['Summary','B7:G27'],['Forecast','B13:G29'],['Providers','B7:G27']])
    log.push((await book.inspect({kind:'table',range:name+'!'+addr,include:'values,formulas',tableMaxRows:25,tableMaxCols:6})).ndjson);
  const errors=await book.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',options:{useRegex:true,maxResults:50}});
  log.push(errors.ndjson);
  await fs.writeFile(dest+'/.xlsx/'+tag+'.log',log.join('\n'));
  assert.doesNotMatch(errors.ndjson,/#REF!|#DIV\/0!|#VALUE!|#NAME\?|#N\/A|#NUM!|#NULL!|#SPILL!|#CALC!/);
}
function exercise(book) {
  function test(name,addr,value,tab,target,expected) {
    const cell=get(book,name,addr), old=cell.values;
    cell.values=[[value]];
    book.recalculate();
    check(book,tab,target,expected);
    cell.values=old;
    book.recalculate();
  }
  test('Cedar','E147',null,'Summary','G25','n.a.');
  test('Cedar','E154',100,'Summary','G20','Hold');
  test('Cedar','E147',0,'Summary','G22',79500);
  test('Cedar','E147',8000,'Forecast','E68',0);
  test('Cedar','E147',8000,'Forecast','G45','');
  test('Cedar','E147',-1,'Summary','G22','n.a.');
  test('Cedar','E147',0.001,'Summary','G22','n.a.');
  test('Cedar','D147','EUR','Summary','G20','Hold');
  test('Cedar','B147',start+6,'Summary','G20','Hold');
  test('Forecast','E7',0,'Summary','G23','n.a.');
  test('Forecast','E7',null,'Summary','G26','n.a.');
  test('Forecast','E7',180000.001,'Summary','G27','Check budget');
  test('Forecast','E7',250000,'Summary','G27','Within budget');
  test('Forecast','G7',0.91,'Forecast','C21','Below');
  test('Forecast','G7',null,'Forecast','C21','n.a.');
  test('Forecast','C7',today+1,'Summary','G20','Stale');
  test('Forecast','C8',start+1,'Summary','G20','Hold');
  test('Aster','D96',null,'Summary','F12','n.a.');
  test('Aster','B96','2026-03-01','Summary','F12',64000);
  test('Aster','D180',312000.01,'Summary','D12','n.a.');
  test('Aster','B97',serial('2026-03-02'),'Summary','D12','n.a.');
  test('Aster','C97','South','Summary','D12','n.a.');
  test('Aster','E97','EUR','Summary','D12','n.a.');
  verify(book,false);
  // Change the leading provider while preserving the printed total.
  for(const j of [102,123,144,165]) {
    const pair=get(book,'Aster','D'+j+':D'+(j+1));
    pair.values=pair.values.reverse();
  }
  book.recalculate();
  check(book,'Summary','B14','North Tuesday');
  check(book,'Summary','F12',64000);
  get(book,'Cedar','B154:E154').values=[[today,'Cedar / compute','USD',3500]];
  get(book,'Forecast','C7').values=[[today+1]];
  book.recalculate();
  check(book,'Summary','G22',90000);
  check(book,'Summary','G24',180000);
  check(book,'Summary','G25',200357.14);
  // Close at 30 days, then promote the completed cycle in a fresh copy.
  const tail=Array.from({length:15},(_,i)=>[today+i+1,'Cedar / compute','USD',6000]);
  get(book,'Cedar','B155:E169').values=tail;
  get(book,'Forecast','C7').values=[[today+16]];
  book.recalculate();
  check(book,'Summary','G20','Closed');
  check(book,'Summary','G22',180000);
  get(book,'Cedar','B8:E37').values=get(book,'Cedar','B140:E169').values;
  for(const n of blocks.slice(1)) get(book,'Cedar',`B${n}:E${n+29}`).clear({applyTo:'contents'});
  get(book,'Forecast','C7:C8').values=[[today+23],[today+16]];
  get(book,'Cedar','B74:E80').values=tail.slice(0,7).map(([day,...rest])=>[day+15,...rest]);
  book.recalculate();
  check(book,'Summary','C22',180000);
  check(book,'Summary','E22',42000);
  check(book,'Summary','E25',180000);
  check(book,'Summary','E27','Within budget');
}
function replay(book) {
  const timings = [];
  function load(label,tab,addr,rows) {
    const began=performance.now();
    get(book,tab,addr).values=rows;
    book.recalculate();
    timings.push({label,ms:Number((performance.now()-began).toFixed(2))});
  }
  load('current.xlsx','Aster','B96:E180',charges[1].map(([day,...rest])=>[day?iso(day):null,...rest]));
  check(book,'Summary','F12',64000);
  check(book,'Summary','F14',43000);
  for(const [i,n] of blocks.entries()) {
    if(!i) continue;
    load(stages[i],'Cedar',`B${n}:E${n+cedar[i].length-1}`,cedar[i]);
    check(book,'Summary',col(i+1)+27,key.cedar[stages[i]].state);
  }
  load('next.csv','Aster','B184:E268',charges[2]);
  verify(book,false);
  return timings;
}
for(const participant of [false,true]) {
  const tag=participant?'participant':'benchmark';
  const path=dest+'/'+tag+'.xlsx';
  const book=build(participant);
  book.recalculate();
  await inspect(book,tag);
  verify(book,participant);
  await (await SpreadsheetFile.exportXlsx(book)).save(path);
  const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(path));
  verify(saved,participant);
  await inspect(saved,tag+'-saved');
  for(const [i,name] of names.entries()) {
    const view=await saved.render({sheetName:name,range:['A1:G31','A1:G34','A1:G56','A1:G11','A1:G15','A1:H16','A1:D26'][i],scale:1,format:'png'});
    await fs.writeFile(`${dest}/.xlsx/${tag}-${name}.png`,new Uint8Array(await view.arrayBuffer()));
  }
  const correction=await saved.render({sheetName:'Forecast',range:'A35:G52',scale:1,format:'png'});
  await fs.writeFile(`${dest}/.xlsx/${tag}-correction.png`,new Uint8Array(await correction.arrayBuffer()));
  if(!participant) exercise(saved);
  else await fs.writeFile(dest+'/.xlsx/replay.json',JSON.stringify(replay(saved),null,2));
  console.log(tag+' passed');
}
