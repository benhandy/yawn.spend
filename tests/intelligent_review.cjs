// Real file inputs, no operator records or external services.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [390,1280]) {
      const page = await browser.newPage({viewport:{width,height:850},hasTouch:width===390,reducedMotion:"reduce"});
      const issues = [];
      page.setDefaultTimeout(9000);
      page.on("pageerror",e=>issues.push(e.message));
      await page.route("**/*",r=>r.request().url().startsWith(host+"/") ? r.continue() : r.abort());
      const act = selector=>width===390 ? page.tap(selector) : page.locator(selector).press("Enter");
      const wait = selector=>page.waitForSelector(selector);
      const main = ()=>page.innerText("main");
      async function open(file) {
        await page.goto(host+"/workspace");
        await wait("#choose");
        await page.setInputFiles("#file", "examples/review/"+file);
        await wait("#fileDeck");
      }
      await open("statement.txt");
      await wait("#openBatch");
      assert.match(await main(), /79\.50/);
      assert.doesNotMatch(await page.content(),/Q-782/);
      await act("#sourceLens summary");
      await wait(".paperTrace mark");
      assert.match(await page.innerText(".paperTrace mark"), /disputes/);
      await act('button[aria-label="Printed due · Show source"]');
      await page.waitForFunction(()=>document.querySelector(".paperTrace mark")?.textContent.includes("79,50"));
      await act("#sourceLens summary");
      await page.waitForFunction(()=>!document.body.textContent.includes("Q-782"));
      await act("#openBatch");
      await wait("#change");
      assert.match(await main(),/72\.50/);
      await open("numbers.csv");
      assert.match(await main(),/1\.200 means EUR 1\.20/);
      await act("#answer0");
      await wait("#reviseAnswer");
      assert.match(await page.innerText("h1"),/3\.40/);
      await act("#reviseAnswer");
      await act("#answer1");
      await wait("#openBatch");
      assert.match(await page.innerText("h1"),/3,400\.00/);
      await open("two.csv");
      await act("#answer0");
      await page.getByText(/Does the issuer apply/).first().waitFor();
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#answer1");
      await wait(".fileError");
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#undo0");
      await act("#answer0");
      await wait("#openBatch");
      assert.match(await page.innerText("h1"),/2,050\.00/);
      assert.match(await main(),/Dispute open/);
      await open("heading.txt");
      await act("#sourceLens summary");
      await wait(".paperTrace mark");
      assert.equal(await page.innerText(".paperTrace mark"),"Meridian Systems");
      await act("#answer0");
      await wait("#openBatch");
      const upload = page.waitForEvent("filechooser");
      await act("#replace0");
      await (await upload).setFiles({name:"other.txt",mimeType:"text/plain",
        buffer:Buffer.from("Other Company\nInvoice #AI-830\nCurrency: USD\nCompute: 900\nInvoice total: 900\nAmount due: 900")});
      await wait("#answer0");
      assert.equal(await page.locator("#openBatch").count(),0);
      assert(!await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth));
      assert.deepEqual(issues,[]);
      await page.close();
    }
    console.log("PASS · source inspection, touch, keyboard, refusal, correction and changed documents");
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
