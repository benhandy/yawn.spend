// Browser-level contract. The workbook contains no real account or customer data.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const file = name => "examples/mapping/" + name;
(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1280,820,390,320]) {
      const touch = width<=820;
      const context = await browser.newContext({viewport:{width,height:840},hasTouch:touch,reducedMotion:"reduce"});
      const page = await context.newPage();
      const errors = [];
      page.on("pageerror",e=>errors.push(e.message));
      page.setDefaultTimeout(8000);
      await page.route("**/*", r=>r.request().url().startsWith(host+"/") ? r.continue() : r.abort());
      const wait = selector=>page.waitForSelector(selector);
      async function act(selector, next) {
        if (touch) await page.tap(selector);
        else await page.locator(selector).press("Enter");
        if (next) await wait(next);
      }
      const main = ()=>page.innerText("main");
      async function open(name) {
        await page.goto(host+"/workspace");
        await wait("#choose");
        await page.setInputFiles("#file",file(name));
        await wait("#beginMap");
        assert.doesNotMatch(await page.content(),/AI-440/);
        await act("#beginMap","#mapSource");
      }
      await open("april.xlsx");
      assert.match(await main(),/Dispute reported/);
      await act("#piece11","[aria-pressed=true]");
      await act("#piece11","text=outside your selection");
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#undoMap","#whole");
      await act("#piece10","text=Which receipt applies?");
      if (!touch) {
        await page.keyboard.press("Tab");
        await wait("#jumpReceipt:focus");
        await page.keyboard.press("Enter");
        await wait("#piece15:focus");
      }
      await act("#piece15","#retryReceipt");
      assert.match(await main(),/another invoice/);
      await act("#retryReceipt","text=Which receipt applies?");
      await act("#piece16","#openBatch");
      assert.match(await main(),/819\.00/);
      assert.match(await main(),/660\.00/);
      await act("#amount16","#piece16[data-ink]");
      await act("#piece15","#meaning:has-text('Excluded')");
      await act(".mapDeck details:first-of-type summary","details[open]");
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
      await act("#openBatch","#change");
      assert.match(await main(),/Inference/);
      assert.match(await main(),/720\.00/);
      assert.doesNotMatch(await page.content(),/AI-440/);
      await act("#beginMap","#openBatch");
      await act("#changeMap","#whole");
      await page.setInputFiles("#newMap",file("extra.xlsx"));
      await wait("#beginMap");
      await act("#beginMap","#progressiveQuestion");
      for (let i=0; i<2; i++) {
        await act("#interpretationOption0","text=Which column shows the full line charge?");
        await act("#interpretationOption0",i===0 ? "text=What does this section contain?" :
          "text=Does this balance come from earlier bills?");
      }
      await act("#interpretationOption0","text=This bill is on hold.");
      assert.match(await main(),/This bill is on hold/);
      assert.doesNotMatch(await main(),/Open analysis/);
      await act("#cancelBatch","#change");
      assert.match(await main(),/660\.00/);
      const term="AI-440";
      assert.ok(!page.url().includes(term));
      assert.ok(!await page.evaluate(id=>JSON.stringify([localStorage,sessionStorage,history.state]).includes(id),term));
      if (!touch) {
        const tab = await page.context().newPage();
        await tab.goto(host+"/workspace");
        await tab.waitForSelector("#choose");
        assert.doesNotMatch(await tab.innerText("main"),/660\.00|AI-440/);
        await tab.close();
        await page.reload();
        await wait("#choose");
        assert.doesNotMatch(await main(),/660\.00|AI-440/);
      }
      await open("scale.csv");
      await act("#scale0","#whole");
      await act("#whole","#openBatch");
      assert.match(await main(),/KWD 3\.400/);
      await act("#changeDecimal","#scale1");
      await act("#scale1","#whole");
      await act("#whole","#openBatch");
      assert.match(await main(),/KWD 3,400\.000/);
      await act("#cancelBatch","#choose");
      await open("may.csv");
      if (!touch) {
        let resume;
        const gate = new Promise(resolve=>{resume=resolve;});
        await page.route("**/opportunities",async r=>{await gate; await r.abort().catch(()=>{});},{times:1});
        await act("#whole","#stopBatch");
        await page.keyboard.press("Escape");
        resume();
        await wait("#whole");
        assert.equal(await page.locator("#openBatch").count(),0);
      }
      await act("#piece3","[aria-pressed=true]");
      await act("#piece4","#openBatch");
      assert.match(await main(),/420\.00/);
      await open("rates.csv");
      await act("#whole","#openBatch");
      assert.match(await main(),/quantity × unit price/);
      assert.match(await main(),/GBP 74.00/);
      await act("#piece3","#meaning:has-text('Units are never added')");
      await act("#piece4","#meaning:has-text('extended line cost')");
      await open("rate-error.csv");
      await act("#whole","text=Keep this on hold.");
      assert.equal(await page.locator("#openBatch").count(),0);
      assert.deepEqual(errors,[]);
      await context.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
