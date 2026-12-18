"""Copy small original components; never change prior projects or WIMs."""
from common import *
import pefile

def main():
    old=WORKSPACE/'windows7-overdrive-acpi'
    system=old/'work/components/boot/1/Windows/System32'
    paths={n:system/n for n in ['ntoskrnl.exe','halacpi.dll','ntdll.dll']}
    paths.update({'winload.exe':old/'work/no-testmode-research/winload.exe',
                  'ci.dll':old/'work/oobe-diagnosis/ci.dll'})
    lock={'created_utc':now(),'base':'Windows 7 SP1 x86 6.1.7601.17514',
          'components':{},'prior_sources_modified':False}
    SOURCES.mkdir(exist_ok=True)
    for name,source in paths.items():
        raw=source.read_bytes(); p=pefile.PE(data=raw)
        v=p.VS_FIXEDFILEINFO[0]
        version=[v.FileVersionMS>>16,v.FileVersionMS&65535,v.FileVersionLS>>16,v.FileVersionLS&65535]
        assert p.FILE_HEADER.Machine==0x14c and version==[6,1,7601,17514],(name,version)
        dest=SOURCES/name
        if dest.exists(): assert dest.read_bytes()==raw
        else: dest.write_bytes(raw)
        lock['components'][name]={'file':name,'original_path':str(source),
            'sha256':sha(raw),'bytes':len(raw),'version':version,'image_base':p.OPTIONAL_HEADER.ImageBase}
    output=ROOT/'inputs.json'
    if output.exists():
        previous=json.loads(output.read_text(encoding='utf-8'))
        assert previous['components']==lock['components']
    else: output.write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'five_original_components_pinned','components':len(paths)}))

if __name__=='__main__': main()
