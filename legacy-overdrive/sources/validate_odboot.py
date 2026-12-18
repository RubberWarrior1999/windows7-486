"""Execute the real bootstrap in isolation with mocked Win32 imports."""
import json,struct,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools/python'))
import pefile,capstone
from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP
binary=ROOT/'work/patched/odboot.exe'
pe=pefile.PE(str(binary));base=pe.OPTIONAL_HEADER.ImageBase
marker=b'WIN7-OVERDRIVE-SWAP-7C795F9B-6FCE-40E2'
argc={'CloseHandle':1,'CreateFileW':7,'CreateProcessW':10,'ExitProcess':1,'FlushFileBuffers':1,
      'GetDiskFreeSpaceExW':4,'GetEnvironmentVariableW':3,'GetExitCodeProcess':2,
      'GetFileAttributesExW':3,'GetLastError':0,'GetLogicalDrives':0,'GetWindowsDirectoryW':2,
      'ReadFile':5,'SetErrorMode':1,'Sleep':1,'WaitForSingleObject':2,'WriteFile':5,'MessageBoxW':4}
def check(config):
    u=Uc(UC_ARCH_X86,UC_MODE_32)
    u.mem_map(base,(pe.OPTIONAL_HEADER.SizeOfImage+4095)&~4095)
    u.mem_write(base,pe.get_memory_mapped_image())
    u.mem_map(0x70000000,0x10000);u.mem_map(0x200000,0x20000)
    u.reg_write(UC_X86_REG_ESP,0x21f000)
    stubs={};calls=[];messages=[];exit_codes=[];marker_handles={};writes=[]
    def text(address):
        data=bytearray()
        while True:
            pair=bytes(u.mem_read(address,2));address+=2
            if pair==b'\0\0':return data.decode('utf-16-le')
            data.extend(pair)
            if len(data)>2048:raise ValueError('Unbounded string')
    def wtext(address,value):u.mem_write(address,(value+'\0').encode('utf-16-le'))
    def dword(address,value):u.mem_write(address,struct.pack('<I',value))
    for descriptor in pe.DIRECTORY_ENTRY_IMPORT:
        for item in descriptor.imports:
            name=item.name.decode('ascii');assert name in argc
            stub=0x70000000+len(stubs)*0x20;stubs[stub]=name
            u.mem_write(stub,b'\xc2'+struct.pack('<H',argc[name]*4));dword(item.address,stub)
    def hook(cpu,address,size,user):
        if address not in stubs:return
        name=stubs[address];esp=cpu.reg_read(UC_X86_REG_ESP)
        args=struct.unpack('<'+'I'*argc[name],bytes(cpu.mem_read(esp+4,argc[name]*4))) if argc[name] else ()
        result=1
        if name=='GetLogicalDrives':result=sum(1<<(ord(d)-65) for d in set(config.get('markers',{'C':marker}))|{'D','X'})
        elif name=='CreateFileW':
            path=text(args[0])
            if path.upper().endswith('O7SWAP.TAG'):
                data=config.get('markers',{'C':marker}).get(path[0])
                if data is None:result=0xffffffff
                else:result=1000+ord(path[0]);marker_handles[result]=data
            else:
                assert path.upper().endswith('ODBOOT.LOG'),path
                writes.append(path);result=500
        elif name=='ReadFile':
            data=marker_handles[args[0]];cpu.mem_write(args[1],data);dword(args[3],len(data))
        elif name=='WriteFile':
            if args[3]:dword(args[3],args[2])
        elif name=='GetDiskFreeSpaceExW':
            cpu.mem_write(args[1],struct.pack('<Q',config.get('free_mib',254)*1024*1024))
            cpu.mem_write(args[2],struct.pack('<Q',config.get('total_mib',255)*1024*1024))
        elif name=='GetFileAttributesExW':
            size=config.get('existing_mib',0)*1024*1024
            result=bool(size)
            if size:cpu.mem_write(args[2],bytes(28)+struct.pack('<II',0,size))
        elif name=='GetWindowsDirectoryW':wtext(args[0],'X:\\Windows');result=len('X:\\Windows')
        elif name=='GetEnvironmentVariableW':
            assert text(args[0])=='SYSTEMDRIVE';wtext(args[1],'X:');result=2
        elif name=='CreateProcessW':
            exe,command=text(args[0]),text(args[1]);calls.append({'exe':exe,'command':command})
            assert exe in ('X:\\Windows\\System32\\wpeutil.exe','X:\\setup.exe')
            cpu.mem_write(args[9],struct.pack('<IIII',100,101,1,1))
        elif name=='GetExitCodeProcess':dword(args[1],config.get('pagefile_exit',0) if len(calls)==1 else 0)
        elif name=='GetLastError':result=5
        elif name=='MessageBoxW':messages.append(text(args[1]))
        elif name=='ExitProcess':exit_codes.append(args[0]);cpu.emu_stop()
        cpu.reg_write(UC_X86_REG_EAX,int(result))
    u.hook_add(UC_HOOK_CODE,hook)
    u.emu_start(base+pe.OPTIONAL_HEADER.AddressOfEntryPoint,0,count=2000000)
    assert exit_codes,'Bootstrap did not terminate'
    return {'calls':calls,'messages':messages,'exit':exit_codes[0],'log_paths':sorted(set(writes))}

results=[]
for name,config,expected_calls in [
    ('marked-C',{},2),('marked-E',{'markers':{'E':marker}},2),
    ('no-marker',{'markers':{}},0),('wrong-marker',{'markers':{'C':b'wrong'}},0),
    ('duplicate-marker',{'markers':{'C':marker,'E':marker}},0),
    ('small-volume',{'total_mib':128,'free_mib':127},0),
    ('large-volume',{'total_mib':20000,'free_mib':19000},0),
    ('low-free',{'free_mib':150},0),
    ('reused-pagefile',{'free_mib':158,'existing_mib':96},2),
    ('pagefile-failure',{'pagefile_exit':8},1)]:
    outcome=check(config);assert len(outcome['calls'])==expected_calls,(name,outcome)
    if expected_calls==2:
        drive=next(iter(config.get('markers',{'C':marker})))
        assert outcome['calls'][0]['command']==f'"X:\\Windows\\System32\\wpeutil.exe" CreatePageFile /path={drive}:\\ODSWAP.SYS /size=96'
        assert outcome['exit']==0 and not outcome['messages']
        assert set(outcome['log_paths'])=={'X:\\odboot.log',drive+':\\ODBOOT.LOG'}
    else:assert outcome['exit']!=0 and outcome['messages']
    results.append({'case':name,'passed':True})
decoder=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
for section in pe.sections:
    if section.Characteristics&0x20000000:
        for instruction in decoder.disasm(section.get_data(),base+section.VirtualAddress):
            assert not instruction.mnemonic.startswith('cmov') and 'xmm' not in instruction.op_str and 'ymm' not in instruction.op_str
report={'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'isolated_cases':results,
        'all_passed':True,'guest_runtime_pagefile_validated':False}
(ROOT/'odboot-validation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({'all_passed':True,'cases':len(results),'binary_bytes':binary.stat().st_size}))
