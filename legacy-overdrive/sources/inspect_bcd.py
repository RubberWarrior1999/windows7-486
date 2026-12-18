from prepare_hives import ROOT,Hive,lib
import json
hive=Hive(ROOT/'work/components/boot/1/Windows/System32/config/BCD-Template',ROOT/'work/bcd-template-inspect')
for guid in hive.children('Objects'):
    prefix='Objects\\'+guid
    print(guid,hive.children(prefix))
    elements=prefix+'\\Elements'
    if hive.node(elements):
        for element in hive.children(elements):
            value=hive.get(elements+'\\'+element,'Element')
            print(element,value)
lib.hivex_close(hive.h)
