"""Exact-build Windows 7 x86 Winlogon compatibility patch; never edits a live OS.

Only changes WluiiWaitForServer's ServerReadyEvent deadline, 30 s -> 600 s,
and the PE checksum. Unknown/already-modified source files are rejected.
"""
from pathlib import Path
import argparse, hashlib, json, struct, sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tools/python'))
import pefile
from patch_ram import version
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EAX

STOCK_SHA256 = 'be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271'
RVA = 0x4e8d
ORIGINAL_MS, PATCHED_MS = 30000, 600000
FRAGMENT = bytes.fromhex(
    '3935d0c10301751c8d45fc50ff35dcc1030153e87fd9000085c0754f'
    '3935d0c1030174476830750000ff35d0c10301ff151015000185c07532'
    '8b352413000157ff35ccc10301ffd6bfb30600003bc70f842ff40100'
    '891de0c103018bf35fe9add1ffff53e8b3dfffffeb9553e8abdfffffe99ad1ffff')


def patch_bytes(data):
    if hashlib.sha256(data).hexdigest() != STOCK_SHA256:
        raise ValueError('Only the exact, untouched 6.1.7601.17514 x86 source is supported')
    pe = pefile.PE(data=data)
    if pe.FILE_HEADER.Machine != 0x14c or version(pe) != (6, 1, 7601, 17514):
        raise ValueError('Unsupported PE architecture or version')
    if pe.get_data(0x4e68, len(FRAGMENT)) != FRAGMENT:
        raise ValueError('Full WluiiWaitForServer fragment mismatch')
    if pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size:
        raise ValueError('Unexpected embedded signature')
    if any(e.type and RVA-3 <= e.rva < RVA+4
           for block in pe.DIRECTORY_ENTRY_BASERELOC for e in block.entries):
        raise ValueError('Relocation intersects patch')
    wait_import = next(i for d in pe.DIRECTORY_ENTRY_IMPORT for i in d.imports
                       if i.name == b'WaitForSingleObject')
    if wait_import.address - pe.OPTIONAL_HEADER.ImageBase != 0x1510:
        raise ValueError('Unexpected WaitForSingleObject IAT')
    offset = pe.get_offset_from_rva(RVA)
    result = bytearray(data)
    struct.pack_into('<I', result, offset, PATCHED_MS)
    checksum = pe.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')
    struct.pack_into('<I', result, checksum, 0)
    struct.pack_into('<I', result, checksum, pefile.PE(data=result).generate_checksum())
    permitted = set(range(offset, offset+4)) | set(range(checksum, checksum+4))
    if len(data) != len(result) or any(a != b and n not in permitted for n, (a, b) in enumerate(zip(data, result))):
        raise AssertionError('Unexpected byte changes')
    return bytes(result), offset


def emulate(data, base, result_code, expected_ms):
    pe = pefile.PE(data=data)
    mapped = pe.get_memory_mapped_image(ImageBase=base)
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(base, (len(mapped)+4095)&~4095)
    uc.mem_write(base, mapped)
    stack, stub = 0x50000000, 0x60000000
    uc.mem_map(stack, 0x10000)
    uc.mem_map(stub, 0x1000)
    uc.mem_write(stub, b'\xc3')
    uc.mem_write(base+0x1510, struct.pack('<I', stub))
    uc.mem_write(base+0x3c1d0, struct.pack('<I', 0x1234))
    uc.reg_write(UC_X86_REG_ESP, stack+0x8000)
    observed = {}

    def hook(cpu, address, size, unused):
        if address == stub:
            sp = cpu.reg_read(UC_X86_REG_ESP)
            ret, handle, timeout = struct.unpack('<III', bytes(cpu.mem_read(sp, 12)))
            assert handle == 0x1234 and timeout == expected_ms
            observed.update(handle=handle, timeout_ms=timeout)
            cpu.reg_write(UC_X86_REG_EAX, result_code)
            cpu.reg_write(UC_X86_REG_ESP, sp+12)
            cpu.reg_write(UC_X86_REG_EIP, ret)
        elif address in (base+0x4ea1, base+0x2e84):
            observed['path'] = 'ready' if address == base+0x4ea1 else 'shutdown'
            cpu.emu_stop()

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(base+0x4e8c, base+0x4ede, count=50)
    assert observed['path'] == ('ready' if result_code == 0 else 'shutdown')
    return dict(base=hex(base), wait_result=hex(result_code), **observed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    original = args.source.read_bytes()
    patched, offset = patch_bytes(original)
    tests = []
    for data, milliseconds in ((original, ORIGINAL_MS), (patched, PATCHED_MS)):
        for base in (0x1000000, 0x550000, 0x3600000):
            for code in (0, 0x102, 0xffffffff):
                tests.append(emulate(data, base, code, milliseconds))
    negatives = []
    for name, invalid in [('already_patched', patched), ('truncated', original[:-1])]:
        try:
            patch_bytes(invalid)
        except ValueError:
            negatives.append(name)
        else:
            raise AssertionError('Unsafe source accepted: '+name)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as stream:
        stream.write(patched)
    report = dict(source=str(args.source), source_sha256=STOCK_SHA256,
                  unsigned_sha256=hashlib.sha256(patched).hexdigest(), version='6.1.7601.17514',
                  instruction_rva='0x4e8c', immediate_rva=hex(RVA), immediate_file_offset=hex(offset),
                  original_ms=ORIGINAL_MS, patched_ms=PATCHED_MS,
                  changed_fields=['timeout immediate', 'PE checksum'],
                  isolated_execution_tests=tests, rejected_sources=negatives,
                  runtime_integration_validated=False, clean_installation_validated=False)
    (args.output.parent/'patch.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
