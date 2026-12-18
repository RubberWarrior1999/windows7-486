"""Offline Windows 7 SP1 x86 / 486 research; all outputs stay in this folder."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, struct, sys

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
LIB = WORKSPACE / 'windows7-overdrive-acpi/tools/python'
sys.path.insert(0, str(LIB))
SOURCES = ROOT / 'sources'
REPORTS = ROOT / 'reports'
CANDIDATES = ROOT / 'candidates'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def now():
    return datetime.now(timezone.utc).isoformat()

def report(name, value):
    REPORTS.mkdir(exist_ok=True)
    p = REPORTS / name
    p.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return p

# Compatibility names for the reviewed generic Vista helpers.
sha256=sha
utc_now=now
write_json=report

def pinned(name):
    lock = json.loads((ROOT/'inputs.json').read_text(encoding='utf-8'))
    row = (json.loads((ROOT/'bootmgr-input.json').read_text(encoding='utf-8'))
           if name=='bootmgr-app.exe' else lock['components'][name])
    data = (SOURCES/row['file']).read_bytes()
    if sha(data) != row['sha256'] or len(data) != row['bytes']:
        raise ValueError('Source identity mismatch: '+name)
    return data

class Code:
    """Small PIC assembler inherited from the Vista experiment."""
    def __init__(self, rva):
        self.rva=rva; self.data=bytearray(); self.labels={}; self.fixups=[]
    def emit(self, raw): self.data.extend(bytes.fromhex(raw))
    def label(self, name):
        if name in self.labels: raise ValueError('Duplicate label '+name)
        self.labels[name]=self.rva+len(self.data)
    def branch(self, op, target):
        self.emit(op); self.fixups.append((len(self.data),target)); self.data.extend(bytes(4))
    def address(self, target):
        self.emit('e80000000058 05'); self.fixups.append((len(self.data),target,'address')); self.data.extend(bytes(4))
    def finish(self):
        for off,target,*kind in self.fixups:
            dest=self.labels[target] if isinstance(target,str) else target
            origin=self.rva+off-2 if kind else self.rva+off+4
            struct.pack_into('<i',self.data,off,dest-origin)
        return bytes(self.data)
