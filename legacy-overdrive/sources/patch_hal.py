"""Adapt the Vista TSC-backed ACPI timer to Windows 7's own halacpi.dll."""
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools/python'))
import pefile
from patch_ram import version

CALLS = [0x961a, 0x96c5, 0x96e0, 0x97ef, 0xb740]
SHIM = bytes.fromhex('53 0f31 89c1 89d3 b89911ff0a f7e1 89d1 b89911ff0a f7e3 01c8 25ffffff00 5b c20400')


def main():
    source = ROOT / 'work/components/boot/1/Windows/System32/halacpi.dll'
    data = source.read_bytes()
    pe = pefile.PE(data=data)
    if version(pe) != (6,1,7601,17514) or pe.FILE_HEADER.Machine != 0x14c:
        raise ValueError('Unsupported HAL version')
    port_read = next(e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name == b'READ_PORT_ULONG')
    section = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
    shim_delta = (section.Misc_VirtualSize+15)&~15
    shim_rva = section.VirtualAddress + shim_delta
    shim_offset = section.PointerToRawData + shim_delta
    if shim_delta+len(SHIM) > section.SizeOfRawData:
        raise ValueError('Insufficient .text padding')
    if any(data[shim_offset:shim_offset+len(SHIM)]):
        raise ValueError('Expected zero-filled unused .text padding')
    for block in pe.DIRECTORY_ENTRY_BASERELOC:
        for entry in block.entries:
            if entry.type and shim_rva-3 <= entry.rva < shim_rva+len(SHIM):
                raise ValueError('Relocation intersects shim')
    result = bytearray(data)
    call_report = []
    for rva in CALLS:
        offset = pe.get_offset_from_rva(rva)
        old = data[offset:offset+5]
        if old[0] != 0xe8 or rva+5+struct.unpack('<i',old[1:])[0] != port_read:
            raise ValueError(f'Unexpected call at {rva:x}')
        # Each selected routine reads the same HAL ACPI timer port variable.
        preceding = pe.get_data(max(0,rva-24),24)
        if bytes.fromhex('ff35bc3f0280') not in preceding:
            raise ValueError('Missing expected PM timer port argument')
        new = b'\xe8' + struct.pack('<i',shim_rva-rva-5)
        result[offset:offset+5] = new
        call_report.append({'rva':rva,'offset':offset,'before':old.hex(),'after':new.hex()})
    result[shim_offset:shim_offset+len(SHIM)] = SHIM
    struct.pack_into('<I',result,section.get_file_offset()+8,shim_delta+len(SHIM))
    # Clear obsolete Authenticode metadata; signing creates a new certificate.
    security = pe.OPTIONAL_HEADER.DATA_DIRECTORY[4]
    struct.pack_into('<II',result,security.get_file_offset(),0,0)
    if security.Size and security.VirtualAddress+security.Size == len(result):
        del result[security.VirtualAddress:]
    checkoff = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I',result,checkoff,0)
    struct.pack_into('<I',result,checkoff,pefile.PE(data=result).generate_checksum())
    destination = ROOT / 'work/patched/halacpi-tsc-unsigned.dll'
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open('xb') as f:
        f.write(result)
    report = {'source':str(source),'version':'.'.join(map(str,version(pe))),
              'source_sha256':hashlib.sha256(data).hexdigest(),
              'patched_sha256':hashlib.sha256(result).hexdigest(),
              'shim_rva':shim_rva,'shim_offset':shim_offset,'shim_hex':SHIM.hex(),
              'cpu_hz':83333333,'pm_hz':3579545,'multiplier':184488345,
              'formula':'((TSC * 184488345) >> 32) & 0xffffff',
              'port_read_rva':port_read,'calls':call_report,'runtime_validated':False}
    (ROOT/'hal-tsc-patch.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
