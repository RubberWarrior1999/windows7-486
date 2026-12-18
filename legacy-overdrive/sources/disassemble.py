import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools/python'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
pe = pefile.PE(sys.argv[1])
rva, size = int(sys.argv[2], 0), int(sys.argv[3], 0)
for i in Cs(CS_ARCH_X86, CS_MODE_32).disasm(pe.get_data(rva, size), rva):
    print(f'{i.address:08x} {i.bytes.hex():24} {i.mnemonic} {i.op_str}')
