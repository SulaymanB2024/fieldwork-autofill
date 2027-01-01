from summarize import report,BASE,readlines,load,save,hashlib
from feasibility import make
from zipfile import ZipFile, ZIP_DEFLATED
import json
report()
make()
r=load(BASE/'results.json')
tables={k:readlines(BASE/(p+'.jsonl')) for k,p in [('observations','observations/preflight'),('rechecks','observations/rechecks'),('page_comparison','page-comparison'),('scenario_readiness','scenario-readiness'),('trial_status','trial-status')]}
assert len(tables['scenario_readiness'])==len(tables['page_comparison'])==24
assert all(t['started']==False and t['elapsed_seconds']==None and t['no_repair_pass']==None for t in tables['trial_status'])
assert sum(x['planned_pairs']for x in tables['scenario_readiness'])==120
assert all(r['completion']==None and r['fill_seconds']==None for r in tables['observations'])
single=BASE.parent/'Live-benchmark.json'
save(single,dict(summary=r,**tables))
assert load(single)['summary']==r
zpath=BASE.parent/'Live-benchmark.zip'
with ZipFile(zpath,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
 for file in sorted([*BASE.glob('*.json'),*BASE.glob('*.jsonl'),*BASE.glob('*.py'),*BASE.glob('*.md'),*(BASE/'observations').glob('*')]):
  z.write(file,file.relative_to(BASE.parent))
 for name in ['autofill-corpus/products.json','autofill-corpus/trial-plan.jsonl','blueprint/benchmark/scenarios.csv','blueprint/benchmark/Protocol.md','autofill-corpus/measurement.json']:
  z.write(BASE.parent/name,name)
with ZipFile(zpath) as z:
 assert z.testzip() is None
 for name in z.namelist():assert z.read(name)==(BASE.parent/name).read_bytes()
 print(len(z.namelist()),'files checked')
