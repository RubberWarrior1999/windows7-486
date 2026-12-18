"""Port the corrected paired-PIT timer to the exact Win7 HAL/boot applications."""
from stage2lib import *
import timer_boundary,cycle_scale,cpu

HZ=1193182;CYCLES=100000000

def scale(c,label,multiplier):
    c.label(label)
    c.emit('535156575589c689d7b9');c.data.extend(struct.pack('<I',multiplier))
    c.emit('f7e189c389d589f8f7e101e883d20089c789d031d2b9')
    c.data.extend(struct.pack('<I',HZ))
    c.emit('f7f189f8f7f189c589d8f7f189ea5d5f5e595bc3')

def emit_backend(c,state):
    old=0x100000
    data,labels=timer_boundary.build(old+state-c.rva)
    shift=c.rva-old
    c.data.extend(data)
    c.labels.update({n:v+shift for n,v in labels.items()})
    c.label('qpc');c.emit('51');c.branch('e8','clock_update');c.emit('8b4c240885c9')
    c.branch('0f84','qpc_done');c.emit('c701'+struct.pack('<I',HZ).hex()+'c7410400000000')
    c.label('qpc_done');c.emit('59c20400')
    c.label('virtual_cycles');c.emit('9c51');c.branch('e8','clock_update')
    c.branch('e8','scale_cycles');c.emit('599dc3');scale(c,'scale_cycles',CYCLES)
    c.label('pm_counter');c.emit('9c');c.branch('e8','clock_update');c.branch('e8','scale_pm')
    c.emit('25ffffff009dc20400');scale(c,'scale_pm',3579545)
    # Bounded busy wait. Each read samples both counters; reserve PIT2.
    c.label('stall');c.emit('9c6089e5');c.address(state);c.emit('83781000')
    c.branch('0f84','stall_admitted');c.emit('0f0b')
    c.label('stall_admitted');c.emit('8b7d2885ff');c.branch('0f84','stall_done')
    c.label('stall_chunk');c.emit('89f83d40420f00');c.branch('0f86','stall_size');c.emit('b840420f00')
    c.label('stall_size');c.emit('29c7b9'+struct.pack('<I',HZ).hex())
    c.emit('f7e1053f420f0083d200b940420f00f7f14089c3')
    c.branch('e8','clock_update');c.emit('89c6')
    c.label('stall_poll');c.branch('e8','clock_update');c.emit('89c229f289c639da')
    c.branch('0f83','stall_chunk_done');c.emit('29d3');c.branch('e9','stall_poll')
    c.label('stall_chunk_done');c.emit('85ff');c.branch('0f85','stall_chunk')
    c.label('stall_done');c.emit('619dc20400')

def build(name,parent=None):
    raw=Path(parent['path']).read_bytes() if parent else pinned(name)
    raw=ensure_slots(raw,2 if name in ['halacpi.dll','winload.exe','bootmgr-app.exe'] else 1)
    o=Overlay(raw);public=symbols(name);o.targets.update(v['rva'] for v in public.values())
    c=Code(o.rva);state=o.rva+0x18000;skip=[];changes=[]
    local=name in ['halacpi.dll','winload.exe','bootmgr-app.exe']
    if local:emit_backend(c,state)
    elif name=='ntoskrnl.exe':
        c.label('virtual_cycles');c.emit('9c516a00')
        c.address(public['_imp__KeQueryPerformanceCounter']['rva']);c.emit('ff10')
        c.branch('e8','scale_cycles');c.emit('599dc3');scale(c,'scale_cycles',CYCLES)
    elif name=='ntdll.dll':
        syscall=next(e.address for e in o.pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'NtQueryPerformanceCounter')
        c.label('virtual_cycles');c.emit('9c5183ec088d04246a0050');c.branch('e8',syscall)
        c.emit('85c0');c.branch('0f89','user_qpc_ok');c.emit('0f0b')
        c.label('user_qpc_ok');c.emit('8b04248b542404');c.branch('e8','scale_cycles')
        c.emit('83c408599dc3');scale(c,'scale_cycles',CYCLES)
    def replace(sym,label,size=5):
        site=public[sym]['rva'];hook(o,site,c.labels[label],sym,size)
        changes.append({'kind':'whole_function','symbol':sym,'site':site,'target':c.labels[label]})
    if name in ['winload.exe','bootmgr-app.exe']:
        # BlTimeQueryPerformanceCounter takes its optional pointer in EAX.
        c.label('bl_qpc');c.emit('85c0');c.branch('0f84','bl_qpc_read')
        c.emit('c700'+struct.pack('<I',CYCLES).hex()+'c7400400000000')
        c.label('bl_qpc_read');c.branch('e9','virtual_cycles')
        c.label('bl_init');c.address(public['BlpTimeInitialize']['rva'])
        # Frequency location is derived from the guarded original query.
        query=public['BlTimeQueryPerformanceCounter']['rva']
        assert o.pe.get_data(query,6)==bytes.fromhex('85c074118b0d')
        freq_va=struct.unpack('<I',o.pe.get_data(query+6,4))[0]
        freq=freq_va-o.pe.OPTIONAL_HEADER.ImageBase
        c.address(freq);c.emit('c700'+struct.pack('<I',CYCLES).hex()+'c740040000000031c0c3')
        for sym,label,size in [('BlArchGetPerformanceCounter','virtual_cycles',5),
            ('BlTimeQueryPerformanceCounter','bl_qpc',10),('BlpTimeInitialize','bl_init',5)]:
            replace(sym,label,size)
            start=public[sym]['rva']
            end=min(v['rva'] for v in public.values() if v['rva']>start)
            skip.append((start,end,sym))
    if name=='halacpi.dll':
        replace('KeQueryPerformanceCounter','qpc');replace('KeStallExecutionProcessor','stall')
        # Phase-zero HalInitSystem calls HalpResetProcessorCounter even without
        # CPUID.TSC/MSR. The native reset/restore write MSR 0x10 unconditionally.
        # Our counter is monotonic PIT state, with no hardware TSC to reset.
        c.label('no_hardware_tsc_write');c.emit('c3')
        for sym in ['HalpResetProcessorCounter','HalpRestoreProcessorCounter']:
            replace(sym,'no_hardware_tsc_write')
        c.label('synthetic_mhz');c.emit('51648b0d20000000c781c0030000640000005931c0c3')
        replace('HalpScaleTimers','synthetic_mhz')
        start=public['HalpScaleTimers']['rva'];skip.append((start,start+0x65,'HalpScaleTimers'))
        c.label('up_calibrate');c.emit('9cfa8b4c2408833901');c.branch('0f84','up_ok');c.emit('0f0b')
        c.label('up_ok');c.emit('ff099dc20c00');replace('HalCalibratePerformanceCounter','up_calibrate')
        c.label('beep_off');c.emit('31c0c20400');replace('HalMakeBeep','beep_off')
        reload,increment=struct.unpack('<II',o.pe.get_data(0x2a20,8));assert reload==11949 and increment==100144
        # Fixed minimum matches the fixed physical IRQ0 interval.
        assert struct.unpack('<I',o.pe.get_data(0x29dc,4))[0]<increment
        o.edit(0x29dc,o.pe.get_data(0x29dc,4),struct.pack('<I',increment),'fixed_minimum_interval')
        for label,native,force in [('init_clock',public['Halp8254InitializeClock']['rva'],True),
                                  ('resume_clock',public['Halp8254ReinitializeClock']['rva'],False)]:
            c.label(label);c.emit('9cfa60');c.address(state);c.emit('89c7');c.branch('e8','clock_update')
            c.emit('c7473c01000000c7471001000000')
            if force:
                c.address(0x13880);c.emit('c70002000000')
                c.address(public['Halp8254ClockInterrupt']['rva']);c.emit('89c2')
                c.address(public['HalpClockInterrupt']['rva']);c.emit('8910')
            c.branch('e8',native)
            c.address(0x130c4);c.emit('8138'+struct.pack('<I',reload).hex());c.branch('0f85','clock_invalid')
            c.emit('c7473801000000c7471000000000');c.branch('e8','clock_update')
            c.emit('c7473c00000000619dc3')
        replace('HalpInitializeClock','init_clock')
        # Reinitialization dispatch: retain original routine for wrapper calls.
        reinit=public.get('HalpReinitializeClock')
        if reinit:hook(o,reinit['rva'],c.labels['resume_clock'],'resume_clock')
        c.label('fixed_interval');c.emit('b8'+struct.pack('<I',increment).hex()+'c20400')
        replace('HalSetTimeIncrement','fixed_interval')
        # Every hardware tick extends the PIT epoch before normal accounting.
        irq=public['Halp8254ClockInterrupt']['rva']
        def irq_body(code,ins):
            code.emit('9c60');code.branch('e8','clock_update');code.emit('619d');code.data.extend(ins.bytes)
        changes.append(detour(o,c,irq,irq_body,'irq0_clock_sample'))
        port=next(e.address for e in o.pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name==b'READ_PORT_ULONG')
        for site in [0x961a,0x96c5,0x96e0,0x97ef,0xb740]:
            old=o.pe.get_data(site,5)
            assert old[:1]==b'\xe8' and site+5+struct.unpack('<i',old[1:])[0]==port
            assert bytes.fromhex('ff35bc3f0280') in o.pe.get_data(site-24,24)
            o.edit(site,old,b'\xe8'+struct.pack('<i',c.labels['pm_counter']-site-5),'pit_backed_pm_read')
    # Original source inventory only; injected emitters are deliberately excluded.
    from capstone import Cs,CS_ARCH_X86,CS_MODE_32
    decoder=Cs(CS_ARCH_X86,CS_MODE_32);decoder.skipdata=True
    original=pefile.PE(data=pinned(name));sites=[]
    for s in original.sections:
        if s.Characteristics&0x20000000:
            sites.extend(i.address for i in decoder.disasm(s.get_data()[:s.Misc_VirtualSize],s.VirtualAddress) if i.mnemonic=='rdtsc')
    for site in sites:
        exempt=next((label for a,b,label in skip if a<=site<b),None)
        if name=='ntoskrnl.exe' and public['KiInterruptTemplate']['rva']<=site<public['KiInterruptTemplateDispatch']['rva']+32:
            exempt='copied_interrupt_template_uses_global_ud'
        if exempt:changes.append({'site':hex(site),'kind':'unreachable_or_global_ud','reason':exempt});continue
        assert o.pe.get_data(site,2)==b'\x0f\x31',(name,hex(site))
        def cycles(code,ins):code.branch('e8','virtual_cycles')
        changes.append(detour(o,c,site,cycles,'rdtsc_100mhz'))
    payload=c.finish();assert len(payload)<0x18000
    result=o.finish(payload,name=b'.w7clk',writable=False)
    if local:result=append_state(result,state,128)
    result,gaps=normalize(result)
    names={'ntoskrnl.exe':'nt486krn.exe','halacpi.dll':'hal486.dll','winload.exe':'winload.exe',
        'bootmgr-app.exe':'bootmgr-app.exe','ntdll.dll':'ntdll.dll'}
    return write_binary(names[name],result,{'component':name,'parent_sha256':sha(raw),'labels':c.labels,
        'clock_rva':o.rva,'state_rva':state if local else None,'changes':changes,'edits':o.edits,
        'gap_removal':gaps,'qpc_hz':HZ,'synthetic_cycles_hz':CYCLES,'original_rdtsc_sites':len(sites)})

def main():
    parents=json.loads((REPORTS/'cpu-candidates.json').read_text())['components'];results={}
    for name in ['halacpi.dll','winload.exe','ntoskrnl.exe','ntdll.dll','bootmgr-app.exe']:
        results[name]=build(name,parents.get(name))
        record('clock-components.json',{'generated_utc':now(),'components':results,'runtime_validated':False})
        print(json.dumps({'component':name,'bytes':results[name]['bytes'],'rdtsc_sites':results[name]['original_rdtsc_sites']}),flush=True)

if __name__=='__main__':main()
