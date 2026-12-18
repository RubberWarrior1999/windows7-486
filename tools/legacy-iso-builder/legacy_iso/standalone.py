"""Diagnostics and exports for the frozen distribution, never for installed guests."""
from pathlib import Path
import ctypes
import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import zipfile
from .util import check_file, within
from .profile import validate


def verify_bundle(app):
    manifest=json.loads((app/'bundle-manifest.json').read_text(encoding='utf-8'))
    for name,row in manifest['files'].items():check_file(within(app,name),row)
    return manifest


def self_test(app):
    manifest=verify_bundle(app)
    import pycdlib
    version=importlib.metadata.version('pycdlib')
    if version!='1.22.0':raise ValueError('Expected bundled pycdlib 1.22.0')
    names=[];packages=set();supported_editions={}
    for name in ('windows7','vista'):
        p=validate(json.loads((app/'profiles'/(name+'.json')).read_text(encoding='utf-8')))
        from .editions import load,expand
        p=validate(expand(p,load(app,p)))
        supported_editions[name]=[i.get('edition_id','Ultimate')for i in p['images']['486']if i['wim']=='install']
        for asset,row in p['assets'].items():check_file(within(app/'assets',asset),row)
        for package,row in p['packages'].items():
            path=within(app,row['path']);check_file(path,row)
            packages.add(row['path'])
            with zipfile.ZipFile(path) as z:
                if z.testzip() is not None:raise ValueError('Corrupt patch package')
        check_file(app/'tools/wimlib/wimlib-imagex.exe',p['wimlib'])
        names.append(p['display_name'])
    for name in ('offreg.dll','wimgapi.dll'):
        ctypes.WinDLL(str(Path(os.environ['WINDIR'])/'System32'/name))
    completed=subprocess.run([str(app/'tools/wimlib/wimlib-imagex.exe'),'--version'],
        capture_output=True,text=True,encoding='utf-8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    if '1.14.5' not in completed.stdout:raise ValueError('Unexpected wimlib version')
    probe={}
    from .gui import start
    def inspect(ui):
        if len(ui['profiles'])!=2 or not ui['bundled']:raise ValueError('Incomplete frozen GUI')
        if set(ui['values'])!={'source'} or ui['selector'] is not None:raise ValueError('Expected ISO-only automatic GUI')
        probe['gui_initialized']=True
        probe['tcl_version']=ui['window'].tk.call('info','patchlevel')
    start(app,probe=inspect)
    if not probe.get('gui_initialized'):raise ValueError('GUI probe failed')
    return {'status':'pass','frozen':bool(getattr(sys,'frozen',False)),
            'embedded_python':sys.version.split()[0],'pycdlib':version,'profiles':names,
            'bundled_files_verified':len(manifest['files']),'wimlib':'1.14.5',**probe,
            'embedded_patch_packages_verified':len(packages),
            'supported_editions':supported_editions,
            'GUI_requires_only_original_ISO':True,
            'host_registry_or_BCD_modified':False,'ISO_built':False,'VM_started':False}


def export_resources(app,target):
    verify_bundle(app)
    target=Path(target).resolve()
    if target.exists() or target.is_relative_to(app.resolve()):raise ValueError('Choose a new export directory outside the app')
    target.mkdir(parents=True)
    for name in ('assets','tools','licenses'):
        shutil.copytree(app/name,target/name)
    return {'status':'exported','directory':str(target),'Windows_ISO_or_installed_disk_included':False}
