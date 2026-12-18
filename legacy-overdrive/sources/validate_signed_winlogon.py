"""Verify signing changed only checksum/security metadata and certificate overlay."""
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tools/python'))
import pefile
from patch_winlogon_timeout import emulate
out = ROOT/'work/winlogon-integration'
unsigned = (out/'winlogon-unsigned.exe').read_bytes()
signed = (out/'winlogon.exe').read_bytes()
a, b = pefile.PE(data=unsigned), pefile.PE(data=signed)
assert a.FILE_HEADER.TimeDateStamp == b.FILE_HEADER.TimeDateStamp
assert a.OPTIONAL_HEADER.DllCharacteristics == b.OPTIONAL_HEADER.DllCharacteristics
assert a.OPTIONAL_HEADER.SizeOfImage == b.OPTIONAL_HEADER.SizeOfImage
assert len(a.sections) == len(b.sections)
for first, second in zip(a.sections, b.sections):
    assert first.__pack__() == second.__pack__()
    assert first.get_data() == second.get_data()
allowed = set(range(a.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'), a.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum')+4))
security = a.OPTIONAL_HEADER.DATA_DIRECTORY[4].get_file_offset()
allowed.update(range(security, security+8))
assert all(x == y or offset in allowed for offset, (x, y) in enumerate(zip(unsigned, signed[:len(unsigned)])))
assert b.OPTIONAL_HEADER.DATA_DIRECTORY[4].VirtualAddress >= len(unsigned)
assert b.get_data(0x4e8c, 5) == bytes.fromhex('68c0270900')
assert b.OPTIONAL_HEADER.CheckSum == b.generate_checksum()
tests = [emulate(signed, base, result, 600000)
         for base in (0x1000000, 0x550000, 0x3600000)
         for result in (0, 0x102, 0xffffffff)]
log = (out/'signature-verification.log').read_text()
assert 'Signature verification: ok' in log and 'Succeeded' in log
report = dict(all_passed=True, signed_sha256=hashlib.sha256(signed).hexdigest(),
              unsigned_sha256=hashlib.sha256(unsigned).hexdigest(), signed_bytes=len(signed),
              executable_sections_unchanged_by_signing=True, pe_checksum_valid=True,
              signature_cryptographically_verified_with_explicit_local_test_ca=True,
              host_trust_store_modified=False, signed_execution_tests=tests,
              windows_loader_acceptance_validated=False)
(out/'signed-validation.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
