"""Generate observable facts and latent closes independently of application code."""
from datetime import date, timedelta
from random import Random
import json

SEED = 10807061
MIX = ['finished']*22 + ['shared']*10 + ['recurring']*16 + ['unknown']*6 + ['absent']*7 + ['incorrect']*6 + ['cancelled']*4 + ['restart']*7 + ['understated']*4 + ['overstated']*3 + ['correction']*6 + ['late']*9
MATCH = ('finished','recurring','restart','incorrect')


def cycle(g, variant, adoption):
    r = Random(SEED + g)
    q = variant or r.choice(MIX)
    n = r.choice([21,28,29,30,31,35,42,56])
    start = date(2024,1,1) + timedelta(r.randrange(1100))
    day = lambda i: str(start + timedelta(i))
    u = r.choice(['USD','credits'])
    places = 2 if u=='USD' else 6
    scale = 10**places
    def fmt(x):
        return '%d.%0*d' % (x//scale, places, x%scale)
    avg = r.randint(10,999)*scale + r.randrange(scale)
    i = r.randint(3,n*3//5)
    j = r.randint(i+4,n-2)
    extra = avg*r.randint(12,155)//10
    part = extra*r.randint(20,80)//100
    cap = avg*n*r.choice([85,95,99,104,108,115,120,130,144,165])//100
    policy = dict(start=day(0), end=day(n-1), scope='Account A', kind=u, limit=fmt(cap),
                  rate='' if u=='USD' else r.choice(['','0.000002781','0.13']), paused=False,
                  freshness=r.choice([0,0,1]), threshold=r.choice([80,90,95,100]), lead_days=r.choice([3,5,7]))
    shape = r.choice(['flat','flat','noisy','ramp','fade','week','shift','sparse','batch'])
    k, factor = r.randrange(6,n), r.choice([35,75,135,185])
    values = []
    for d in range(n):
        mult = dict(flat=100,noisy=r.randint(45,160), ramp=75+60*d//n, fade=130-52*d//n,
                    week=36 if date.fromisoformat(day(d)).weekday()>4 else 122,
                    shift=100 if d<k else factor, sparse=r.choice([0,0,75,115,175,220]),
                    batch=320 if d%7==2 else 65)[shape]
        values.append(avg*mult//100)
    values[i] += extra
    if q in ('recurring','incorrect'):
        values[j] += extra
    elif q == 'restart':
        for d in range(j,n):
            values[d] += extra//3
    if not variant and r.randrange(11)==0:
        policy['plans'] = {day(j): dict(type='Workload',amount=fmt(extra),label='Run 9')}
        values[j] = max(values[j], extra)
    status = 'recurring' if q in ('recurring','cancelled') else 'unknown' if q=='unknown' else 'finished'
    arrival = i+1 + (r.randint(5,10) if q=='late' else r.choice([0,0,0,1,2]))
    portion = part if q in ('shared','understated') else (extra + values[i])//2 if q=='overstated' else extra
    # In shared, the untagged balance belongs to a different simultaneous batch.
    # For correction an initially overstated aggregate is revised. Keep the original reference stale.
    initial = values[i]+(extra//2 if q=='correction' else 0)
    event = dict(day=day(i),amount=fmt(portion),recorded=fmt(initial),status=status,
                 as_of=day(arrival),next=day(j) if status=='recurring' else '',
                 reference='batch-1',basis=r.choice(['owner','record']))
    cuts = sorted(set([max(3,i-1),i+1,i+3,(n+i)//2,n-3, min(n-1,arrival)]))
    gap = r.choice([None,None,None,None,i+3])
    checks = []
    for t in cuts:
        count = t - (2 if gap==t else 0)
        known = values[:count]
        if i < count and t < i+3:
            known[i] = initial
        check = dict(today=day(t),rows=[[day(d),fmt(x)] for d,x in enumerate(known)])
        if q!='absent' and t>=arrival and count>i:
            check['workload']=event
        checks.append(check)
    return dict(group=g,quality=q,matched=bool(variant),adopt=adoption,shape=shape,policy=policy,
                values=values,scale=scale,cap=cap,checks=checks)


if __name__ == '__main__':
    for first,length in [(0,3200),(3200,400)]:
        ranks = list(range(length))
        Random(SEED-first).shuffle(ranks)
        for offset,rank in enumerate(ranks):
            for variant in (MATCH if first else [None]):
                print(json.dumps(cycle(first+offset,variant,rank*100//length),separators=(',',':')))
