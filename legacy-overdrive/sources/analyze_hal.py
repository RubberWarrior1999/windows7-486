import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools/python'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
path = ROOT / 'work/components/boot/1/Windows/System32/halacpi.dll'
pe = pefile.PE(str(path))
base = pe.OPTIONAL_HEADER.ImageBase
exports = {e.name.decode(): e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
target = base + exports['READ_PORT_ULONG']
print('READ_PORT_ULONG', hex(target))
contexts = []
for section in pe.sections:
    if not section.Characteristics & 0x20000000:
        continue
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    decoder.skipdata = True
    ins = list(decoder.disasm(section.get_data(), base + section.VirtualAddress))
    for n, i in enumerate(ins):
        if (i.mnemonic == 'call' and i.op_str == hex(target)) or i.mnemonic == 'in' and i.op_str == 'eax, dx':
            contexts.append([{'rva': hex(a.address-base), 'bytes': a.bytes.hex(),
                              'asm': a.mnemonic + ' ' + a.op_str} for a in ins[max(0,n-6):n+5]])
(ROOT / 'hal-port-calls.json').write_text(json.dumps(contexts, indent=2), encoding='utf-8')
for context in contexts:
    print('\n'.join(f"{i['rva']}: {i['asm']}" for i in context))
    print()
