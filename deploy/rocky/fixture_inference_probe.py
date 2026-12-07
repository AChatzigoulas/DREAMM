"""Focused frozen O95425-2 inference/receipt regression; no upstream calculation."""
import json,os,sys,time
from pathlib import Path
P=Path('/extra/deployment/runtime-v1.1')
if sys.version_info[:2]!=(3,14):
    os.execv(str(P/'runtime/tree/science/bin/python3.14'),[str(P/'runtime/tree/science/bin/python3.14'),'-I','-S','-B',__file__,*sys.argv[1:]])
job=Path('/extra/dreamm/jobs')/sys.argv[1];deadline=time.monotonic()+30
while True:
    try:
        if job.stat().st_uid==os.geteuid():break
    except PermissionError:pass
    assert time.monotonic()<deadline;time.sleep(.1)
assert os.geteuid()!=0
config=json.loads((job/'config.json').read_bytes());sys.path.insert(0,config['application'])
from dreamm.modern_runtime import enable_imports
enable_imports(P/'runtime/tree')
from dreamm.modern_inference import infer_checkpoint
from dreamm_m1.identity import digest
from dreamm_m1.receipt_chunks import read_scientific_receipt
from dreamm_m1.local_budget import local_budget,UNLIMITED
from types import SimpleNamespace
checkpoint=job/'checkpoint';meta=(checkpoint/'checkpoint.json').read_bytes();source=json.loads(meta)['source_sha256']
runtime=json.loads((P/'runtime/runtime.json').read_bytes());assets=P/'runtime/tree'
with local_budget(UNLIMITED,UNLIMITED,UNLIMITED):
    infer_checkpoint(SimpleNamespace(checkpoint=str(checkpoint),sha256=digest(meta),
        model=str(assets/runtime['roles']['model']),reference=str(assets/runtime['roles']['reference']),
        zeroed=str(assets/runtime['roles']['zeroed']),output=str(job/'prediction')))
    assert json.loads((job/'prediction/labels.json').read_bytes())==json.loads((job/'expected-labels.json').read_bytes())
    assert (job/'prediction/membrane.csv').read_bytes()==(job/'expected-membrane.csv').read_bytes()
    raw=read_scientific_receipt(job/'prediction/scaling.json',fixture_sha256=source)
    assert digest(raw)==(job/'expected-scaling-sha256').read_text().strip()
    scaled=json.loads(raw);assert len(scaled['feature_names'])==727 and len(scaled['scaled'])==1544
report={'O95425_raw_labels':1544,'final_calls':69,'labels_calls_flags':'identical',
 'scaling_sha256':digest(raw),'scaling_bytes':len(raw),'scaling_byte_identical':True,
 'upstream_recomputed':False,'original_classifier':True}
(job/'fixture-result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
