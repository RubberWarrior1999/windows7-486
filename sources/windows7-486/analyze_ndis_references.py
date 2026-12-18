"""Find retained miniport pointers in a frozen RAM capture (heuristic owners)."""
from common import *
from collections import defaultdict

def main():
    label=sys.argv[1];assert label and all(c.isalnum() or c in '-_' for c in label)
    work=ROOT/'r4';proof=json.loads((work/(label+'-ram.json')).read_text())
    raw=Path(proof['path']).read_bytes();assert sha(raw)==proof['sha256']
    state=json.loads((work/(label+'-state.json')).read_text());directory=int(proof['page_directory'],16)
    aliases=defaultdict(list)
    def word(at):return struct.unpack_from('<I',raw,at)[0]
    for i in range(512,1024):
        pde=word(directory+i*4)
        if not pde&1:continue
        if pde&0x80:
            for n in range(1024):aliases[(pde&0xffc00000)+n*4096].append((i<<22)+n*4096)
            continue
        table=pde&0xfffff000
        if table+4096>len(raw):continue
        for n in range(1024):
            pte=word(table+n*4)
            if pte&1 or pte&0xc00==0x800:aliases[pte&0xfffff000].append((i<<22)+(n<<12))
    result={'generated_utc':now(),'snapshot_sha256':proof['sha256'],'read_only':True,
        'candidate_owners_are_heuristic':True,'miniports':[]}
    for mini in state.get('ndis_remove_wait',[]):
        address=int(mini['miniport'],16);entries=[];start=0;needle=struct.pack('<I',address)
        while True:
            pos=raw.find(needle,start)
            if pos<0:break
            start=pos+4
            if pos%4:continue
            virtual=[hex(v+(pos&4095)) for v in aliases.get(pos&~4095,[])]
            if not virtual:continue
            tag=None;header=None;at=pos&~4095
            while at<=pos and at+8<len(raw):
                size=raw[at+2]*8
                if not size or at+size>(pos&~4095)+4096:break
                if at<=pos<at+size:
                    candidate=raw[at+4:at+8]
                    if all(32<=b<127 for b in candidate):tag=candidate.decode();header=at
                    break
                at+=size
            entries.append({'physical':hex(pos),'virtual_aliases':virtual[:8],'pool_tag_candidate':tag,
                'offset_from_pool_header':hex(pos-header) if header is not None else None,
                'nearby_dwords':[hex(word(at)) for at in range(max(0,pos-16),pos+20,4)]})
        result['miniports'].append({'miniport':hex(address),'driver':mini['driver_name'],'references':entries})
    (work/(label+'-pointer-owners.json')).write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))

if __name__=='__main__':main()
