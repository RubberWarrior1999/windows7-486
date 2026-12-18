"""Decode a read-only benchmark VM snapshot and compare identical CAS loops."""
from media_common import *
import statistics,csv,io

def main():
    assert REVISION=='r6' and R2 in (ROOT/'r6/benchmark',ROOT/'r6/benchmark-full')
    meta=json.loads((R2/'driver.json').read_text());snapshot=json.loads((R2/'bench-measurement-ram.json').read_text())
    state=json.loads((R2/'bench-measurement-state.json').read_text());proof=json.loads((R2/'trial-process.json').read_text())
    assert snapshot['pid']==state['pid']==proof['pid'] and snapshot['created_filetime']==proof['created_filetime']
    data=Path(snapshot['path']).read_bytes();assert len(data)==snapshot['bytes'] and sha(data)==snapshot['sha256']
    directory=int(state['page_directory'],16)
    def pd(at):return struct.unpack_from('<I',data,at)[0]
    def read(at,size):
        out=bytearray()
        while size:
            count=min(size,4096-(at&4095));pde=pd(directory+(at>>22)*4)
            if not pde&1:raise ValueError('Missing PDE')
            if pde&128:physical=(pde&0xffc00000)+(at&0x3fffff)
            else:
                pte=pd((pde&0xfffff000)+((at>>12)&1023)*4)
                if not pte&1:raise ValueError('Missing benchmark PTE')
                physical=(pte&0xfffff000)+(at&4095)
            assert 0<=physical<=len(data)-count
            out.extend(data[physical:physical+count]);at+=count;size-=count
        return bytes(out)
    module=next((m for m in state['modules'] if m['name'].lower()=='w7casbench.sys'),None)
    if not module:raise ValueError('Benchmark driver not loaded yet')
    base=int(module['base'],16);binary=(R2/'w7casbench.sys').read_bytes();assert sha(binary)==meta['sha256']
    pe=pefile.PE(data=binary);assert module['bytes']==pe.OPTIONAL_HEADER.SizeOfImage
    assert read(base+meta['labels']['trap'],5)==b'\xf0\x0f\xc7\x0f\xc3'
    assert read(base+meta['labels']['dispatch'],32)==pe.get_data(meta['labels']['dispatch'],32)
    if meta.get('includes_site_detour'):
        for label in ('direct_site','direct_trampoline'):
            assert read(base+meta['labels'][label],5)==pe.get_data(meta['labels'][label],5)
    report=read(base+meta['report_rva'],0x80+len(meta['rows'])*32)
    assert report[:8]==b'W7CASBM1'
    version,count,status,completed=struct.unpack_from('<4I',report,8);frequency=struct.unpack_from('<Q',report,24)[0]
    if status!=2:raise ValueError(f'Benchmark status={status}, completed={completed}/{count}')
    assert version==1 and count==completed==len(meta['rows']) and frequency>0
    software,native,fallback=struct.unpack('<3I',read(base+meta['state_rva']+4,12))
    assert software==meta['iterations']*count//2 and native==fallback==0
    samples=[]
    for i,expected in enumerate(meta['rows']):
        direct,success,offset,n,ticks=struct.unpack_from('<4IQ',report,0x80+i*32)
        assert (direct,success,offset,n)==(int(expected['direct']),int(expected['success']),expected['offset'],meta['iterations']) and ticks>0
        samples.append({**expected,'ticks':ticks,'qpc_frequency':frequency,'guest_ns_per_operation':ticks*1e9/frequency/n})
    summary=[]
    for offset in (0,4):
        for success in (True,False):
            direct=[s['guest_ns_per_operation'] for s in samples if s['offset']==offset and s['success']==success and s['direct']]
            ud=[s['guest_ns_per_operation'] for s in samples if s['offset']==offset and s['success']==success and not s['direct']]
            a=statistics.median(direct);b=statistics.median(ud)
            summary.append({'alignment':8 if offset==0 else 4,'comparison':'equal' if success else 'different',
                'direct_guest_ns_median':a,'UD_guest_ns_median':b,'UD_over_direct_ratio':b/a,
                'time_reduction_percent':100*(1-a/b),'direct_min':min(direct),'direct_max':max(direct),'UD_min':min(ud),'UD_max':max(ud)})
    drivers=json.loads((ROOT/'r6/direct-driver-components.json').read_text());sizes=[]
    for row in drivers['components']:
        if not row['changes']:continue
        before=Path(row['source']).read_bytes();after=Path(row['path']).read_bytes();a=pefile.PE(data=before);b=pefile.PE(data=after)
        added=[s for s in b.sections if s.Name.rstrip(b'\0') in (b'.w7dcas',b'.w7time')]
        sizes.append({'driver':row['name'],'original_file_bytes':len(before),'patched_file_bytes':len(after),'file_delta_bytes':len(after)-len(before),
            'image_virtual_delta_bytes':b.OPTIONAL_HEADER.SizeOfImage-a.OPTIONAL_HEADER.SizeOfImage,
            'new_nonpageable_sections_page_rounded_bytes':sum(align(s.Misc_VirtualSize,4096) for s in added)})
    result={'status':'measured','includes_site_detour':meta.get('includes_site_detour',False),'observed_utc':snapshot['observed_utc'],'process':proof,'benchmark_driver_sha256':meta['sha256'],
        'snapshot_sha256':snapshot['sha256'],'benchmark_iso':json.loads((R2/'media.json').read_text())['iso'],
        'CPU':'86Box 6.0 Intel DX4 100 MHz interpreter, one CPU, non-PAE','qpc_frequency':frequency,
        'case_count':count,'iterations_per_case':meta['iterations'],'total_CAS_operations':count*meta['iterations'],
        'direct_software_calls':software,'direct_native_calls':native,'direct_fallback_calls':fallback,'bugcheck':state['bugcheck'],
        'summary':summary,'samples':samples,'driver_storage':sizes,'storage_totals':{k:sum(r[k] for r in sizes) for k in ['file_delta_bytes','image_virtual_delta_bytes','new_nonpageable_sections_page_rounded_bytes']},
        'limits':['Guest emulated QPC time, not host wall time or physical 486 silicon.','Same loop setup and result checks are included in both paths.',
            'Full-detour variant includes a representative entry JMP, EDI save/move/restore, dispatcher call and RET; site-specific displaced branches vary.',
            'First direct batch includes one-time CPU-cache initialization; medians use five interleaved samples.',
            'This measures kernel CAS64 on admitted RAM; it does not measure overall Windows speed, all drivers, or boot time.',
            'Page-rounded section bytes are an image layout estimate, not a working-set measurement.'],
        'release_installer_or_user_disk_modified':False}
    (R2/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=list(samples[0]));writer.writeheader();writer.writerows(samples)
    (R2/'samples.csv').write_text(stream.getvalue(),encoding='utf-8-sig')
    print(json.dumps({'status':'measured','qpc_frequency':frequency,'summary':summary,'storage_totals':result['storage_totals']}))

if __name__=='__main__':main()
