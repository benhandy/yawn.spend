// Separately pinned, offline-only diagnostic. Never part of the public bundle.
(()=>{
  const run = by('run'), outcome = by('outcome'), explanation = by('explanation');
  const steps = by('stepsDone'), samples = "@examples";
  const pick = name => new File([decodeBytes(samples[name])],name);
  const expect = ok => { if (!ok) throw Error(); };
  const pause = () => new Promise(resolve=>setTimeout(resolve,40));
  const total = () => by('total').textContent;
  const idle = async (held=false)=>{
    while (timer) await pause();
    expect(by('problem').hidden!==held && !by('work').inert);
  };
  // Capture exactly the payloads passed to the download boundary. Do not write to disk.
  let exports;
  download = (text,name)=>{ exports[name] = new File([text],name); };
  if (by('work').hidden) {
    explanation.textContent = by('startup').textContent;
    return;
  }
  run.disabled = false;
  explanation.textContent = 'Use the built-in example to check billing files, recovery and a return visit. Nothing leaves this device.';
  run.onclick = async ()=>{
    run.disabled = true;
    exports = Object.create(null);
    steps.replaceChildren();
    const start = performance.now();
    let phase, background = document.hidden;
    const track = ()=>{ if (document.hidden) background = true; };
    document.addEventListener('visibilitychange',track);
    async function check(label,test) {
      phase = label;
      const item = node('li',label+' …');
      steps.append(item);
      await pause();
      await test();
      item.textContent = label+' · passed';
    }
    const load = async (files,mode='open',held=false)=>{
      importFiles(files,task=mode);
      await idle(held);
    };
    const confirm = async value=>{
      expect(pending && !by('scope').hidden && by('accepted').hidden);
      by('confirm').click();
      await idle();
      expect(!pending && total()===value);
    };
    const march = 'USD 312,000';
    try {
      outcome.textContent = 'Checking…';
      explanation.textContent = 'Keep this page open. Each step updates here.';
      await check('Cancel and restart',async()=>{
        by('example').click();
        by('stop').click();
        expect(!active && !pending && !timer);
        by('example').click();
        await idle();
        expect(total()===march && active.request.example);
        clear();
      });
      await check('Workbook and compressed bill',async()=>{
        await load([pick('current.xlsx'),pick('previous.csv.gz')]);
        await confirm(march);
        expect(by('change').textContent.includes('+64,000') && by('finding').textContent.includes('78,000'));
      });
      await check('Trace 168 charges',async()=>{
        by('cite').click();
        expect(by('proof').querySelectorAll('td').length===672);
      });
      await check('Keep the last good result',async()=>{
        const prior = active;
        await load([new File(['unreadable'],'partial.xlsx')],'open',true);
        expect(active===prior && total()===march);
        dismissProblem();
      });
      await check('Prepare brief and save',async()=>{
        by('download').click();
        expect(by('previous').open && Object.keys(exports).length===0);
        by('proceed').click();
        by('save').click();
        expect(Object.keys(exports).length===2);
        const text = await exports['spend-review-2026-03-28.txt'].text();
        expect(text.includes('312,000') && text.includes('248,000') && exports['billing-sources.yawn'].size);
        clear();
        expect(!active && !worker && !total());
      });
      await check('Reopen and confirm',async()=>{
        await load([exports['billing-sources.yawn']],'saved');
        await confirm(march);
      });
      await check('Compare the next bill and clear',async()=>{
        await load([pick('next.csv')],'compare');
        await confirm('USD 291,000');
        expect(by('change').textContent.includes('312,000'));
        clear();
        expect(!worker && !active && !pending && !total() && !by('proof').querySelector('td'));
      });
      outcome.textContent = 'All checks passed';
      explanation.textContent = 'Seven checks in '+((performance.now()-start)/1000).toFixed(1)+' seconds.'+
        (background?' The page was in the background for part of the test.':'')+' No files were written.';
    } catch {
      clear();
      outcome.textContent = 'Check stopped';
      explanation.textContent = phase+' did not finish correctly. Close other tabs and retry with the page visible.';
    } finally {
      document.removeEventListener('visibilitychange',track);
      exports = null;
      run.textContent = 'Run again';
      run.disabled = false;
      focusOn(outcome);
    }
  };
  if (location.hash==='#run') run.click();
})();
