// Change only the amounts in the fictional Charges exports. Exercise the
// original unopened participant template separately for every form.
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import { SpreadsheetFile, FileBlob } from '@oai/artifact-tool';

const out = process.argv[2];
const load = async path => SpreadsheetFile.importXlsx(await FileBlob.load(path));
const keys = JSON.parse(await fs.readFile(out+'/keys.json','utf8'));
const reports = out+'/.proof';
await fs.mkdir(reports);
const area = (book, tab, ref) => book.worksheets.getItem(tab).getRange(ref);
const serial = d => Date.parse(d+'T00:00:00Z')/86400000+25569;
async function render(book, form, sheetName, range){
  const preview = await book.render({sheetName, range, scale:1, format:'png'});
  await fs.writeFile(reports+'/'+form+'-'+sheetName+'.png', new Uint8Array(await preview.arrayBuffer()));
}
for(const [form, {aster, cedar}] of Object.entries(keys)){
  const {books, files}=JSON.parse(await fs.readFile(out+'/'+form+'.json','utf8'));
  const raw=await load('examples/enterprise-v1/current.xlsx');
  const path=out+'/'+form+'/current.xlsx';
  const source=area(raw,'Charges','A2:D86');
  assert.deepEqual(source.values.map(([d,p,,u])=>[d||'',p,u]), books[1].map(([d,p,,u])=>[d,p,u]));
  const money=area(raw,'Charges','C2:C86');
  money.values=books[1].map(r=>[Number(r[2])]);
  money.setNumberFormat('#,##0.00');
  for(const col of 'ABCD')area(raw,'Charges',col+'1').format.columnWidth=18;
  area(raw,'Charges','D1:D86').format.horizontalAlignment='center';
  raw.recalculate();
  await (await SpreadsheetFile.exportXlsx(raw)).save(path);
  const saved=await load(path);
  const rows=area(saved,'Charges','A2:D86').values;
  assert.deepEqual(rows.map(([d,p,n,u])=>[d||'',p,n.toFixed(2),u]), books[1]);
  await render(saved,form,'Charges','A1:D11');
  const book=await load(out+'/participant.xlsx');
  const check=(ref,expected,tab='Summary')=>{
    const value=area(book,tab,ref).values[0][0];
    assert.equal(value,expected,form+' '+tab+'!'+ref+' got '+value+', expected '+expected);
  };
  function paste(tab, ref, data){
    area(book,tab,ref).values=data;
    book.recalculate();
  }
  check('D12','n.a.');
  check('E12','n.a.');
  check('C12',248000);
  check('C22',162000);
  paste('Aster','B96:E180',rows);
  check('B14',aster.lead+' '+aster.weekday);
  check('F14',Number(aster.changes[0].matched));
  check('E12','n.a.');
  for(const [i,top] of [8,41,74,107,140].entries()){
    const col='CDEFG'[i], key=cedar.files[i];
    if(i)paste('Cedar','B'+top+':E'+(top+files[i].length-1),
               files[i].map(([d,...r])=>[serial(d),...r]));
    check(col+'27',key.state);
    check(col+'21',key.threshold??'n.a.','Forecast');
    for(const [offset,k] of ['actual','remaining','paceClose','recentClose'].entries())
      check(col+(22+offset), k in key?Number(key[k]):'n.a.');
  }
  check('G29',cedar.change,'Forecast');
  check('E'+(37+cedar.day),cedar.change,'Forecast');
  paste('Aster','B184:E268',books[2].map(([d,p,n,u])=>[d||null,p,Number(n),u]));
  for(const [i,k] of ['South','North','Harbor','total'].entries()){
    for(const [j,col] of [...'CDE'].entries())check(col+(9+i),Number(aster.totals[j][k]));
    for(const [j,col] of [...'FG'].entries())check(col+(9+i),Number(aster.changes[j][k]));
  }
  const audit=await book.inspect({kind:'table',range:'Summary!B8:G27',include:'values,formulas',tableMaxRows:20});
  await fs.writeFile(reports+'/'+form+'.txt',audit.ndjson);
  await render(book,form,'Summary','A1:G31');
  await render(book,form,'Forecast','A35:G52');
  console.log(form,'matched measured charges, revision, matched group and both shared forecasts');
}
