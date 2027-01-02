"""Join the worker traces to latent truth, never to model inputs."""
from fractions import Fraction as F
from itertools import accumulate
from collections import Counter,defaultdict
from statistics import median
from pathlib import Path
from datetime import date
import json,sys
out=Path(sys.argv[1])
def read(name):
    return map(json.loads,(out/(name+'.jsonl')).open())
old, new = read('old'), read('with')
sets=defaultdict(Counter)
leads=defaultdict(list)
audit=(out/'audit.jsonl').open('w')
veto=(out/'veto.jsonl').open('w')
rates=(0,10,25,50,75,100)
def pct(x,y):
    return round(float(100*x/y),5) if y else None

def score(c):
    quality=c['quality']
    u=c['policy']['kind']
    scale=c['scale']
    close,cap=sum(c['values']),c['cap']
    breach=next((i for i,x in enumerate(accumulate(c['values'])) if x>cap),None)
    bad=breach is not None
    dates=[]
    groups=['all',u,'matched' if c['matched'] else 'independent','quality/'+quality,'shape/'+c['shape'],
            'over' if bad else 'within','scheduled' if c['policy'].get('plans') else 'unscheduled']
    if quality in ('finished','shared','recurring','late'):
        groups+=['truthful']
    elif quality in ('incorrect','cancelled','understated','overstated'):
        groups+=['wrong']
    else:
        groups+=['other']
    for check in c['checks']:
        b,a=next(old),next(new)
        t=(date.fromisoformat(check['today'])-date.fromisoformat(c['policy']['start'])).days
        w=check.get('workload',{})
        assert not w or w['as_of']<=check['today']
        known=sum(F(row[1]) for row in check['rows'])*scale
        valid=(breach is None or t<=breach) and known<=cap and len(check['rows'])>=3
        eligible=bool(valid and b['primary'] and b['status'] in ('threshold','watch','projected'))
        estimates={}
        if eligible:
            estimates={'primary':F(b['primary'])*scale,'pace':F(b['pace'])*scale,
                       'sheet':known*len(c['values'])/len(check['rows']),
                       'supplement':F(a['scenario'] or a['primary'])*scale}
        item=dict(group=c['group'],quality=quality,matched=c['matched'],kind=u,adopt=c['adopt'],
                  t=t,reported=len(check['rows']),close=close,cap=cap,scale=scale,breach=breach,
                  status=w.get('status'),estimate={k:str(v) for k,v in estimates.items()},
                  scenario=a['scenario'],old=b['notice'],new=a['notice'],eligible=eligible,
                  valid=valid,same=b['digest']==a['digest'],corrected=a['corrected'])
        print(json.dumps(item,separators=(',',':')),file=audit)
        dates.append((t,valid,estimates,b,a,w,item))
    first=next((row for row in dates if row[1] and row[4]['notice'] and row[4]['status'] in ('threshold','projected')),None)
    vetoable=False
    if first:
        t,_,es,b,a,w,item=first
        vetoable=bool(es and a['status']=='projected' and w.get('status')=='finished' and a['scenario']
                      and es['supplement']<=cap and not any(a[k] for k in
                       ('corrected','urgent','due','reached','exhausted','planned','delayed')))
        if vetoable:
            print(json.dumps(item),file=veto)
    # Aggregate per cycle before stratifying. Fractions remain exact until rendering.
    metrics=Counter(cycles=1,over=int(bad),within=int(not bad),checks=len(dates),
                    veto_hit=int(vetoable and bad),veto_false=int(vetoable and not bad))
    for t,valid,es,b,a,w,item in dates:
        metrics['snapshot_mismatch']+=b['digest']!=a['digest']
        metrics['notice_mismatch']+=b['notice']!=a['notice']
        metrics['corrections']+=int(a['corrected'])
        metrics['stale']+=a['status']=='stale'
        metrics['scenario_on_stale']+=bool(a['scenario'] and a['status']=='stale')
        metrics['scenario_without_evidence']+=bool(a['scenario'] and not w)
        metrics['all_notices_old']+=b['notice']
        metrics['all_notices_new']+=a['notice']
        if not es: continue
        metrics['eligible']+=1
        metrics['opportunities_'+('over' if bad else 'within')]+=1
        metrics['with_record']+=bool(w)
        metrics['issued']+=bool(a['scenario'])
        metrics['close_'+u]+=close
        for key,x in es.items():
            error=abs(x-close)
            metrics[key+'_ae_'+u]+=error
            metrics[key+'_nmae']+=error/cap
            metrics[key+'_bias']+=(x-close)/cap
            metrics[key+'_false']+=int(x>cap and not bad)
            metrics[key+'_hit']+=int(x>cap and bad)
            if a['scenario']:
                metrics[key+'_issued_nmae']+=error/cap
                metrics[key+'_issued_false']+=int(x>cap and not bad)
                metrics[key+'_issued_hit']+=int(x>cap and bad)
        metrics['better']+=abs(es['supplement']-close)<abs(es['primary']-close)
        metrics['worse']+=abs(es['supplement']-close)>abs(es['primary']-close)
    timing={}
    for key in ('primary','pace','sheet','supplement','old','new','veto'):
        alarms=[]
        for row in dates:
            t,valid,es,b,a,w,item=row
            if key in ('old','new','veto'):
                s=b if key=='old' else a
                alert=valid and s['notice'] and s['status'] in ('threshold','projected')
                if key=='veto' and row is first and vetoable:
                    alert=False
            else:
                alert=es and es[key]>cap
            if alert: alarms.append(t)
        metrics[key+'_false_cycles']+=int(not bad and bool(alarms))
        metrics[key+'_hit_cycles']+=int(bad and bool(alarms))
        metrics[key+'_miss_cycles']+=int(bad and not alarms)
        metrics[key+'_repeats']+=max(0,len(alarms)-1)
        metrics[key+'_warnings']+=len(alarms)
        if bad and alarms: timing[key]=breach-alarms[0]
    if vetoable and bad:
        metrics['veto_lost']+=int('veto' not in timing)
        metrics['veto_later']+=int('veto' in timing)
        if 'veto' in timing: timing['lost_days']=timing['new']-timing['veto']
    for g in groups:
        sets[g].update(metrics)
        for key,v in timing.items(): leads[g,key].append(v)
    # Adoption selects whole groups. Without evidence, retain the frozen primary.
    for rate in rates:
        g='adoption/'+str(rate)
        chosen='supplement' if c['adopt']<rate else 'primary'
        notice='new' if c['adopt']<rate else 'old'
        for k,v in metrics.items():
            if k.startswith(chosen+'_'): sets[g][k.replace(chosen,'selected',1)]+=v
            if k.startswith(notice+'_'): sets[g][k.replace(notice,'review',1)]+=v
            if k.startswith(('close_','eligible','over','within','cycles','opportunities_')): sets[g][k]+=v
            if c['adopt']<rate and k.startswith(('veto_','issued','with_record','better','worse')): sets[g][k]+=v
        for name,key in [('selected',chosen),('review',notice)]:
            if key in timing: leads[g,name].append(timing[key])

for c in read('cycles'): score(c)
assert next(old,None) is next(new,None) is None
audit.close()
veto.close()
output={}
for group,m in sets.items():
    row=output[group]={k:v for k,v in m.items() if type(v)==int and not k.startswith('close_')}
    for key in ('primary','pace','sheet','supplement','old','new','veto','lost_days','selected','review'):
        if key+'_warnings' in m or leads[group,key]:
            row[key+'_median_lead']=median(leads[group,key]) if leads[group,key] else None
        if key+'_nmae' not in m: continue
        row[key+'_mae_pct_budget']=pct(m[key+'_nmae'],m['eligible'])
        row[key+'_bias_pct_budget']=pct(m[key+'_bias'],m['eligible'])
        for u in ('credits','USD'):
            row[key+'_wape_'+u]=pct(m[key+'_ae_'+u],m['close_'+u])
        if key+'_issued_nmae' in m:
            row[key+'_issued_mae_pct_budget']=pct(m[key+'_issued_nmae'],m['issued'])
(out/'metrics.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
print(json.dumps(output['all']))
