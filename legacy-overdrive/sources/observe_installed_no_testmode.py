"""Read-only loader/HAL/process evidence for the separate installed-OS trial."""
from pathlib import Path
import argparse,ctypes as C,datetime,hashlib,json,re,struct,sys
from ctypes import wintypes as W
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'work/no-testmode-installed';OUT=BASE
parser=argparse.ArgumentParser();parser.add_argument('--epoch');args=parser.parse_args()
if args.epoch:
    assert re.fullmatch(r'reboot-[1-9][0-9]?',args.epoch)
    OUT=BASE/'epochs'/args.epoch
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
from fat_image import FatImage
meta=json.loads((OUT/'boot-scan.json').read_text(encoding='utf-8-sig'))
run=json.loads((OUT/'run.json').read_text(encoding='utf-8-sig'));assert meta['pid']==run['pid']
assert len(meta['guest_ram_candidates'])==1
ram=meta['guest_ram_candidates'][0];base=int(ram['host_ram_base'],0)
loader=pefile.PE(str(ROOT/'work/no-testmode-trial/odload.exe'))
kernel=pefile.PE(str(ROOT/'work/components/boot/1/Windows/System32/ntoskrnl.exe'))
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];k.QueryFullProcessImageNameW.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,run['pid']);assert h
def read(at,n):
    assert 0<=at<=256*1024*1024-n
    data=C.create_string_buffer(n);got=C.c_size_t()
    assert k.ReadProcessMemory(h,base+at,data,n,C.byref(got)) and got.value==n
    return data.raw
loaders=[];kernels=[]
try:
    name=C.create_unicode_buffer(32768);n=W.DWORD(len(name));assert k.QueryFullProcessImageNameW(h,0,name,C.byref(n))
    assert Path(name.value).resolve()==(ROOT.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe').resolve()
    assert read(0x90000,4)==b'FACS'
    export=next(e.address for e in kernel.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'PsGetCurrentThread')
    code=kernel.get_data(export,7);assert code==bytes.fromhex('64a124010000c3')
    for row in ram.get('physical_pe_headers',[]):
        physical=int(row['physical'],0);names=row.get('pdb_names',[])
        if 'winload_prod.pdb' in names and row['image_bytes']==loader.OPTIONAL_HEADER.SizeOfImage:
            head=read(physical,4096);off=struct.unpack_from('<I',head,0x3c)[0]
            if struct.unpack_from('<I',head,off+8)[0]==loader.FILE_HEADER.TimeDateStamp:
                branch=read(physical+0x28f27,2);loaders.append({'physical':hex(physical),'branch':branch.hex(),'patched_branch_matches':branch==b'\xeb\x2e'})
        if 'ntkrnlmp.pdb' in names and row['image_bytes']==kernel.OPTIONAL_HEADER.SizeOfImage and read(physical+export,7)==code:
            kernels.append({'physical':hex(physical),'export_code_matches':True})
finally:k.CloseHandle(h)
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
pre=json.loads((BASE/'preflight.json').read_text());helper=FatImage(ROOT/'vm/no-testmode-installed/grub2-win7-paging.img')
bcd=helper.read('/Boot/BCD');(OUT/'BCD-runtime').write_bytes(bcd)
assert helper.read('/odload.exe')==(ROOT/'work/no-testmode-trial/odload.exe').read_bytes()
originals={'config':sha(ROOT/'vm/overdrive-256/86box.cfg')==pre['original_config_sha256'],
    'helper':sha(ROOT/'vm/overdrive-256/grub2-win7-paging.img')==pre['original_helper_sha256']}
assert all(originals.values())
processes=[{'pid':p['pid'],'name':p['name']} for ctx in ram.get('validated_process_lists',[]) for p in ctx['processes']]
ci_proof=json.loads((OUT/'integrity-runtime-audit.json').read_text()) if (OUT/'integrity-runtime-audit.json').exists() else {}
ci_confirmed=ci_proof.get('pid')==run['pid'] and ci_proof.get('runtime_testsigning_off_confirmed_from_live_state',False)
result={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'host_pid':run['pid'],'memory_written':False,
    'loader_candidates':loaders,'trial_loader_observed':any(x['patched_branch_matches'] for x in loaders),
    'mapped_kernel_candidates':kernels,'loaded_custom_hal_matches':ram.get('loaded_custom_hal_matches',[]),
    'processes':processes,'runtime_bcd_sha256':hashlib.sha256(bcd).hexdigest(),'original_config_and_helper_unchanged':originals,
    'installed_os_path_selected_in_trial_vm':True,'testsigning_runtime_flag_independently_confirmed':ci_confirmed,
    'testsigning_runtime_proof':'integrity-runtime-audit.json' if ci_confirmed else None,
    'desktop_observed':False,'clean_installation_validated':False}
for name,condition in [('loader-first-seen.json',result['trial_loader_observed']),('hal-first-seen.json',bool(result['loaded_custom_hal_matches'])),
    ('explorer-first-seen.json',any(p['name']=='explorer.exe' for p in processes))]:
    if condition and not (OUT/name).exists():(OUT/name).write_text(json.dumps(result,indent=2))
result['loader_seen_at_any_observation']=(OUT/'loader-first-seen.json').exists()
(OUT/'runtime.json').write_text(json.dumps(result,indent=2))
with (OUT/'observations.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(result)+'\n')
print(json.dumps(result,indent=2))
