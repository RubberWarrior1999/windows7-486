"""Adapt the reviewed global #UD decoder to the Windows 7 trap worker."""
from stage2lib import *

def main():
    source=WORKSPACE/'vista-486-plan-20261026/implementacion/vista_ud7.py'
    text=source.read_text(encoding='utf-8')
    body=text[text.index('    class Emitter('):]
    body=body.replace('legacy.vs.KERNEL_SHA',"sha(pinned('ntoskrnl.exe'))")
    header='''"""Windows 7 global CPUID/RDTSC/CX8 #UD backend, ordinary UP RAM only."""
from stage2lib import *
import bridge as legacy

ORIGINAL_BUILD=legacy.build
ORIGINAL_CODE=legacy.Code

def build(rva,cycle_rva):
    _,original=ORIGINAL_BUILD()
    syms=symbols('ntoskrnl.exe')
    valid=syms['MmIsAddressValid']['rva']
    probe=original['symbols']['ProbeForRead']
'''
    # The kernel worker now admits dword alignment only on a single page.
    # Existing worker guards remain in place after the generalized decoder.
    destination=ROOT/'global_ud.py'
    destination.write_text(header+body,encoding='utf-8')
    record('global-ud-provenance.json',{'source':str(source),'source_sha256':sha(source.read_bytes()),
        'destination':str(destination),'sha256':sha(destination.read_bytes()),'windows7_symbols_required':True})
    print('Global Win7 #UD emitter port prepared.')

if __name__=='__main__':main()
