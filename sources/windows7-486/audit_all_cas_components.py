"""Audit PE code across all frozen r4 WIMs for CMPXCHG8B decoder coverage.

Operand alignment is dynamic and cannot be inferred from an opcode alone.
Linear disassembly can include embedded code-section data; any unsupported
form needs control-flow validation before a new emulation path is enabled.
"""
from media_common import *
from wim_read import Wim
from capstone import Cs,CS_ARCH_X86,CS_MODE_32
from collections import Counter

def main():
    assert REVISION=='r4'
    source=json.loads((R2/'wim-build.json').read_text());assert source['status']=='final_wims_integrated_verified'
    accepted={'f00fc70e','f00fc70f','f00fc74d00','0fc70e','0fc70f','0fc74d00'}
    extensions={'.exe','.dll','.sys','.drv','.ocx','.cpl','.acm','.tsp','.ax'}
    cache={};counts=Counter();images=[];decoder=Cs(CS_ARCH_X86,CS_MODE_32);decoder.skipdata=True
    output=R2/'all-components-cas-audit.json'
    def save(status):
        unsupported=[row for row in cache.values() if row.get('unsupported_sites')]
        result={'generated_utc':now(),'status':status,'source_revision':'r4 RC3 frozen inputs',
            'read_only_wims':True,'counts':dict(counts),'images':images,'accepted_encodings':sorted(accepted),
            'alignment_is_dynamic':True,'user_four_byte_fix_is_central':True,'kernel_four_byte_same_page_already_admitted':True,
            'linear_disassembly_reachability_not_proved':True,'unsupported_component_count':len(unsupported),
            'unsupported_components':unsupported,'components':list(cache.values())}
        output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    for wim in source['wims']:
        path=Path(wim['path']);before=(path.stat().st_size,path.stat().st_mtime_ns)
        for index in wim['indices']:
            image={'wim':wim['wim'],'index':index,'path':str(path),'source_sha256':wim['sha256'],'selected_files':0};images.append(image)
            with Wim(path) as opened:
                handle=opened.image(index)
                for item in opened.walk(handle):
                    if item['attrs']&16 or Path(item['path']).suffix.lower() not in extensions:continue
                    image['selected_files']+=1;counts['file_paths']+=1
                    alias={'wim':wim['wim'],'index':index,'path':item['path']};key=item['sha1']+':'+str(item['bytes'])
                    if key in cache:cache[key]['locations'].append(alias);continue
                    raw=opened.read(handle,item['path'],limit=256*1024*1024)
                    row={'sha1':item['sha1'],'sha256':sha(raw),'bytes':len(raw),'locations':[alias],'sites':[],'unsupported_sites':[]};cache[key]=row
                    if raw[:2]!=b'MZ':counts['not_pe']+=1;continue
                    try:pe=pefile.PE(data=raw,fast_load=True)
                    except pefile.PEFormatError:counts['not_pe']+=1;continue
                    row['machine']=hex(pe.FILE_HEADER.Machine)
                    if pe.FILE_HEADER.Machine!=0x14c:counts['non_x86_pe']+=1;continue
                    counts['unique_x86_pe']+=1
                    row['mode']='driver' if Path(item['path']).suffix.lower() in ['.sys','.drv'] else 'user_or_boot'
                    for section in pe.sections:
                        if not section.Characteristics&0x20000000:continue
                        code=section.get_data()[:section.Misc_VirtualSize]
                        if b'\x0f\xc7' not in code:continue
                        for rva,size,mnemonic,operands in decoder.disasm_lite(code,section.VirtualAddress):
                            if not mnemonic.endswith('cmpxchg8b'):continue
                            data=pe.get_data(rva,size).hex();site={'rva':rva,'bytes':data,'asm':mnemonic+' '+operands,'decoder_admitted':data in accepted}
                            row['sites'].append(site);counts['cx8_sites']+=1
                            if data not in accepted:row['unsupported_sites'].append(site);counts['unsupported_static_sites']+=1
                    if row['sites']:counts['components_with_cx8']+=1
                    if counts['unique_x86_pe']%100==0:
                        save('scanning');print(json.dumps({'wim':wim['wim'],'index':index,**dict(counts)}),flush=True)
            assert before==(path.stat().st_size,path.stat().st_mtime_ns),'A source WIM changed'
            save('scanning');print(json.dumps({'image_completed':image,'counts':dict(counts)}),flush=True)
    save('complete');print(json.dumps({'status':'complete','counts':dict(counts),'report':str(output)}),flush=True)

if __name__=='__main__':main()
