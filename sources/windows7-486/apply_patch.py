"""Apply the exact-input development patch to a NEW directory, offline.

Standard library only. Never writes source files, host registry, host BCD,
virtual-machine disks or Windows installation directories.
"""
from pathlib import Path
import argparse, hashlib, json, zipfile

def digest(data): return hashlib.sha256(data).hexdigest()

def apply(package, inputs, output):
    inputs=Path(inputs).resolve(strict=True);output=Path(output).resolve()
    if output.exists(): raise FileExistsError('Output must be a new directory: '+str(output))
    if output==inputs or inputs.is_relative_to(output): raise ValueError('Unsafe output directory')
    prepared=[]
    with zipfile.ZipFile(package) as z:
        metadata=json.loads(z.read('manifest.json'))
        assert metadata['format']=='windows7-486-exact-delta-v1'
        assert metadata['bootable_release'] is False
        for item in metadata['components']:
            name=item['source_name'];target=item['output_name']
            if Path(name).name!=name or Path(target).name!=target: raise ValueError('Invalid filename')
            raw=(inputs/name).read_bytes()
            if len(raw)!=item['source_bytes'] or digest(raw)!=item['source_sha256']:
                raise ValueError('Unsupported source (full hash required): '+name)
            result=bytearray(raw)
            end=0
            for edit in item['edits']:
                offset=edit['offset'];length=edit['length']
                assert offset>=end and length>0 and offset+length<=len(raw)
                data=z.read(edit['member']);assert len(data)==length
                result[offset:offset+length]=data;end=offset+length
            append=z.read(item['append_member'])
            result.extend(append)
            if len(result)!=item['output_bytes'] or digest(result)!=item['output_sha256']:
                raise ValueError('Output verification failed: '+target)
            prepared.append((target,bytes(result)))
    output.mkdir(parents=True,exist_ok=False)
    for name,data in prepared:
        with (output/name).open('xb') as f:f.write(data)
        assert digest((output/name).read_bytes())==digest(data)
    return metadata

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--patch',type=Path,default=Path(__file__).with_name('Windows7-486-r1-development.w7p'))
    p.add_argument('--input-dir',required=True,type=Path)
    p.add_argument('--output-dir',required=True,type=Path)
    a=p.parse_args();meta=apply(a.patch,a.input_dir,a.output_dir)
    print(json.dumps({'status':'development_components_created','components':len(meta['components']),
        'output':str(a.output_dir.resolve()),'bootable_release':False,'clean_install_validated':False}))

if __name__=='__main__':main()
