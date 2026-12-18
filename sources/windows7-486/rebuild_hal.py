"""Rebuild and promote only the HAL, retaining every other verified component."""
from media_common import *
import clock_port

def main():
    assert REVISION=='r3'
    parents=json.loads((REPORTS/'cpu-candidates.json').read_text())['components']
    components=json.loads((R2/'components.json').read_text());old=components['components']['halacpi.dll']
    row=clock_port.build('halacpi.dll',parents['halacpi.dll'])
    components['components']['halacpi.dll']=row;record('components.json',components)
    clocks=json.loads((R2/'clock-components.json').read_text());clocks['components']['halacpi.dll']=row
    record('clock-components.json',clocks)
    plan=json.loads((R2/'media-plan.json').read_text());paths=[]
    for image in plan['images']:
        for operation in image['operations']:
            if operation['sha256']==old['sha256']:
                assert operation['image_path'].lower()=='windows/system32/hal486.dll'
                operation.update(source=row['path'],sha256=row['sha256'])
                paths.append([image['wim'],image['output_index'],operation['image_path']])
    assert len(paths)==4
    record('media-plan.json',plan)
    record('hal-tsc-correction.json',{'generated_utc':now(),'parent_sha256':old['sha256'],
        'sha256':row['sha256'],'scope':['HalpResetProcessorCounter','HalpRestoreProcessorCounter'],
        'reason':'retained phase-zero exception: WRMSR(0x10, 0) on 486',
        'hardware_tsc_present':False,'counter_backend':'unchanged monotonic paired PIT','effective_aliases':paths})
    print(json.dumps({'hal_sha256':row['sha256'],'updated_aliases':paths}),flush=True)

if __name__=='__main__':main()
