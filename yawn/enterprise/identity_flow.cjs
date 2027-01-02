// Only the synthetic stage supervisor may invoke this check. No customer data or contacts.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const env=process.env, playwright=require("playwright");
assert.equal(env.YAWN_FACTOR_CHECK,"required");
assert.equal(env.YAWN_FRESH_CHECK,"1");
assert.equal(env.YAWN_RUNTIME,"stage-test");
const base="http://127.0.0.1:"+Number(env.YAWN_WEB_PORT);
const op="http://localhost:"+Number(env.YAWN_ISSUER_PORT);
const builtin=env.YAWN_NODE_PROVIDER==="0";
const file=path.join(env.YAWN_ISSUER_DIR,"prover.json");
const accounts=JSON.parse(fs.readFileSync(file));
fs.unlinkSync(file);
const hit=async (p,selector)=>p.locator(selector).first().press("Enter");
const button=(p,value)=>hit(p,"button[value="+value+"]");
const screenshots=env.IDENTITY_CAPTURE;
if (screenshots) fs.mkdirSync(screenshots,{recursive:true,mode:0o700});
const failures=[];
let activations=0;
async function snap(p,key) {
  await p.waitForLoadState();
  for(const field of await p.locator("[name=number], [name=passphrase]").all())
    assert.equal(await field.inputValue(),"");
  for(const width of [320,390,768,1024,1440]) {
    await p.setViewportSize({width,height:width>768?960:844});
    await p.evaluate(async()=>{await document.fonts.ready; window.scrollTo(0,0)});
    if(!await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)) failures.push([key,width,"overflow"]);
    if(![390,1440].includes(width)) continue;
    if(screenshots) await p.screenshot({path:path.join(screenshots,key+width+".png"),fullPage:true});
    const a=await p.evaluate(async()=>(await axe.run(document,{runOnly:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]})).violations.map(x=>[x.id,x.nodes[0].target,x.nodes[0].failureSummary]));
    if(a.length) failures.push([key,width,a]);
  }
  activations++;
  console.log("Checked",key,"at 5 widths and in 2 accessibility scans.");
}
async function signin(p,subject,action="signup",wrong=false){
  await p.goto(base+"/oidc/start/"+action+"/");
  if(builtin) await button(p,subject);
  else await p.selectOption("select[name=subject]",subject);
  await p.waitForSelector("[name=number]");
  assert.equal(new URL(p.url()).origin,op);
  if(wrong) await snap(p,"challenge");
  const details=accounts[subject];
  await p.fill("[name=passphrase]",details.passphrase);
  const number=wrong?"000":details.codes.shift();
  assert(number);
  await p.fill("[name=number]",number);
  await hit(p,"button.primary");
  if(wrong) return p.getByText("Verification failed or expired.").waitFor();
  await p.waitForURL(base+(action==="signup"?"/choose/":"/directory/"));
}
async function delegate(owner) {
  await owner.goto(base+"/directory/");
  await snap(owner,"directory");
  await signin(owner,"person-001","directory");
  await owner.selectOption("select[name=subject]","person-002");
  await owner.check("[name=confirm]");
  await snap(owner,"grant");
  const [download]=await Promise.all([owner.waitForEvent("download"),button(owner,"authorize")]);
  const data=JSON.parse(fs.readFileSync(await download.path()));
  await download.delete();
  assert.equal(data.resource,null);
  return data.credential;
}
async function beginReview(p) {
  const root="private/stage-check/bills";
  await p.goto(base+"/budget/full/");
  await p.waitForSelector("#upload input[multiple]:visible");
  // Shared installations validate and save the cost delivery before adding an invoice.
  await p.setInputFiles("#upload input[type=file]",path.join(root,"cedar-3.csv"));
  await p.waitForSelector("#selection li");
  await button(p,"preview");
  await p.waitForSelector('[value="save"]');
  assert((await p.innerText("main")).includes("164,300"));
  await p.check('[name="confirm"]'); await button(p,"save");
  await p.waitForSelector(".journal");
  await p.getByText("Check against invoice",{exact:true}).press("Enter");
  await p.setInputFiles("#check-invoice input[type=file]",path.join(root,"cedar-3.json"));
  await button(p,"invoice");
  await p.waitForSelector("button[value=match]");
  assert((await p.innerText("main")).includes("0 USD difference"));
  await p.check("[name=confirm]"); await button(p,"match");
  await p.waitForSelector(".journal");
  await hit(p,'.case-link a[href^="/desk/"]');
  await p.waitForSelector(".closing");
  await button(p,"request");
  console.log("Requested an independent check of 93 rows in the shared workspace.");
  await hit(p,'.next a[href^="/cases/"]');
  await p.waitForSelector(".case-log");
  return p.url();
}
async function finding(p, text, kind="verified") {
  await p.selectOption("[name=finding]",kind);
  await p.fill("[name=note]",text);
  await p.check("[name=confirm]");
}
async function verify() {
  const engine=env.IDENTITY_ENGINE || "chromium";
  assert(["chromium","firefox","webkit"].includes(engine));
  const b=await playwright[engine].launch(
    env.WK_EXEC && engine==="webkit" ? {executablePath:env.WK_EXEC} : {});
  const api=await playwright.request.newContext();
  const page=async()=>{
    const p=await b.newPage({viewport:{width:1440,height:960},reducedMotion:"reduce"});
    p.setDefaultTimeout(14000);
    p.on("pageerror",()=>failures.push("page error"));
    await p.addInitScript({path:require.resolve("axe-core/axe.min.js")});
    return p;
  };
  try{
    const owner=await page(), reviewer=await page();
    await signin(owner,"person-001","signup",true);
    await signin(owner,"person-001");
    await owner.fill("[name=name]","Cedar Research");
    await button(owner,"create");
    await owner.waitForURL(base+"/");
    await signin(reviewer,"person-002");
    console.log("Wrong code denied. Separate users authenticated. Browser:",engine);
    const credential=await delegate(owner);
    const collection=base+"/scim/v2/Users";
    const headers={Authorization:"Bearer "+credential,"Content-Type":"application/scim+json"};
    const resource={schemas:["urn:ietf:params:scim:schemas:core:2.0:User"],
      externalId:"person-002",userName:"reviewer@orbit.test",active:true};
    const create=()=>api.post(collection,{headers,data:resource});
    const added=await create();
    assert.equal(added.status(),201);
    const item=collection+"/"+(await added.json()).id;
    assert.equal((await create()).status(),409);
    const patch=(tag,active)=>api.patch(item,{headers:{...headers,"If-Match":tag},
      data:{schemas:["urn:ietf:params:scim:api:messages:2.0:PatchOp"],Operations:[{op:"replace",path:"active",value:active}]}});
    assert.equal((await api.get(item,{headers})).headers().etag,'W/"1"');
    await reviewer.reload();
    await button(reviewer,"open");
    await reviewer.waitForURL(base+"/");
    console.log("Scoped SCIM create passed. Duplicate held.");
    const url=await beginReview(owner);
    await reviewer.goto(url);
    const original="Check the subscription on the March invoice.";
    await finding(reviewer,original,"evidence");
    await button(reviewer,"respond");
    await reviewer.getByText("Response recorded",{exact:true}).waitFor();
    await owner.reload();
    await owner.getByText("Request clarification",{exact:true}).press("Enter");
    const ask=owner.locator("form:has([value=clarify])");
    await ask.locator("[name=note]").fill("Recheck the agreed invoiced amount against March.");
    await ask.locator("[name=respond]").check();
    await button(owner,"clarify");
    await owner.locator(".case-log").getByText(/Clarification requested/).first().waitFor();
    await reviewer.reload();
    await finding(reviewer,"This submission must never enter the record.");
    const removed=await patch('W/"1"',false);
    assert.equal(removed.status(),200);
    assert.equal((await removed.json()).active,false);
    const [denied]=await Promise.all([reviewer.waitForResponse(r=>r.url()===url&&r.request().method()==="POST"),
                                       button(reviewer,"respond")]);
    assert.equal(denied.status(),403);
    assert.equal((await patch('W/"1"',true)).status(),412);
    assert.equal((await reviewer.goto(url)).status(),403);
    console.log("Deprovisioned with response in progress. Next POST 403. Late activation 412. Next read 403.");
    await owner.goto(base+"/administration/");
    await owner.getByText(/case needs a new owner/).waitFor();
    await snap(owner,"departure");
    await owner.goto(base+"/directory/");
    await button(owner,"stop");
    await owner.getByText("Directory access off").waitFor();
    assert.equal((await api.get(item,{headers})).status(),403);
    await owner.goto(base+"/team/");
    await owner.selectOption("[name=email]","new@studio.test");
    await button(owner,"invite");
    await owner.getByText("Cancel invitation").waitFor();
    const replacement=await page();
    await signin(replacement,"person-004");
    await button(replacement,"join");
    await replacement.waitForURL(base+"/");
    await owner.goto(url);
    await owner.getByText("Change assignment or due date",{exact:true}).press("Enter");
    const assignment=owner.locator("form:has([value=assign])");
    const label=await assignment.locator("option").filter({hasText:"new@studio.test"}).textContent();
    await assignment.locator("[name=assignee]").selectOption({label});
    await assignment.locator("[name=respond]").check();
    await button(owner,"assign");
    await owner.locator(".case-log").getByText("Assignment updated").waitFor();
    await replacement.goto(url);
    await replacement.getByText("Record your finding").waitFor();
    await snap(replacement,"new-reviewer");
    await hit(replacement,'.case-panel a[href^="/budget/full/"]');
    await replacement.waitForURL(/ref=invoice/);
    assert((await replacement.innerText("main")).includes("164,300"));
    await replacement.goBack();
    await finding(replacement,"Checked the March invoice against the recorded 164,300 USD before tax.");
    await button(replacement,"respond");
    await replacement.getByText("Response recorded",{exact:true}).waitFor();
    await owner.reload();
    const history=await owner.innerText(".case-log");
    assert(history.includes(original)&&history.includes("Former seat")&&!history.includes("must never"));
    await snap(owner,"history");
    await owner.getByText("Resolve investigation",{exact:true}).press("Enter");
    const resolve=owner.locator("form:has([value=resolve])");
    await resolve.locator("[name=note]").fill("Matched the March invoice, charges and current reviewer.");
    await resolve.locator("[name=confirm]").check();
    await button(owner,"resolve");
    await owner.getByText("Investigation resolved",{exact:true}).waitFor();
    await hit(owner,'a[href^="/desk/"]:not([href="/desk/"])');
    await owner.check("[name=confirm]"); await button(owner,"close");
    await owner.getByText("Close recorded",{exact:true}).waitFor();
    const [receipt]=await Promise.all([owner.waitForEvent("download"),hit(owner,'a[href^="?receipt="]')]);
    const result=JSON.parse(fs.readFileSync(await receipt.path()));
    assert.equal(result.record.source.total,"164300");
    assert.equal(result.record.source.gap,"0");
    assert.notEqual(result.record.reviewer,result.owner_seat);
    assert.equal((await reviewer.goto(url)).status(),403);
    await owner.goto(base+"/administration/?group=Access");
    await snap(owner,"audit");
    const [audit]=await Promise.all([owner.waitForEvent("download"),hit(owner,'a[href^="export/"]')]);
    const entries=JSON.parse(fs.readFileSync(await audit.path())).events;
    const affected=action=>entries.find(x=>x.action===action).subject;
    assert.equal(affected("Directory seat added"),affected("Directory seat removed"));
    const joined=entries.filter(e=>e.action==="Reviewer joined");
    assert.equal(joined.length,1);
    assert.equal(result.current_at_download,true);
    assert.equal(result.record.reviewer,joined[0].actor);
    assert.notEqual(result.record.reviewer,affected("Directory seat removed"));
    assert(entries.some(x=>x.action==="Directory client stopped"));
    console.log("Replacement supplied the independent finding. Surviving March close: USD 164300. Zero gap.");
    console.log("Original finding retained. Stale submission absent. Scoped credential revoked. Audit export matched.");
    console.log(activations*5,"layouts",activations*2,"automated accessibility scans");
    assert.deepEqual(failures,[]);
  }finally{await api.dispose(); await b.close();}
}
verify().catch(err=>{
  // Keep sign-in query strings, claims and machine credentials out of logs.
  console.error(String(err.name), String(err.message).replace(/https?:\/\/\S+/g,"[request]").slice(0,650));
  console.error(err.stack.split("\n").filter(line=>line.includes("identity_flow.cjs:")).map(l=>l.split("identity_flow.cjs:")[1]));
  console.error(failures); process.exitCode=1;
});
