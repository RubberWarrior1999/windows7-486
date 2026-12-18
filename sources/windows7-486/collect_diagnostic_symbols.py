"""Extract selected existing WinPE images for matched Microsoft PDB diagnostics."""
from media_common import *
from wim_read import Wim
import symbols as sy

def main():
    paths={'cng.sys':'Windows/System32/drivers/cng.sys','vds.exe':'Windows/System32/vds.exe',
        'wmiprov.dll':'Windows/System32/wbem/wmiprov.dll','wmiprvse.exe':'Windows/System32/wbem/wmiprvse.exe',
        'fastprox.dll':'Windows/System32/wbem/fastprox.dll'}
    selected=sys.argv[1:] or ['cng.sys']
    source=OLD/'work/source/sources/boot.wim'
    for name in selected:
        assert name in paths
        with Wim(source) as w:raw=w.read(w.image(2),paths[name])
        path=SOURCES/name
        if path.exists():assert path.read_bytes()==raw
        else:path.write_bytes(raw)
        pin=sy.pinned
        sy.pinned=lambda key:raw if key==name else pin(key)
        try:sy.collect(name)
        finally:sy.pinned=pin
        record('diagnostic-input-'+name+'.json',{'source_wim':str(source),'source_index':2,
            'image_path':paths[name],'sha256':sha(raw),'diagnostic_only':True,'media_modified':False})

if __name__=='__main__':main()
