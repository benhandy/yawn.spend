// Synthetic workbook and detached register through the normal Workspace route.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const host = "http://127.0.0.1:" + process.env.DEMO_PORT;
const files = "examples/mapping/";
const linkQuestion = ".sheetWitnesses";
const signControl = "#pickRemittance:has-text('Add remittance')";
const disclosure = "#remittanceEvidence > summary";

async function walk(browser, width) {
  const touch = width < 800;
  const context = await browser.newContext({
    viewport:{width,height:820}, hasTouch:touch, reducedMotion:"reduce",
  });
  try {
    await context.route("**/*", route => route.request().url().startsWith(host+"/") ? route.continue() : route.abort());
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const act = selector => touch ? page.tap(selector) : page.locator(selector).press("Enter");
    const wait = selector => page.waitForSelector(selector);
    const onlyHold = async () => {
      assert.equal(await page.locator("#openBatch,.mapMath:has-text('USD 70.00')").count(),0);
    };
    await page.goto(host+"/workspace");
    await page.setInputFiles("#file", files+"harbor-sheets.xlsx");
    await act("#beginMap");
    await wait("#progressiveQuestion:focus");
    await act("#interpretationOption0");
    await wait(".progressiveColumn");
    await act(".progressiveColumn");
    await wait(linkQuestion);
    const scope = await page.locator(linkQuestion).innerText();
    assert.match(scope, /Charges.*FJ-80.*Sheet 1.+B1.*USD.*Summary.*FJ-80.*Sheet 2.+B1.*USD/s);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    await act("#progressiveUnsure");
    await wait("h1:has-text('hold')");
    await onlyHold();
    await act("#teachAnswers summary");
    await act("#teachAnswers [data-amend]:has-text('Worksheets for this invoice')");
    await wait(linkQuestion);
    await act("#interpretationOption0");
    await wait(signControl);
    assert.match(await page.locator("#fileDeck").innerText(), /\(30\.00\)/);
    assert.equal(await page.locator("#teachYes").count(),0);
    await page.setInputFiles("#newRemittance", files+"harbor-allocation.csv");
    await wait("#confirmRemittance");
    assert.match(await page.locator(".remittanceCompare").innerText(), /Receipt reference.*R-11.*Applied Amount/s);
    assert.match(await page.locator(".remittanceReview").innerText(), /deduction/);
    await act("#confirmRemittance");
    await wait("#paymentProofJump");
    assert.match(await page.locator(".mapMath").innerText(), /USD 100\.00.*USD 30\.00.*USD 70\.00/s);
    await act("#paymentProofJump");
    await wait(disclosure+":focus");
    assert.match(await page.locator("#remittanceEvidence").innerText(), /Sheet 2 · B5.*\(30\.00\).*R-11/s);
    await act("#removeRemittance");
    await wait(signControl);
    await onlyHold();
    await act("#teachAnswers summary");
    assert.equal(await page.locator("#teachAnswers [data-amend]").count(),3);
    await page.setInputFiles("#newMap", files+"harbor-sheets-conflict.xlsx");
    await wait("#beginMap");
    await act("#beginMap");
    await wait("h1:has-text('hold')");
    assert.match(await page.locator("#explain").innerText(), /Sheet 1.+B1 and Sheet 2.+B1 show different invoice numbers/);
    await onlyHold();
    assert.deepEqual(errors,[]);
    console.log(`Passed sheet reconciliation at ${width}px.`);
  } finally {
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    for (const width of [1280,390,320]) await walk(browser,width);
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1;});
