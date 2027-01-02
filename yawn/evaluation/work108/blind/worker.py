"""Read only the current evidence. No simulation labels, cutoffs or later facts."""
import json,sys,hashlib
from datetime import date
sys.path.insert(0,sys.argv[1])
from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
if sys.argv[2]=='with':
    from enterprise.workload import scenario

for line in sys.stdin:
    reset,policy,rows,day = json.loads(line)
    if reset:
        old=dict(policy={},result={},rows=[],active=False,peak=0,acknowledged=False,notice='')
    corrected=old['rows']!=rows[:len(old['rows'])]
    today=date.fromisoformat(day)
    result=evaluate(policy,rows,today)
    state=transition(old,policy,result,corrected)
    old=dict(state,policy=policy,result=result,rows=rows)
    exact=''
    if sys.argv[2]=='with':
        before=json.dumps([policy,rows,result])
        alt=scenario(policy,rows,result,today)
        assert before==json.dumps([policy,rows,result])
        if alt:
            exact=alt['exact']
    data=dict(status=result['status'],primary=result.get('outlook_exact',''),pace=result.get('projected_exact',''),
              notice=bool(state['active'] and state['notice']),corrected=corrected,
              urgent=bool(result.get('urgent')),due=bool(result.get('response_due')),
              reached=bool(result.get('reached')),exhausted=bool(result.get('exhausted')),
              planned=bool(policy.get('plans') or result.get('plan_risk') or result.get('plan_shortfall')),
              delayed=bool(result.get('delayed')),scenario=exact,
              digest=hashlib.sha256(json.dumps([result,state],sort_keys=True).encode()).hexdigest())
    print(json.dumps(data,separators=(',',':')))
