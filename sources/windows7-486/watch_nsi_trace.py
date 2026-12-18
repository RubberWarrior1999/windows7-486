"""Observe native NSI lock calls in the owned DX4 diagnostic trial."""
from media_common import *
import time

def main():
    minutes=int(sys.argv[sys.argv.index('--minutes')+1]) if '--minutes' in sys.argv else 45
    assert 1<=minutes<=180
    deadline=time.monotonic()+minutes*60;errors=0
    while time.monotonic()<deadline:
        run=subprocess.run([sys.executable,str(ROOT/'read_progress.py'),'--nsi-trace','--compact'],capture_output=True,text=True,timeout=60)
        if run.returncode:
            errors+=1;print(json.dumps({'utc':now(),'reader_error':run.stderr[-500:],'consecutive':errors}),flush=True)
            if errors>=3:return
        else:
            errors=0;state=json.loads((R2/'runtime-progress.json').read_text());trace=state.get('nsi_lock_trace')
            names=[p['name'] for p in state['processes']]
            summary={'utc':state['observed_utc'],'vm_pid':state['pid'],'bugcheck':state['bugcheck'],
                'nsi_pid':trace['pid'] if trace else None,'trace_count':trace['count'] if trace else None,
                'module':state.get('nsi_trace_module'),
                'last_calls':trace['entries'][-4:] if trace else [],'oobe':'msoobe.exe' in names}
            record('nsi-observer-state.json',summary)
            print(json.dumps(summary),flush=True)
            if any(state['bugcheck']) or summary['oobe']:return
        time.sleep(40)

if __name__=='__main__':main()
