"""Post-freeze secondary arithmetic check. Never imported into the locked replay."""
import json
from fractions import Fraction as F
from statistics import median
from datetime import date
from collections import Counter,defaultdict
tr=map(json.loads,open('with.jsonl'))
observed=Counter()
for cycle in map(json.loads,open('cycles.jsonl')):
    p=cycle['policy']
    n=len(cycle['values'])
    for point in cycle['checks']:
        a=next(tr)
        if not a['scenario']: continue
        w=point['workload']
        rows=point['rows']
        prices=dict((k,F(v)) for k,v in rows)
        batch=F(w['amount'])
        assert 0 < batch <= prices[w['day']] == F(w['recorded'])
        assert w['status'] in ('finished','recurring')
        assert w['as_of']<=point['today'] and (not w['next'] or w['next']>=point['today'])
        assert w['day'] in dict(rows[-7:])
        assert not a['delayed'] and not a['exhausted']
        recent=[prices[d] for d,v in rows[-7:]]
        mean=(sum(recent)-batch)/len(recent)
        close=sum(prices.values())+mean*(n-len(rows))
        if w['next']: close+=batch
        for d,plan in p.get('plans',{}).items():
            if d>=point['today']:
                close+=max(0,F(plan['amount'])-mean-(batch if w['next']==d else 0))
        assert close==F(a['scenario'])
        observed[w['status']]+=1
        observed['plans']+=bool(p.get('plans'))
        observed['corrections']+=a['corrected']
        observed['restart']+=cycle['quality']=='restart'
        observed['late']+=cycle['quality']=='late'
print(observed)
