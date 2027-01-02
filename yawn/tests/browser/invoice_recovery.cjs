// Fictional invoices and receipt rows. Run against the local demo server.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const invoice = "examples/mapping/harbor-recovery.csv";
const receipts = "examples/mapping/harbor-allocation.csv";
const pending = "examples/mapping/harbor-allocation-pending.csv";
const register = fs.readFileSync(receipts,"utf8");
const csv = (name,text) => ({name, mimeType:"text/csv", buffer:Buffer.from(text)});
const otherInvoice = csv("unrelated-remittance.csv",register.replace(/^R-11,.*\r?\n?/m,""));

async function walk(browser,width) {
  const touch = width<800;
  const ctx = await browser.newContext({viewport:{width,height:840},hasTouch:touch,reducedMotion:"reduce"});
  try {
    const page = await ctx.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror",error=>errors.push(error.message));
    await ctx.route("**/*",r=>r.request().url().startsWith(host+"/") ? r.continue() : r.abort());
    const wait = selector => page.waitForSelector(selector);
    const act = selector => touch ? page.tap(selector) : page.locator(selector).press("Enter");
    const disclose = "#remittanceEvidence > summary";
    const attach = file => page.setInputFiles("#newRemittance",file);
    const hiddenBalance = async () => {
      assert.equal(await page.locator("#openBatch").count(),0);
      assert.doesNotMatch(await page.locator("main").innerText(),/75\.00|Allocation checked/);
    };
    const checkAnswers = async () => {
      await act("#teachAnswers summary");
      const answers = await page.locator("#teachAnswers [data-amend]").allTextContents();
      assert.equal(answers.length,5);
      assert.match(answers.at(-1),/Tax on this invoice/);
    };
    const confirm = async () => {
      await wait("#confirmRemittance");
      await act("#confirmRemittance");
      await wait("#openBatch");
      assert.match(await page.locator(".mapMath").innerText(),/USD 75\.00/);
    };
    const openAnalysis = async () => {
      await act("#openBatch");
      await wait("#change");
      assert.match(await page.locator("main").innerText(),/75\.00/);
    };

    const readSections = async file => {
      await page.setInputFiles("#file",file);
      await act("#beginMap");
      for (let i=0;i<2;i++) {
        await wait("#progressiveQuestion:focus");
        await act("#interpretationOption0");
        await wait(".progressiveColumn");
        await act("#interpretationOption0");
        await wait(i===0 ? "#progressiveLocation:has-text('Upland Branch')" : ".progressiveExcerpt");
      }
    };
    await page.goto(host+"/workspace");
    await readSections(invoice);
    const row = await page.locator(".progressiveReview").innerText();
    assert.match(row,/FJ-80/);
    assert.match(row,/Invoice Summary/);
    assert.match(row,/Tax on this invoice\s+5\s+Record 13/);
    await act("#progressiveUnsure");
    await wait("h1:has-text('hold')");
    await hiddenBalance();
    await act("#teachAnswers summary");
    await act("#teachAnswers [data-amend]:has-text('Tax on this invoice')");
    await wait("#progressiveQuestion:focus");
    await act("#interpretationOption0");
    await wait("#pickRemittance:has-text('Add remittance')");
    assert.match(await page.locator(".remittanceRecord").innerText(),/FJ-80.*USD.*30/s);

    await attach(otherInvoice);
    await wait("h1:has-text('payment is on hold')");
    assert.match(await page.locator("#explain").innerText(),/names this invoice/i);
    assert.equal(await page.locator("#confirmRemittance").count(),0);
    await hiddenBalance();
    await attach(receipts);
    await wait("#confirmRemittance");
    assert.match(await page.locator(".remittanceCompare").innerText(),/FJ-80.*30.*R-11/s);
    await act("#remittanceRecords summary");
    assert.match(await page.locator("#remittanceRecords").innerText(),/FJ-81.*30.*R-10/s);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    await confirm();
    await openAnalysis();

    // Removing evidence from an accepted result hides it before the response.
    let release;
    const gate = new Promise(resolve=>{release=resolve;});
    await page.route("**/opportunities",async route=>{
      await gate;
      await route.continue().catch(()=>{});
    },{times:1});
    await act(disclose);
    await act("#removeRemittance");
    await wait("#stopBatch");
    await hiddenBalance();
    await page.keyboard.press("Escape");
    release();
    await wait("#retryBatch");
    await hiddenBalance();
    await act("#retryBatch");
    await wait("#pickRemittance:has-text('Add remittance')");
    await hiddenBalance();
    await checkAnswers();

    // Replacing a matched remittance with a pending one invalidates the match.
    await attach(receipts);
    await confirm();
    await openAnalysis();
    await act("#beginMap");
    await wait(".mapMath");
    await act(disclose);
    await attach(pending);
    await wait("h1:has-text('payment is on hold')");
    assert.match(await page.locator("#explain").innerText(),/pending/i);
    await hiddenBalance();
    await checkAnswers();
    await page.evaluate(()=>history.back());
    await wait("#choose");
    assert.equal(await page.locator("#resume").count(),0);
    await hiddenBalance();

    if (!touch) {
      // A printed receipt ID keeps the opt-in evidence path distinct from the
      // existing manual answer. A gross amount retains its exact heading.
      const referenced = fs.readFileSync(invoice,"utf8").replace("Payment applied,30","Receipt ID,R-99\nPayment applied,30");
      await readSections(csv("referenced-invoice.csv",referenced));
      await act("#interpretationOption0");
      await wait("#teachYes");
      await wait("#pickRemittance:has-text('Add remittance')");
      await attach(receipts);
      await wait("h1:has-text('payment is on hold')");
      assert.match(await page.locator("#explain").innerText(),/receipt reference differs/i);
      await hiddenBalance();
      const matching = register.replace("R-11","R-99");
      await attach(csv("gross-remittance.csv",matching.replace("Applied Amount","Payment Amount")));
      await wait("#explain:has-text('receipt amount')");
      await act("#remittanceRecords summary");
      assert.match(await page.locator("#remittanceRecords dl").first().innerText(),/Payment Amount/);
      await hiddenBalance();
      await attach(csv("allocated-remittance.csv",matching));
      await confirm();
      await act(disclose);
      await act("#removeRemittance");
      await wait("#pickRemittance:has-text('Add remittance')");
      assert.equal(await page.locator("#teachYes").count(),0);
      await hiddenBalance();
    }
    assert.deepEqual(errors,[]);
    console.log(`Passed invoice recovery at ${width}px.`);
  } finally {
    await ctx.close();
  }
}

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1280,390,320]) await walk(browser,width);
  } finally {
    await browser.close();
  }
}

run().catch(error=>{console.error(error);process.exitCode=1;});
