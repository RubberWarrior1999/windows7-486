"""Create a small exact-input delta and independently reconstruct every output."""
from common import *
import tempfile, zipfile
import apply_patch

def main():
    rows=json.loads((REPORTS/'cpu-candidates.json').read_text())['components']
    assert len(rows)==5 and all(not r['deferred'] for r in rows.values())
    validation=json.loads((REPORTS/'validation.json').read_text())
    assert validation['status']=='isolated_development_stage_pass'
    checked={r['sha256'] for r in validation['components']}
    assert all(row['sha256'] in checked for row in rows.values())
    package=ROOT/'Windows7-486-r1-development.w7p'
    metadata={'format':'windows7-486-exact-delta-v1','created_utc':now(),
        'base':'Windows 7 SP1 x86 6.1.7601.17514','status':'development_components_only',
        'bootable_release':False,'clean_install_validated':False,
        'remaining':['RDTSC and timing units, HAL clock and early loader/BOOTMGR',
            'CPU admission, drivers and copied code, signature acceptance, WIM/BCD propagation',
            'native clean installation, OOBE, desktop and restart'],
        'components':[]}
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for index,(name,row) in enumerate(rows.items()):
            raw=pinned(name);result=Path(row['path']).read_bytes()
            assert sha(result)==row['sha256'] and len(result)>=len(raw)
            edits=[];cursor=0
            while cursor<len(raw):
                if raw[cursor]==result[cursor]:cursor+=1;continue
                start=cursor
                while cursor<len(raw) and raw[cursor]!=result[cursor]:cursor+=1
                member=f'data/{index}/{len(edits)}.bin';z.writestr(member,result[start:cursor])
                edits.append({'offset':start,'length':cursor-start,'member':member})
            append=f'data/{index}/append.bin';z.writestr(append,result[len(raw):])
            metadata['components'].append({'source_name':name,'source_bytes':len(raw),'source_sha256':sha(raw),
                'output_name':Path(row['path']).name,'output_bytes':len(result),'output_sha256':sha(result),
                'edits':edits,'append_member':append})
        z.writestr('manifest.json',json.dumps(metadata,indent=2)+'\n')
    with tempfile.TemporaryDirectory(prefix='w7486-roundtrip-') as temp:
        apply_patch.apply(package,SOURCES,Path(temp)/'outputs')
        for item in metadata['components']:
            assert sha((Path(temp)/'outputs'/item['output_name']).read_bytes())==item['output_sha256']
    report('delta-roundtrip.json',{'generated_utc':now(),'status':'pass','components':5,
        'package':str(package),'package_sha256':sha(package.read_bytes()),'bytes':package.stat().st_size,
        'reconstructed_every_output_exactly':True,'source_files_modified':False,'bootable_release':False})
    print(json.dumps({'status':'exact_delta_roundtrip_pass','bytes':package.stat().st_size,'components':5}))

if __name__=='__main__':main()
