// Only a brand-new fictional demo, one per run. No direct database writes.
const assert = require("node:assert/strict"), fs = require("fs"), path = require("path");
const {createHash} = require("node:crypto");
const [base, dir, out, engine = "chromium", mode = "verify"] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/demo\/$/.test(base));
const annual = ["year","year-seed"].includes(mode);
const ref = JSON.parse(fs.readFileSync(path.join(dir, "controls.json")));
const file = name => path.join(out, name);
const sha = b => createHash("sha256").update(b).digest("hex");
const money = s => BigInt(s).toLocaleString("en-US");
fs.mkdirSync(out, {recursive:true});
async function exercise(){
  const browser = await require("playwright")[engine].launch(
    process.env.WK_EXEC && engine === "webkit" ? {executablePath:process.env.WK_EXEC} : {});
  const errors=[], failures=[];
  let clicks=0, current;
  const go = (p, url) => p.goto(new URL(url,base).href);
  const hit = async locator => {clicks++; await locator.first().press("Enter")};
  const button = (p,v) => hit(p.locator('button[value="'+v+'"]'));
  const launch = async seat => {
    const p = await browser.newPage({viewport:{width:1440,height:960},reducedMotion:"reduce",acceptDownloads:true});
    p.setDefaultTimeout(18000);
    p.on("pageerror",e=>errors.push(e.message));
    p.on("response",r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname])});

    await p.addInitScript({path:require.resolve("axe-core/axe.min.js")});
    await p.goto(base);
    await button(p,seat);
    await p.waitForSelector("header nav");
    if(!p.url().endsWith("/desk/")) await hit(p.locator('nav a[href="/desk/"]'));
    await p.waitForSelector(".desk");
    return p;
  };
  const snap = async (p,key) => {
    if (!key || mode==="fast") return;
    for (const width of [320,390,768,1024,1440]){
      await p.setViewportSize({width,height:width>768?960:844});
      await p.evaluate(async()=>{await document.fonts.ready; window.scrollTo(0,0)});
      if(!await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)) failures.push([key,width,"overflow"]);
      if(![390,1440].includes(width)) continue;
      if(engine==="chromium")await p.screenshot({path:file(key+width+".png"),fullPage:true});
      const a=await p.evaluate(async()=>(await axe.run(document,{runOnly:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]})).violations.map(x=>[x.id,x.nodes[0].target,x.nodes[0].failureSummary]));
      if(a.length) failures.push([key,width,a]);
    }
    console.log(key,"5 layouts · 2 axe scans",failures.length,"findings");
  };
  async function download(p,selector){
    const [d] = await Promise.all([p.waitForEvent("download"),hit(p.locator(selector))]);
    const b=fs.readFileSync(await d.path());
    fs.writeFileSync(file(d.suggestedFilename()), b);
    return b;
  }
  try {
    for (const org of annual ? ["cedar"] : ["aster","cedar"]){
      const c=await launch(org==="cedar"?"cedar-desk":"aster-owner"), r=await launch(org==="cedar"?"cedar-read-desk":"aster-reviewer");
      current=c;
      const at = key => org==="cedar" ? key : "";
      const desk = async p=>{await hit(p.locator('nav a[href="/desk/"]'));await p.waitForSelector("#months")};
      const months = {};
      const intake=async key=>{
        const data=ref[key], start=Date.now();
        await hit(c.getByRole("link",{name:/Review a bill/}));
        await c.waitForSelector("#upload input[multiple]:visible");
        await c.waitForLoadState();
        await c.setInputFiles("#upload input[type=file]",annual ? ["cost.csv","invoice.json"].map(n=>path.join(dir,key,n)) : [".csv",".json"].map(ext=>path.join(dir,key+ext)));
        await c.waitForSelector("#selection li:nth-child(2)");
        await button(c,"preview");
        await c.waitForSelector('[value="save"]');
        assert((await c.innerText("main")).includes(money(data.total)));
        console.log(key,"preview",Date.now()-start,"ms");
        if(key==="2024-06") await snap(c,"delivery");
        if(key==="cedar-3") await snap(c,"intake");
        if(key.endsWith("revised") || key.endsWith("-v2")) await c.check('[name="corrected"]');
        await c.check('[name="confirm"]'); await button(c,"save");
        await c.waitForSelector(".journal");
        if(key==="cedar-4") await snap(c,"match");
        await hit(c.locator('.case-link a[href^="/desk/"]'));
        await c.waitForSelector(".closing");
        return c.url();
      };
      const verify=async key=>{
        const uri=c.url();
        if(await c.isVisible("button[value=request]")) await button(c,"request");
        else {
          await hit(c.locator(".next .primary"));
          await hit(c.getByText("Request clarification",{exact:true}));
          const clarify=c.locator("form:has([value=clarify])");
          await clarify.locator('[name=note]').fill(key==="2025-01-v2" ? "Verify the new invoice tax against unchanged pretax charges." : "Check the revised cost split against the unchanged total.");
          await clarify.locator('[name=respond]').check();
          await button(c,"clarify");
          await c.waitForSelector(".case-panel");
          await c.locator(".case-log").getByText(/Clarification requested/).first().waitFor();
          await go(c,uri);
        }
        await c.waitForSelector(".next a[href^='/cases/']");
        await desk(r);
        current=r;
        if(key==="cedar-4")await snap(r,"queue");
        await hit(r.locator(".blackbook .primary"));
        await r.waitForSelector("[name=finding]");
        if(key==="cedar-4")await snap(r,"reviewer");
        await hit(r.getByRole("link",{name:/Inspect source records/}));
        await r.waitForURL(/ref=invoice/);
        await r.waitForLoadState();
        assert((await r.innerText("main")).includes(money(ref[key].total)));
        await r.goBack();
        await r.selectOption("[name=finding]","verified");
        await r.fill("[name=note]","Checked the named scope, all "+ref[key].rows+" cost records and pretax invoice against the independent control.");
        await r.check("[name=confirm]");
        await button(r,"respond");
        await r.getByText("Response recorded",{exact:true}).waitFor();
        current=c;
        await hit(c.locator(".next .primary"));
        await hit(c.getByText("Resolve investigation",{exact:true}));
        const form = c.locator("form:has([value=resolve])");
        await form.locator("[name=note]").fill("Control totals, invoice ID and daily coverage checked. Payment is separate.");
        await form.locator("[name=confirm]").check();
        await button(c,"resolve");
        await c.getByText("Investigation resolved",{exact:true}).waitFor();
        await hit(c.locator('a[href^="/desk/"]:not([href="/desk/"])'));
        await c.waitForSelector("button[value=close]");
      };
      const close=async key=>{
        current=c;
        const data=ref[key];
        await c.check("[name=confirm]"); await button(c,"close");
        await c.getByText("Close recorded",{exact:true}).waitFor();
        const receipt=JSON.parse(await download(c,'a[href^="?receipt="]'));
        const rec=receipt.record;
        assert(receipt.current_at_download && rec.reviewer!==receipt.owner_seat);
        if (key==="cedar-5" && rec.prior.revision>1)
          assert.equal(rec.prior_decision,months["cedar-4-revised"].decision);
        assert.deepEqual([rec.source.total,rec.source.ai,rec.source.tax,rec.source.invoice,rec.source.gap],
          [data.total,data.ai,data.tax,data.invoice,"0"]);
        await hit(c.locator(".next .primary"));
        await c.waitForSelector(".issued-body");
        const b=await download(c,"a[download]");
        assert.equal(sha(b),rec.document_sha256);
        for(const s of [data.csv,data.invoice,rec.identifier,"Figures verified",money(data.ai)]) assert(b.toString().includes(s),s);
        if(key==="cedar-5" && rec.prior.revision===2){
          assert(b.toString().includes("50 USD lower"));
          assert(b.toString().includes("+4,400 USD"));
          await snap(c,"reissued");
          if(engine==="chromium")await c.pdf({path:file("May-reissued.pdf"),format:"A4",margin:{top:"14mm",bottom:"14mm",left:"14mm",right:"14mm"}});
        }
        if(key==="cedar-5" && rec.prior.revision===1){
          assert(b.toString().includes("100 USD lower"));
          await snap(c,"issued");
          if(engine==="chromium")await c.pdf({path:file("May.pdf"),format:"A4",margin:{top:"14mm",bottom:"14mm",left:"14mm",right:"14mm"}});
        }
        console.log("CLOSED",key,rec.identifier,data.total,"USD",rec.source.gap,"gap",sha(b));
        months[key]={url:c.url(),b,decision:receipt.decision};
        await desk(c);
      };
      assert.equal(await c.locator(".log-row").count(),0);
      const keys = annual ? Object.keys(ref).filter(k=>!k.endsWith("-v2")) : [3,4,5].map(m=>org+"-"+m);
      for(const key of keys){
        const start=Date.now(), n=clicks;
        await intake(key);
        await hit(c.getByText("Set target",{exact:true}));
        await c.fill("[name=amount]",ref[key].target); await button(c,"target");
        await c.getByText("Direct AI target set",{exact:false}).first().waitFor();
        if(key==="cedar-4")await snap(c,"request");
        await verify(key);
        if(key==="cedar-5")await snap(c,"ready");
        await close(key);
        console.log(key,"script elapsed",Date.now()-start,"ms ·",clicks-n,"activations");
      }
      if(annual){
        await require("./year_check.cjs")({c,r,mode,ref,dir,engine,file,months,desk,go,hit,button,
          snap,download,verify,intake,close});
        await c.close(); await r.close();
        continue;
      }
      assert.match(await c.innerText("main"),/3 of 3 closed/);
      await snap(c,at("closed"));
      if(org==="cedar"){
        const key="cedar-4-revised";
        const url=await intake(key);
        await desk(c);
        assert.match(await c.innerText("main"),/1 of 3 closed/);
        assert.match(await c.innerText("main"),/Comparison revised/);
        await snap(c,"returned");
        await hit(c.getByRole("link",{name:/Evidence · v2/}));
        await c.waitForSelector(".edition-pair");
        await snap(c,"split");
        const changed=await c.innerText(".edition-pair");
        for(const s of ["180,000","178,500"])assert(changed.includes(s),s);
        await hit(c.getByRole("link",{name:/Review the impact/}));
        await c.waitForSelector(".edition-pair");
        await snap(c,"impact");
        assert.match(await c.innerText(".jump [href*='ref=driver']"),/Largest monthly move/);
        const impact=await c.innerText(".edition-pair");
        for(const s of ["2,900","4,400"])assert(impact.includes(s),s);
        await desk(c);
        assert.match(await c.innerText("main"),/1,500 USD/);
        assert.match(await c.innerText("main"),/Comparison on hold/);
        await hit(c.getByRole("link",{name:/May 2025/}));
        assert.equal(await c.locator("button[value=close]").count(),0);
        assert.match(await c.innerText("main"),/Finish April first/);
        await snap(c,"held");
        if(mode!=="seed"){
          await go(c,url); await verify(key); await close(key);
          await hit(c.getByRole("link",{name:/May 2025/}));
          assert.match(await c.innerText("main"),/Ready to close/);
          await snap(c,"reissue");
          const original=months["cedar-5"];
          await close("cedar-5");
          await go(c,original.url);
          assert.match(await c.innerText("main"),/Superseded/);
          assert.deepEqual(await download(c,"a[download]"),original.b);
          await desk(c);
          assert.match(await c.innerText("main"),/3 of 3 closed/);
          await snap(c,"corrected");
          await hit(c.getByRole("link",{name:/May 2025/}));
          const past=c.locator('a[href="?receipt='+original.decision+'"]');
          const [archive]=await Promise.all([c.waitForEvent("download"), hit(past)]);
          const payload=fs.readFileSync(await archive.path());
          const old=JSON.parse(payload);
          assert.equal(old.current_at_download,false);
          assert.equal(old.record.document_sha256,sha(original.b));
          fs.writeFileSync(file("superseded-receipt.json"),payload);
          await hit(c.locator('a[href="/desk/"]'));
          await hit(c.locator('a[href="/desk/records/"]'));
          await c.waitForSelector(".published form");
          await snap(c,"records");
          await c.check("[name=confirm]");
          await download(c,".published form button");
          console.log("Historical download identical. 3 of 3 closed after correction.");
        }
      }
      await c.close(); await r.close();
    }
    assert.deepEqual(errors,[]);
    assert.deepEqual(failures,[]);
  }catch(e){
    if(current && !current.isClosed())console.error(current.url(),(await current.innerText("body").catch(()=>"")).slice(0,1300));
    throw e;
  }finally{console.log({errors,failures:JSON.stringify(failures)});await browser.close()}
}
exercise().catch(e=>{console.error(e);process.exitCode=1});
