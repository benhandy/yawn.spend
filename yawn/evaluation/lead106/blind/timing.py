"""Secondary opt-in experiment. Run from repo root after compare.py."""
import sys, subprocess, json, tempfile
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from statistics import median
from collections import Counter
from compare import ROOT, BASE, START, check, dump
NEW='d135c65ad6c1f61989e01359d0900f93f3b1052b'
folder=ROOT/NEW
noon=datetime.combine(START,datetime.min.time(),tzinfo=timezone.utc).replace(hour=12)
DAY=timedelta(days=1)
def amount(v,kind):
    places=2 if kind=='USD' else 6
    return f'{v//10**places}.{v%10**places:0{places}d}'

def replay(kind,limit,releases,export,minute):
    from enterprise.freshness import next_read,with_export_time
    from enterprise.watch_math import evaluate
    from enterprise.watch_priority import transition
    policy=dict(scope="Synthetic",kind=kind,limit=amount(limit,kind),threshold=95,
                lead_days=3,freshness=0,interval=1440,rate="",paused=False,synthetic=False,
                start=str(START),end=str(START+29*DAY))
    if export:
        policy=with_export_time(policy|dict(export_time='06:00'),noon,{})
        assert policy["regular_read"]=="12:00"
    rows=[]
    now=due=noon
    old=dict(result={},policy={},active=False,acknowledged=False,peak=0,rows=[])
    events=[]
    clocks=[]
    delivery=iter(releases)
    forthcoming=next(delivery,None)
    reads=0
    while now<=noon+38*DAY:
        day=(now.date()-START).days
        if now!=noon:
            reads+=1
        delivered=False
        if forthcoming and now>=noon.replace(hour=6,minute=minute)+forthcoming[0]*DAY:
            assert forthcoming[0]==day
            rows=[[str(START+DAY*i),amount(v,kind)] for i,v in enumerate(forthcoming[1])]
            forthcoming=next(delivery,None)
            delivered=True
        # Assume immediate manual approval on corrected entries; no bypass in product.
        if delivered or (due and now>=due):
            result=evaluate(policy,rows,now.date())
            status=result["status"]
            assert not (0<len(rows)<min(day,30)) or (status=="stale" and not result["projected"] and not result["outlook"])
            assert len(rows)<30 or status=="closed"
            corrected=rows[:len(old["rows"])]!=old["rows"]
            message=""
            if (policy,rows,result)!=(old["policy"],old["rows"],old["result"]):
                state=transition(old,policy,result,corrected)
                message=state["notice"]
                if corrected:
                    assert message.startswith("Corrected evidence")
                old=dict(state,policy=policy,rows=rows,result=result)
            events.append([day,status,message,corrected])
            clocks.append(now)
            due=now+DAY if status!="closed" else None
        through=rows[-1][0] if rows else ""
        now=next_read(policy,now,through)
        assert now.hour in (6,12) and now.minute==0
        if due:
            assert now<=due
    assert forthcoming is None
    return events,clocks,reads

def run():
    check()
    contents=subprocess.check_output(['git','archive',NEW,'enterprise','*.py'])
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['tar','-xf','-','-C',tmp],input=contents,check=True)
        sys.path.insert(0,tmp)
        inputs=[(r['id'],r['kind'],r['limit'],r['releases']) for r in map(json.loads,(ROOT/'panel.jsonl').read_text().splitlines())]
        outputs={}
        for key,export,minute in [('noon',False,0),('early',True,0),('missed',True,1)]:
            outputs[key]={}
            for identity,kind,limit,releases in inputs:
                outputs[key][identity]=replay(kind,limit,releases,export,minute)
            print('frozen',key,flush=True)
        adjudicate(outputs)

def stamp(dt):
    return dt.strftime('%Y-%m-%dT%H:%MZ') if dt else None

def adjudicate(outputs):
    for lead in (3,7):
        assert (folder/f'{BASE}-{lead}.jsonl').read_bytes()==(folder/f'{NEW}-{lead}.jsonl').read_bytes()
    baseline=dict(map(json.loads,(folder/f'{BASE}-3.jsonl').read_text().splitlines()))
    answers={r['id']:r['final'] for r in map(json.loads,(ROOT/'expected.jsonl').read_text().splitlines())}
    records=[]
    for r in map(json.loads,(ROOT/'panel.jsonl').read_text().splitlines()):
        identity=r['id']
        truth=answers[identity]
        events=baseline[identity]
        row=dict(id=identity,family=r['family'],kind=r['kind'],mode=r['mode'],final=amount(sum(r['truth']),r['kind']),
                 budget=amount(r['limit'],r['kind']),material=10*sum(r['truth'])>=11*r['limit'],crossing_day=truth,
                 crossing_date=str(START+truth*DAY) if truth is not None else None)
        for key,name in [('noon','base'),('early','new'),('missed','missed')]:
            observed,times,reads=outputs[key][identity]
            assert observed==events,(identity,key)
            alarm=[t for (_,status,msg,_),t in zip(observed,times) if status=='projected' and msg]
            row[name+'_first']=stamp(alarm[0]) if alarm else None
            row[name+'_count']=len(alarm)
            row[name+'_reads']=reads
        assert row['base_first']==row['missed_first']
        row['notices']=sum(bool(msg) for _,_,msg,_ in events)
        row['repeats']=max(0,row['new_count']-1)
        first=next((day for day,status,msg,_ in events if status=='projected' and msg),None)
        row['lead']=truth-first if truth is not None and first is not None else None
        row['hours_gained']=None
        if first is not None:
            row['hours_gained']=(datetime.fromisoformat(row['base_first'])-datetime.fromisoformat(row['new_first'])).total_seconds()//3600
            assert row['hours_gained']==6
        eligible=[d for d,s,_,_ in events if s=='projected']
        row['opportunity']=truth is not None and any(truth-d>=3 for d in eligible)
        for label,window in [('cycle',30),('week',7)]:
            def over(d,v):
                k=min(window,len(v))
                return (len(v)==d and 3<=d<30 and sum(v)<=r['limit'] and
                        sum(v[-k:])*(30-d)>k*(r['limit']-sum(v)))
            row[label+'_day']=next((day for day,v in r['releases'] if over(day,v)),None)
        records.append(row)
    (ROOT/'cycles.json').write_text(json.dumps(records,separators=(',',':'))+'\n')
    summary=dict(base=BASE,candidate=NEW,policy_lead=3,start=str(START),crossing_day='zero-based UTC service-day index',
                 units='decimal strings, no conversion',window='38 days of source reads after noon setup, including post-close checks',
                 assumption='Local simulated 06:00 UTC publication before read, immediate approval of corrections, source before scheduled check. Missed slot uses 06:01 UTC.',
                 primary=summarize(records),material=summarize([r for r in records if r['material']]))
    for feature in ['kind','family','mode']:
        summary[feature]={k:summarize([r for r in records if r[feature]==k]) for k in sorted({r[feature] for r in records})}
    summary['secondary_policy_7']=json.loads((folder/'summary-7.json').read_text())['final']
    dump(ROOT/'aggregate.json',summary)
    print(summary['primary'])

def summarize(rows):
    n=len(rows)
    over=[r for r in rows if r['crossing_day'] is not None]
    within=[r for r in rows if r['crossing_day'] is None]
    def warning(group):
        return dict(n=len(group),first=sum(r['new_count']>0 for r in group),projections=sum(r['new_count'] for r in group),
                    gained_hours=dict(Counter(str(int(r['hours_gained'])) for r in group if r['hours_gained'] is not None)))
    result=dict(n=n,over=warning(over),within=warning(within),
                opportunity=sum(r['opportunity'] for r in rows),same=sum(r['lead']==0 for r in over),
                absent=sum(r['lead'] is None for r in over),late=sum(r['lead'] is not None and r['lead']<0 for r in over),
                **{k:sum(r[k] for r in rows) for k in ('base_reads','new_reads','missed_reads','repeats','notices')},
                **{f'ge{t}':sum(r['lead'] is not None and r['lead']>=t for r in over) for t in (1,3,7)},
                date_changes=0,repeat_changes=0,missed_slot_hours=0)
    for label in ('cycle','week'):
        field=label+'_day'
        result[label]=dict(any_over=sum(r[field] is not None for r in over),within_flagged=sum(r[field] is not None for r in within),
                           **{f'ge{t}':sum(r[field] is not None and r['crossing_day']-r[field]>=t for r in over) for t in (1,3,7)})
    return result

if __name__=='__main__':
    run()
