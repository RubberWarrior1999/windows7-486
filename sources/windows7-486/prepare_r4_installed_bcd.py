"""Prepare BCD replacements for the stopped cloned disk, never the host store."""
from prepare_r4_bcd import *

def main():
    assert REVISION=='r4'
    marker='--marker' in sys.argv
    suffix='-pristine' if '--pristine' in sys.argv else '-marker' if marker else ''
    if (R2/'trial-process.json').exists():
        assert json.loads((R2/'trial-stopped.json').read_text())['pid']==json.loads((R2/'trial-process.json').read_text())['pid']
    before=json.loads((R2/'installed-readback/readback.json').read_text())
    replacements=[]
    for part,path,label in [(0,'/Boot/BCD','installed-BCD'),(1,'/Windows/System32/config/BCD-Template','installed-BCD-Template')]:
        row=next(f for p in before['partitions'] if p['index']==part for f in p['files'] if f['guest_path']==path)
        source=R2/'installed-readback'/row['saved'];assert digest(source)==row['sha256']
        patched=patch(source,label+suffix);replacements.append({'partition':part,'guest_path':path,'expected_old_sha256':row['sha256'],**patched})
    kernel=json.loads((R2/'components.json').read_text())['components']['ntoskrnl.exe']
    old_kernel=next(f for p in before['partitions'] if p['index']==1 for f in p['files'] if f['guest_path']=='/Windows/System32/nt486krn.exe')
    assert old_kernel['sha256'] in [kernel['ci_policy']['parent_sha256'],kernel['ci_policy'].get('previous_candidate_sha256')]
    replacements.append({'partition':1,'guest_path':'/Windows/System32/nt486krn.exe','path':kernel['path'],
        'sha256':kernel['sha256'],'expected_old_sha256':old_kernel['sha256']})
    record('offline-install-plan'+suffix+'.json',{'generated_utc':now(),'disk':str(R2/'vm/disk.img'),'writes':replacements,'guest_vm_stopped':True})
    print(json.dumps({'prepared_private_files':len(replacements),'guest_only':True}))
if __name__=='__main__':main()
