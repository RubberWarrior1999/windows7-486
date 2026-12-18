"""Build the Windows executable from reviewed, hash-pinned resources."""
from pathlib import Path
import argparse
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys

APP=Path(__file__).resolve().parent
EXE_NAME='Legacy-ISO-Builder-0.1.1-win64'


def identity(path):
    raw=path.read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',type=Path,required=True,help='Resource directory, e.g. exported from the release executable')
    parser.add_argument('--wimlib',type=Path,required=True,help='wimlib-imagex.exe with its DLL and license files beside it')
    parser.add_argument('--licenses',type=Path,required=True,help='Reviewed runtime/license directory')
    parser.add_argument('--work',type=Path,required=True,help='New build directory outside the source checkout')
    args=parser.parse_args()
    work=args.work.resolve()
    if work.exists():parser.error('Build directory must be new')
    if work.is_relative_to(APP):parser.error('Keep executable build files outside source')
    from legacy_iso.util import check_file,within
    for name in ('windows7','vista'):
        p=json.loads((APP/'profiles'/(name+'.json')).read_text(encoding='utf-8'))
        check_file(args.wimlib,p['wimlib'])
        for name,row in p['assets'].items():check_file(within(args.assets,name),row)
    if importlib.metadata.version('pyinstaller')!='6.22.3':parser.error('Install the pinned build requirements')
    work.mkdir(parents=True)
    stage=work/'payload';stage.mkdir()
    for name in ('profiles','patches'):shutil.copytree(APP/name,stage/name)
    shutil.copytree(args.assets,stage/'assets')
    shutil.copytree(args.wimlib.parent,stage/'tools/wimlib',ignore=shutil.ignore_patterns('__pycache__','installed-files.json'))
    shutil.copytree(args.licenses,stage/'licenses')
    manifest={'format':'legacy-iso-executable-bundle-v1','files':{}}
    for path in sorted(stage.rglob('*')):
        if path.is_file():manifest['files'][path.relative_to(stage).as_posix()]=identity(path)
    (stage/'bundle-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    command=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--noupx',
        '--name',EXE_NAME,'--distpath',str(work/'dist'),'--workpath',str(work/'pyinstaller'),
        '--specpath',str(work),'--copy-metadata','pycdlib','--hidden-import','legacy_iso.engine',
        '--hidden-import','legacy_iso.gui','--hidden-import','legacy_iso.standalone',
        '--hidden-import','pycdlib','--paths',str(APP)]
    for name in ('profiles','patches','assets','tools','licenses','bundle-manifest.json'):
        command.extend(['--add-data',str(stage/name)+':'+('.' if name.endswith('.json') else name)])
    command.append(str(APP/'build_iso.py'))
    with (work/'pyinstaller.log').open('w',encoding='utf-8') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    exe=work/'dist'/(EXE_NAME+'.exe')
    receipt={'executable':exe.name,**identity(exe),'pyinstaller':'6.22.3','pycdlib':'1.22.0',
             'python':sys.version.split()[0],'frozen_bundle_files':len(manifest['files'])}
    (work/'build-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
