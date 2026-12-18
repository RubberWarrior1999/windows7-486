"""Exact-build, private WinPE loader trial; no live disk/host/ISO edits.

Implements PatchPae2's 7601 validation-call branch for an isolated experiment.
This is NOT a HAL-only exception. The retained source certificate becomes
invalid when code changes; the output is not Microsoft-signed.
"""
from pathlib import Path
import hashlib,json,struct,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP,UC_X86_REG_ESP,UC_X86_REG_EBP,UC_X86_REG_EAX
OUT=ROOT/'work/no-testmode-trial'
EXPECTED='1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4'
FRAGMENT=bytes.fromhex('508d8594feffff50ffb5d4feffff8b45dcff75e8e8630500008945f885c07d2e')
def patch(data):
    if hashlib.sha256(data).hexdigest()!=EXPECTED:raise ValueError('Unsupported or already modified loader')
    pe=pefile.PE(data=data)
    assert pe.FILE_HEADER.Machine==0x14c and pe.get_data(0x28f09,len(FRAGMENT))==FRAGMENT
    assert pe.get_offset_from_rva(0x28f27)==0x28327
    assert not any(e.type and 0x28f27<=e.rva<0x28f29 for b in pe.DIRECTORY_ENTRY_BASERELOC for e in b.entries)
    out=bytearray(data);out[0x28327]=0xeb
    checksum=pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I',out,checksum,0)
    struct.pack_into('<I',out,checksum,pefile.PE(data=out).generate_checksum())
    allowed={0x28327,*range(checksum,checksum+4)}
    assert len(data)==len(out) and all(a==b or i in allowed for i,(a,b) in enumerate(zip(data,out)))
    return bytes(out)
def emulate(data,base,status,modified):
    pe=pefile.PE(data=data);image=pe.get_memory_mapped_image(ImageBase=base)
    u=Uc(UC_ARCH_X86,UC_MODE_32);u.mem_map(base,(len(image)+4095)&~4095);u.mem_write(base,image)
    u.mem_map(0x50000000,0x10000);u.reg_write(UC_X86_REG_ESP,0x50008000);u.reg_write(UC_X86_REG_EBP,0x50009000)
    u.reg_write(UC_X86_REG_EAX,status);observed=[]
    def hook(cpu,at,size,user):
        if at in (base+0x28f29,base+0x28f57):observed.append(at-base);cpu.emu_stop()
    u.hook_add(UC_HOOK_CODE,hook);u.emu_start(base+0x28f22,base+0x28f60,count=8)
    expected=0x28f57 if modified or status<0x80000000 else 0x28f29
    assert observed==[expected]
    assert struct.unpack('<I',u.mem_read(0x50008ff8,4))[0]==status
    return {'base':hex(base),'status':hex(status),'modified':modified,'next_rva':hex(expected)}
def main():
    source=OUT/'original/winload.exe';dest=OUT/'odload.exe'
    original=source.read_bytes();changed=patch(original);tests=[]
    for base in (0x400000,0x1700000,0x3600000):
        for status in (0,1,0xc0000428,0xc0000001):
            for binary,modified in ((original,False),(changed,True)):tests.append(emulate(binary,base,status,modified))
    negative=0
    for sample in (changed,original[:100]+bytes([original[100]^1])+original[101:]):
        try:patch(sample)
        except ValueError:negative+=1
    assert negative==2 and not dest.exists()
    dest.write_bytes(changed)
    report={'source_sha256':EXPECTED,'output_sha256':hashlib.sha256(changed).hexdigest(),
        'branch_file_offset':'0x28327','branch_rva':'0x28f27','before':'7d2e','after':'eb2e',
        'scope':'All failures of this boot image validation call; not restricted to the HAL',
        'source_signature_invalidated':True,'microsoft_signed_output':False,'checksum_valid':pefile.PE(data=changed).verify_checksum(),
        'isolated_execution_tests':tests,'negative_source_tests':negative,'guest_disk_modified':False,'runtime_validated':False}
    (OUT/'loader-patch.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='isolated_execution_tests'},indent=2))
if __name__=='__main__':main()
