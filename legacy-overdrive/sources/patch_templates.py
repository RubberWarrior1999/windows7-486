import json
from prepare_hives import ROOT, Hive

report={}
for kind,index in [('boot',1),('boot',2),('install',5)]:
    source=ROOT/f'work/components/{kind}/{index}/Windows/System32/config/BCD-Template'
    target=ROOT/f'work/patched/hives/{kind}/{index}/BCD-Template'
    hive=Hive(source,target)
    loaders=[]
    for guid in hive.children('Objects'):
        prefix='Objects\\'+guid+'\\Elements\\'
        path=hive.get(prefix+'12000002','Element') or hive.get(prefix+'42000002','Element')
        if path and path[1].decode('utf-16le').rstrip('\0').lower().endswith('winload.exe'):
            loaders.append(guid)
            hive.set(prefix+'16000049','Element',3,b'\1')
            hive.set(prefix+'16000048','Element',3,b'\0')
            hive.set(prefix+'26000010','Element',3,b'\0')
            hive.set(prefix+'26000024','Element',3,b'\1')
            hive.set(prefix+'22000012','Element',1,'halacpi-tsc.dll\0'.encode('utf-16le'))
    if not loaders: raise ValueError('No winload application in BCD template')
    report[f'{kind}/{index}']={'loaders':loaders,'changes':hive.finish()}
(ROOT/'bcd-template-patches.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({key:val['loaders'] for key,val in report.items()},indent=2))
