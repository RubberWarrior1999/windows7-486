"""Remove only the emulated CX8/TSC CPU minima; retain Win7's FPU check."""
from stage2lib import *
from test_stage2 import image_machine
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *

def main():
    report=json.loads((R2/'components.json').read_text());row=report['components']['ntoskrnl.exe']
    if row.get('admission_patch'):
        assert sha(Path(row['path']).read_bytes())==row['sha256'];print('Admission patch already verified.');return
    raw=Path(row['path']).read_bytes();assert sha(raw)==row['sha256']
    p=pefile.PE(data=raw);result=bytearray(raw)
    for site,old in [(0x3106c1,'0f89c5000000'),(0x3106c9,'0f84bd000000')]:
        assert p.get_data(site,6).hex()==old
        pos=p.get_offset_from_rva(site);result[pos:pos+6]=b'\x90'*6
    result=checksum(bytes(result));q=pefile.PE(data=result)
    assert q.get_data(0x3106cf,10)==p.get_data(0x3106cf,10)==bytes.fromhex('807dd3000f84b3000000')
    cases=0
    for base in [0x400000,0x84000000]:
        for data,patched in [(raw,False),(result,True)]:
            u=image_machine(data,base);u.reg_write(UC_X86_REG_EBP,0x30009000)
            def stop(cpu,address,size,unused):
                if address in [base+0x3106d9,base+0x31078c]:cpu.emu_stop()
            u.hook_add(UC_HOOK_CODE,stop)
            for features in range(256):
                for fpu in [0,1]:
                    u.mem_write(0x30008fd3,bytes([fpu]));u.reg_write(UC_X86_REG_EAX,features)
                    u.emu_start(base+0x3106bf,base+0x3106d9,count=100)
                    expected=fpu and (patched or features&0x82==0x82)
                    assert (u.reg_read(UC_X86_REG_EIP)==base+0x3106d9)==bool(expected)
                    cases+=1
    target=BIN/'nt486krn-admission.exe';target.write_bytes(result)
    patch={'sites':['0x3106c1','0x3106c9'],'fpu_check_retained':True,'cases':cases,
        'prior_sha256':sha(raw),'scope':'CX8 and TSC implemented in software; no fabricated feature bits; 386 and no-FPU rejection retained'}
    row.update(path=str(target),sha256=sha(result),bytes=len(result),admission_patch=patch)
    record('components.json',report)
    record('admission-tests.json',{'status':'pass','patch':patch,'sha256':sha(result),'parent_sha256':sha(raw)})
    plan=json.loads((R2/'media-plan.json').read_text())
    for image in plan['images']:
        for op in image['operations']:
            if op['image_path'].lower()=='windows/system32/nt486krn.exe':op.update(source=str(target),sha256=sha(result))
    record('media-plan.json',plan)
    print(json.dumps({'cpu_admission_cases':cases,'fpu_check_retained':True,'sha256':sha(result)}))

if __name__=='__main__':main()
