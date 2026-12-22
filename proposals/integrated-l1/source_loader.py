"""Read the pinned source revision from Git, or a local verified working copy."""
from pathlib import Path
import json,subprocess,hashlib
BASE='2ae246a5e2a0c492a8d0f1e9dd9ea7d123adfd03'
FILES={
 'framework_current_principles.json':('principles.json','b1bad73b4aa6eefdb30007fafa1f2f81cfb08fd1'),
 'framework_current_l1.schema.json':('l1.schema.json','d63a5ee98dfe4228019c2d225856b77901108043'),
 'framework_current_modules_project.json':('modules/project.json','f57d6289143f8599cce28524e5732f723902bc98'),
 'framework_current_modules_feedback.json':('modules/feedback.json','673f4c249d51ce57cbb5ccde53d0a1654a63b968'),
 'framework_current_modules_plan.json':('modules/plan.json','1dd093d571fd1d1c58bb5651326599348c42d7b1'),
 'framework_current_modules_outcome.json':('modules/outcome.json','2849bf4bcb04e66ebfec16fa97c21098b660e216'),
}
def read(name):
    path,sha=FILES[name]
    local=Path(__file__).parent/'source'/name
    data=local.read_bytes() if local.exists() else subprocess.check_output(['git','show',BASE+':framework/current/'+path])
    actual=hashlib.sha1(b'blob '+str(len(data)).encode()+bytes([0])+data).hexdigest()
    if actual!=sha:raise ValueError('source revision mismatch: '+name)
    return json.loads(data)
def modules():return [read(n) for n in sorted(FILES) if 'modules_' in n]
