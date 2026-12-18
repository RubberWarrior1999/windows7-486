"""Static audit of the exact x86 loader; emits no patched executable."""
from pathlib import Path
import datetime,hashlib,json,struct,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_32
OUT=ROOT/'work/no-testmode-research'
path=ROOT/'work/oobe-diagnosis/winload.exe'
raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
assert digest=='1a516bc932b16ae132cc8a59791abd28b3b343f94b522e2491409dc689c4c8d4'
pe=pefile.PE(data=raw);assert pe.FILE_HEADER.Machine==0x14c
symbols=json.loads((ROOT/'work/oobe-diagnosis/symbols-winload.json').read_text())
assert symbols['image_sha256']==digest
pattern=bytes.fromhex('50 8d 85 94 fe ff ff 50 ff b5 d4 fe ff ff 8b 45 dc ff 75 e8')
matches=[];start=0
while (at:=raw.find(pattern,start))>=0:matches.append(at);start=at+1
assert len(matches)==1,matches
at=matches[0];rva=pe.get_rva_from_offset(at)
section=pe.get_section_by_rva(rva);assert section.Characteristics&0x20000000
assert raw[at+20]==0xe8 and raw[at+25:at+30]==bytes.fromhex('89 45 f8 85 c0')
assert raw[at+30:at+32]==bytes.fromhex('7d 2e')
call_target=rva+25+struct.unpack_from('<i',raw,at+21)[0]
assert call_target==symbols['symbols']['ImgpValidateImageHash']['rva']
branch_rva=rva+30;success_rva=branch_rva+2+raw[at+31]
instructions=[{'rva':hex(i.address),'bytes':i.bytes.hex(),'instruction':i.mnemonic+' '+i.op_str}
    for i in Cs(CS_ARCH_X86,CS_MODE_32).disasm(raw[at:at+48],rva)]
report={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'source_sha256':digest,'machine':'I386','version':'.'.join(str(v) for v in
        [pe.VS_FIXEDFILEINFO[0].FileVersionMS>>16,pe.VS_FIXEDFILEINFO[0].FileVersionMS&65535,
         pe.VS_FIXEDFILEINFO[0].FileVersionLS>>16,pe.VS_FIXEDFILEINFO[0].FileVersionLS&65535]),
    'public_symbols_url':symbols['source_url'],'source_reference':'https://github.com/wj32/PatchPae2/blob/master/PatchPae2/main.c',
    'reference_function':'PatchLoader7601','unique_pattern_matches':len(matches),
    'pattern_file_offset':hex(at),'pattern_rva':hex(rva),'validation_call_target_rva':hex(call_target),
    'symbol_match':True,'conditional_branch_file_offset':hex(at+30),'conditional_branch_rva':hex(branch_rva),
    'current_branch_bytes':'7d2e','reference_branch_bytes':'eb2e','success_target_rva':hex(success_rva),
    'scope':'The reference bypass accepts every failure from this validation call, not just this HAL. A filename/hash-scoped exception would require additional design and tests.',
    'instructions':instructions,'modified_pe_written':False,'guest_disk_modified':False,'runtime_validated':False}
(OUT/'loader-signature-audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='instructions'},indent=2))
