"""Run inside an archived source tree. Input only includes already issued evidence."""
import json,sys
from datetime import date,timedelta
sys.path.insert(0,'.')
from enterprise.watch_math import evaluate
from enterprise.watch_priority import transition
start=date(2028,2,14)
for line in sys.stdin:
    day,policy,rows=json.loads(line)
    if day==0:
        old=dict(result={},policy={},active=False,acknowledged=False,peak=0,rows=[])
    result=evaluate(policy,rows,start+timedelta(days=day))
    status=result["status"]
    if 0<len(rows)<min(day,30):
        assert status=="stale" and not result["projected"] and not result["outlook"]
    if len(rows)==30:
        assert status=="closed"
    corrected=rows[:len(old["rows"])]!=old["rows"]
    message=""
    if (policy,rows,result)!=(old["policy"],old["rows"],old["result"]):
        state=transition(old,policy,result,corrected)
        message=state["notice"]
        if corrected:
            assert message.startswith("Corrected evidence")
        old=dict(state,policy=policy,rows=rows,result=result)
    print(json.dumps([day,status,message,corrected]),flush=True)
