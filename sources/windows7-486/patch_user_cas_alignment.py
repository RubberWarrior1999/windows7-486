"""Correct the captured NSI user CAS alignment failure, preserving r4 CI."""
from media_common import *
import global_ud

def main():
    assert REVISION=='r4'
    components=json.loads((R2/'components.json').read_text());parent=components['components']['ntoskrnl.exe']
    raw=Path(parent['path']).read_bytes();assert sha(raw)==parent['sha256']=='95bac40dda79f7f059dbb9ee8ef989edd01bbe87ee3c83fa6d230374acab968d'
    fault=json.loads((R2/'nsi-cas-fault-context.json').read_text());assert fault['contexts'] and fault['contexts'][0]['mod8']==4 and fault['contexts'][0]['mod4']==0
    tests=json.loads((R2/'user-cas-alignment-experiment.json').read_text());assert tests['status']=='pass' and len(tests['cases'])>=96
    o=Overlay(ensure_slots(raw,1));code,meta=global_ud.build(o.rva,parent['labels']['virtual_cycles'],user_alignment=4)
    old=bytes.fromhex(parent['global_ud']['hook_detour']);assert o.pe.get_data(0x3757a,6)==old
    o.edit(0x3757a,old,bytes.fromhex(meta['hook_detour']),'user_cas_four_byte_alignment')
    result=o.finish(code,name=b'.w7u4',writable=False);path=BIN/'nt486krn-cas4.exe';path.write_bytes(result)
    component={**parent,'path':str(path),'sha256':sha(result),'bytes':len(result),'global_ud':{**parent['global_ud'],**meta},
        'user_cas_alignment_fix':{'parent_sha256':sha(raw),'captured_operand':fault['contexts'][0]['operand'],
            'admitted_alignment':4,'eight_byte_misalignment_requires_ac_clear':True,
            'mdl_lock_map_cleanup_retained':True,'kernel_cas_dispatch_unchanged':True,'ci_policy_unchanged':True}}
    p=pefile.PE(data=result);prior=pefile.PE(data=raw)
    assert p.get_data(meta['code_rva'],len(code))==code
    ci=parent['ci_policy'];assert p.get_data(ci['site_rva'],5)==prior.get_data(ci['site_rva'],5)
    assert p.get_data(ci['trampoline_rva'],512)==prior.get_data(ci['trampoline_rva'],512)
    record('user-cas-alignment-fix-build.json',{'generated_utc':now(),'component':component,
        'root_cause_evidence':'nsi-cas-fault-context.json','shipped_rc3_preserved':True,'installed_in_guest':False})
    print(json.dumps({'built':str(path),'sha256':sha(result),'user_alignment':4,'ci_preserved':True}))

if __name__=='__main__':main()
