"""Read-only post-loader process progress using exact Win7 PDB types."""
from media_common import *
import ctypes as C
from ctypes import wintypes as W
import pefile

def main():
    proof=json.loads((R2/'trial-process.json').read_text());state=json.loads((R2/'runtime-state.json').read_text())
    assert state['pid']==proof['pid'];host=int(state['host_ram_base'],16)
    kernel=state['images']['ntoskrnl.exe'];base=int(kernel['physical'],16)+0x80000000
    api=C.WinDLL('kernel32',use_last_error=True)
    api.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];api.OpenProcess.restype=W.HANDLE
    api.ReadProcessMemory.argtypes=[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)]
    api.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]
    api.GetProcessTimes.argtypes=[W.HANDLE,*([C.POINTER(W.FILETIME)]*4)];api.CloseHandle.argtypes=[W.HANDLE]
    h=api.OpenProcess(0x410,False,proof['pid']);assert h
    try:
        name=C.create_unicode_buffer(4096);n=W.DWORD(4096);assert api.QueryFullProcessImageNameW(h,0,name,C.byref(n))
        assert Path(name.value).resolve()==Path(proof['executable']).resolve()
        ts=[W.FILETIME() for _ in range(4)];assert api.GetProcessTimes(h,*(C.byref(t) for t in ts))
        assert ((ts[0].dwHighDateTime<<32)|ts[0].dwLowDateTime)==proof['created_filetime']
        chunks=[]
        for offset in range(0,256*1024*1024,65536):
            buf=C.create_string_buffer(65536);done=C.c_size_t()
            assert api.ReadProcessMemory(h,host+offset,buf,65536,C.byref(done)) and done.value==65536
            chunks.append(buf.raw)
        data=b''.join(chunks)
    finally:api.CloseHandle(h)
    if '--setup-log-fragments' in sys.argv:
        import re
        lines=set()
        timestamp=rb'(?:19|20)\d{2}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}, '
        for wide in [False,True]:
            pattern=rb'(?:[12]\x00[09]\x00\d\x00\d\x00)-\x00\d\x00\d\x00-\x00\d\x00\d\x00 \x00\d\x00\d\x00:\x00\d\x00\d\x00:\x00\d\x00\d\x00,\x00 \x00' if wide else timestamp
            for match in re.finditer(pattern,data):
                end=data.find(b'\n\x00' if wide else b'\n',match.start(),match.start()+4096)
                if end<0:continue
                line=data[match.start():end].decode('utf-16le' if wide else 'utf-8',errors='replace').strip()
                if len(line)>2000 or any(ord(x)<32 and x!='\t' for x in line) or '\ufffd' in line:continue
                if any(x in line.lower() for x in ['productkey','product key','password']):continue
                if any(x in line for x in ['Info','Error','Warning']):lines.add(line)
        retained=sorted(lines)[-120:]
        record('runtime-setup-log-fragments.json',{'observed_utc':now(),'pid':proof['pid'],
            'read_only':True,'source':'timestamped log fragments in guest physical RAM; incomplete and potentially stale',
            'lines':retained})
        print(json.dumps({'setup_log_fragments_tail':retained[-20:]}),flush=True)
    symbols_report=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())
    transition=symbols_report['types']['_MMPTE_TRANSITION']['members']
    software=symbols_report['types']['_MMPTE_SOFTWARE']['members']
    assert {n:transition[n]['bit_position'] for n in ['Valid','Prototype','Transition','PageFrameNumber']}=={'Valid':0,'Prototype':10,'Transition':11,'PageFrameNumber':12}
    assert software['PageFileLow']['bit_position']==1 and software['PageFileHigh']['bit_position']==12
    paging=b''
    derived=proof.get('derived_from_r3_first_stage',json.loads((R2/'trial-prepared.json').read_text()).get('derived_from_r3_first_stage',False))
    if '--threads' in sys.argv and not derived:
        sys.path.insert(0,str(OLD));from fat_image import FatImage
        auxiliary=Path(proof['vm'])/'swap.img';assert auxiliary.resolve().parent==(R2/'vm').resolve()
        fat=FatImage(auxiliary);assert fat.read('/O7SWAP.TAG')==b'WIN7-486-SWAP-7C795F9B-6FCE-40E2'
        try:paging=fat.read('/ODSWAP.SYS')
        except StopIteration:pass
        assert len(paging) in [0,96*1024*1024]
        del fat
    paged_reads=0;transition_reads=0
    def pd(offset):return struct.unpack_from('<I',data,offset)[0]
    def translate(directory,address):
        entry=pd(directory+(address>>22)*4)
        if not entry&1:return None
        if entry&0x80:return (entry&0xffc00000)+(address&0x3fffff)
        table=entry&0xfffff000
        if table>=len(data):return None
        entry=pd(table+((address>>12)&1023)*4)
        physical=(entry&0xfffff000)+(address&4095)
        if entry&1:return physical if physical<len(data) else None
        if entry&0xc00==0x800:return physical if physical<len(data) else None
        if not entry&0xc00 and entry>>12 and (entry>>1)&15==0:
            offset=(entry>>12)*4096+(address&4095)
            if offset<len(paging):return len(data)+offset
        return None
    roots=[];detour=bytes.fromhex(json.loads((R2/'components.json').read_text())['components']['ntoskrnl.exe']['global_ud']['hook_detour'])
    if '--native-kernel' in sys.argv:
        assert REVISION=='r5' and kernel.get('native_original')
        detour=pefile.PE(data=pinned('ntoskrnl.exe')).get_data(0x3757a,6)
    override_path=R2/'runtime-component-override.json'
    if override_path.exists():
        override=json.loads(override_path.read_text())
        if override['pid']==proof['pid'] and override['created_filetime']==proof['created_filetime']:
            candidate=override['kernel'];path=Path(candidate['path']).resolve()
            assert path.is_relative_to((R2/'bin').resolve()) and digest(path)==candidate['sha256']
            detour=bytes.fromhex(candidate['global_ud']['hook_detour'])
    for directory in range(4096,len(data),4096):
        entry=pd(directory+768*4)
        if entry&1 and entry&0xfffff000==directory:
            location=translate(directory,base+0x3757a)
            if location is not None and data[location:location+6]==detour:roots.append(directory)
    assert roots,'No matching non-PAE directory found'
    directory=roots[0]
    if '--save-snapshot' in sys.argv:
        import re
        label=sys.argv[sys.argv.index('--save-snapshot')+1]
        assert re.fullmatch(r'[a-z0-9_-]{1,64}',label)
        dump=R2/(label+'.ram');assert not dump.exists(),'Refuse to overwrite a snapshot'
        with dump.open('xb') as output:output.write(data)
        record(label+'-ram.json',{'observed_utc':now(),'pid':proof['pid'],'created_filetime':proof['created_filetime'],
            'path':str(dump),'bytes':len(data),'sha256':sha(data),'host_ram_base':hex(host),
            'kernel_base':hex(base),'page_directory':hex(directory),'read_only':True,'snapshot_not_atomic':True,
            'resumable_vm_state':False})
    def vr(address,size,directory_override=None):
        nonlocal paged_reads
        result=bytearray()
        for va in range(address,address+size):
            physical=translate(directory if directory_override is None else directory_override,va)
            if physical is None:raise ValueError('Unmapped '+hex(va))
            if physical<len(data):result.append(data[physical])
            else:result.append(paging[physical-len(data)]);paged_reads+=1
        return bytes(result)
    def vd(address,directory_override=None):return struct.unpack('<I',vr(address,4,directory_override))[0]
    def walk(head,maximum):
        entry=vd(head);seen=set()
        while entry and entry!=head and entry not in seen and len(seen)<maximum:
            seen.add(entry);yield entry;entry=vd(entry)
    pub=symbols_report['symbols']
    import bisect
    symbol_by_rva={}
    for name,value in sorted(pub.items()):symbol_by_rva.setdefault(value['rva'],name)
    symbol_rvas=sorted(symbol_by_rva)
    kernel_pe=pefile.PE(json.loads((R2/'components.json').read_text())['components']['ntoskrnl.exe']['path'])
    executable=[(base+s.VirtualAddress,base+s.VirtualAddress+s.Misc_VirtualSize) for s in kernel_pe.sections if s.Characteristics&0x20000000]
    process_layout=symbols_report['types']['_EPROCESS']['members'];pcb=symbols_report['types']['_KPROCESS']['members']
    result={'observed_utc':now(),'pid':proof['pid'],'read_only':True,'snapshot_not_atomic':True,
        'page_directory':hex(directory),'kernel_base':hex(base),'bugcheck':kernel['bugcheck_data'],'processes':[],'modules':[]}
    try:
        prcb=vd(base+pub['KiProcessorBlock']['rva'])
        current=vd(prcb+symbols_report['types']['_KPRCB']['members']['CurrentThread']['offset'])
        owner=vd(current+symbols_report['types']['_KTHREAD']['members']['Process']['offset'])
        ethread=symbols_report['types']['_ETHREAD']['members'];cid=symbols_report['types']['_CLIENT_ID']['members']
        result['snapshot_current_thread']={'address':hex(current),'process':hex(owner),
            'process_name':vr(owner+process_layout['ImageFileName']['offset'],16).split(b'\0')[0].decode('ascii',errors='replace'),
            'thread_id':vd(current+ethread['Cid']['offset']+cid['UniqueThread']['offset'])}
    except ValueError:pass
    try:
        for entry in walk(base+pub['PsActiveProcessHead']['rva'],128):
            process=entry-process_layout['ActiveProcessLinks']['offset']
            row={'address':hex(process),'name':vr(process+process_layout['ImageFileName']['offset'],16).split(b'\0')[0].decode('ascii',errors='replace')}
            for field in ['UniqueProcessId','ActiveThreads','VirtualSize']:
                row[field]=vd(process+process_layout[field]['offset'])
            for field in ['KernelTime','UserTime']:
                row[field]=vd(process+process_layout['Pcb']['offset']+pcb[field]['offset'])
            result['processes'].append(row)
            if ('--threads' in sys.argv and row['name'].lower() in ['setup.exe','setupcl.exe','smss.exe','csrss.exe','windeploy.exe','drvinst.exe','vdsldr.exe','vds.exe','wmiprvse.exe']) or ('--system-threads' in sys.argv and row['name']=='System') or (any(f in sys.argv for f in ['--nsi-trace','--nsi-lock']) and row['name']=='svchost.exe') or ('--process-pid' in sys.argv and row['UniqueProcessId']==int(sys.argv[sys.argv.index('--process-pid')+1])):
                et=symbols_report['types']['_ETHREAD']['members'];kt=symbols_report['types']['_KTHREAD']['members']
                cid=symbols_report['types']['_CLIENT_ID']['members'];trap=symbols_report['types']['_KTRAP_FRAME']['members']
                process_directory=vd(process+process_layout['Pcb']['offset']+pcb['DirectoryTableBase']['offset'])&0xfffff000
                row['page_directory']=hex(process_directory);row['user_modules']=[]
                def vp(address,size):return vr(address,size,process_directory)
                def dp(address):return vd(address,process_directory)
                try:
                    peb=vd(process+process_layout['Peb']['offset'])
                    ldr=dp(peb+symbols_report['types']['_PEB']['members']['Ldr']['offset'])
                    head=ldr+symbols_report['types']['_PEB_LDR_DATA']['members']['InLoadOrderModuleList']['offset']
                    link=dp(head);visited=set();ld=symbols_report['types']['_LDR_DATA_TABLE_ENTRY']['members']
                    while link and link!=head and link not in visited and len(visited)<128:
                        visited.add(link);image=link-ld['InLoadOrderLinks']['offset'];nameptr=image+ld['BaseDllName']['offset']
                        length=struct.unpack('<H',vp(nameptr,2))[0];buffer=dp(nameptr+4)
                        row['user_modules'].append({'base':dp(image+ld['DllBase']['offset']),'bytes':dp(image+ld['SizeOfImage']['offset']),
                            'name':vp(buffer,min(length,512)).decode('utf-16-le',errors='replace')})
                        link=dp(link)
                except ValueError:pass
                if '--nsi-lock' in sys.argv:
                    nsi=next((m for m in row['user_modules'] if m['name'].lower()=='nsisvc.dll'),None)
                    if nsi:
                        public_nsi=json.loads((REPORTS/'symbols-nsisvc.dll.json').read_text())
                        lock=nsi['base']+public_nsi['symbols']['NsiKernelClientNotificationListLock']['rva']
                        try:
                            debug,count,recursion,owner,semaphore,spin=struct.unpack('<6I',vp(lock,24))
                            tids=[vd(link-et['ThreadListEntry']['offset']+et['Cid']['offset']+cid['UniqueThread']['offset']) for link in walk(process+process_layout['ThreadListHead']['offset'],128)]
                            result['nsi_lock']={'pid':row['UniqueProcessId'],'module_bytes':nsi['bytes'],'address':hex(lock),
                                'lock_count':hex(count),'recursion':recursion,'owner_thread':owner,'owner_present':owner in tids,
                                'debug_info_backlink_verified':bool(debug) and dp(debug+4)==lock,'thread_ids':tids}
                        except ValueError as error:result['nsi_lock_read_error']=str(error)
                if '--nsi-trace' in sys.argv:
                    nsi=next((m for m in row['user_modules'] if m['name'].lower()=='nsisvc.dll'),None)
                    if nsi:
                        diagnostic=json.loads((R2/'nsi-lock-trace-build.json').read_text())
                        expected=pefile.PE(diagnostic['path']).OPTIONAL_HEADER.SizeOfImage
                        result['nsi_trace_module']={'pid':row['UniqueProcessId'],'base':hex(nsi['base']),
                            'bytes':nsi['bytes'],'expected_bytes':expected,'diagnostic_size_matches':nsi['bytes']==expected}
                        if nsi['bytes']==expected:
                            try:
                                trace_address=nsi['base']+diagnostic['data_rva']
                                count=dp(trace_address);entries=[];unavailable=0
                                fields=['sequence','phase','thread_id','critical_section','lock_count','recursion','owner_thread','caller','return_eax','eflags']
                                for index in range(min(count,256)):
                                    try:values=struct.unpack('<10I',vp(trace_address+0x40+index*64,40))
                                    except ValueError:unavailable+=1;continue
                                    if values[0] and max(0,count-256)<values[0]<=count:entries.append(dict(zip(fields,values)))
                                result['nsi_lock_trace']={'pid':row['UniqueProcessId'],'base':hex(nsi['base']),
                                    'count':count,'unavailable_entries':unavailable,'entries':sorted(entries,key=lambda e:e['sequence'])}
                            except ValueError as error:result['nsi_lock_trace_read_error']=str(error)
                def describe(address):
                    for image in row['user_modules']:
                        if image['base']<=address<image['base']+image['bytes']:
                            return image['name']+'+'+hex(address-image['base'])
                    return hex(address)
                row['threads']=[]
                for link in walk(process+process_layout['ThreadListHead']['offset'],128):
                    thread=link-et['ThreadListEntry']['offset'];tcb=thread+et['Tcb']['offset']
                    item={'address':hex(thread),'id':vd(thread+et['Cid']['offset']+cid['UniqueThread']['offset']),
                        'state':vr(tcb+kt['State']['offset'],1)[0],'wait_reason':vr(tcb+kt['WaitReason']['offset'],1)[0],
                        'context_switches':vd(tcb+kt['ContextSwitches']['offset']),
                        'kernel_stack':hex(vd(tcb+kt['KernelStack']['offset'])),
                        'start':hex(vd(thread+et['Win32StartAddress']['offset']))}
                    if '--full-stacks' in sys.argv or row['name'].lower() in ['system','setup.exe','setupcl.exe','smss.exe','csrss.exe','windeploy.exe','drvinst.exe'] or item['id'] in [784,820,888,900,904,920,1068,1088]:
                        ksp=int(item['kernel_stack'],16);top=vd(tcb+kt['InitialStack']['offset'])
                        try:
                            limit=12288 if '--full-stacks' in sys.argv else 1024
                            stack=vr(ksp,min(limit,max(0,top-ksp)));candidates=[]
                            item['_stack_dwords']=[struct.unpack_from('<I',stack,at)[0] for at in range(0,len(stack)-3,4)]
                            for at in range(0,len(stack)-3,4):
                                value=struct.unpack_from('<I',stack,at)[0]
                                if any(a<=value<b for a,b in executable):
                                    symbol_rva=symbol_rvas[bisect.bisect_right(symbol_rvas,value-base)-1]
                                    near=(value-base-symbol_rva,symbol_by_rva[symbol_rva])
                                    candidates.append({'stack_offset':hex(at),'value':hex(value),'symbol':near[1],'displacement':hex(near[0])})
                            item['kernel_stack_return_candidates']=candidates
                        except ValueError:pass
                    tf=vd(tcb+kt['TrapFrame']['offset'])
                    if tf:
                        try:item['trap']={n:hex(vd(tf+trap[n]['offset'])) for n in ['Eip','Ebp','HardwareEsp','EFlags','SegCs']}
                        except ValueError:pass
                    if 'trap' not in item:
                        initial=vd(tcb+kt['InitialStack']['offset'])
                        for candidate in [initial-symbols_report['types']['_KTRAP_FRAME']['bytes'],initial-0x29c,initial-0x28c]:
                            try:
                                if vd(candidate+trap['SegCs']['offset'])==0x1b and vd(candidate+trap['HardwareSegSs']['offset'])==0x23:
                                    item['trap']={n:hex(vd(candidate+trap[n]['offset'])) for n in ['Eip','Ebp','HardwareEsp','EFlags','SegCs']};break
                            except ValueError:pass
                    if 'trap' in item:
                        item['trap_function']=describe(int(item['trap']['Eip'],16))
                        frames=[];frame=int(item['trap']['Ebp'],16);visited=set()
                        while 0<frame<0x7fffffff-8 and frame not in visited and len(frames)<20:
                            visited.add(frame)
                            try:next_frame,ret=struct.unpack('<II',vp(frame,8))
                            except ValueError:break
                            frames.append({'frame':hex(frame),'return':hex(ret),'function':describe(ret)})
                            if not frame<next_frame<frame+1048576:break
                            frame=next_frame
                        item['user_frame_chain']=frames
                    row['threads'].append(item)
        for entry in walk(base+pub['PsLoadedModuleList']['rva'],512):
            length=struct.unpack('<H',vr(entry+0x2c,2))[0];pointer=vd(entry+0x30)
            result['modules'].append({'base':hex(vd(entry+0x18)),'bytes':vd(entry+0x20),
                'name':vr(pointer,min(length,512)).decode('utf-16-le',errors='replace')})
    except ValueError as e:result['partial_snapshot_reason']=str(e)
    if '--pnp-remove' in sys.argv:
        ndis=next((m for m in result['modules'] if m['name'].lower()=='ndis.sys'),None)
        ndis_types=json.loads((REPORTS/'symbols-ndis.sys.json').read_text())['types']
        ml=ndis_types['_NDIS_MINIPORT_BLOCK']['members'];dl=symbols_report['types']['_DEVICE_OBJECT']['members']
        assert ml['Ref']['offset']==0x9f8 and ml['RemoveReadyEvent']['offset']==0x3bc
        if ndis:
            nb=int(ndis['base'],16)
            ndis_symbols=json.loads((REPORTS/'symbols-ndis.sys.json').read_text())
            source=R2/'installed-readback/p1-22-ndis.sys';raw=source.read_bytes()
            assert sha(raw)==ndis_symbols['source_sha256']
            ndis_pe=pefile.PE(data=raw)
            assert vr(nb+0x3848e,16)==ndis_pe.get_data(0x3848e,16),'Loaded NDIS prolog differs'
            result['ndis_remove_prolog_verified']=True
            try:
                import uuid
                loaded=pefile.PE(data=vr(nb,4096),fast_load=True)
                debug=loaded.OPTIONAL_HEADER.DATA_DIRECTORY[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_DEBUG']]
                for pos in range(0,debug.Size,28):
                    item=struct.unpack('<IIHHIIII',vr(nb+debug.VirtualAddress+pos,28))
                    if item[4]!=2 or not 24<=item[5]<=4096:continue
                    cv=vr(nb+item[6],item[5]);assert cv[:4]==b'RSDS'
                    identity={'guid':str(uuid.UUID(bytes_le=cv[4:20])),'age':struct.unpack_from('<I',cv,20)[0]}
                    assert identity=={'guid':ndis_symbols['pdb_guid'],'age':ndis_symbols['pdb_age']}
                    result['loaded_ndis_pdb_identity']=identity
            except ValueError:pass
    for process in result['processes']:
        for thread in process.get('threads',[]):
            driver_frames=[]
            stack_values=thread.pop('_stack_dwords',[])
            if '--pnp-remove' in sys.argv and process['name']=='System':
                if ndis:
                    for at,value in enumerate(stack_values):
                        if value!=nb+0x38571:continue
                        # Exact original prolog: EBP-0x20 locals/saved registers,
                        # five arguments and CALL => saved return at EBP-0x38.
                        frame=int(thread['kernel_stack'],16)+at*4+0x38
                        try:
                            irp=vd(frame+12);event=frame-0x14
                            assert struct.unpack('<H',vr(irp,2))[0]==6
                            # Original code overwrites [EBP+8] with its status.
                            # Find the device saved by its callers and verify its
                            # extension points back to this exact stack event.
                            devices=[]
                            for candidate in dict.fromkeys(stack_values):
                                if not 0x80000000<=candidate<0xc0000000:continue
                                try:
                                    if struct.unpack('<H',vr(candidate+dl['Type']['offset'],2))[0]!=3:continue
                                    extension=vd(candidate+dl['DeviceExtension']['offset'])
                                    if extension and vd(extension+ml['RemoveReadyEvent']['offset'])==event:
                                        devices.append((candidate,extension))
                                except ValueError:pass
                            assert len(devices)==1,'No unique device with matching RemoveReadyEvent'
                            device,mini=devices[0]
                            entry={'thread_id':thread['id'],'frame':hex(frame),'device_object':hex(device),'irp':hex(irp),
                                'miniport':hex(mini),'remove_event':hex(event),'event_raw':vr(event,16).hex(),
                                'ulong_ref_count':vd(mini+ml['Ref']['offset']+4),'frame_verified':True,
                                'remove_status':hex(vd(frame+8))}
                            for field in ['PnPFlags','PnPDeviceState','OldPnPDeviceState','NumOpens','OpenQueue','NsiOpenReferences','UserModeOpenReferences']:
                                entry[field]=hex(vd(mini+ml[field]['offset']))
                            def read_unicode(address):
                                length,maximum,pointer=struct.unpack('<HHI',vr(address,8))
                                if length==0:return ''
                                if length>1024 or maximum<length:return None
                                return vr(pointer,length).decode('utf-16le',errors='replace')
                            for field in ['BaseName','MiniportName','ExportName','FdoName']:
                                try:entry[field]=read_unicode(mini+ml[field]['offset'])
                                except ValueError:entry[field]=None
                            driver=vd(device+dl['DriverObject']['offset']);driver_layout=symbols_report['types']['_DRIVER_OBJECT']['members']
                            entry['driver_object']=hex(driver)
                            entry['driver_name']=read_unicode(driver+driver_layout['DriverName']['offset'])
                            result.setdefault('ndis_remove_wait',[]).append(entry)
                        except (ValueError,AssertionError) as error:
                            detail={'message':str(error) or 'Frame validation failed','candidate_frame':hex(frame),
                                'window_start':hex(frame-0x20)}
                            try:detail['window_dwords']=[hex(v) for v in struct.unpack('<32I',vr(frame-0x20,128))]
                            except ValueError:pass
                            result.setdefault('ndis_remove_wait_errors',[]).append(detail)
            for index,value in enumerate(stack_values):
                for image in result['modules']:
                    module_base=int(image['base'],16)
                    if module_base!=base and module_base<=value<module_base+image['bytes']:
                        driver_frames.append({'stack_offset':hex(index*4),'value':hex(value),'module':image['name'],'rva':hex(value-module_base)})
                        break
            if driver_frames:thread['driver_stack_return_candidates']=driver_frames
    if (R2/'runtime-progress.json').exists():
        prior=json.loads((R2/'runtime-progress.json').read_text())
        same_boot=prior.get('pid')==result['pid'] and prior.get('kernel_base')==result['kernel_base']
        old={p['UniqueProcessId']:p for p in prior['processes']} if same_boot else {}
        changes=[]
        for row in result['processes']:
            previous=old.get(row['UniqueProcessId'])
            if previous and previous['address']==row['address'] and previous['name']==row['name']:
                delta={n:row[n]-previous[n] for n in ['ActiveThreads','VirtualSize','KernelTime','UserTime'] if row[n]!=previous[n]}
                if delta:changes.append({'name':row['name'],'pid':row['UniqueProcessId'],'delta':delta})
            else:changes.append({'name':row['name'],'pid':row['UniqueProcessId'],'new':True})
        result['changes_since_previous_read']=changes
    result['auxiliary_pagefile_read_only']=bool(paging);result['bytes_read_from_pagefile']=paged_reads
    record('runtime-progress.json',result)
    if '--save-snapshot' in sys.argv:
        record(label+'-state.json',result)
    with (R2/'runtime-progress-history.jsonl').open('a',encoding='utf-8') as out:out.write(json.dumps(result)+'\n')
    if '--compact' in sys.argv:
        print(json.dumps({'utc':result['observed_utc'],'bugcheck':result['bugcheck'],
            'process_names':[p['name'] for p in result['processes']],
            'changes':result.get('changes_since_previous_read')}),flush=True)
    else:print(json.dumps({k:v for k,v in result.items() if k!='modules'}),flush=True)

if __name__=='__main__':main()
