// Start python -m public.serve first. Run node public/check.cjs [capture directory].
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require("playwright");
const out = process.argv[2];
const base = "http://localhost:8770/";
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({bypassCSP: false});
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
    page.on("request", r => { if (!r.url().startsWith(base)) errors.push(r.url()); });
    await page.addInitScript({path: require.resolve("axe-core/axe.min.js")});
    await page.addInitScript(() => {
      window.shift = 0;
      new PerformanceObserver(l => {
        for (const e of l.getEntries()) if (!e.hadRecentInput) window.shift += e.value;
      }).observe({type: "layout-shift", buffered: true});
    });
    for (const width of [1440,390,320,768,1280,1920]) {
      await page.setViewportSize({width, height:900});
      await page.emulateMedia({reducedMotion: width <= 768 ? "reduce" : "no-preference"});
      for (const route of ["", "review.html", "original.html", "guide.html", "trust.html", "pilot.html"]) {
        const res = await page.goto(base + route);
        assert(res.ok());
        await page.evaluate(() => document.fonts.ready);
        await page.waitForTimeout(120);
        const metrics = await page.evaluate(() => ({
          overflow: document.documentElement.scrollWidth - innerWidth,
          bytes: [...performance.getEntriesByType("navigation"), ...performance.getEntriesByType("resource")]
            .reduce((n,e) => n + e.transferSize, 0),
          fcp: Math.round(performance.getEntriesByName("first-contentful-paint")[0]?.startTime),
          shift: window.shift,
        }));
        console.log(width, route || "home", metrics);
        assert(metrics.overflow <= 0 && metrics.bytes < 320000 && metrics.shift < .1);
        if ([390,1440].includes(width)) {
          if (out) await page.screenshot({path: out + "/" + (route === "pilot.html" ? "enquiry" : route.split(".")[0] || "after") + width + ".png", fullPage: !!route});
          const violations = await page.evaluate(async () =>
            (await axe.run(document, {runOnly: ["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"]}))
              .violations.map(v => [v.id, v.nodes.map(n => n.target)]));
          assert.deepEqual(violations, []);
        }
        if (route === "review.html") {
          await page.locator("summary").first().press("Enter");
          assert.deepEqual(await page.locator(".peak > *").allTextContents(), ["17","50","5,200","23,200","+18,000"]);
          assert(await page.locator(".peak").isVisible());
          await page.locator(".all-days summary").press("Enter");
          assert.equal(await page.locator(".all-days tbody tr").count(),28);
          await page.locator('[href="#capacity"]').press("Enter");
          await page.getByText("750 · Fits").click();
          assert.equal(await page.inputValue("#volume"),"750");
          assert.match(await page.innerText("#growth"),/25%/);
          assert.match(await page.innerText("#balance"), /12,000 credits left/);
          await page.getByText("Try 900").click();
          assert.equal(await page.inputValue("#volume"),"900");
          assert.match(await page.innerText("#growth"),/50%/);
          assert(await page.getByText("$2,400", {exact:true}).isVisible());
          assert.match(await page.innerText("#estimate"), /29 Apr 2026/);
          await page.locator("#volume").press("Home");
          assert.match(await page.innerText("#balance"), /120,000 credits left/);
          for (let i=0;i<=20;i++) {
            if (i) await page.locator("#volume").press("ArrowRight");
            const difference = (600+30*i)*12*60 - 552000;
            assert.equal(await page.innerText("#balance"),
              Math.abs(difference).toLocaleString("en-US")+" credits "+(difference>0?"over":"left")+" at month end");
          }
          await page.locator("#capacity .inputs summary").click();
          assert.equal(await page.locator("#capacity .inputs tbody tr").count(),18);
          await page.locator("#next summary").press("Enter");
          assert.deepEqual(await page.locator("#next tbody tr").allTextContents(),
            ["South200,000177,000−23,000","Harbor45,00046,000+1,000","North67,00068,000+1,000"]);
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        }
        if (route === "original.html") {
          await page.locator("summary").first().focus();
          await page.keyboard.press("Enter");
          assert(await page.getByText(/2026-02-03 · XLSX row 3/).isVisible());
        }
      }
    }
    await page.goto(base);
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(() => document.activeElement.id), "content");
    const enterprise = await (await page.request.get(base + "aster-enterprise.txt")).text();
    assert(enterprise.includes("+64000.00") && enterprise.includes("+18000.00") && !enterprise.includes("South"));
    const brief = await (await page.request.get(base + "aster.txt")).text();
    assert(brief.includes("+89.75") && !brief.includes("South"));
    for (const path of ["build.py","home/","preview/","examples/pilot/aster.csv"])
      assert.equal((await page.request.get(base + path)).status(),404);
    const missing = await page.request.get(base + "unknown/path");
    const recovery = await missing.text();
    assert.equal(missing.status(), 404);
    assert.match(recovery, /name="robots" content="noindex"/);
    assert.match(recovery, /class="primary" href="\/review.html"/);
    assert.equal((await page.request.head(base + "unknown/path")).status(), 404);
    assert.deepEqual(errors, []);
    console.log("Public checks passed.");
  } finally { await browser.close(); }
})();
