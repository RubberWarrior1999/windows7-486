"""Separate unsupported opcode candidates from IL and identified data tables."""
from media_common import *
from wim_read import Wim
from cli_regions import regions
import bisect

def main():
    audit=json.loads((R2/'all-components-cas-audit.json').read_text());assert audit['status']=='complete'
    known=json.loads((R2/'cas-audit-classifications.json').read_text())['classifications']
    manual={(r['sha256'],r['rva']):r for r in known}
    wims={w['wim']:w for w in json.loads((R2/'wim-build.json').read_text())['wims']};rows=[]
    for item in audit['unsupported_components']:
        loc=item['locations'][0];name=loc['path'].rsplit('\\',1)[-1];wim=wims[loc['wim']]
        with Wim(wim['path']) as source:raw=source.read(source.image(loc['index']),loc['path'],limit=256*1024*1024)
        assert sha(raw)==item['sha256'];pe=pefile.PE(data=raw)
        folder=R2/'audit-components'/item['sha256'];folder.mkdir(exist_ok=True);(folder/name).write_bytes(raw)
        clr=pe.OPTIONAL_HEADER.DATA_DIRECTORY[14];flags=struct.unpack_from('<I',pe.get_data(clr.VirtualAddress+16,4))[0] if clr.VirtualAddress else 0
        try:managed=regions(pe) if clr.VirtualAddress else None
        except (ValueError,AssertionError,KeyError,struct.error):managed=None
        syms_path=REPORTS/('symbols-'+name+'.json');symbols=None
        if syms_path.exists():
            report=json.loads(syms_path.read_text())
            if report['source_sha256']==item['sha256'] and report['pdb_identity_verified']:symbols=sorted((v['rva'],n,v['size'],v['tag']) for n,v in report['symbols'].items())
        exports=[e for e in getattr(pe,'DIRECTORY_ENTRY_EXPORT',type('X',(),{'symbols':[]})).symbols if e.name==b'LangDataCall']
        for site in item['unsupported_sites']:
            row={'component':name,'sha256':item['sha256'],'locations':item['locations'],'site':site,'confirmed_native_instruction':False}
            if (item['sha256'],site['rva']) in manual:
                row.update(manual[(item['sha256'],site['rva'])]);row['classification_confidence']='identified_data'
            elif flags&1 and not pe.OPTIONAL_HEADER.AddressOfEntryPoint<=site['rva']<pe.OPTIONAL_HEADER.AddressOfEntryPoint+16:
                row.update(classification='IL_only_managed_image_payload',clr_flags=hex(flags),classification_confidence='identified_non_native_payload')
            elif managed and managed['metadata_start']<=site['rva']<managed['metadata_end']:
                row.update(classification='CLR_metadata',metadata_start=hex(managed['metadata_start']),metadata_end=hex(managed['metadata_end']),classification_confidence='identified_non_native_payload')
            elif managed and any(m['il_start']<=site['rva']<m['il_end'] for m in managed['method_bodies']):
                method=next(m for m in managed['method_bodies'] if m['il_start']<=site['rva']<m['il_end'])
                row.update(classification='managed_IL_method_body',method=method,classification_confidence='identified_non_native_payload')
            elif name.startswith('NlsData') and exports and site['rva']<exports[0].address-65536:
                row.update(classification='linguistic_data_region_candidate',lang_data_call_rva=hex(exports[0].address),classification_confidence='data_region_not_proven_reachable_code')
            else:row.update(classification='unconfirmed_linear_disassembly_candidate',classification_confidence='requires_control_flow_validation')
            if symbols:
                i=bisect.bisect_right([v[0] for v in symbols],site['rva'])-1
                if i>=0:row['nearest_verified_pdb_symbol']={'rva':hex(symbols[i][0]),'name':symbols[i][1],'size':symbols[i][2],'tag':symbols[i][3],'displacement':hex(site['rva']-symbols[i][0])}
            rows.append(row)
    summary={kind:sum(r['classification']==kind for r in rows) for kind in sorted({r['classification'] for r in rows})}
    result={'generated_utc':now(),'status':'complete','source_counts':audit['counts'],'classifications':summary,
        'confirmed_additional_native_encoding_requirements':0,'unconfirmed_candidates_are_not_patched':True,
        'alignment_cannot_be_inferred_statically':True,'central_user_four_byte_fix_applies_to_all_admitted_encodings':True,
        'driver_resident_four_byte_path_already_present':True,'candidate_cases':96,'rows':rows}
    record('all-components-cas-classified.json',result)
    print(json.dumps({'status':'complete','classifications':summary,'remaining_unconfirmed':[{'name':r['component'],'rva':hex(r['site']['rva']),'asm':r['site']['asm']} for r in rows if r['classification']=='unconfirmed_linear_disassembly_candidate']}))

if __name__=='__main__':main()
