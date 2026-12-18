"""Package the partial development stage, sources excluded, with exact hashes."""
from common import *
import zipfile

def main():
    validation=json.loads((REPORTS/'validation.json').read_text())
    delta=json.loads((REPORTS/'delta-roundtrip.json').read_text())
    rejection=json.loads((REPORTS/'package-rejection-tests.json').read_text())
    assert validation['status']=='isolated_development_stage_pass'
    assert delta['status']==rejection['status']=='pass'
    patch=ROOT/'Windows7-486-r1-development.w7p'
    assert sha(patch.read_bytes())==delta['package_sha256']
    files=sorted([ROOT/'README.md',ROOT/'inputs.json',patch,*ROOT.glob('*.py'),*REPORTS.glob('*.json')])
    files=[p for p in files if p.name!='release.json']
    output=WORKSPACE/'Windows7-486-r1-desarrollo.zip'
    checks={str(p.relative_to(ROOT)).replace('\\','/'):sha(p.read_bytes()) for p in files}
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in files:z.write(p,str(p.relative_to(ROOT)))
        z.writestr('MANIFEST-SHA256.txt',''.join(f'{digest}  {name}\n' for name,digest in checks.items()))
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        assert all(sha(z.read(name))==digest for name,digest in checks.items())
    digest=sha(output.read_bytes())
    output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n',encoding='ascii')
    report('release.json',{'created_utc':now(),'status':'partial_development_package_verified',
        'path':str(output),'sha256':digest,'bytes':output.stat().st_size,'members':len(checks)+1,
        'isolated_cases':validation['isolated_cases'],'original_pe_files_distributed':False,
        'source_pe_files_modified':False,'bootable_release':False,'clean_install_validated':False})
    print(json.dumps({'path':str(output),'bytes':output.stat().st_size,'sha256':digest,'members':len(checks)+1}))

if __name__=='__main__':main()
