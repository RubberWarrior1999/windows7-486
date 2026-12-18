"""Validated read-only, non-PAE reads from this project's retained VM RAM."""
from common import *

class Snapshot:
    def __init__(self,label):
        assert label and all(c.isalnum() or c in '-_' for c in label)
        self.work=ROOT/'r4';self.proof=json.loads((self.work/(label+'-ram.json')).read_text())
        self.raw=Path(self.proof['path']).read_bytes()
        assert len(self.raw)==self.proof['bytes'] and sha(self.raw)==self.proof['sha256']
        self.state=json.loads((self.work/(label+'-state.json')).read_text());assert self.state['pid']==self.proof['pid']
        self.directory=int(self.proof['page_directory'],16)
        self.kernel=json.loads((REPORTS/'symbols-ntoskrnl.exe.json').read_text())
    def physical_dword(self,at):
        assert 0<=at<=len(self.raw)-4
        return struct.unpack_from('<I',self.raw,at)[0]
    def translate(self,address,directory=None):
        pde=self.physical_dword((self.directory if directory is None else directory)+(address>>22)*4)
        if not pde&1:raise ValueError('PDE unavailable')
        if pde&0x80:return (pde&0xffc00000)+(address&0x3fffff)
        pte=self.physical_dword((pde&0xfffff000)+((address>>12)&1023)*4)
        if not (pte&1 or pte&0xc00==0x800):raise ValueError('PTE unavailable')
        return (pte&0xfffff000)+(address&4095)
    def read(self,address,length,directory=None):
        out=bytearray()
        while length:
            count=min(length,4096-(address&4095));at=self.translate(address,directory)
            if not 0<=at<=len(self.raw)-count:raise ValueError('Outside captured RAM')
            out.extend(self.raw[at:at+count]);address+=count;length-=count
        return bytes(out)
    def dword(self,address,directory=None):return struct.unpack('<I',self.read(address,4,directory))[0]
    def offset(self,typename,field):return self.kernel['types'][typename]['members'][field]['offset']
    def field(self,address,typename,field):return self.dword(address+self.offset(typename,field))
    def process(self,address):
        return {'address':hex(address),'pid':self.field(address,'_EPROCESS','UniqueProcessId'),
            'name':self.read(address+self.offset('_EPROCESS','ImageFileName'),15).split(b'\0')[0].decode(errors='replace')}
