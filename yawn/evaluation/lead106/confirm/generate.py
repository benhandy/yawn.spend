"""Previously unseen release timing histories, with paired cumulative prefixes."""
import json
from pathlib import Path
from random import Random
from hashlib import sha256
from itertools import accumulate
ROOT=Path(__file__).resolve().parent
R=Random(0xcfe771a326a414aa98cf69)
def panel():
    for k in range(360):
        kind=['credits','USD'][k%2]
        unit=R.randint(700000,900000000) if kind=='credits' else R.randint(90,320000)
        family=['stable','launch','intermittent','spike','growth','weekly'][(k//2)%6]
        change=R.randint(5,23)
        days=[]
        for d in range(30):
            level=dict(stable=100,launch=40 if d<change else 170,intermittent=0 if R.randrange(4) else 400,
                       spike=920 if d in (change,change+1) else 100,growth=40+d*6,
                       weekly=[120,120,150,145,85,30,25][(k+d)%7])[family]
            days.append(unit*level*R.randint(87,114)//10000)
        assert sum(days)
        limit=max(1,sum(days)*R.choice([4200,6500,8050,9200,9860,9999,10000,10001,10250,12400,15500])//10000)
        mode=['normal','gaps','revised','both','closing_gap'][(k//12)%5]
        timing=['alternate','erratic','edge','weekdays','alternate_late','fragmented'][k//60]
        dates=set(range(1,31))
        if mode in ('gaps','both','closing_gap'):
            for start in (R.randint(2,9),R.randint(13,22)):
                dates-=set(range(start,start+R.randint(2,5)))
        if mode=='closing_gap':
            dates-=set(range(28,31))
            dates.add(R.randint(31,34))
        corrections=[]
        if mode in ('revised','both','closing_gap'):
            corrections=[(0,7,R.randint(10,18),R.choice([38,72,175,260])),
                         (19,30,R.randint(35,38),R.choice([35,66,170,240]))]
            dates.update(item[2] for item in corrections)
        releases=[]
        for d in sorted(dates):
            pre=R.randint(5,360)
            post=R.randint(361,720)
            minute=dict(alternate=pre if d%2 else post,alternate_late=post if d%2 else pre,
                        erratic=R.choice([pre,post]),edge=R.choice([359,360,361,720]),
                        weekdays=pre if d%7<4 else post,
                        fragmented=R.choice([pre,post,360,361,720]))[timing]
            view=days[:d]
            for a,b,settled,factor in corrections:
                if d<settled:
                    for i in range(a,min(b,len(view))):
                        view[i]=view[i]*factor//100
            releases.append([d,minute,view])
        assert releases[-1][-1]==days and len(set(d for d,_,_ in releases))==len(releases)
        assert any(m<=360 for d,m,_ in releases) and any(m>360 for d,m,_ in releases)
        yield dict(id=sha256(f'{kind}-{k}'.encode()).hexdigest()[:16],kind=kind,limit=limit,family=family,
                   mode=mode,timing=timing,releases=releases,truth=days)
if __name__=='__main__':
    rows=list(panel())
    assert len({tuple(r['truth']) for r in rows})==len(rows)==360
    def write(name,items):
        (ROOT/name).write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in items))
    write('panel.jsonl',rows)
    write('expected.jsonl',[dict(id=r['id'],crossed=next((i for i,x in enumerate(accumulate(r['truth'])) if x>r['limit']),None),
                                 material=sum(r['truth'])*10>=r['limit']*11) for r in rows])
