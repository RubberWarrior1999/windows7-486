"""Apply Ramtech's x86 winsetup RAM gate patch to a separate output file.

Reject unknown versions, ambiguous matches and unexpected instructions. The
five-byte replacement targets exactly the original JA's success destination.
This does not patch the Windows kernel or its memory allocator.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools' / 'python'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

ORIGINAL = bytes.fromhex('77 07 3d 78 01')
REPLACEMENT = bytes.fromhex('e9 04 00 00 00')
SOURCE_URL = 'https://rutube.ru/video/2e3f2f9cadcd1f6fdb9a31071a8fcceb/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def version(pe):
    info = getattr(pe, 'VS_FIXEDFILEINFO', [])
    if not info:
        raise ValueError('No fixed file version resource')
    values = {(v.FileVersionMS >> 16, v.FileVersionMS & 65535,
               v.FileVersionLS >> 16, v.FileVersionLS & 65535) for v in info}
    if len(values) != 1:
        raise ValueError('Ambiguous file version')
    return values.pop()


def instructions(data, address):
    return [{'address': i.address, 'bytes': i.bytes.hex(), 'mnemonic': i.mnemonic,
             'operands': i.op_str, 'size': i.size}
            for i in Cs(CS_ARCH_X86, CS_MODE_32).disasm(data, address)]


def transform(data):
    pe = pefile.PE(data=data)
    ver = version(pe)
    if pe.FILE_HEADER.Machine != 0x14c or pe.OPTIONAL_HEADER.Magic != 0x10b:
        raise ValueError('Only PE32 i386 is supported')
    if ver[:2] != (6, 1) or ver[2] not in (7600, 7601):
        raise ValueError(f'Unsupported Windows version: {ver}')
    matches = []
    for section in pe.sections:
        if section.Characteristics & 0x20000000:
            start = section.PointerToRawData
            end = start + section.SizeOfRawData
            pos = data.find(ORIGINAL, start, end)
            while pos >= 0:
                matches.append((section, pos))
                pos = data.find(ORIGINAL, pos + 1, end)
    if len(matches) != 1:
        raise ValueError(f'Expected one RAM gate in executable code, got {len(matches)}')
    section, offset = matches[0]
    rva = section.VirtualAddress + offset - section.PointerToRawData
    original = instructions(data[offset:offset + 9], rva)
    if (len(original) != 3 or original[0]['mnemonic'] != 'ja'
            or original[0]['size'] != 2 or original[1]['mnemonic'] != 'cmp'
            or original[1]['operands'] != 'eax, 0x178'
            or original[1]['size'] != 5 or original[2]['size'] != 2
            or not original[2]['mnemonic'].startswith('j')):
        raise ValueError(f'Unexpected RAM gate instructions: {original}')
    target = rva + 2 + struct.unpack('b', data[offset+1:offset+2])[0]
    if target != rva + 9:
        raise ValueError('Unexpected original success target')
    # A relocation inside the replacement would cause the loader to corrupt it.
    for block in getattr(pe, 'DIRECTORY_ENTRY_BASERELOC', []):
        for entry in block.entries:
            if entry.type and entry.rva < rva + 5 and entry.rva + 4 > rva:
                raise ValueError('Relocation intersects replacement')
    patched = bytearray(data)
    patched[offset:offset+5] = REPLACEMENT
    checksum_offset = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I', patched, checksum_offset, 0)
    checksum = pefile.PE(data=patched).generate_checksum()
    struct.pack_into('<I', patched, checksum_offset, checksum)
    changed = {i for i, (a, b) in enumerate(zip(data, patched)) if a != b}
    permitted = set(range(offset, offset+5)) | set(range(checksum_offset, checksum_offset+4))
    if len(data) != len(patched) or not changed <= permitted:
        raise AssertionError('Unexpected bytes changed')
    jump = instructions(patched[offset:offset+5], rva)
    if len(jump) != 1 or jump[0]['mnemonic'] != 'jmp':
        raise AssertionError('Replacement is not one JMP')
    patched_target = rva + 5 + struct.unpack('<i', patched[offset+1:offset+5])[0]
    if patched_target != target:
        raise AssertionError('Success target changed')
    return bytes(patched), {
        'version': '.'.join(map(str, ver)), 'offset': offset, 'rva': rva,
        'original': ORIGINAL.hex(), 'replacement': REPLACEMENT.hex(),
        'original_instructions': original, 'patched_instructions': jump,
        'success_target_rva': target, 'sha256_original': sha(data),
        'sha256_patched': sha(patched), 'bytes_changed': sorted(changed),
        'pe_checksum': checksum, 'source': SOURCE_URL,
        'original_signature_valid_after_patch': False,
        'runtime_validated': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.source.name.lower() != 'winsetup.dll':
        raise ValueError('The source must be winsetup.dll')
    if args.source.resolve() == args.output.resolve() or args.output.exists():
        raise ValueError('Output must be a new file distinct from the source')
    result, report = transform(args.source.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as f:
        f.write(result)
    report['source_file'] = str(args.source.resolve())
    report['output_file'] = str(args.output.resolve())
    args.output.with_suffix('.patch.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
