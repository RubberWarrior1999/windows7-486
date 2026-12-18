"""One offline Windows application, with separate pinned OS profiles."""
from pathlib import Path
import argparse
import json
import os
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', choices=('windows7','vista'))
    parser.add_argument('--source', type=Path, help='Original ISO or original extracted directory')
    parser.add_argument('--assets', type=Path, help='Hash-pinned GRUB/helper asset directory')
    parser.add_argument('--wimlib', type=Path, help='Path to the reference wimlib-imagex.exe')
    parser.add_argument('--work', type=Path, help='New workspace; never automatically deleted')
    parser.add_argument('--output', type=Path, help='New output ISO, outside workspace')
    parser.add_argument('--python-modules', type=Path, help='Optional existing pycdlib installation directory')
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--list-profiles', action='store_true')
    parser.add_argument('--self-test', action='store_true',help='Verify bundled resources, native APIs and hidden GUI; no ISO is built')
    parser.add_argument('--export-resources',type=Path,help='Export bundled boot resources, tools and licenses to a new directory')
    parser.add_argument('--report',type=Path,help='Write a JSON result (recommended for the windowed executable)')
    parser.add_argument('--results-root',type=Path,help='Optional parent for automatic results; defaults to Downloads/Legacy ISO Builder')
    parser.add_argument('--resume-master', type=Path, help='Resume only ISO mastering from a verified MASTER-INPUTS checkpoint')
    args = parser.parse_args()
    app = Path(__file__).resolve().parent
    frozen=bool(getattr(sys,'frozen',False))
    def result(data):
        if args.report:
            args.report.parent.mkdir(parents=True,exist_ok=True)
            args.report.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(data,indent=2))
    if args.self_test:
        from legacy_iso.standalone import self_test
        result(self_test(app));return 0
    if args.export_resources:
        from legacy_iso.standalone import export_resources
        result(export_resources(app,args.export_resources));return 0
    if args.list_profiles:
        rows=[]
        for p in sorted((app/'profiles').glob('*.json')):
            info=json.loads(p.read_text(encoding='utf-8'))
            if 'id' in info:
                print(info['id'],info['status'],info['display_name'])
                rows.append({k:info[k] for k in ('id','status','display_name')})
        if args.report:result({'profiles':rows})
        return 0
    if (app/'assets').is_dir() and args.assets is None:args.assets=app/'assets'
    if (app/'tools/wimlib/wimlib-imagex.exe').is_file() and args.wimlib is None:args.wimlib=app/'tools/wimlib/wimlib-imagex.exe'
    if args.gui or (frozen and not any((args.source,args.resume_master))):
        from legacy_iso.gui import start
        start(app, vars(args))
        return 0
    if args.python_modules:
        sys.path.insert(0,str(args.python_modules.resolve(strict=True)))
    if args.resume_master:
        if not args.output:parser.error('--output is required for --resume-master')
        from legacy_iso.engine import resume_master
        built=resume_master(app,args.resume_master,args.output)
        result(built['iso'])
        return 0
    if args.source and not args.work and not args.output:
        from legacy_iso.automatic import run
        built=run(app,args.source,args.results_root,expected_profile=args.profile)
        result({'iso':built['iso'],'automatic':built['automatic']})
        return 0
    if not all((args.source,args.assets,args.wimlib,args.work,args.output)):
        parser.error('--source, --assets, --wimlib, --work and --output are required')
    from legacy_iso.engine import Builder
    built=Builder(app,args.profile or 'windows7',args.source,args.assets,args.wimlib,args.work,args.output).run()
    result(built['iso'])
    return 0


if __name__=='__main__':
    for stream in ('stdout','stderr'):
        if getattr(sys,stream) is None:setattr(sys,stream,open(os.devnull,'w',encoding='utf-8'))
    try:
        raise SystemExit(main())
    except Exception as error:
        print(type(error).__name__+': '+str(error),file=sys.stderr)
        if '--report' in sys.argv:
            path=Path(sys.argv[sys.argv.index('--report')+1])
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps({'status':'failed','error':type(error).__name__+': '+str(error)},indent=2)+'\n',encoding='utf-8')
        elif getattr(sys,'frozen',False):
            from tkinter import messagebox
            messagebox.showerror('Legacy ISO Builder',str(error))
        raise SystemExit(1)
