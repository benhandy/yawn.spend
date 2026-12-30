// Additional exercise on a fresh demo after twelve closes. Use separate sessions.
const assert = require("node:assert/strict"), fs=require("fs"), path=require("path");
module.exports=async function year({c,r,mode,dir,engine,file,months,desk,go,hit,button,
  snap,download,verify,intake,close}) {
  const original = {...months};
  const period = key => c.locator(".log-row a").filter({hasText:key}).first();
  async function check(name, ai, tax){
    await desk(c);
    assert.match(await c.innerText("main"), /12 of 12 closed/);
    await hit(c.getByRole("link",{name:/Year in review/}));
    await c.waitForSelector(".annual-file");
    if(await c.locator(".amendments").count())await hit(c.locator(".amendments summary"));
    await snap(c,name);
    if(engine==="chromium")await c.pdf({path:file(name+".pdf"),format:"A4",margin:{top:"12mm",bottom:"12mm",left:"12mm",right:"12mm"}});
    await c.check("[name=confirm]");
    const data=await download(c,".annual-file button");
    fs.writeFileSync(file(name+".json"),data);
    const copy=JSON.parse(data);
    assert.equal(copy.months.length,12);
    assert.deepEqual([copy.totals.ai,copy.totals.total,copy.totals.tax,copy.totals.target],
      [ai,"1712250",tax,"1598900"]);
    await go(r,c.url());
    await r.waitForSelector(".year-result");
    assert.equal(await r.locator(".annual-file").count(),0);
    await desk(c);
  }
  async function blocked(name){
    await desk(c);
    assert.match(await c.innerText("main"), /10 of 12 closed/);
    await hit(c.getByRole("link",{name:/Year in review/}));
    await c.waitForSelector(".year-result.waiting");
    assert.equal(await c.locator(".annual-file").count(),0);
    assert.equal(await c.locator(".year-row.hold").count(),2);
    await snap(c,name);
    await desk(c);
  }
  await check("first-year","1605050","136980");
  await hit(period("January 2025"));
  await c.waitForSelector(".closing");
  await hit(c.locator(".closing a[href*='full/?review=']").first());
  await c.waitForSelector("#check-invoice");
  if(!await c.locator("#check-invoice").evaluate(el=>el.open))await hit(c.locator("#check-invoice summary"));
  await c.setInputFiles("#check-invoice input[type=file]",path.join(dir,"2025-01-v2","invoice.json"));
  await button(c,"invoice");
  await c.waitForSelector("[value=match]");
  await c.check('[name="corrected"]');await c.check('[name="confirm"]');
  await button(c,"match");
  await c.waitForSelector(".journal");
  await snap(c,"tax");
  await blocked("tax-hold");
  await hit(period("January 2025")); await c.waitForSelector(".closing");
  await verify("2025-01-v2");await close("2025-01-v2");
  await hit(period("February 2025"));await c.waitForSelector("[value=close]");
  await close("2025-02");
  await check("tax-year","1605050","137105");
  const url=await intake("2025-04-v2");
  await blocked("split-hold");
  await snap(c,"returned");
  await go(c,url);
  if(mode==="year-seed"){
    if(await c.isVisible("button[value=request]"))await button(c,"request");
    else {
      await hit(c.locator(".next .primary"));
      await hit(c.getByText("Request clarification",{exact:true}));
      const clarify=c.locator("form:has([value=clarify])");
      await clarify.locator("[name=note]").fill("Confirm which April records moved $1,500 out of direct AI before we reissue May.");
      await clarify.locator("[name=respond]").check();
      await button(c,"clarify");
    }
    await desk(r);await snap(r,"pending");
    await r.locator(".blackbook .primary").press("Enter");await r.waitForSelector("[name=finding]");
    await snap(r,"request");
    return;
  }
  await verify("2025-04-v2");await close("2025-04-v2");
  await hit(period("May 2025"));await c.waitForSelector("[value=close]");
  await close("2025-05");
  await check("final-year","1603550","137105");
  for(const [key,{url,b}] of Object.entries(original)){
    await go(c,url);
    if(["2025-01","2025-02","2025-04","2025-05"].includes(key))assert.match(await c.innerText("main"),/Superseded/);
    assert.deepEqual(await download(c,"a[download]"),b);
  }
  await desk(c);
  await hit(c.locator('a[href="/desk/records/"]'));
  await c.waitForSelector(".published form");
  await c.check("[name=confirm]");
  await download(c,".published form button");
  console.log("12 original closes, 4 replacement decisions, 12 historical texts identical.");
};
