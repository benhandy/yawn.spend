// Local synthetic bills. All confirmations use the same controls as a customer.
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const file = name=>"examples/mapping/"+name;

async function check(page) {
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
  if (process.env.AXE && page.viewportSize().width===1280) {
    const failures = await page.evaluate(async () =>
      (await axe.run(document, {runOnly:{
        type:"tag", values:["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"],
      }})).violations.map(v=>[v.id,v.nodes[0].target]));
    assert.deepEqual(failures,[]);
  }
}

(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1600,1280,820,390,320]) {
      const touch = width<=820;
      const context = await browser.newContext({
        viewport:{width,height:width===320?568:840}, hasTouch:touch, reducedMotion:"reduce",
        forcedColors:width===820?"active":"none",
      });
      context.setDefaultTimeout(6000);
      const errors = [];
      await context.route("**/*",route=>{
        if (route.request().url().startsWith(host+"/")) return route.continue();
        errors.push("External request");
        return route.abort();
      });
      if (process.env.AXE && width===1280) await context.addInitScript({path:process.env.AXE});
      const p = await context.newPage();
      p.on("pageerror",e=>errors.push(e.message));
      const wait = selector=>p.waitForSelector(selector);
      const act = async (selector,next)=>{
        if (touch) await p.tap(selector);
        else await p.press(selector,"Enter");
        if (next) await wait(next);
      };
      const open = async (name,input="#file")=>{
        await p.setInputFiles(input,file(name));
        await wait("#beginMap");
        assert.doesNotMatch(await p.content(),/JB-10[34]|Juniper Bridge/);
        await act("#beginMap","#lessonSource");
      };
      const none = async selector=>assert.equal(await p.locator(selector).count(),0);
      const storage = ()=>p.evaluate(()=>JSON.stringify([localStorage,sessionStorage,history.state]));
      await p.goto(host+"/workspace");
      await wait("#choose");
      await open("bridge.csv");
      await check(p);
      if (!touch) {
        await p.keyboard.press("Tab");
        await wait("#teachYes:focus");
      }
      if (width===1280) {
        let resume;
        const gate = new Promise(resolve=>{resume=resolve;});
        await p.route("**/opportunities",async r=>{await gate;await r.abort().catch(()=>{});},{times:1});
        await act("#teachYes","#stopBatch");
        await p.keyboard.press("Escape");
        resume();
        await wait("#lessonSource");
        await none("#grid0");
      }
      await act("#teachNo","#changeMap");
      assert.match(await p.innerText("#explain"),/Juniper Bridge/);
      await none("#openBatch");
      await act("#undoMap","#lessonSource");
      await act("#teachYes","#grid0");
      await check(p);
      assert.match(await p.innerText("#teachYes"),/Service extension/);
      assert.equal(await p.locator("td[data-column]").count(),2);
      if (!touch) {
        await p.keyboard.press("Tab");
        await wait("#teachYes:focus");
      }
      if (width===1600) {
        await p.evaluate(()=>document.documentElement.style.zoom="200%");
        await check(p);
        await p.evaluate(()=>document.documentElement.style.zoom="");
      }
      await act("#teachSource summary","#teachSource[open]");
      assert.match(await p.innerText("#teachSource"),/Invoice total/);
      await check(p);
      await act("#teachSource summary");
      await act("#teachYes","#openBatch");
      await check(p);
      assert.match(await p.innerText("main"),/USD 252\.00/);
      await act("#teachAnswers summary","[data-amend='1']");
      await act("[data-amend='1']","#grid0");
      await none("#openBatch");
      await act("#teachYes","#hintMap");
      const before = await storage();
      await act("#hintMap","#hintMap:has-text('Forget')");
      assert.equal(await storage(),before);
      if (width===1280) {
        const tab = await context.newPage();
        await tab.goto(host+"/workspace");
        await tab.waitForSelector("#choose");
        await tab.setInputFiles("#file",file("bridge.csv"));
        await tab.click("#beginMap");
        await tab.click("#teachYes");
        await tab.waitForSelector("#grid0");
        assert.equal(await tab.locator("#forgetHint0").count(),0);
        await tab.close();
      }
      await open("changed.csv","#newMap");
      await act("#teachYes","#grid0");
      await wait("#teachYes small:has-text('Used before')");
      await check(p);
      await act("#forgetHint0");
      await none("#teachYes small");
      await act("#teachYes","text=Keep this on hold.");
      await none("#openBatch");
      assert.match(await p.innerText("main"),/4 × USD 15.*USD 60.*USD 40.*USD 20.*lower/);
      await open("cloud.csv","#newMap");
      await act("#teachYes","#grid0");
      await none("#forgetHint0");
      await act("#teachYes","#lessonSource");
      assert.match(await p.innerText("#teachYes"),/Credit/);
      await act("#teachNo","#changeMap");
      await none("#openBatch");
      assert.match(await p.innerText("#explain"),/Does this credit reduce/);
      assert.match(await p.innerText("#mapSource [data-ink]"),/Credit/);
      await act("#changeMap","#lessonSource");
      assert.match(await p.innerText("#teachYes"),/Credit/);
      await act("#teachYes","#openBatch");
      assert.match(await p.innerText("main"),/EUR 670\.00/);
      await act("#openBatch","#clear");
      assert.match(await p.innerText(".serviceLines"),/Language processing/);
      await check(p);
      await act("#beginMap","#openBatch");
      await act("#undoMap","#lessonSource");
      await act("#cancelBatch","#clear");
      assert.match(await p.innerText("main"),/EUR 670\.00/);
      await act("#clear","#confirmClear");
      await act("#confirmClear","#choose");
      assert.doesNotMatch(await storage(),/Juniper Bridge|JB-10|Language processing/);
      await open("july.xlsx");
      await act("#teachYes","#grid0");
      await act("#teachYes","#jumpReceipt");
      await check(p);
      await act("#jumpReceipt","#piece18:focus");
      assert.ok(await p.evaluate(()=>[...document.querySelectorAll("#mapReceipts button")].every(el=>{
        const rect = el.getBoundingClientRect();
        return rect.top>=0 && rect.bottom<=innerHeight+1;
      })),"Both receipt references should be visible after jumping");
      await act("#piece18","#retryReceipt");
      await none("#openBatch");
      await wait("#mapDispute");
      await act("#retryReceipt","#jumpReceipt");
      await act("#piece19","#openBatch");
      await wait("#mapDispute");
      assert.match(await p.innerText(".mapMath"),/USD 660\.00/);
      await act("#amount19","#piece19[data-ink]");
      await check(p);
      await act("#openBatch","#clear");
      await wait(".serviceLines:has-text('Storage')");
      await wait("text=Dispute open");
      assert.doesNotMatch(await storage(),/SF-207|R-2|Model inference/);
      assert.deepEqual(errors,[]);
      await context.close();
      console.log("Teaching review passed at "+width+"px");
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
