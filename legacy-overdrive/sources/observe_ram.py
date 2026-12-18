"""Read only the identified 86Box process's guest RAM for boot diagnostics."""
import ctypes as C
from ctypes import wintypes as W
import json
import sys
import struct
import datetime

UI_DIAGNOSTIC_PROCESSES=('msoobe.exe','oobeldr.exe','csrss.exe','winlogon.exe','logonui.exe','userinit.exe','explorer.exe','dwm.exe')
if '--focus-process' in sys.argv:
    focus=sys.argv[sys.argv.index('--focus-process')+1].lower()
    if not focus.endswith('.exe') or len(focus)>15 or not focus.replace('.','').isalnum():raise ValueError('Expected one short process image name')
    UI_DIAGNOSTIC_PROCESSES+=(focus,)

PID=int(sys.argv[1])
k=C.WinDLL('kernel32',use_last_error=True)
class MBI(C.Structure):
    _fields_=[('BaseAddress',C.c_void_p),('AllocationBase',C.c_void_p),
              ('AllocationProtect',W.DWORD),('PartitionId',W.WORD),('RegionSize',C.c_size_t),
              ('State',W.DWORD),('Protect',W.DWORD),('Type',W.DWORD)]
k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];k.OpenProcess.restype=W.HANDLE
k.VirtualQueryEx.argtypes=[W.HANDLE,C.c_void_p,C.POINTER(MBI),C.c_size_t];k.VirtualQueryEx.restype=C.c_size_t
k.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
k.ReadProcessMemory.restype=W.BOOL
k.CloseHandle.argtypes=[W.HANDLE]
h=k.OpenProcess(0x410,False,PID)
if not h:raise C.WinError(C.get_last_error())
address=0
candidates=[]
while address<0x7fffffffffff:
    info=MBI()
    if not k.VirtualQueryEx(h,C.c_void_p(address),C.byref(info),C.sizeof(info)):break
    base=info.BaseAddress or 0
    if info.State==0x1000 and info.Protect&0xff in (4,0x40) and 256*1024*1024<=info.RegionSize<=512*1024*1024:
        buffer=C.create_string_buffer(0x102000)
        read=C.c_size_t()
        if k.ReadProcessMemory(h,C.c_void_p(base),buffer,len(buffer),C.byref(read)):
            data=buffer.raw[:read.value]
            facs=data.find(b'FACS\x40\0\0\0')
            if 0x90000<=facs<=0x92000:
                ram_base=base+facs-0x90000
                low=data[facs-0x90000:]
                candidates.append({'host_ram_base':hex(ram_base),'region_bytes':info.RegionSize,
                  'facs_at':hex(facs),'rsdp_seed':low[0x9ff00:0x9ff14].hex(),
                  'ebda_segment':low[0x40e:0x410].hex(),
                  'low_ram_matches':True})
                if any(flag in sys.argv for flag in ('--scan','--processes','--setup-logs')):
                    whole=C.create_string_buffer(256*1024*1024)
                    if k.ReadProcessMemory(h,C.c_void_p(ram_base),whole,len(whole),C.byref(read)):
                        memory=whole.raw
                        if '--hal-audit' in sys.argv:
                            from pathlib import Path
                            report_path=Path(__file__).resolve().parent/'hal-tsc-patch.json'
                            patch=json.loads(report_path.read_text(encoding='utf-8'))
                            shim=bytes.fromhex(patch['shim_hex'])
                            matches=[]
                            position=memory.find(shim)
                            while position>=0:
                                image_base=position-patch['shim_rva']
                                if image_base>=0 and memory[image_base:image_base+2]==b'MZ':
                                    calls=[{'rva':item['rva'],
                                            'actual':memory[image_base+item['rva']:image_base+item['rva']+5].hex(),
                                            'expected':item['after']} for item in patch['calls']]
                                    matches.append({'physical':hex(image_base),'shim_matches':True,
                                                    'calls':calls,
                                                    'all_calls_match':all(i['actual']==i['expected'] for i in calls)})
                                position=memory.find(shim,position+len(shim))
                            candidates[-1]['loaded_custom_hal_matches']=matches
                        if '--setup-logs' in sys.argv:
                            import re
                            pattern=r'20\d{2}-\d{2}-\d{2} [0-9:.]{8,16}, [ \t]*(?:Info|Warning|Error)[^\r\n\x00]{0,1000}'
                            lines=[];known=set()
                            for encoding,material in [('ascii',memory.decode('latin1')),('utf-16-le',memory.decode('utf-16-le',errors='replace'))]:
                                for match in re.finditer(pattern,material):
                                    line=match.group()
                                    if line in known or any(ord(c)<32 and c!='\t' for c in line):continue
                                    known.add(line)
                                    lines.append({'physical':hex(match.start()*(2 if encoding=='utf-16-le' else 1)),
                                                  'encoding':encoding,'line':line})
                            candidates[-1]['cached_setup_log_lines']=lines
                        if '--processes' in sys.argv:
                            from pathlib import Path
                            root=Path(__file__).resolve().parent
                            sys.path.insert(0,str(root/'tools/python'))
                            import pefile
                            kernel=pefile.PE(str(root/'work/components/boot/1/Windows/System32/ntoskrnl.exe'))
                            types=None
                            if '--threads' in sys.argv:
                                import hashlib
                                type_report=json.loads((root/'kernel-types.json').read_text(encoding='utf-8'))
                                if hashlib.sha256((root/'work/components/boot/1/Windows/System32/ntoskrnl.exe').read_bytes()).hexdigest()!=type_report['kernel_sha256']:
                                    raise ValueError('Kernel symbol offsets belong to another binary')
                                types=type_report['types']
                                offset=lambda name,field:types[name]['members'][field]['offset']
                                for field,expected in [('UniqueProcessId',0xb4),('ActiveProcessLinks',0xb8),('ImageFileName',0x16c),('Peb',0x1a8)]:
                                    if offset('_EPROCESS',field)!=expected:raise ValueError('EPROCESS layout mismatch')
                            system_rva=next(e.address for e in kernel.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'PsInitialSystemProcess')
                            expected_size=kernel.OPTIONAL_HEADER.SizeOfImage
                            kernel_candidates=[]
                            for candidate in range(0,len(memory)-expected_size,4096):
                                if memory[candidate:candidate+2]!=b'MZ':continue
                                pe_delta=struct.unpack_from('<I',memory,candidate+0x3c)[0]
                                if not 0x40<=pe_delta<0x1000:continue
                                header=candidate+pe_delta
                                if memory[header:header+4]!=b'PE\0\0':continue
                                if struct.unpack_from('<I',memory,header+8)[0]!=kernel.FILE_HEADER.TimeDateStamp:continue
                                if struct.unpack_from('<I',memory,header+24+56)[0]!=expected_size:continue
                                kernel_candidates.append(candidate)
                            if len(kernel_candidates)>1:
                                candidates[-1]['kernel_header_candidates']=[hex(p) for p in kernel_candidates]
                                def maps_actual_system(candidate):
                                    system=struct.unpack_from('<I',memory,candidate+system_rva)[0]
                                    if system<0x80000000 or system&3:return False
                                    position=memory.find(b'System\0')
                                    while position>=0:
                                        process=position-0x16c
                                        try:
                                            if process>=0 and struct.unpack_from('<I',memory,process+0xb4)[0]==4:
                                                table=struct.unpack_from('<I',memory,process+0x18)[0]&0xfffff000
                                                if not 0<table<len(memory)-4096:raise ValueError('DTB outside RAM')
                                                pde=struct.unpack_from('<I',memory,table+(system>>22)*4)[0]
                                                if pde&1:
                                                    if pde&0x80:physical=(pde&0xffc00000)+(system&0x3fffff)
                                                    else:
                                                        pte=struct.unpack_from('<I',memory,(pde&0xfffff000)+((system>>12)&1023)*4)[0]
                                                        physical=(pte&0xfffff000)+(system&4095) if pte&1 else -1
                                                    if physical==process:return True
                                        except (ValueError,struct.error):pass
                                        position=memory.find(b'System\0',position+7)
                                    return False
                                kernel_candidates=[p for p in kernel_candidates if maps_actual_system(p)]
                            if len(kernel_candidates)!=1:raise ValueError(f'Expected one mapped kernel, found {kernel_candidates}')
                            kernel_physical=kernel_candidates[0]
                            candidates[-1]['kernel_physical']=hex(kernel_physical)
                            system_va=struct.unpack_from('<I',memory,kernel_physical+system_rva)[0]
                            u32=lambda p:struct.unpack_from('<I',memory,p)[0]
                            contexts=[]
                            pos=memory.find(b'System\0')
                            while pos>=0:
                                process=pos-0x16c
                                if process>=0 and u32(process+0xb4)==4:
                                    dtb=u32(process+0x18)&0xfffff000
                                    def translate(va):
                                        if not 0<dtb<len(memory)-4096:raise ValueError('Invalid DTB')
                                        pde=u32(dtb+(va>>22)*4)
                                        if not pde&1:raise ValueError('PDE absent')
                                        if pde&0x80:return (pde&0xffc00000)+(va&0x3fffff)
                                        pte=u32((pde&0xfffff000)+((va>>12)&1023)*4)
                                        if not pte&1:
                                            # A non-prototype transition PTE still identifies a resident
                                            # physical page. This is a read-only diagnostic fallback.
                                            if not ('--oobe-stacks' in sys.argv and pte&0x800 and not pte&0x400 and 0<(pte&0xfffff000)<len(memory)-4096):
                                                raise ValueError(f'PTE absent at {va:#x}: {pte:#x}')
                                        return (pte&0xfffff000)+(va&4095)
                                    def vread(va,length):
                                        out=bytearray()
                                        while length:
                                            count=min(length,4096-(va&4095))
                                            physical=translate(va)
                                            if physical+count>len(memory):raise ValueError('Outside guest RAM')
                                            out.extend(memory[physical:physical+count]);va+=count;length-=count
                                        return bytes(out)
                                    try:
                                        if translate(system_va)!=process:raise ValueError('System VA does not map to candidate')
                                        head=u32(process+0xbc)
                                        current=system_va;seen=set();processes=[]
                                        while current not in seen and len(seen)<100:
                                            seen.add(current)
                                            body=vread(current,0x1ac)
                                            pid=struct.unpack_from('<I',body,0xb4)[0]
                                            name=body[0x16c:0x17b].split(b'\0')[0].decode('ascii')
                                            if not name or any(ord(c)<32 for c in name):raise ValueError('Invalid process name')
                                            row={'pid':pid,'name':name,'eprocess':hex(current)}
                                            if types:
                                                row['cpu_ticks']={field:struct.unpack_from('<I',body,offset('_KPROCESS',field))[0]
                                                                  for field in ('KernelTime','UserTime')}
                                                row['cycle_time']=struct.unpack_from('<Q',body,offset('_KPROCESS','CycleTime'))[0]
                                                row['memory_pages']={field:struct.unpack_from('<I',body,offset('_EPROCESS',field))[0]
                                                                     for field in ('CommitCharge','NumberOfPrivatePages')}
                                                row['exit_status']=hex(struct.unpack('<I',vread(current+offset('_EPROCESS','ExitStatus'),4))[0])
                                                row['create_time_100ns']=struct.unpack('<Q',vread(current+offset('_EPROCESS','CreateTime'),8))[0]
                                            process_dtb=struct.unpack_from('<I',body,0x18)[0]&0xfffff000
                                            if '--oobe-stacks' in sys.argv:row['directory_table']=hex(process_dtb)
                                            peb=struct.unpack_from('<I',body,0x1a8)[0]
                                            if 0<peb<0x80000000:
                                                system_dtb=dtb
                                                try:
                                                    dtb=process_dtb
                                                    row['nt_global_flag']=hex(struct.unpack('<I',vread(peb+0x68,4))[0])
                                                    if '--modules' in sys.argv and name.lower() in ('setup.exe','sppsvc.exe')+UI_DIAGNOSTIC_PROCESSES:
                                                        # x86 layouts derived from Microsoft's winternl.h definitions:
                                                        # PEB.Ldr, PEB_LDR_DATA.InMemoryOrderModuleList,
                                                        # LDR_DATA_TABLE_ENTRY.InMemoryOrderLinks/DllBase/FullDllName.
                                                        ldr=struct.unpack('<I',vread(peb+0x0c,4))[0]
                                                        module_head=ldr+0x14
                                                        link=struct.unpack('<I',vread(module_head,4))[0]
                                                        modules=[];module_seen=set()
                                                        row['modules']=modules
                                                        while link!=module_head and link not in module_seen and len(modules)<256:
                                                            module_seen.add(link)
                                                            entry=link-8
                                                            data=vread(entry,0x2c)
                                                            next_link=struct.unpack_from('<I',data,8)[0]
                                                            if struct.unpack('<I',vread(next_link+4,4))[0]!=link:
                                                                raise ValueError('Module links not reciprocal')
                                                            dll_base=struct.unpack_from('<I',data,0x18)[0]
                                                            length,maximum,path_va=struct.unpack_from('<HHI',data,0x24)
                                                            if length>maximum or length>4096 or length%2:
                                                                raise ValueError('Invalid module path length')
                                                            module_name=vread(path_va,length).decode('utf-16-le').replace('\\','/').rsplit('/',1)[-1]
                                                            module={'name':module_name,'base':hex(dll_base),
                                                                    'image_bytes':struct.unpack_from('<I',data,0x20)[0]}
                                                            try:
                                                                pe_header=vread(dll_base,0x40)
                                                                if pe_header[:2]!=b'MZ':raise ValueError('Module has no MZ header')
                                                                pe_delta=struct.unpack_from('<I',pe_header,0x3c)[0]
                                                                if not 0x40<=pe_delta<0x1000:raise ValueError('Invalid module PE offset')
                                                                if vread(dll_base+pe_delta,4)!=b'PE\0\0':raise ValueError('Invalid module PE header')
                                                                module['resident_pe_header_validated']=True
                                                            except (ValueError,struct.error) as error:
                                                                module['header_observation_error']=str(error)
                                                            if module_name.lower()=='winsetup.dll':
                                                                actual=vread(dll_base+0x8f1f5,5)
                                                                module['ram_patch_at_rva_0x8f1f5']=actual.hex()
                                                                module['expected_patch_present']=actual==bytes.fromhex('e904000000')
                                                            modules.append(module)
                                                            link=next_link
                                                        row['modules']=modules
                                                        row['module_list_validated']=link==module_head
                                                except (ValueError,struct.error) as error:row['peb_observation_error']=str(error)
                                                finally:dtb=system_dtb
                                            if types and ('--all-threads' in sys.argv or name.lower() in ('setup.exe','vds.exe','wmiprvse.exe','sppsvc.exe','mpcmdrun.exe','windeploy.exe')+UI_DIAGNOSTIC_PROCESSES or
                                                          ('--system-threads' in sys.argv and name=='System')):
                                                try:
                                                    thread_head=current+offset('_EPROCESS','ThreadListHead')
                                                    link=struct.unpack('<I',vread(thread_head,4))[0]
                                                    thread_seen=set();threads=[]
                                                    while link!=thread_head and link not in thread_seen and len(threads)<256:
                                                        thread_seen.add(link)
                                                        thread=link-offset('_ETHREAD','ThreadListEntry')
                                                        thread_body=vread(thread,offset('_ETHREAD','ThreadListEntry')+8)
                                                        field32=lambda field:struct.unpack_from('<I',thread_body,offset('_KTHREAD',field))[0]
                                                        owner,tid=struct.unpack_from('<II',thread_body,offset('_ETHREAD','Cid'))
                                                        if owner!=pid or field32('Process')!=current:raise ValueError('Thread owner mismatch')
                                                        following=struct.unpack('<I',vread(link,4))[0]
                                                        if struct.unpack('<I',vread(following+4,4))[0]!=link:raise ValueError('Thread links not reciprocal')
                                                        item={'tid':tid,'ethread':hex(thread),'state':thread_body[offset('_KTHREAD','State')],
                                                              'wait_reason':thread_body[offset('_KTHREAD','WaitReason')],
                                                              'context_switches':field32('ContextSwitches'),
                                                              'cpu_ticks':{f:field32(f) for f in ('KernelTime','UserTime')},
                                                              'cycle_time':struct.unpack_from('<Q',thread_body,offset('_KTHREAD','CycleTime'))[0]}
                                                        trap=field32('TrapFrame')
                                                        if name.lower()=='sppsvc.exe':
                                                            item['saved_stack_fields']={f:hex(field32(f)) for f in ('TrapFrame','StackBase','StackLimit','KernelStack','InitialStack','Teb')}
                                                            if trap==0:
                                                                frame=field32('StackBase')-0x2cc
                                                                try:
                                                                    registers={f:struct.unpack('<I',vread(frame+offset('_KTRAP_FRAME',f),4))[0]
                                                                               for f in ('Eip','Ebp','HardwareEsp','SegCs','Ebx','Esi','Edi')}
                                                                    if registers['SegCs'] in (0x1b,0x23) and 0<registers['Eip']<0x80000000:
                                                                        item['candidate_interrupt_frame']={'address':hex(frame),
                                                                            'registers':{f:hex(v) for f,v in registers.items()},
                                                                            'heuristic_not_live_context':True}
                                                                        previous_dtb=dtb
                                                                        try:
                                                                            dtb=process_dtb
                                                                            item['candidate_interrupt_frame']['code_at_eip_hex']=vread(registers['Eip'],64).hex()
                                                                            stack_high,stack_low=struct.unpack('<II',vread(field32('Teb')+4,8))
                                                                            esp=registers['HardwareEsp'];ebp=registers['Ebp']
                                                                            if not 0<stack_low<=esp<stack_high<0x80000000:
                                                                                raise ValueError('Candidate user ESP outside TEB stack')
                                                                            item['candidate_interrupt_frame']['teb_stack_bounds']={'low':hex(stack_low),'high':hex(stack_high)}
                                                                            frames=[];frame_seen=set()
                                                                            while stack_low<=ebp<=stack_high-8 and ebp not in frame_seen and len(frames)<32:
                                                                                frame_seen.add(ebp)
                                                                                previous,return_address=struct.unpack('<II',vread(ebp,8))
                                                                                if not 0<return_address<0x80000000:break
                                                                                frames.append({'ebp':hex(ebp),'return_address':hex(return_address)})
                                                                                if not ebp<previous<stack_high:break
                                                                                ebp=previous
                                                                            item['candidate_interrupt_frame']['candidate_ebp_chain']=frames
                                                                            local_counter=struct.unpack('<I',vread(registers['Ebp']-0x18,4))[0]
                                                                            item['candidate_interrupt_frame']['arithmetic_loop_counter_candidate']=local_counter
                                                                            if 0x6f9466a0<=registers['Eip']<0x6f9468d5:
                                                                                abi=registers['Ebx']
                                                                                if stack_low<=abi<stack_high-0x20:
                                                                                    saved,ret,*arguments=struct.unpack('<8I',vread(abi,32))
                                                                                    item['candidate_interrupt_frame']['aligned_call_frame_candidate']={
                                                                                        'address':hex(abi),'return_address':hex(ret),
                                                                                        'argument_pointers':[hex(v) for v in arguments[:4]],
                                                                                        'argument5_word_count':arguments[4],
                                                                                        'argument6':hex(arguments[5])}
                                                                        finally:dtb=previous_dtb
                                                                except (ValueError,struct.error):pass
                                                        if trap>=0x80000000:
                                                            try:
                                                                item['trap_eip']=hex(struct.unpack('<I',vread(trap+offset('_KTRAP_FRAME','Eip'),4))[0])
                                                            except (ValueError,struct.error):pass
                                                        if ('--oobe-stacks' in sys.argv and name.lower() in UI_DIAGNOSTIC_PROCESSES):
                                                            item['saved_stack_fields']={f:hex(field32(f)) for f in ('TrapFrame','StackBase','StackLimit','KernelStack','InitialStack','Teb')}
                                                        if (name=='System' and tid==8 and '--system-threads' in sys.argv) or ('--oobe-stacks' in sys.argv and name.lower() in UI_DIAGNOSTIC_PROCESSES):
                                                            try:
                                                                stack={f:field32(f) for f in ('StackBase','StackLimit','KernelStack')}
                                                                if not 0x80000000<=stack['StackLimit']<=stack['KernelStack']<stack['StackBase']:
                                                                    raise ValueError('Saved kernel stack outside bounds')
                                                                length=min(stack['StackBase']-stack['KernelStack'],8192)
                                                                material=vread(stack['KernelStack'],length)
                                                                stack['candidate_words']=[{'stack_va':hex(stack['KernelStack']+n),
                                                                                           'value':hex(struct.unpack_from('<I',material,n)[0])}
                                                                                          for n in range(0,len(material)-3,4)
                                                                                          if struct.unpack_from('<I',material,n)[0]>=0x80000000]
                                                                item['saved_kernel_stack']=stack
                                                            except (ValueError,struct.error) as error:item['stack_observation_error']=str(error)
                                                        if '--oobe-stacks' in sys.argv and name.lower() in UI_DIAGNOSTIC_PROCESSES and trap>=0x80000000:
                                                            previous_dtb=dtb
                                                            try:
                                                                registers={f:struct.unpack('<I',vread(trap+offset('_KTRAP_FRAME',f),4))[0] for f in ('Eip','Ebp','HardwareEsp','SegCs')}
                                                                item['saved_trap_registers']={f:hex(v) for f,v in registers.items()}
                                                                if registers['SegCs'] not in (0x1b,0x23):raise ValueError('Not a saved user-mode trap')
                                                                dtb=process_dtb
                                                                low_high=struct.unpack('<II',vread(field32('Teb')+4,8))
                                                                high,low=low_high;esp=registers['HardwareEsp'];ebp=registers['Ebp']
                                                                if not 0<low<=esp<high<0x80000000:raise ValueError('User stack outside TEB bounds')
                                                                frames=[];known_frames=set()
                                                                while low<=ebp<=high-8 and ebp not in known_frames and len(frames)<32:
                                                                    known_frames.add(ebp)
                                                                    previous,ret=struct.unpack('<II',vread(ebp,8))
                                                                    if not 0<ret<0x80000000:break
                                                                    frames.append({'ebp':hex(ebp),'return_address':hex(ret)})
                                                                    if not ebp<previous<high:break
                                                                    ebp=previous
                                                                item['saved_user_ebp_chain']=frames
                                                                item['saved_stack_not_live_context']=True
                                                            except (ValueError,struct.error) as error:item['user_stack_observation_error']=str(error)
                                                            finally:dtb=previous_dtb
                                                        threads.append(item);link=following
                                                    row['threads']=threads;row['thread_list_validated']=link==thread_head
                                                except (ValueError,struct.error) as error:
                                                    row['thread_observation_error']=str(error)
                                            processes.append(row)
                                            forward=struct.unpack_from('<I',body,0xb8)[0]
                                            backward_link=struct.unpack('<I',vread(forward+4,4))[0]
                                            if backward_link!=current+0xb8:raise ValueError('Process links not reciprocal')
                                            if forward==head:
                                                if struct.unpack('<I',vread(head,4))[0]!=system_va+0xb8:
                                                    raise ValueError('List head does not point to System')
                                                current=system_va
                                                break
                                            current=forward-0xb8
                                        if current!=system_va:raise ValueError('List did not close at System')
                                        context={'directory_table':hex(dtb),'system_eprocess':hex(system_va),
                                                 'processes':processes,'structural_validation_passed':True}
                                        if types:
                                            shared={}
                                            for time_field in ('InterruptTime','TickCount'):
                                                low,high1,high2=struct.unpack('<III',vread(0xffdf0000+offset('_KUSER_SHARED_DATA',time_field),12))
                                                if high1!=high2:raise ValueError('Shared clock sample changed during read')
                                                shared[time_field]=low|(high1<<32)
                                            context['shared_clock']=shared
                                            kernel_mappings=[]
                                            for pdi in range(512,768):
                                                pde=u32(dtb+pdi*4)
                                                if not pde&1:continue
                                                if pde&0x80:
                                                    if pde&0xffc00000 != kernel_physical&0xffc00000:continue
                                                    options=[(pdi<<22)|(kernel_physical&0x3fffff)]
                                                else:
                                                    table=pde&0xfffff000
                                                    if table+4096>len(memory):continue
                                                    options=[(pdi<<22)|(pti<<12) for pti in range(1024)
                                                             if u32(table+pti*4)&1 and u32(table+pti*4)&0xfffff000==kernel_physical]
                                                for virtual in options:
                                                    try:
                                                        if vread(virtual,2)==b'MZ' and struct.unpack('<I',vread(virtual+system_rva,4))[0]==system_va:
                                                            kernel_mappings.append(virtual)
                                                    except (ValueError,struct.error):continue
                                            if len(kernel_mappings)==1:
                                                virtual=kernel_mappings[0]
                                                context['kernel_virtual']=hex(virtual)
                                                context['kernel_globals']={name:struct.unpack('<I',vread(virtual+item['rva'],4))[0]
                                                                           for name,item in type_report.get('symbols',{}).items() if name!='PsLoadedModuleList'}
                                                if '--kernel-modules' in sys.argv and 'PsLoadedModuleList' in type_report.get('symbols',{}):
                                                    module_head=virtual+type_report['symbols']['PsLoadedModuleList']['rva']
                                                    link=struct.unpack('<I',vread(module_head,4))[0];module_seen=set();loaded=[]
                                                    while link!=module_head and link not in module_seen and len(loaded)<512:
                                                        module_seen.add(link);entry=vread(link,0x34)
                                                        following=struct.unpack_from('<I',entry)[0]
                                                        if struct.unpack('<I',vread(following+4,4))[0]!=link:raise ValueError('Kernel module links not reciprocal')
                                                        size,maximum,path=struct.unpack_from('<HHI',entry,0x24)
                                                        if size>maximum or size>4096 or size%2:raise ValueError('Invalid kernel module path')
                                                        loaded.append({'name':vread(path,size).decode('utf-16-le'),'base':hex(struct.unpack_from('<I',entry,0x18)[0]),'image_bytes':struct.unpack_from('<I',entry,0x20)[0]})
                                                        link=following
                                                    context['kernel_modules']=loaded
                                                    context['kernel_module_list_validated']=link==module_head
                                            else:context['kernel_mapping_candidates']=[hex(v) for v in kernel_mappings]
                                        contexts.append(context)
                                    except (ValueError,struct.error,UnicodeDecodeError) as error:
                                        candidates[-1].setdefault('process_context_errors',[]).append(
                                            {'physical':hex(process),'dtb':hex(dtb),'error':str(error)})
                                pos=memory.find(b'System\0',pos+7)
                            candidates[-1]['system_process_export']=hex(system_va)
                            candidates[-1]['validated_process_lists']=contexts
                        images=[]
                        position=memory.find(b'MZ')
                        while position>=0:
                            if position+0x100<len(memory):
                                peoff=struct.unpack_from('<I',memory,position+0x3c)[0]
                                header=position+peoff
                                if 0x40<=peoff<0x1000 and header+0x100<len(memory) and memory[header:header+4]==b'PE\0\0':
                                    machine=struct.unpack_from('<H',memory,header+4)[0]
                                    if machine==0x14c:
                                        image_size=struct.unpack_from('<I',memory,header+24+56)[0]
                                        pdb=[]
                                        area=memory[position:position+min(image_size,0x1000000)]
                                        rsds=area.find(b'RSDS')
                                        while rsds>=0:
                                            name=area[rsds+24:rsds+280].split(b'\0')[0]
                                            if name.lower().endswith(b'.pdb'):pdb.append(name.decode('ascii',errors='replace'))
                                            rsds=area.find(b'RSDS',rsds+4)
                                        images.append({'physical':hex(position),'image_bytes':image_size,'pdb_names':pdb[:5]})
                            position=memory.find(b'MZ',position+2)
                        if '--scan' in sys.argv:candidates[-1]['physical_pe_headers']=images[:80]
    if not info.RegionSize:break
    address=base+info.RegionSize
k.CloseHandle(h)
print(json.dumps({'pid':PID,'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'guest_ram_candidates':candidates,'read_only':True},indent=2))
