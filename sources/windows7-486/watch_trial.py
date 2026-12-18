"""Bounded read-only observer for our disposable 486 VM."""
from media_common import *
import time

def main():
    minutes=int(sys.argv[sys.argv.index('--minutes')+1]) if '--minutes' in sys.argv else 20
    assert 1<=minutes<=180
    deadline=time.monotonic()+60*minutes
    while time.monotonic()<deadline:
        # Once located, read the small known state blocks instead of rescanning
        # all process allocations during a CPU-heavy WIM application.
        have_ram=(R2/'runtime-ram.json').exists()
        if have_ram:
            scan=json.loads((R2/'runtime-ram.json').read_text())
            control_path=R2/'runtime-cpu-control.json'
            control=json.loads(control_path.read_text()) if control_path.exists() else {}
            # A BIOS-time scan is legitimately empty. Locate RAM again when
            # the CPU subsequently enters the installed kernel after reboot.
            if not scan.get('guest_ram_candidates') and control.get('kernel_base_hint'):
                have_ram=False
        scripts=([('observe_trial.py',['ram'])] if not have_ram else [])+[('read_cpu_control.py',['--kernel']),('read_runtime.py',[])]
        failed=False
        for script,args in scripts:
            p=subprocess.run([sys.executable,str(ROOT/script),*args],capture_output=True,timeout=180)
            if p.returncode:
                print(json.dumps({'utc':now(),'state':'refreshing observation after guest transition',
                    'reader':script,'message':p.stderr.decode(errors='replace')[-500:]}),flush=True)
                scan=subprocess.run([sys.executable,str(ROOT/'observe_trial.py'),'ram'],capture_output=True,timeout=180)
                if scan.returncode:raise RuntimeError(scan.stderr.decode(errors='replace')[-2400:])
                failed=True;break
        if failed:time.sleep(20);continue
        if not p.stdout.lstrip().startswith(b'{'):
            print(json.dumps({'utc':now(),'state':p.stdout.decode(errors='replace').strip()}),flush=True)
            time.sleep(20);continue
        result=json.loads((R2/'runtime-state.json').read_text())
        images=result['images'];bug=images.get('ntoskrnl.exe',{}).get('bugcheck_data')
        hal=images.get('halacpi.dll',{});pit=hal.get('paired_pit_state')
        print(json.dumps({'utc':now(),'images':list(images),'bugcheck':bug,
            'pit_owned':pit[14] if pit else None,'pit_ticks':pit[2] if pit else None,
            'system_ticks':images.get('ntoskrnl.exe',{}).get('KeTickCount'),
            'exception':result.get('phase0_exception')}),flush=True)
        if bug and bug[0]:break
        time.sleep(20)

if __name__=='__main__':main()
