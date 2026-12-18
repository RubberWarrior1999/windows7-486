"""Restore exact frozen r3 binaries from matching original files, offline.

Standard library only. Inputs are never modified. A new output directory is
required. This restores components, not a complete Windows installation.
"""
from pathlib import Path
import argparse,hashlib,json,zipfile,zlib

def sha(data):return hashlib.sha256(data).hexdigest()
def restore(package,inputs,output):
    inputs=Path(inputs).resolve(strict=True);output=Path(output).resolve()
    assert not output.exists(),'Output directory must be new'
    assert output!=inputs and not inputs.is_relative_to(output)
    prepared=[]
    with zipfile.ZipFile(package) as z:
        manifest=json.loads(z.read('manifest.json'));assert manifest['format']=='windows7-486-r3-xor-v1'
        for row in manifest['components']:
            assert Path(row['source_name']).name==row['source_name']
            assert Path(row['output_name']).name==row['output_name']
            raw=(inputs/row['source_name']).read_bytes()
            assert len(raw)==row['source_bytes'] and sha(raw)==row['source_sha256'],row['source_name']
            n=row['output_bytes'];delta=zlib.decompress(z.read(row['delta_member']))
            assert len(delta)==n
            base=raw[:n].ljust(n,b'\0');result=bytes(a^b for a,b in zip(base,delta))
            assert sha(result)==row['output_sha256'],row['output_name']
            prepared.append((row['output_name'],result))
    assert len({name for name,_ in prepared})==len(prepared)
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in prepared:
        with (output/name).open('xb') as f:f.write(raw)
        assert sha((output/name).read_bytes())==sha(raw)
    return manifest
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--patch',type=Path,default=Path(__file__).with_name('Windows7-486-r3-componentes.w7p'))
    p.add_argument('--input-dir',required=True,type=Path);p.add_argument('--output-dir',required=True,type=Path)
    a=p.parse_args();m=restore(a.patch,a.input_dir,a.output_dir)
    print(json.dumps({'status':'pass','components':len(m['components']),'output':str(a.output_dir),'full_install_validated':False}))
if __name__=='__main__':main()
