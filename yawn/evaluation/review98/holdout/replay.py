from pathlib import Path
from types import SimpleNamespace
import json,hashlib,sys
from fixtures import bill,invoice
from enterprise import full_bill as fb,delivery,month_story as ms
e=json.loads(Path(__file__).with_name('expected.json').read_text())
for module in (fb,delivery,ms):
    print(module.__name__,hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest())
passed=[]
def chk(name,b,detail):
    print('PASS' if b else 'FAIL',name,detail)
    passed.append(b)
def reject(name,fn):
    try: fn()
    except ValueError as ex: chk(name,True,str(ex))
    else: chk(name,False,'accepted')
def doc(**kw): return delivery.control(invoice(**kw),'Azure')
j=fb.read(bill(1))
f=fb.read(bill())
pr=SimpleNamespace(summary=j,pk=38)
d=doc()
def story(r,inv=None):return ms.findings(r,inv,pr)['lookup']
s=story(f,d)
for k,r in [('January',j),('February',f)]:
    chk(k,r['total']==e[k]==r['ai'],r['total'])
st=f['groups'][0].get('step')
chk('step',st==e['step'] and all(v in s['driver']['text'] for v in ['2.25','1.75']) and s['driver']['value']=='February 13',s['driver']['text'])
chk('month_change',s['change']['value']==e['month_change'],s['change']['value'])
values=[d[k] for k in ['before','tax','total']]
chk('invoice',values==e['invoice'],values)
chk('diff',s['invoice']['value']==e['diff'] and e['direction'] in s['invoice']['text'],s['invoice']['text'])
chk('uncertainty','cause is unknown' in s['driver']['why'] and 'cannot separate price from volume' in s['change']['why'],s['driver']['why'])
for label,kw in [('gaps',{'days':28}),('different_meter',{'meter':'beta'})]:
    h=story(fb.read(bill(**kw)))
    chk(label,'change' not in h and 'scope' in h,h['scope']['why'] if 'scope' in h else list(h))
h=story(fb.read(bill(service='Unmapped expense')))
chk('absent','change' not in h and h['absent']['value']=='Unknown',h['absent']['why'])
reject('mixed_currency',lambda:fb.read(bill().replace(b'USD',b'EUR',1)))
reject('duplicate',lambda:fb.read(bill()+bill().splitlines()[-1]+b'\n'))
reject('incorrect_invoice_total',lambda:doc(total=61))
reject('wrong_profile',lambda:story(f,doc(profile='P-2')))
print(sum(passed),'/',len(passed))
sys.exit(not all(passed))
