"""Freeze read-only WIM and memory-only Offreg access for private guest hives."""
from stage2lib import *

def main():
    origin=WORKSPACE/'vista-486-plan-20261026/implementacion'
    text=(origin/'wim_read7.py').read_text(encoding='utf-8')
    text=text.replace("scratch=PLAN/'scratch-etapa7'","scratch=ROOT/'r2/scratch'")
    text=text.replace('    def stat(self,image,path):\n','    def stat(self,image,path):\n        path=path.replace("/", "\\\\")\n')
    text=text.replace('    def read(self,image,path,limit=16*1024*1024):\n','    def read(self,image,path,limit=16*1024*1024):\n        path=path.replace("/", "\\\\")\n')
    text=text[:text.index("if __name__")] if "if __name__" in text else text
    (ROOT/'wim_read.py').write_text(text,encoding='utf-8')
    text=(origin/'offline_hive7.py').read_text(encoding='utf-8')
    text=text[:text.index("if __name__")]
    text=text.replace("h=W.HANDLE();self.check(self.api.OROpenKey(self.h,path,C.byref(h)))",
        "h=W.HANDLE() if path else self.h\n        if path:self.check(self.api.OROpenKey(self.h,path,C.byref(h)))")
    text=text.replace("finally:self.check(self.api.ORCloseKey(h))\n    def get", "finally:\n            if path:self.check(self.api.ORCloseKey(h))\n    def get")
    text=text.replace('PLAN.resolve()',"(ROOT/'r2').resolve()")
    text=text.replace('4*1024*1024','64*1024*1024')
    text=text.replace("path.parent!=(PLAN/'candidatos-etapa7/bcd').resolve()","not path.is_relative_to((ROOT/'r2/hives').resolve())")
    text=text.replace('str(path),6,0','str(path),6,1')
    (ROOT/'guest_hive.py').write_text(text,encoding='utf-8')
    source=WORKSPACE/'vista-486-plan-20261026/implementacion'
    text=(source/'test_dual7.py').read_text(encoding='utf-8')
    classes=text[text.index('class DualPit:'):text.index('\ndef machine(')]
    text=(source/'etapa11/test_pit_reload8.py').read_text(encoding='utf-8')
    classes+=text[text.index('class PhasePit('):text.index('\ndef machine(')]
    text=(source/'etapa11/test_pit_boundary9.py').read_text(encoding='utf-8')
    classes+=text[text.index('class BoundaryPit('):text.index('\ndef machine(')].replace('previous.PhasePit','PhasePit')
    text=(source/'etapa11/test_pit_boundary10.py').read_text(encoding='utf-8')
    classes+=text[text.index('class BiasPit('):text.index('\ndef machine(')]
    header='from common import *\nimport timer_dual as dual\nfrom unicorn.x86_const import *\n'
    (ROOT/'timer_models.py').write_text(header+classes,encoding='utf-8')
    print('Private WIM, Offreg and timer device-model helpers prepared.')

if __name__=='__main__':main()
