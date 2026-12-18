"""Inspect original SPP binaries and compare the sampled instruction bytes."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import uuid

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root/'tools/python'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

rows = []
for path in sorted((root/'work/spp-diagnosis').glob('*')):
    if path.suffix.lower() not in ('.dll', '.exe'):
        continue
    pe = pefile.PE(str(path))
    row = {'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
           'image_bytes': pe.OPTIONAL_HEADER.SizeOfImage}
    for entry in getattr(pe, 'DIRECTORY_ENTRY_DEBUG', []):
        cv = pe.get_data(entry.struct.AddressOfRawData, entry.struct.SizeOfData)
        if cv[:4] == b'RSDS':
            guid = uuid.UUID(bytes_le=cv[4:20]); age = struct.unpack_from('<I', cv, 20)[0]
            name = cv[24:].split(b'\0')[0].decode().replace('\\', '/').rsplit('/', 1)[-1]
            row['pdb'] = {'name': name, 'guid': str(guid), 'age': age,
                          'url': f'https://msdl.microsoft.com/download/symbols/{name}/{guid.hex.upper()}{age:X}/{name}'}
    if path.name.lower() == 'sppobjs.dll':
        report = json.loads((root/'runtime-20261021-spp-chain.json').read_text(encoding='utf-8-sig'))
        process = next(p for p in report['guest_ram_candidates'][0]['validated_process_lists'][0]['processes']
                       if p['name'].lower() == 'sppsvc.exe')
        frame = next(t['candidate_interrupt_frame'] for t in process['threads'] if t['tid'] == 1272)
        rva = int(frame['registers']['Eip'], 16)-0x6f890000
        sampled = bytes.fromhex(frame['code_at_eip_hex'])
        row['sampled_rva'] = hex(rva)
        row['sampled_code_matches_original'] = pe.get_data(rva, len(sampled)) == sampled
        decoder = Cs(CS_ARCH_X86, CS_MODE_32)
        row['nearby_code'] = [{'rva': hex(i.address), 'asm': i.mnemonic+' '+i.op_str}
                              for i in decoder.disasm(pe.get_data(0xb66e0, 0x300), 0xb66e0)]
    rows.append(row)
(root/'work/spp-diagnosis/binary-inspection.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
print(json.dumps(rows, indent=2))
