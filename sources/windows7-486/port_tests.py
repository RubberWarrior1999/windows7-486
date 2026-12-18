"""Preserve the Vista differential tests, rebind sources and offsets to Win7."""
from common import *

def main():
    origin=WORKSPACE/'vista-486-plan-20261026/implementacion'
    records=[]
    for source,dest in [('test_vista_bridge.py','test_bridge.py'),('test_vista_kernel_cx8.py','test_kernel.py')]:
        p=origin/source;text=p.read_text(encoding='utf-8')
        text=text.replace('Vista','Windows 7').replace('VISTA486_KERNEL_CANDIDATE','WIN7486_KERNEL_CANDIDATE')
        if source=='test_vista_bridge.py':
            text=text.replace('import vista_symbols as vs',"from types import SimpleNamespace\nvs=SimpleNamespace(KERNEL=SOURCES/'ntoskrnl.exe',KERNEL_SHA=sha(pinned('ntoskrnl.exe')))")
            text=text.replace('import vista_cx8_bridge as bridge','import bridge')
            text=text.replace('import cx8_sites','import sites as cx8_sites')
            text=text.replace('import lfh_candidate',"lfh_candidate=SimpleNamespace(original_paths=lambda:[SOURCES/'ntdll.dll'])")
            text=text.replace("os.environ.get('WIN7486_KERNEL_CANDIDATE')","os.environ.get('WIN7486_KERNEL_CANDIDATE',str(CANDIDATES/'nt486krn.cx8.experimental.exe'))")
            text=text.replace("write_json('etapa3-pruebas-puente-vista.json'","write_json('cx8-user-tests.json'")
        else:
            text=text.replace('import test_vista_bridge as t','import test_bridge as t')
            text=text.replace("write_json('etapa3-pruebas-cx8-kernel.json'","write_json('cx8-kernel-tests.json'")
        output=ROOT/dest
        if output.exists(): assert output.read_text(encoding='utf-8')==text
        else: output.write_text(text,encoding='utf-8')
        records.append({'source':str(p),'source_sha256':sha(p.read_bytes()),'destination':dest,'sha256':sha(output.read_bytes())})
    report('test-provenance.json',{'generated_utc':now(),'files':records})
    print('Windows 7 native trap/IRETD and SEH3 tests prepared.')

if __name__=='__main__': main()
