"""Observe the owned VM's Setup processes; stop for OOBE, desktop, or a bugcheck.

Read-only guest-memory snapshots. Never send input or change the guest disk.
Keep the kernel watcher running separately to follow ASLR after guest reboots.
"""
from media_common import *
import time

def main():
    minutes=int(sys.argv[sys.argv.index('--minutes')+1]) if '--minutes' in sys.argv else 60
    assert 1<=minutes<=180
    deadline=time.monotonic()+minutes*60;errors=0;previous=set()
    while time.monotonic()<deadline:
        run=subprocess.run([sys.executable,str(ROOT/'read_progress.py'),'--compact'],capture_output=True,text=True,timeout=45)
        if run.returncode:
            errors+=1
            print(json.dumps({'utc':now(),'state':'guest transition or reader failure','consecutive_errors':errors,
                'detail':run.stderr[-800:]}),flush=True)
            if errors>=3:return
        else:
            errors=0;j=json.loads(run.stdout);snapshot=json.loads((R2/'runtime-progress.json').read_text())
            names=set(j['process_names']);workers=[p for p in snapshot['processes'] if p['name']=='drvinst.exe']
            result={'utc':j['utc'],'vm_pid':snapshot['pid'],'bugcheck':j['bugcheck'],
                'new_process_names':sorted(names-previous),'driver_installers':[p['UniqueProcessId'] for p in workers],
                'setup_running':'Setup.exe' in names or 'setup.exe' in names,
                'oobe_process_observed':'msoobe.exe' in names,'explorer_process_observed':'explorer.exe' in names}
            record('setup-observer-state.json',result)
            print(json.dumps(result),flush=True);previous=names
            if any(j['bugcheck']) or names.intersection(['msoobe.exe','explorer.exe']):return
        time.sleep(45)

if __name__=='__main__':main()
