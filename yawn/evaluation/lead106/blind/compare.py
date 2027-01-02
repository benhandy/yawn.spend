"""Run from the repository root with .venv/bin/python ../../outputs/lead106/blind/compare.py <commit>."""
from datetime import date,timedelta
from pathlib import Path
from hashlib import sha256
from statistics import median
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import json, subprocess, sys, re, csv

ROOT=Path(__file__).resolve().parent
BASE="54ecf4f4881e7cb18ce2094fb3f8bef3b7e2c487"
START=date(2028,2,14)
def check():
    assert sha256((ROOT/'lock.sha256').read_bytes()).hexdigest()=="5bf0c732c2697646f8fe947b916db25fdfa6c6aeb8a02b794175db783aa32c43"
    for manifest in ("lock.sha256","data.sha256","runner.sha256"):
        for line in (ROOT/manifest).read_text().splitlines():
            digest,name=line.split()
            assert digest==sha256((ROOT/name).read_bytes()).hexdigest(),name

def dump(path,data):
    path.write_text(json.dumps(data,indent=2)+'\n')

def simulate(proc,record,lead):
    places=2 if record['kind']=='USD' else 6
    scale=10**places
    def fmt(v):
        return f'{v//scale}.{v%scale:0{places}d}'
    policy=dict(scope="Synthetic",kind=record['kind'],limit=fmt(record['limit']),threshold=95,
                lead_days=lead,freshness=0,interval=1440,rate="",paused=False,synthetic=False,
                start=str(START),end=str(START+timedelta(days=29)))
    deliveries=dict(record['releases'])
    rows=[]
    events=[]
    for day in range(39):
        if len(rows)==30 and day not in deliveries:
            continue
        if day in deliveries:
            rows=[[str(START+timedelta(days=i)),fmt(v)] for i,v in enumerate(deliveries[day])]
        print(json.dumps([day,policy,rows]),file=proc.stdin,flush=True)
        event=json.loads(proc.stdout.readline())
        assert event[0]==day
        events.append(event)
    return events

def run(commit,folder,inputs):
    with TemporaryDirectory() as tmp:
        files=subprocess.check_output(['git','archive',commit,'enterprise','*.py'])
        subprocess.run(['tar','-xf','-','-C',tmp],input=files,check=True)
        with subprocess.Popen([sys.executable,'-I','-B',str(ROOT/'worker.py')],cwd=tmp,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
            try:
                for lead in (3,7):
                    with (folder/f'{commit}-{lead}.jsonl').open('x') as f:
                        for record in inputs:
                            events=simulate(proc,record,lead)
                            print(json.dumps([record['id'],events]),file=f)
                proc.stdin.close()
                assert proc.wait()==0
            except BaseException:
                proc.kill()
                raise

def row(record,expected,pair,variant):
    crossing=expected['initial' if variant=='initial' else 'final']
    entry={k:record[k] for k in ('id','family','mode','kind')}
    entry.update(crossing=crossing,initial=expected['initial'],final=expected['final'])
    for who,events in zip(('base','new'),pair):
        notices=[(day,status) for day,status,msg,corrected in events if msg and
                 not (variant=='uncorrected' and corrected)]
        warned=[d for d,s in notices if s=='projected']
        assert all(d<30 for d in warned)
        lead=crossing-warned[0] if warned and crossing is not None else None
        measures=dict(lead=lead,first=warned[0] if warned else None,projections=len(warned),
                      repeats=max(0,len(warned)-1),notices=len(notices),
                      fp_cycles=int(bool(warned) and crossing is None),
                      fp_count=len(warned) if crossing is None else 0,
                      same=int(lead==0),late=int(lead is not None and lead<0),
                      absent=int(crossing is not None and not warned),
                      **{f'ge{t}':int(lead is not None and lead>=t) for t in (1,3,7)})
        entry.update({who+'_'+k:v for k,v in measures.items()})
    a,b=entry['base_lead'],entry['new_lead']
    entry['change']=('unchanged' if a==b else 'new' if a is None else 'lost' if b is None
                     else 'earlier' if b>a else 'later')
    entry['lead_delta']=b-a if None not in (a,b) else None
    entry['regressions']=','.join([k for k in ('ge1','ge3','ge7') if entry['base_'+k]>entry['new_'+k]]+
        [k for k in ('fp_cycles','fp_count','repeats','notices') if entry['base_'+k]<entry['new_'+k]]+
        ([entry['change']] if entry['change'] in ('later','lost') else []))
    return entry

def stats(rows):
    n=sum(r['crossing'] is not None for r in rows)
    out=dict(n=len(rows),crossed=n,within=len(rows)-n)
    for key in ('ge1','ge3','ge7','same','late','absent','fp_cycles','fp_count','projections','repeats','notices'):
        pairs=[(r['base_'+key],r['new_'+key]) for r in rows]
        out[key]=dict(base=sum(a for a,b in pairs),new=sum(b for a,b in pairs),
                      increased_cycles=sum(a<b for a,b in pairs),decreased_cycles=sum(a>b for a,b in pairs))
    matched=[r for r in rows if r['lead_delta'] is not None]
    out['paired']={k:sum(r['change']==k for r in rows if r['crossing'] is not None)
                   for k in ('earlier','later','new','lost','unchanged')}
    out['matched_n']=len(matched)
    if matched:
        out['matched_medians']={k:median(r[k] for r in matched) for k in ('base_lead','new_lead','lead_delta')}
    return out

def score(folder,panel,commits):
    answers={r['id']:r for r in map(json.loads,(ROOT/'expected.jsonl').read_text().splitlines())}
    for r in panel:
        for name,values in [('final',r['truth']),('initial',next(v for d,v in r['releases'] if len(v)==30))]:
            assert answers[r['id']][name]==next((i for i in range(30) if sum(values[:i+1])>r['limit']),None)
    for lead in (3,7):
        tables=[dict(map(json.loads,(folder/f'{commit}-{lead}.jsonl').read_text().splitlines())) for commit in commits]
        assert all(set(t)==set(answers) for t in tables)
        report={}
        for variant in ('final','uncorrected','initial'):
            rows=[row(r,answers[r['id']],[t[r['id']] for t in tables],variant) for r in panel]
            report[variant]=stats(rows)
            if variant=='final':
                for feature in ('mode','family','kind'):
                    report[feature]={k:stats([r for r in rows if r[feature]==k]) for k in sorted({r[feature] for r in rows})}
            with (folder/f'{variant}-{lead}.csv').open('w') as handle:
                writer=csv.DictWriter(handle,fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        dump(folder/f'summary-{lead}.json',report)

if __name__=='__main__':
    check()
    candidate=sys.argv[1]
    assert re.fullmatch('[a-f0-9]{40}',candidate) and candidate!=BASE
    commits=(BASE,candidate)
    folder=ROOT/candidate
    folder.mkdir()
    panel=list(map(json.loads,(ROOT/'panel.jsonl').read_text().splitlines()))
    inputs=[{k:r[k] for k in ('id','kind','limit','releases')} for r in panel]
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks=[pool.submit(run,c,folder,inputs) for c in commits]
        for task in tasks:
            task.result()
    check()
    score(folder,panel,commits)
