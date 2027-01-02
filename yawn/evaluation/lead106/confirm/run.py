"""Independent source and watch clocks, call from repo root."""
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from tempfile import TemporaryDirectory
import json,subprocess,sys
ROOT=Path(__file__).resolve().parent
BLIND=ROOT.parent/'blind'
BASE='54ecf4f4881e7cb18ce2094fb3f8bef3b7e2c487'
OLD='d135c65ad6c1f61989e01359d0900f93f3b1052b'
NEW='59e0f2185c9db61c2d1a5c1f47347b720dd82bb3'
DAY=timedelta(days=1)
def rows(path):
    return map(json.loads,path.read_text().splitlines())
def check():
    for directory,digest in ((ROOT,'27663f62362f17a51753f414ad2e015aecf3b10593b52532e86c04b5fc5d09a4'),(BLIND,'5bf0c732c2697646f8fe947b916db25fdfa6c6aeb8a02b794175db783aa32c43')):
        assert sha256((directory/'lock.sha256').read_bytes()).hexdigest()==digest
        for manifest in (['lock.sha256'] if directory==ROOT else ['lock.sha256','data.sha256','results.sha256']):
            for line in (directory/manifest).read_text().splitlines():
                h,name=line.split()
                assert sha256((directory/name).read_bytes()).hexdigest()==h
def simulate(identity,kind,limit,releases,arm):
    from enterprise import freshness
    from enterprise.watch_math import evaluate
    from enterprise.watch_priority import transition
    prior=arm in ('fixed','missed')
    noon=datetime(2028,2,14,12,tzinfo=timezone.utc) if prior else datetime(2029,3,26,12,tzinfo=timezone.utc)
    start=noon.date()
    places=2 if kind=='USD' else 6
    def fmt(v):
        return f'{v//10**places}.{v%10**places:0{places}d}'
    terms=dict(scope='Synthetic',kind=kind,limit=fmt(limit),threshold=95,lead_days=3,freshness=0,interval=1440,
               rate='',paused=False,synthetic=False,start=str(start),end=str(start+DAY*29))
    if arm!='base':
        terms=freshness.with_export_time(terms|dict(export_time='06:00'),noon,{})
    previous=dict(active=False,rows=[],result={},policy={},peak=0,acknowledged=False)
    expected=iter(releases)
    upcoming=next(expected,None)
    source=noon
    watch=noon
    reads=ticks=accepted=confirmed=0
    evidence=[]
    events=[]
    while True:
        now=min(source,watch) if watch else source
        if now>noon+38*DAY:
            break
        day=(now.date()-start).days
        minute=60*now.hour+now.minute
        changed=False
        if source==now:
            reads+=int(day!=0)
            if upcoming and (day,minute)>=tuple(upcoming[:2]):
                assert day==upcoming[0] and len(upcoming[-1])<=min(day,30)
                evidence=[[str(start+i*DAY),fmt(v)] for i,v in enumerate(upcoming[-1])]
                changed=True
                accepted+=1
                upcoming=next(expected,None)
            source=freshness.next_read(terms,now,evidence[-1][0] if evidence else '')
            assert source>now
        if changed or watch==now:
            ticks+=int(not changed and now>noon)
            result=evaluate(terms,evidence,now.date())
            status=result['status']
            if 0<len(evidence)<min(day,30):
                assert status=='stale' and not result['outlook'] and not result['projected']
            if len(evidence)==30:
                assert status=='closed'
            corrected=evidence[:len(previous['rows'])]!=previous['rows']
            confirmed+=int(corrected)
            message=''
            if (terms,evidence,result)!=(previous['policy'],previous['rows'],previous['result']):
                state=transition(previous,terms,result,corrected)
                message=state['notice']
                if corrected:
                    assert message.startswith('Corrected evidence')
                previous=dict(state,policy=terms,rows=evidence,result=result)
            events.append([day,status,message,corrected,minute])
            watch=None if status=='closed' else freshness.next_check(terms,now) if arm not in ('old','base') else now+DAY
            assert not watch or watch>now
    assert upcoming is None
    return dict(id=identity,events=events,reads=reads,ticks=ticks,accepted=accepted,approvals=confirmed)
def worker(arm):
    sys.path.insert(0,'.')
    for line in sys.stdin:
        print(json.dumps(simulate(*json.loads(line),arm),separators=(',',':')))
def run(arm):
    commit=BASE if arm=='base' else OLD if arm=='old' else NEW
    with TemporaryDirectory() as tmp:
        archive=subprocess.check_output(['git','archive',commit,'enterprise','*.py'])
        subprocess.run(['tar','-xf','-','-C',tmp],check=True,input=archive)
        prior=arm in ('fixed','missed')
        with (ROOT/(arm+'.jsonl')).open('w') as out,subprocess.Popen([sys.executable,'-B','-I',str(ROOT/'run.py'),arm],stdin=subprocess.PIPE,stdout=out,text=True,cwd=tmp) as proc:
            for r in rows((BLIND if prior else ROOT)/'panel.jsonl'):
                data=r['releases'] if not prior else [[d,360+int(arm=='missed'),v] for d,v in r['releases']]
                print(json.dumps([r['id'],r['kind'],r['limit'],data]),file=proc.stdin)
            proc.stdin.close()
            assert proc.wait()==0
        print('frozen',arm,flush=True)
if __name__=='__main__':
    if len(sys.argv)>1:
        worker(sys.argv[1])
    else:
        check()
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(run,('base','new','fixed','missed','old')))
        check()
