"""Honor the explicit WIN7_486_CI_OFF marker in the experimental guest kernel.

The pinned kernel otherwise keeps g_CiEnabled=1 even when CiInitialize receives
options 0, so the modified native NTDLL is rejected by mandatory image checks.
Retain default/test-signing enforcement when either enforcement bit 1/2 is set.
No status is forged; disabled validation uses the existing native allocation,
context and page-validation paths. CiInitialize still runs normally.
"""
from media_common import *

SITE=0x16a857
def main():
    assert REVISION=='r4'
    state=json.loads((R2/'components.json').read_text());previous_candidate=state['components']['ntoskrnl.exe']
    parent=json.loads((ROOT/'r3/components.json').read_text())['components']['ntoskrnl.exe']
    assert parent['sha256']=='ea95278f2c0d759c1c5d52c3161c4f7cdd05e04cf8f11cfe7cdbeab3b2cdcfd1'
    raw=Path(parent['path']).read_bytes();assert sha(raw)==parent['sha256']
    o=Overlay(ensure_slots(raw,1));public=symbols('ntoskrnl.exe');o.targets.update(v['rva'] for v in public.values())
    assert o.pe.get_data(SITE,5)==bytes.fromhex('8bc883c020')
    c=Code(o.rva);c.label('ci_policy');c.emit('9c6085c0');c.branch('0f84','restore_registers')
    c.emit('8b505485d2');c.branch('0f84','restore_registers')
    c.address('marker');c.emit('5052');c.branch('e8',0x16a873)
    c.emit('85c0');c.branch('0f84','restore_registers');c.emit('83642410f9')
    c.label('restore_registers');c.emit('61f7c306000000');c.branch('0f85','original')
    c.emit('50');c.address(public['g_CiEnabled']['rva']);c.emit('c6000058')
    c.label('original');c.emit('9d8bc883c020');c.branch('e9',SITE+5)
    c.label('marker');c.data.extend(b'WIN7_486_CI_OFF\0')
    hook(o,SITE,c.labels['ci_policy'],'explicit_guest_ci_disable')
    result=o.finish(c.finish(),name=b'.w7ci',writable=False)
    meta={'site_rva':SITE,'continuation_rva':SITE+5,'trampoline_rva':c.rva,
        'ci_enabled_rva':public['g_CiEnabled']['rva'],'before':'8bc883c020',
        'after':pefile.PE(data=result).get_data(SITE,5).hex(),'enforcement_mask':6,
        'scope':'Guest only: native option parser recognizes WIN7_486_CI_OFF and clears CiInitialize enforcement bits 1/2; g_CiEnabled cleared iff both bits are zero; default enforcement and native context allocation retained',
        'security_effect':'Explicit WIN7_486_CI_OFF disables guest kernel image-signature enforcement, including native NTDLL; it does not create Microsoft signatures',
        'parent_sha256':parent['sha256'],'explicit_marker':'WIN7_486_CI_OFF','marker_rva':c.labels['marker'],
        'previous_candidate_sha256':previous_candidate['sha256']}
    row=write_binary('nt486krn-marker.exe',result,{**parent,'ci_policy':meta,'parent_sha256':parent['sha256'],
        'path':str(BIN/'nt486krn-marker.exe'),'sha256':sha(result),'bytes':len(result)})
    state['components']['ntoskrnl.exe']=row;record('components.json',state)
    plan=json.loads((R2/'media-plan.json').read_text());paths=[]
    for image in plan['images']:
        for operation in image['operations']:
            if operation['sha256']==previous_candidate['sha256']:
                assert operation['image_path'].lower()=='windows/system32/nt486krn.exe'
                operation.update(source=row['path'],sha256=row['sha256']);paths.append([image['wim'],image['output_index'],operation['image_path']])
    assert len(paths)==4
    record('media-plan.json',plan);record('ci-policy-correction.json',{'generated_utc':now(),**meta,
        'sha256':row['sha256'],'effective_aliases':paths,'host_registry_or_bcd_modified':False})
    print(json.dumps({'kernel_sha256':row['sha256'],'site':hex(SITE),'effective_aliases':paths}),flush=True)
if __name__=='__main__':main()
