"""Synthetic, precommitted one-stream-per-cycle panel. Integer cents or microcredits."""
from random import Random
from pathlib import Path
from hashlib import sha256
import json

ROOT = Path(__file__).resolve().parent
FAMILIES = ("flat", "drift", "step", "reversal", "late", "front", "volatile",
            "weekly", "sparse", "bursts", "steady_ramp", "quiet")
MODES = ("daily", "occasional", "batched", "outage", "corrected", "combined")
N=30

def releases(values, mode, rng):
    revisions=[]
    if mode in ("corrected","combined"):
        start=rng.randrange(0,10)
        revisions.append((start,start+rng.randrange(1,6),rng.randint(17,22),rng.choice([40,65,130,180])))
        start=rng.randrange(20,27)
        revisions.append((start,N,rng.randint(33,38),rng.choice([35,85,125,170])))
    days=set(range(1,N+1))
    if mode=="occasional":
        days-=set(rng.sample(sorted(days),rng.randrange(2,8)))
        days.add(31)
    if mode=="batched":
        step=rng.randint(2,4)
        days=set(range(rng.randint(1,step),N+1,step))|{N+rng.randint(1,2)}
    if mode in ("outage","combined"):
        for start in (rng.randrange(1,12),rng.randrange(17,28)):
            days-=set(range(start,start+rng.randrange(2,7)))
        days.add(32)
    prior=[]
    for day in sorted(days|{x[2] for x in revisions}):
        view=values[:day]
        for start,end,settles,factor in revisions:
            if day < settles:
                for d in range(start,min(end,len(view))):
                    view[d]=view[d]*factor//100
        if view!=prior:
            yield [day,view]
            prior=view
    assert prior==values

def cases():
    rng=Random(0xc41ba2bc01437d2bd57e4cc14)
    for family in FAMILIES:
        for k in range(72):
            kind="USD" if k%2==0 else "credits"
            unit=rng.randint(400,280000) if kind=="USD" else rng.randint(30000,500000000)
            mode=MODES[(k//2)%6]
            start=rng.randint(5,22)
            high=rng.randint(160,560)
            phase=rng.randrange(7)
            noise=rng.choice([4,8,15,25])
            slope=rng.randint(3,17)
            shock=rng.randrange(25,30)
            cutoff=rng.randint(2,10)
            values=[]
            for d in range(N):
                level={"flat":100,"drift":100+slope*d,"steady_ramp":70+slope*d,
                       "step":high if d>=start else 100,"reversal":high if start<=d<start+4 else 100,
                       "late":high*3 if d==shock else 100,"front":high if d<cutoff else 100,
                       "volatile":rng.randint(0,260),"weekly":[128,155,135,125,110,24,12][(phase+d)%7],
                       "sparse":high if rng.randrange(4)==0 else 0,
                       "bursts":high if rng.randrange(6)==0 else 70,"quiet":rng.randrange(10,33)}[family]
                delta=0 if family in ("flat","steady_ramp") else rng.randint(-noise,noise)
                values.append(unit*level*(100+delta)//10000)
            assert sum(values)>0
            # Endpoint stratification is synthetic study design only. The only exposed term is the fixed budget.
            basis=[5300,7100,8350,9100,9600,9875,9995,10000,10005,10125,10900,13700][(k//12)*2+(k%2)]
            # Rotate unit assignment so equality, tiny misses and extremes occur in both units.
            if (FAMILIES.index(family)+MODES.index(mode))%2:
                basis=[7100,5300,9100,8350,9875,9600,10000,9995,10125,10005,13700,10900][(k//12)*2+(k%2)]
            limit=unit*N if family=="quiet" else max(1,sum(values)*basis//10000)
            yield dict(id=sha256(f"{family}/{k}".encode()).hexdigest()[:16],family=family,kind=kind,
                       mode=mode,truth=values,limit=limit,releases=list(releases(values,mode,rng)))

def first(values,limit):
    remaining=limit
    for i,value in enumerate(values):
        remaining-=value
        if remaining<0:
            return i

def write(name,entries):
    (ROOT/name).write_text("".join(json.dumps(row,sort_keys=True,separators=(",",":"))+"\n" for row in entries))

if __name__=="__main__":
    panel=list(cases())
    assert len({r["id"] for r in panel})==len({tuple(r["truth"]) for r in panel})==len(panel)==864
    answers=[]
    for r in panel:
        assert all(0<len(v)<=min(day,30) and day<=38 for day,v in r["releases"])
        assert r["releases"][-1][1]==r["truth"]
        initial=next(v for d,v in r["releases"] if len(v)==30)
        answers.append(dict(id=r["id"],final=first(r["truth"],r["limit"]),initial=first(initial,r["limit"])))
    write("panel.jsonl",panel)
    write("expected.jsonl",answers)
