from run import ROOT,BLIND,BASE,NEW,OLD,rows,check,Counter,json
def stamp(t):
    return None if t is None else f'D{t//1440:02d}T{t//60%24:02d}:{t%60:02d}Z'
def measure(row,answer):
    events=row['events']
    notices=[e for e in events if e[2]]
    projections=[d*1440+minute for d,s,_,_,minute in notices if s=='projected']
    first=projections[0] if projections else None
    crossed=answer['crossed']
    lead=crossed-first//1440 if first is not None and crossed is not None else None
    return dict(first=stamp(first),minutes=first,lead=lead,notices=len(notices),status=Counter(e[1] for e in notices),
                projections=len(projections),repeats=max(0,len(projections)-1),
                fp_cycles=int(crossed is None and bool(projections)),fp_count=len(projections) if crossed is None else 0,
                absent=int(crossed is not None and not projections),same=int(lead==0),late=int(lead is not None and lead<0),
                **{f'ge{t}':int(lead is not None and lead>=t) for t in (1,3,7)},
                **{k:row[k] for k in ('reads','ticks','accepted','approvals')})
def summary(data):
    report=dict(n=len(data),crossed=sum(r['crossed'] is not None for r in data),material=sum(r['material'] for r in data))
    for arm in ('base','new','old'):
        report[arm]={k:sum(r[arm][k] for r in data) for k in ('notices','projections','repeats','fp_cycles','fp_count','ge1','ge3','ge7','absent','same','late','reads','ticks','accepted','approvals')}
        report[arm]['status']=dict(sum((r[arm]['status'] for r in data),Counter()))
        if arm=='base':
            continue
        report[arm]['vs_base']={k:sum(r[arm][k] for r in data) for k in ('notice_changed','projection_dates_changed','increased_repeats','more_stale','earlier','later','new_first','lost_first','same_first','lost_ge3','gain_ge3')}
        for label,over in (('over',True),('within',False)):
            delta=Counter(r[arm]['gain_minutes'] for r in data if (r['crossed'] is not None)==over and r[arm]['gain_minutes'] is not None)
            report[arm][label+'_minutes_gained']=dict(delta)
    return report
def score():
    check()
    frozen=dict(rows(BLIND/OLD/(BASE+'-3.jsonl')))
    original={r['id']:r for r in json.loads((BLIND/'cycles.json').read_text())}
    prior={}
    for arm in ('fixed','missed'):
        count=reads=alarms=ticks=0
        for r in rows(ROOT/(arm+'.jsonl')):
            count+=1
            reads+=r['reads']
            ticks+=r['ticks']
            baseline=frozen[r['id']]
            original_row=original[r['id']]
            assert [e[:-1] for e in r['events'] if e[2]]==[e for e in baseline if e[2]]
            assert r['reads']==original_row['new_reads' if arm=='fixed' else 'missed_reads']
            assert all(e[4]==720 for e in r['events'] if e[1]=='stale' and e[2])
            seen=[e for e in r['events'] if e[1]=='projected' and e[2]]
            assert all(e[4]==(360 if arm=='fixed' else 720) for e in seen)
            assert len(seen)==original_row['base_count']
            alarms+=len(seen)
        assert count==len(frozen)==864
        prior[arm]=dict(n=count,reads=reads,ticks=ticks,projections=alarms,changed_notices=0,changed_dates=0)
    arms={k:{r['id']:r for r in rows(ROOT/(k+'.jsonl'))} for k in ('base','new','old')}
    answers={a['id']:a for a in rows(ROOT/'expected.jsonl')}
    data=[]
    for p in rows(ROOT/'panel.jsonl'):
        identity=p['id']
        answer=answers[identity]
        assert answer['crossed']==next((i for i in range(30) if sum(p['truth'][:i+1])>p['limit']),None)
        entry={k:p[k] for k in ('id','kind','mode','family','timing')}|answer
        for arm,table in arms.items():
            run=table[identity]
            report=measure(run,answer)
            entry[arm]=report
            notices=[e[:4] for e in run['events'] if e[2]]
            dates=[e[0] for e in notices if e[1]=='projected']
            if arm=='base':
                base=report
                base_notices=notices
                base_dates=dates
                continue
            a,b=base['minutes'],report['minutes']
            gain=a-b if a is not None and b is not None else None
            report.update(gain_minutes=gain,notice_changed=notices!=base_notices,projection_dates_changed=dates!=base_dates,
                          increased_repeats=report['repeats']>base['repeats'],more_stale=report['status']['stale']>base['status']['stale'],
                          earlier=gain is not None and gain>0,later=gain is not None and gain<0,
                          new_first=a is None and b is not None,lost_first=a is not None and b is None,same_first=gain==0,
                          lost_ge3=base['ge3']>report['ge3'],gain_ge3=base['ge3']<report['ge3'])
        data.append(entry)
    assert len(data)==360
    out=dict(candidate=NEW,base=BASE,pre_fix=OLD,prior=prior,all=summary(data))
    for key in ('kind','timing','mode','material'):
        out[key]={v:summary([r for r in data if r[key]==v]) for v in sorted(set(r[key] for r in data))}
    (ROOT/'aggregate.json').write_text(json.dumps(out,indent=2)+'\n')
    (ROOT/'cycles.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print(json.dumps(out['all'],indent=2))
if __name__=='__main__':
    score()
