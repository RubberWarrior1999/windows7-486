"""Private WIM/ISO build state, native wimlib and read-only WIMGAPI."""
from stage2lib import *
import subprocess,hashlib
WIMEXE=WORKSPACE/'vista-486-plan-20261026/herramientas-etapa9/wimlib-1.14.5/wimlib-imagex.exe'
MEDIA=R2/'media';MEDIA.mkdir(exist_ok=True)
OLD=WORKSPACE/'windows7-overdrive-acpi'

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def command(args,label,stdin=None):
    out=MEDIA/(label+'.stdout.txt');err=MEDIA/(label+'.stderr.txt')
    with out.open('wb') as a,err.open('wb') as b:
        run=subprocess.run([str(WIMEXE),*map(str,args)],input=stdin.encode('utf-8') if stdin else None,
                           stdout=a,stderr=b,timeout=3600)
    if run.returncode:raise RuntimeError(f'{label}: {run.returncode}; '+err.read_text(errors='replace')[-2000:])

def main():
    results=[]
    for name in ['boot','install']:
        p=OLD/'work/source/sources'/f'{name}.wim'
        before=(p.stat().st_size,p.stat().st_mtime_ns)
        command(['verify',p],f'source-{name}-verify')
        assert before==(p.stat().st_size,p.stat().st_mtime_ns)
        results.append({'path':str(p),'bytes':p.stat().st_size,'sha256':digest(p),'integrity':'pass'})
        record('source-wims.json',{'generated_utc':now(),'wims':results})
        print(json.dumps({'source_wim':name,'full_verify':'pass'}),flush=True)

if __name__=='__main__':main()
