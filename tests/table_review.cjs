// All data is synthetic. The browser sends the file and source choices only.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const csv = text => ({name:"statement.csv",mimeType:"text/csv",buffer:Buffer.from(text)});
const bill = csv(`Invoice number: S-884
Currency: GBP
Activity,Units,Unit price,Usage debit
Model inference,2,£25.00,£50.00
Hosting,3,£8.00,£24.00
Invoice total,,,£74.00
Amount due,,,£74.00`);
const opaque = csv(`Invoice number,WD-81
Currency,USD
Service,Units,Standard,Revised
Inference,120,80,65
Embeddings,5,50,50
Invoice total,115
Amount due,115`);

(async()=>{
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1280,390,320]) {
      const touch = width<800;
      const page = await browser.newPage({viewport:{width,height:840},hasTouch:touch});
      page.setDefaultTimeout(6000);
      const errors = [];
      page.on("pageerror",e=>errors.push(e.message));
      await page.route("**/*", r=>r.request().url().startsWith(host+"/") ? r.continue() : r.abort());
      const wait = selector=>page.waitForSelector(selector);
      async function act(selector,next) {
        if (touch) await page.tap(selector);
        else await page.locator(selector).press("Enter");
        if (next) await wait(next);
      }
      async function open(file,input="#file") {
        await page.setInputFiles(input,file);
        await act("#beginMap","#grid0");
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      }
      await page.goto(host+"/workspace");
      await wait("#choose");
      await open(bill);
      if (!touch) {
        await page.keyboard.press("Tab");
        await wait("#column0:focus");
        assert.equal(await page.locator("td[data-column]").count(),2);
      }
      await act("#range0 summary","#useRange0");
      await page.selectOption("select[name=last]","0");
      await act("#useRange0","text=outside your selection");
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#changeMap","#column0");
      await act("#column0","#hintMap");
      assert.match(await page.innerText("main"),/GBP 74\.00/);
      const storage = ()=>page.evaluate(()=>JSON.stringify([localStorage,sessionStorage,history.state]));
      const before = await storage();
      await act("#hintMap","#hintMap:has-text('Forget')");
      assert.equal(await storage(),before);
      await open(bill,"#newMap");
      await act("#forgetHint0");
      assert.equal(await page.locator("#column0 small").count(),0);
      await act("#column0","#hintMap");
      await act("#hintMap");
      await act("#openBatch","#clear");
      assert.equal(await page.evaluate(()=>scrollY),0);
      await wait(".desk h1:focus");
      await act("#clear","#confirmClear");
      await act("#confirmClear","#choose");
      await open(bill);
      assert.equal(await page.locator("#forgetHint0").count(),0);
      await open(opaque,"#newMap");
      assert.equal(await page.locator("#openBatch, #column0, #useRange0").count(),0);
      if (touch) await page.tap("#cell0-0-1");
      else {
        await page.keyboard.press("Tab");
        await page.keyboard.press("ArrowRight");
      }
      await wait("#hint0:has-text('Units')");
      assert.match(await page.innerText("#hint0"),/Record 4 · B/);
      if (touch) await page.tap("th:nth-child(2) .askColumn");
      else await page.keyboard.press("ArrowUp");
      await wait("#hint0:has-text('Record 5 · B')");
      assert.match(await page.innerText("#hint0"),/Nothing has been added/);
      assert.equal(await page.locator("td[data-column]").count(),2);
      assert.equal(await page.locator("#openBatch").count(),0);
      await act("#mapContext summary","#mapContext[open]");
      assert.match(await page.innerText("#mapContext"),/Invoice total/);
      await act("#cancelBatch","#choose");
      const many = opaque.buffer.toString().replace("Inference,120,80,65",Array.from(
        {length:24},(_,i)=>`Service ${i},120,80,65`).join("\n"));
      await open(csv(many));
      await page.locator("#cell0-0-0").focus();
      for (const key of ["ArrowDown","ArrowUp"]) {
        for (let i=0;i<24;i++) {
          await page.keyboard.press(key);
          assert.ok(await page.evaluate(()=>{
            const el = document.activeElement;
            const r = el.getBoundingClientRect();
            return el.matches("td button") && el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
          }),"The focused source cell must stay visible");
        }
      }
      assert.deepEqual(errors,[]);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
