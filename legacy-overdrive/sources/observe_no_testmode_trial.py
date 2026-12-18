"""Read-only observer for the isolated VM and its explicitly marked helper."""
from pathlib import Path
import argparse,ctypes as C,datetime,hashlib,json,struct,sys
from ctypes import wintypes as W
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile
from fat_image import FatImage
OUT=ROOT/'work/no-testmode-trial';VM=ROOT/'vm/no-testmode-winpe'
parser=argparse.ArgumentParser();parser.add_argument('pid',type=int);parser.add_argument('metadata',type=Path);args=parser.parse_args()
meta=json.loads(args.metadata.read_text(encoding='utf-8-sig'))
run=json.loads((OUT/'run.json').read_text(encoding='utf-8-sig'))
assert args.pid==meta['pid']==run['pid'] and len(meta['guest_ram_candidates'])==1
ram=meta['guest_ram_candidates'][0];base=int(ram['host_ram_base'],0)
pe=pefile.PE(str(OUT/'odload.exe'))
kernel_pe=pefile.PE(str(ROOT/'work/components/boot/1/Windows/System32/ntoskrnl.exe'))
thread_export=next(e.address for e in kernel_pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'PsGetCurrentThread')
thread_code=kernel_pe.get_data(thread_export,7)
assert thread_code==bytes.fromhex('64a124010000c3')
k=C.WinDLL('kernel32',use_last_error=True)
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)];k.ReadProcessMemory.restype=W.BOOL
k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)];k.QueryFullProcessImageNameW.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,args.pid)
if not h:raise C.WinError(C.get_last_error())
def read(at,count):
    assert 0<=at<=256*1024*1024-count
    b=C.create_string_buffer(count);n=C.c_size_t()
    assert k.ReadProcessMemory(h,base+at,b,count,C.byref(n)) and n.value==count
    return b.raw
try:
    path=C.create_unicode_buffer(4096);n=W.DWORD(len(path));assert k.QueryFullProcessImageNameW(h,0,path,C.byref(n))
    assert Path(path.value).resolve()==(ROOT.parent/'vista-overdrive-acpi/emulator-86box60-idefix/86Box.exe').resolve()
    assert read(0x90000,4)==b'FACS'
    loaded=[];mapped_kernel=[]
    for row in ram.get('physical_pe_headers',[]):
        if 'winload_prod.pdb' not in row.get('pdb_names',[]) or row['image_bytes']!=pe.OPTIONAL_HEADER.SizeOfImage:continue
        physical=int(row['physical'],0);head=read(physical,4096);off=struct.unpack_from('<I',head,0x3c)[0]
        if struct.unpack_from('<I',head,off+8)[0]!=pe.FILE_HEADER.TimeDateStamp:continue
        branch=read(physical+0x28f27,2)
        loaded.append({'physical':hex(physical),'validation_branch':branch.hex(),'matches_trial':branch==b'\xeb\x2e'})
    for row in ram.get('physical_pe_headers',[]):
        if 'ntkrnlmp.pdb' not in row.get('pdb_names',[]) or row['image_bytes']!=kernel_pe.OPTIONAL_HEADER.SizeOfImage:continue
        physical=int(row['physical'],0);head=read(physical,4096);off=struct.unpack_from('<I',head,0x3c)[0]
        if struct.unpack_from('<I',head,off+8)[0]!=kernel_pe.FILE_HEADER.TimeDateStamp:continue
        if read(physical+thread_export,7)==thread_code:mapped_kernel.append({'physical':hex(physical),'export_code_matches':True})
finally:k.CloseHandle(h)
helper=FatImage(VM/'grub2-win7-paging.img')
try:log=helper.read('/ODPROBE.LOG').decode('ascii')
except StopIteration:log=''
before=json.loads((OUT/'originals-before-trial.json').read_text())
original=ROOT/'vm/overdrive-256'
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
disk=original/'disk.img'
with disk.open('rb') as f:
    first=f.read(1024*1024);f.seek(-1024*1024,2);last=f.read(1024*1024)
originals={'config':sha(original/'86box.cfg')==before['config_sha256'],
    'helper':sha(original/'grub2-win7-paging.img')==before['installed_helper_sha256'],
    'os_disk_size':disk.stat().st_size==before['os_disk_bytes'],'os_disk_mtime':disk.stat().st_mtime_ns==before['os_disk_mtime_ns'],
    'os_disk_head_tail':hashlib.sha256(first+last).hexdigest()==before['os_disk_head_tail_sha256']}
assert all(originals.values()),'An original artifact changed independently of this isolated trial'
result={'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pid':args.pid,'read_only':True,
    'loader_candidates':loaded,'trial_loader_seen_in_ram':any(x['matches_trial'] for x in loaded),
    'mapped_kernel_candidates':mapped_kernel,
    'loaded_custom_hal_matches':ram.get('loaded_custom_hal_matches',[]),'probe_log':log,
    'native_probe_passed':'ISOLATED_WINPE_PROBE_PASSED' in log,'original_artifacts_unchanged':originals}
for name,condition in [('loader-first-seen.json',result['trial_loader_seen_in_ram']),
    ('hal-first-seen.json',bool(result['loaded_custom_hal_matches'])),('probe-first-passed.json',result['native_probe_passed'])]:
    if condition and not (OUT/name).exists():(OUT/name).write_text(json.dumps(result,indent=2))
with (OUT/'observations.jsonl').open('a',encoding='utf-8') as stream:
    stream.write(json.dumps({'observed_utc':result['observed_utc'],'pid':args.pid,
        'loader_seen_now':result['trial_loader_seen_in_ram'],'hal_seen_now':bool(result['loaded_custom_hal_matches']),
        'native_probe_passed':result['native_probe_passed'],'originals_unchanged':all(originals.values())})+'\n')
result['loader_seen_at_any_observation']=(OUT/'loader-first-seen.json').exists()
result['hal_seen_at_any_observation']=(OUT/'hal-first-seen.json').exists()
(OUT/'runtime.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
