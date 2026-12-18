"""Resolve selected saved stack addresses against exact stock binaries/PDBs."""
from pathlib import Path
import concurrent.futures,json,subprocess,sys
root=Path(__file__).resolve().parent
diag=root/'work/oobe-diagnosis'
login_mode='--login' in sys.argv
metadata_path=Path(sys.argv[sys.argv.index('--metadata')+1]) if '--metadata' in sys.argv else root/('runtime-20261021-logonui-ui-base.json' if login_mode else 'runtime-20261021-oobe-drivers.json')
report=json.loads(metadata_path.read_text(encoding='utf-8-sig'))
context=report['guest_ram_candidates'][0]['validated_process_lists'][0]
process=next(p for p in context['processes'] if p['name']==('winlogon.exe' if login_mode else 'msoobe.exe'))
requests={};locations=[]
def add(address,modules,origin):
    matches=[m for m in modules if int(m['base'],0)<=address<int(m['base'],0)+m['image_bytes']]
    if len(matches)!=1:return
    module=matches[0];name=module['name'].replace('\\','/').rsplit('/',1)[-1].lower()
    rva=address-int(module['base'],0)
    locations.append({'origin':origin,'address':hex(address),'image':name,'rva':hex(rva)})
    if name in ('ntoskrnl.exe','win32k.sys','msoobe.exe','msoobeui.dll','user32.dll','duser.dll','kernel32.dll','ntdll.dll','kernelbase.dll','winlogon.exe','logonui.exe','authui.dll','services.exe','rpcrt4.dll'):
        requests.setdefault(name,set()).add(rva)
for selected in ([p for p in context['processes'] if p['name'].lower() in ('winlogon.exe','logonui.exe','services.exe')] if login_mode else [process]):
    for thread in selected.get('threads',[]):
        for frame in thread.get('saved_user_ebp_chain',[]):add(int(frame['return_address'],0),selected.get('modules',[]),selected['name']+':'+str(thread['tid']))
for p in context['processes']:
    if p['name']=='csrss.exe' and not login_mode:
        for thread in p.get('threads',[]):
            if thread['tid']==816:
                for word in thread.get('saved_kernel_stack',{}).get('candidate_words',[]):add(int(word['value'],0),context['kernel_modules'],'csrss:816 candidate')
# Include main-thread frames from the later transition-page read.
if not login_mode:
    later=json.loads((root/'runtime-20261021-oobe-waits-transition.json').read_text(encoding='utf-8-sig'))
    main=next(p for p in later['guest_ram_candidates'][0]['validated_process_lists'][0]['processes'] if p['name']=='msoobe.exe')
    for thread in main['threads']:
        if thread['tid']==964:
            for frame in thread.get('saved_user_ebp_chain',[]):add(int(frame['return_address'],0),process['modules'],'msoobe:964 transition')
def resolve(pair):
    name,rvas=pair
    if name=='ntoskrnl.exe':args=[]
    else:
        matches=[p for p in diag.rglob('*') if p.is_file() and p.name.lower()==name]
        if len(matches)!=1:return name,{'error':'Binary absent'}
        args=['--image',str(matches[0])]
    result=subprocess.run([sys.executable,str(root/'kernel_types.py'),*args,'--resolve',*[hex(rva) for rva in sorted(rvas)]],capture_output=True,text=True,timeout=65)
    if result.returncode:return name,{'error':result.stderr[-1800:],'exit_code':result.returncode}
    return name,json.loads(result.stdout)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:resolved=dict(pool.map(resolve,requests.items()))
for location in locations:
    values=resolved.get(location['image'],{}).get('resolved',[])
    match=next((v for v in values if v['rva']==location['rva']),None)
    if match:location.update(symbol=match['symbol'],displacement=match['displacement'])
out={'saved_stack_not_guaranteed_live_unwind':True,'resolved':resolved,'locations':locations}
(diag/('resolved-login-stacks.json' if login_mode else 'resolved-stacks.json')).write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps({'images':{n:('ok' if 'resolved' in v else v.get('error')) for n,v in resolved.items()},'main_thread':[v for v in locations if (v['origin'].startswith(('winlogon.exe:','LogonUI.exe:')) if login_mode else v['origin']=='msoobe:964 transition')]},indent=2))
