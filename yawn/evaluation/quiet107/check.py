"""Gate paired financial results, decision flags and timing on the locked panel."""
from collections import Counter
from pathlib import Path
import json
import sys

if not __debug__:
    raise SystemExit("Enable assertions")
out = Path(sys.argv[1])
results = Counter()

for p in map(json.loads,(out/'pairs.jsonl').open()):
    results["cycles"] += 1
    c = p['case']
    for a,b in zip(p['base'],p['candidate'],strict=True):
        assert a["at"] == b["at"]
        if a != b:
            assert a | dict(notice=b["notice"]) == b
            assert a["notice"].startswith("Risk increased")
            assert b["notice"].startswith("Outlook over budget")
            results["reworded"] += 1
    if not c['fork']:
        continue
    if c['id'].endswith('a'):
        low = p
        continue
    lc = low['case']
    assert lc['id'][:-1] == c['id'][:-1]
    assert not low['breach'] and p['breach']
    assert lc['checks']==c['checks'] and lc['error']==c['error'] and lc['policy']==c['policy']
    assert lc['amounts'][:c['fork']]==c['amounts'][:c['fork']]
    shared = sum(check[2]<=c['fork'] for check in c['checks'])
    results['opposite_pairs']+=1
    results['shared_checks']+=shared
    for mode in ('base','candidate'):
        shared_trace = p[mode][:shared]
        results[mode+'_different']+=int(low[mode][:shared]!=shared_trace)
        notices = [e for e in shared_trace if e['notice'] and e['status']=='projected']
        results[mode+'_ambiguous_first'] += int(bool(notices))
        results[mode+'_shared_projections'] += len(notices)
        results[mode+'_repeats']+=max(0,len(notices)-1)
print(dict(results))
assert results["cycles"] == 2400
assert results["opposite_pairs"] == 200 and results["shared_checks"] == 3268
assert results["base_different"] == results["candidate_different"] == 0
assert results["candidate_ambiguous_first"] == 170
(out/'prefix.json').write_text(json.dumps(dict(results),indent=2)+'\n')
