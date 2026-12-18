"""Prepare a byte-preserving Setup retry for the retained clean checkpoint.

This does not touch the running VM, checkpoint disk, accounts, or ISO.
"""
from media_common import *
from guest_hive import Hive
from prepare_setup_retry0 import logical_snapshot

def main():
    assert REVISION=='r4'
    source=R2/'second-phase-checkpoint-inputs/SYSTEM'
    assert digest(source)=='2ff8bce3ad9d707f1eb957311514a260b50730b409ef8821b298576bd244e5c5'
    target=R2/'hives/SYSTEM-clean-checkpoint-retry0';assert not target.exists()
    raw=bytearray(source.read_bytes());assert raw[:4]==b'regf'
    matches=[];block=4096;limit=4096+struct.unpack_from('<I',raw,0x28)[0]
    assert 4096<limit<=len(raw)
    while block<limit:
        assert raw[block:block+4]==b'hbin'
        size=struct.unpack_from('<I',raw,block+8)[0];assert size>=4096 and size%4096==0 and block+size<=limit
        at=block+32
        while at<block+size:
            cell=struct.unpack_from('<i',raw,at)[0];count=abs(cell)
            assert count>=8 and count%8==0 and at+count<=block+size
            v=at+4
            if cell<0 and raw[v:v+2]==b'vk':
                length=struct.unpack_from('<H',raw,v+2)[0];flags=struct.unpack_from('<H',raw,v+16)[0]
                name=bytes(raw[v+20:v+20+length]).decode('latin1' if flags&1 else 'utf-16le')
                if name=='setup.exe':
                    assert struct.unpack_from('<I',raw,v+4)[0]==0x80000004
                    assert struct.unpack_from('<I',raw,v+12)[0]==4
                    matches.append(v+8)
            at+=count
        assert at==block+size;block+=size
    assert len(matches)==1 and struct.unpack_from('<I',raw,matches[0])[0]==1
    struct.pack_into('<I',raw,matches[0],0);target.write_bytes(raw)
    before_raw=source.read_bytes();assert len(raw)==len(before_raw)
    changed_bytes=[i for i in range(len(raw)) if raw[i]!=before_raw[i]];assert changed_bytes==[matches[0]]
    with Hive(source) as h:bk,bv=logical_snapshot(h)
    with Hive(target) as h:
        ak,av=logical_snapshot(h)
        assert h.get('Setup\\Status\\ChildCompletion','setup.exe')==(4,bytes(4))
        assert h.get('ControlSet001\\services\\Npfs\\Aliases','lsass')[1].decode('utf-16le').split('\0').count('samr')==1
    assert bk==ak and bv.keys()==av.keys()
    assert [k for k in bv if bv[k]!=av[k]]==[('Setup\\Status\\ChildCompletion','setup.exe')]
    kernel=json.loads((R2/'user-cas-alignment-fix-build.json').read_text())['component']
    plan={'utc':now(),'source_disk':str(R2/'vm/disk-before-nsi-trace.img'),
        'target_disk':str(R2/'clean-checkpoint-test/disk.img'),'original_checkpoint_never_written':True,
        'prepared_hive_sha256':digest(target),'hive_bytes':len(raw),'changed_hive_bytes':changed_bytes,
        'keys_verified':len(bk),'values_verified':len(bv),'only_hive_change':'Setup\\Status\\ChildCompletion\\setup.exe 1->0',
        'completion3_not_forced':True,'account_or_credentials_injected':False,'original_nsi_unchanged':True,
        'writes':[{'guest_path':'/Windows/System32/config/SYSTEM','source':str(target),'sha256':digest(target),'expected_old_sha256':digest(source)},
                  {'guest_path':'/Windows/System32/nt486krn.exe','source':kernel['path'],'sha256':kernel['sha256'],
                   'expected_old_sha256':'95bac40dda79f7f059dbb9ee8ef989edd01bbe87ee3c83fa6d230374acab968d'}],
        'runtime_test_started':False,'current_vm_repair_has_priority':True}
    record('clean-checkpoint-test-plan.json',plan)
    print(json.dumps({'prepared':True,'only_changed_hive_byte':hex(matches[0]),'hive_size_unchanged':True,'accounts_unchanged':True}))

if __name__=='__main__':main()
