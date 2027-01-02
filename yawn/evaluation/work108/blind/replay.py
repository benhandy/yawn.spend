"""Export two commits into ephemeral directories and run isolated batch workers."""
import subprocess as sp,sys,json,hashlib,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

base='f657b7215be01da40ef1b64f84bcd2d81f2304b4'
here=Path(__file__).resolve().parent
repo,candidate,out=sys.argv[1:]
out=Path(out).resolve()
out.mkdir(parents=True,exist_ok=True)
raw=sp.check_output([sys.executable,here/'panel.py'])
sha=hashlib.sha256(raw).hexdigest()
assert sha==(here/'panel.sha256').read_text().split()[0]
(out/'cycles.jsonl').write_bytes(raw)
def run(mode,ref):
    commit=sp.check_output(['git','-C',repo,'rev-parse',ref+'^{commit}'],text=True).strip()
    (out/(mode+'.commit')).write_text(commit+'\n')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        with sp.Popen(['git','-C',repo,'archive',commit],stdout=sp.PIPE) as p:
            sp.run(['tar','-x','-C',tmp],stdin=p.stdout,check=True)
            assert p.wait()==0
        with (tmp/'in.txt').open('w') as feed:
            for cycle in map(json.loads,raw.splitlines()):
                for k,check in enumerate(cycle['checks']):
                    policy=cycle['policy'].copy()
                    if mode=='with' and 'workload' in check:
                        policy['workload']=check['workload']
                    print(json.dumps([k==0,policy,check['rows'],check['today']]),file=feed)
        with (tmp/'in.txt').open() as feed,(out/(mode+'.jsonl')).open('w') as output:
            sp.run([sys.executable,'-I',here/'worker.py',tmp,mode],cwd=tmp,stdin=feed,stdout=output,check=True)
with ThreadPoolExecutor(max_workers=2) as pool:
    list(pool.map(run,['old','with'],[base,candidate]))
sp.run([sys.executable,here/'score.py',out],check=True)
