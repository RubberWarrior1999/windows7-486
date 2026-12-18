"""Freeze generic timer and PE helpers from the tested Vista revisions."""
from common import *
import ctypes as C

R2=ROOT/'r2'

def unpack(raw):
    header=raw.index(b'BMCI');_,compressed,expanded,offset=struct.unpack_from('<4I',raw,header)
    start=header+offset;assert 0<expanded<8*1024*1024 and start+compressed<=len(raw)
    src=C.create_string_buffer(raw[start:start+compressed]);out=C.create_string_buffer(expanded);size=C.c_ulong()
    fn=C.WinDLL('ntdll').RtlDecompressBuffer
    fn.argtypes=[C.c_ushort,C.c_void_p,C.c_ulong,C.c_void_p,C.c_ulong,C.POINTER(C.c_ulong)];fn.restype=C.c_long
    assert fn(2,out,expanded,src,compressed,C.byref(size))==0 and size.value==expanded
    return out.raw[:size.value],{'header':header,'compressed_bytes':compressed,'expanded_bytes':expanded,'start':start}

def main():
    R2.mkdir(exist_ok=True)
    origin=WORKSPACE/'vista-486-plan-20261026/implementacion'
    files={'pit_dual7.py':'timer_dual.py','etapa11/pit_reload8.py':'timer_reload.py',
        'etapa11/pit_boundary10.py':'timer_boundary.py','cycle_scale5.py':'cycle_scale.py'}
    rows=[]
    for source,dest in files.items():
        p=origin/source;text=p.read_text(encoding='utf-8')
        text=text.replace('from vista_cx8_bridge import Code','from common import Code')
        text=text.replace('import pit_dual7 as dual','import timer_dual as dual')
        text=text.replace('import pit_reload8 as prior','import timer_reload as prior')
        text=text.replace("sys.path.insert(0,str(Path(__file__).resolve().parents[1]))",'')
        target=ROOT/dest
        if target.exists():assert target.read_text(encoding='utf-8')==text
        else:target.write_text(text,encoding='utf-8')
        rows.append({'source':str(p),'source_sha256':sha(p.read_bytes()),'destination':dest,'sha256':sha(target.read_bytes())})
    packed=WORKSPACE/'windows7-overdrive-acpi/work/source/bootmgr'
    app,meta=unpack(packed.read_bytes());dest=SOURCES/'bootmgr-app.exe'
    if dest.exists():assert dest.read_bytes()==app
    else:dest.write_bytes(app)
    extra={'packed_source':str(packed),'packed_sha256':sha(packed.read_bytes()),'compression':meta,
        'file':'bootmgr-app.exe','sha256':sha(app),'bytes':len(app)}
    (ROOT/'bootmgr-input.json').write_text(json.dumps(extra,indent=2)+'\n',encoding='utf-8')
    (R2/'helper-provenance.json').write_text(json.dumps({'generated_utc':now(),'files':rows},indent=2),encoding='utf-8')
    print(json.dumps({'timer_helpers':len(rows),'bootmgr_app_bytes':len(app),'bootmgr_app_sha256':sha(app)}))

if __name__=='__main__':main()
