"""Edit copies of guest hives via libhivex under WSL; never the host registry."""
import ctypes as C
import json
import shutil
import struct
from pathlib import Path

ROOT = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
LIB = '/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root/usr/lib/x86_64-linux-gnu/libhivex.so.0'
lib = C.CDLL(LIB,use_errno=True)
size = C.c_size_t
handle = C.c_void_p
lib.hivex_open.argtypes=[C.c_char_p,C.c_int]; lib.hivex_open.restype=handle
lib.hivex_root.argtypes=[handle]; lib.hivex_root.restype=size
lib.hivex_node_get_child.argtypes=[handle,size,C.c_char_p]; lib.hivex_node_get_child.restype=size
lib.hivex_node_add_child.argtypes=[handle,size,C.c_char_p]; lib.hivex_node_add_child.restype=size
lib.hivex_commit.argtypes=[handle,C.c_char_p,C.c_int]; lib.hivex_commit.restype=C.c_int
lib.hivex_close.argtypes=[handle]; lib.hivex_close.restype=C.c_int
lib.hivex_node_get_value.argtypes=[handle,size,C.c_char_p]; lib.hivex_node_get_value.restype=size
lib.hivex_value_value.argtypes=[handle,size,C.POINTER(C.c_int),C.POINTER(size)]
lib.hivex_value_value.restype=C.c_void_p
lib.hivex_node_children.argtypes=[handle,size]; lib.hivex_node_children.restype=C.POINTER(size)
lib.hivex_node_name.argtypes=[handle,size]; lib.hivex_node_name.restype=C.c_void_p
libc=C.CDLL(None)
libc.free.argtypes=[C.c_void_p]


class Value(C.Structure):
    _fields_=[('key',C.c_char_p),('type',C.c_int),('len',size),('value',C.c_void_p)]


lib.hivex_node_set_value.argtypes=[handle,size,C.POINTER(Value),C.c_int]
lib.hivex_node_set_value.restype=C.c_int


class Hive:
    def __init__(self,source,target):
        if target.exists() and target.read_bytes()!=source.read_bytes():
            raise FileExistsError(target)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        self.target=target
        self.h=lib.hivex_open(bytes(str(target),'utf-8'),4)
        if not self.h: raise OSError(C.get_errno(),'hivex_open failed')
        self.changes=[]

    def node(self,path,create=False):
        node=lib.hivex_root(self.h)
        for part in path.split('\\'):
            child=lib.hivex_node_get_child(self.h,node,part.encode())
            node=child or (lib.hivex_node_add_child(self.h,node,part.encode()) if create else 0)
            if not node: return 0
        return node

    def children(self,path):
        array=lib.hivex_node_children(self.h,self.node(path))
        names=[]
        n=0
        while array[n]:
            name=lib.hivex_node_name(self.h,array[n])
            names.append(C.string_at(name).decode())
            libc.free(name)
            n+=1
        libc.free(C.cast(array,C.c_void_p))
        return names

    def get(self,path,name):
        node=self.node(path)
        value=lib.hivex_node_get_value(self.h,node,name.encode()) if node else 0
        if not value: return None
        kind=C.c_int(); length=size()
        ptr=lib.hivex_value_value(self.h,value,C.byref(kind),C.byref(length))
        data=C.string_at(ptr,length.value)
        libc.free(ptr)
        return kind.value,data

    def set(self,path,name,kind,data):
        node=self.node(path,create=True)
        if not node: raise OSError(C.get_errno(),'node creation failed')
        buf=C.create_string_buffer(data)
        value=Value(name.encode(),kind,len(data),C.cast(buf,C.c_void_p))
        if lib.hivex_node_set_value(self.h,node,C.byref(value),0):
            raise OSError(C.get_errno(),'set value failed')
        self.changes.append({'path':path,'name':name,'type':kind,'data_hex':data.hex()})

    def finish(self):
        if lib.hivex_commit(self.h,None,0): raise OSError(C.get_errno(),'commit failed')
        lib.hivex_close(self.h)
        self.h=lib.hivex_open(str(self.target).encode(),0)
        for change in self.changes:
            if self.get(change['path'],change['name'])!=(change['type'],bytes.fromhex(change['data_hex'])):
                raise AssertionError('Read-back verification failed')
        lib.hivex_close(self.h)
        return self.changes


def main():
    report={}
    for kind,index in [('boot',1),('boot',2),('install',5)]:
        folder=ROOT/f'work/components/{kind}/{index}/Windows/System32/config'
        h=Hive(folder/'SOFTWARE',ROOT/f'work/patched/hives/{kind}/{index}/SOFTWARE')
        names=['csrss.exe','vds.exe','svchost.exe','setup.exe']
        if kind=='install':
            names+=['services.exe','lsass.exe','sppsvc.exe','SearchIndexer.exe','spoolsv.exe',
                    'msoobe.exe','WinSAT.exe','SearchProtocolHost.exe','explorer.exe','dwm.exe']
        for name in names:
            h.set('Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options\\'+name,
                  'GlobalFlag',1,'0x00000010\0'.encode('utf-16le'))
        report[f'{kind}/{index}/SOFTWARE']=h.finish()
        h=Hive(folder/'SYSTEM',ROOT/f'work/patched/hives/{kind}/{index}/SYSTEM')
        h.set('ControlSet001\\Control\\CrashControl','AutoReboot',4,struct.pack('<I',0))
        report[f'{kind}/{index}/SYSTEM']=h.finish()
    h=Hive(ROOT/'work/source/boot/bcd',ROOT/'work/patched/boot/bcd')
    loader='Objects\\{7619dcc9-fafe-11d9-b411-000476eba25f}\\Elements\\'
    values={'22000012':(1,'halacpi-tsc.dll\0'.encode('utf-16le')),
            '26000010':(3,b'\0'),'16000049':(3,b'\1'),
            '16000048':(3,b'\0'),'26000024':(3,b'\1'),
            '26000090':(3,b'\1')}
    for element,(kind,data) in values.items():
        h.set(loader+element,'Element',kind,data)
    report['DVD/Boot/BCD']=h.finish()
    report['lfh_runtime_requirement_proven']=False
    report['ntdll_code_modified']=False
    (ROOT/'guest-hive-patches.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Prepared six guest hives and the DVD BCD; host registry untouched.')


if __name__=='__main__': main()
