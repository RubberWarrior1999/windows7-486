"""Read the retained RC3 RAM snapshot; never attach to or modify a guest."""
from common import *
import bisect

def main():
    work=ROOT/'r4';label=sys.argv[1] if len(sys.argv)>1 else 'rc3-pnp-wait'
    assert label and all(c.isalnum() or c in '-_' for c in label)
    proof=json.loads((work/(label+'-ram.json')).read_text())
    raw=Path(proof['path']).read_bytes();assert len(raw)==proof['bytes'] and sha(raw)==proof['sha256']
    state=json.loads((work/(label+'-state.json')).read_text())
    assert state['pid']==proof['pid'];directory=int(proof['page_directory'],16)
    ndis=json.loads((REPORTS/'symbols-ndis.sys.json').read_text());kernel=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())
    def pd(address):return struct.unpack_from('<I',raw,address)[0]
    def translate(address):
        pde=pd(directory+(address>>22)*4);assert pde&1
        if pde&0x80:return (pde&0xffc00000)+(address&0x3fffff)
        pte=pd((pde&0xfffff000)+((address>>12)&1023)*4)
        assert pte&1 or pte&0xc00==0x800,'Page unavailable in snapshot'
        return (pte&0xfffff000)+(address&4095)
    def vr(address,length):
        out=bytearray()
        while length:
            count=min(length,4096-(address&4095));offset=translate(address)
            assert offset+count<=len(raw);out.extend(raw[offset:offset+count]);address+=count;length-=count
        return bytes(out)
    def vd(address):return struct.unpack('<I',vr(address,4))[0]
    def fields(address,typename,selection):
        layout=ndis['types'][typename]['members']
        return {name:hex(vd(address+layout[name]['offset'])) for name in selection}
    result={'generated_utc':now(),'snapshot_sha256':proof['sha256'],'read_only':True,'snapshot_not_atomic':True,'miniports':[]}
    ml=ndis['types']['_NDIS_MINIPORT_BLOCK']['members']
    for item in state.get('ndis_remove_wait',[]):
        mini=int(item['miniport'],16);row={'miniport':item,'timers':{}}
        row['reference']=fields(mini+ml['Ref']['offset'],'_ULONG_REFERENCE',['SpinLock','ReferenceCount'])
        row['reference']['closing']=vr(mini+ml['Ref']['offset']+ndis['types']['_ULONG_REFERENCE']['members']['Closing']['offset'],1)[0]
        for name in ['WakeUpDpcTimer','MediaDisconnectTimer','RestoreStackTimer']:
            address=mini+ml[name]['offset'];nt=ndis['types']['_NDIS_TIMER']['members']
            timer=address+nt['Timer']['offset'];dpc=address+nt['Dpc']['offset']
            tl=ndis['types']['_KTIMER']['members'];t=fields(timer,'_KTIMER',['Dpc','Period'])
            t.update(address=hex(timer),header_raw=vr(timer,16).hex(),due_time=hex(struct.unpack('<Q',vr(timer+tl['DueTime']['offset'],8))[0]),
                list_links=[hex(v) for v in struct.unpack('<II',vr(timer+tl['TimerListEntry']['offset'],8))],
                dpc=fields(dpc,'_KDPC',['DeferredRoutine','DeferredContext','DpcData','SystemArgument1','SystemArgument2']))
            row['timers'][name]=t
        row['additional_fields']=fields(mini,'_NDIS_MINIPORT_BLOCK',['Flags','MiniportAdapterContext','DriverHandle','RestoreStackBindRefCount','CheckForHangSeconds','CFHangTicks',
            'ProcessingOpen','TimerQueue','WakeUpTimerEvent','AsyncOpCompletionEvent','AsyncOpCompletionStatus','DevicePowerStateWorkItem',
            'SystemPowerStateWorkItem','DeleteMiniportWorkItem'])
        result['miniports'].append(row)
    base=int(proof['kernel_base'],16);pub=kernel['symbols'];prcb=vd(base+pub['KiProcessorBlock']['rva'])
    # Addresses are taken from this exact kernel's KeQueryInterruptTime body.
    low,high,high2=struct.unpack('<III',vr(0xffdf0008,12));assert high==high2
    result['interrupt_time_100ns']=(high<<32)|low
    result['interrupt_time_seconds']=result['interrupt_time_100ns']/10000000
    result['clock_globals']={name:vd(base+pub[name]['rva']) for name in ['KeTickCount','KeTimeIncrement','KeMaximumIncrement']}
    layout=kernel['types']['_KPRCB']['members'];dd=kernel['types']['_KDPC_DATA'];result['dpc_queues']=[]
    for index in range(2):
        address=prcb+layout['DpcData']['offset']+index*dd['bytes'];members=dd['members']
        result['dpc_queues'].append({'index':index,'address':hex(address),
            'queue_depth':vd(address+members['DpcQueueDepth']['offset']),
            'dpc_count':vd(address+members['DpcCount']['offset']),
            'list_links':[hex(v) for v in struct.unpack('<II',vr(address+members['DpcListHead']['offset'],8))]})
    output='pnp-snapshot-timers.json' if label=='rc3-pnp-wait' else label+'-timers.json'
    (work/output).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
