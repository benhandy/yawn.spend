// The two Harbor fixtures use fictional services, references and amounts.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const harbor = "examples/mapping/harbor-progressive.csv";
const receipts = "examples/mapping/harbor-receipts.csv";

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1280,390,320]) {
      const touch = width < 800;
      const ctx = await browser.newContext({viewport:{width,height:840},hasTouch:touch,reducedMotion:"reduce"});
      const page = await ctx.newPage();
      const errors = [];
      page.on("pageerror",error=>errors.push(error.message));
      page.setDefaultTimeout(8000);
      await ctx.route("**/*",r=>r.request().url().startsWith(host+"/") ? r.continue() : r.abort());
      const wait = selector=>page.waitForSelector(selector);
      async function act(selector) {
        if (touch) await page.tap(selector);
        else await page.locator(selector).press("Enter");
      }
      async function open(file) {
        await page.goto(host+"/workspace");
        await page.setInputFiles("#file",file);
        await act("#beginMap");
        await wait("#progressiveQuestion:focus");
      }
      async function choose() {
        await act("#interpretationOption0");
      }
      async function revise(id) {
        await act("#teachAnswers summary");
        await act("#interpretationAnswer"+id);
        await wait("#cancelInterpretation");
      }
      const held = ()=>wait("h1:has-text('on hold')");

      await open(harbor);
      assert.match(await page.innerText("#progressiveLocation"),/Harbor Branch/);
      assert.match(await page.innerText(".progressiveGrid"),/Model inference/);
      assert.equal(await page.locator("#openBatch,#teachSource[open]").count(),0);
      if (!touch) {
        await page.keyboard.press("Tab");
        await wait("#interpretationOption0:focus");
        let release;
        const gate = new Promise(resolve=>{release=resolve;});
        await page.route("**/opportunities",async r=>{
          await gate;
          await r.continue().catch(()=>{});
        },{times:1});
        await choose();
        await wait("#stopBatch");
        await page.keyboard.press("Escape");
        release();
        await wait("#interpretationOption0:focus");
        assert.match(await page.innerText("#progressiveLocation"),/Harbor Branch/);
      }
      await choose();
      await wait(".progressiveColumn");
      await choose();
      await wait("#progressiveLocation:has-text('Upland Branch')");
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#progressiveUnsure");
      await held();
      await revise(1002);
      await act("#cancelInterpretation");
      await held();
      await revise(1002);
      await choose();
      await wait(".progressiveColumn");
      await choose();
      await wait("#openBatch");
      assert.match(await page.innerText(".mapMath"),/USD 100\.00/);
      await revise(1000);
      await act("#progressiveUnsure");
      await held();
      await act("#teachAnswers summary");
      assert.equal(await page.locator("#interpretationAnswer1001").count(),0);
      assert.match(await page.innerText("#interpretationAnswer1003"),/Upland Branch/);
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#interpretationAnswer1000");
      await wait("#cancelInterpretation");
      await choose();
      await wait(".progressiveColumn");
      await choose();
      await wait("#openBatch");
      await act(".mapMath button:has-text('Amount due')");
      assert.match(await page.innerText("#meaning"),/Checks the balance/);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      await act("#openBatch");
      await wait("#change");
      assert.match(await page.innerText("main"),/100\.00/);
      if (!touch) {
        const tab = await ctx.newPage();
        await tab.goto(host+"/workspace");
        await tab.waitForSelector("#choose");
        assert.doesNotMatch(await tab.innerText("main"),/100\.00|Harbor Branch/);
        await tab.close();
      }

      async function reachReceipts(file) {
        await open(file);
        for (let i=0;i<2;i++) {
          await choose();
          await wait(".progressiveColumn");
          await choose();
          await wait(i===0?"#progressiveLocation:has-text('Upland Branch')":"#receiptChoices");
        }
      }
      await reachReceipts(receipts);
      await act("#mapReceipts button:has-text('FJ-81')");
      await wait("#retryReceipt");
      assert.match(await page.innerText("#explain"),/another invoice/);
      await act("#retryReceipt");
      await wait("#receiptChoices");
      await act("#mapReceipts button:has-text('FJ-80')");
      await wait("#openBatch");
      assert.match(await page.innerText(".mapMath"),/USD 70\.00/);
      const bad = fs.readFileSync(receipts,"utf8").replace("Amount due,70","Amount due,71");
      await reachReceipts({name:"contradiction.csv",mimeType:"text/csv",buffer:Buffer.from(bad)});
      await act("#mapReceipts button:has-text('FJ-80')");
      await held();
      assert.match(await page.innerText("#explain"),/not add up|differs/);
      assert.equal(await page.locator("#openBatch").count(),0);
      assert.deepEqual(errors,[]);
      await ctx.close();
      console.log(`Passed progressive Workspace review at ${width}px.`);
    }
  } finally {
    await browser.close();
  }
}

run().catch(error=>{console.error(error);process.exitCode=1;});
