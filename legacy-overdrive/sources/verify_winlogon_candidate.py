"""Read back both ISO namespaces and compare all payloads with the previous ISO."""
from pathlib import Path
import hashlib, json, sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'tools/python'))
import pycdlib

def digest_stream(stream):
    digest = hashlib.sha256()
    while block := stream.read(1024*1024):
        digest.update(block)
    return digest.hexdigest()

def paths(iso):
    return sorted(directory.rstrip('/')+'/'+name
                  for directory, unused, files in iso.walk(udf_path='/') for name in files)

def payload_hash(iso, path, backing_file):
    record = iso.get_record(udf_path=path)
    if record.get_data_length() == 0:
        return hashlib.sha256(b'').hexdigest()
    if record.inode is None:
        if path.lower() != '/boot.cat':
            raise ValueError('Unexpected payload without an inode: '+path)
        with backing_file.open('rb') as stream:
            stream.seek(iso.eltorito_boot_catalog.extent_location()*iso.logical_block_size)
            data = stream.read(record.get_data_length())
        assert len(data) == record.get_data_length()
        return hashlib.sha256(data).hexdigest()
    with iso.open_file_from_iso(udf_path=path) as stream:
        return digest_stream(stream)

def main():
    build = json.loads((ROOT/'iso-winlogon-timeout-build.json').read_text(encoding='utf-8-sig'))
    before_report = json.loads((ROOT/'iso-paging-standard-build.json').read_text())
    candidate = Path(build['iso'])
    old = Path(before_report['iso'])
    with candidate.open('rb') as stream:
        assert digest_stream(stream) == build['sha256']
    with old.open('rb') as stream:
        assert digest_stream(stream) == before_report['sha256']
    previous, current = pycdlib.PyCdlib(), pycdlib.PyCdlib()
    previous.open(str(old)); current.open(str(candidate))
    old_paths, new_paths = paths(previous), paths(current)
    assert old_paths == new_paths
    changed, unchanged = [], []
    for path in new_paths:
        old_hash = payload_hash(previous, path, old)
        new_hash = payload_hash(current, path, candidate)
        if old_hash != new_hash:
            changed.append(dict(path=path, before_sha256=old_hash, after_sha256=new_hash))
        else:
            unchanged.append(path)
    assert {row['path'].lower() for row in changed} == {'/sources/boot.wim', '/sources/install.wim'}
    for row in changed:
        assert row['after_sha256'] == build['verified_embedded_files'][row['path'].lower()]
    for path, key in [('/SOURCES/BOOT.WIM;1', '/sources/boot.wim'),
                      ('/SOURCES/INSTALL.WIM;1', '/sources/install.wim')]:
        with current.open_file_from_iso(iso_path=path) as stream:
            assert digest_stream(stream) == build['verified_embedded_files'][key]
    with current.open_file_from_iso(iso_path='/BOOTMGR;1') as stream:
        bootmgr = digest_stream(stream)
    with previous.open_file_from_iso(iso_path='/BOOTMGR;1') as stream:
        assert bootmgr == digest_stream(stream)
    assert current.eltorito_boot_catalog is not None
    assert previous.eltorito_boot_catalog is not None
    current.close(); previous.close()
    result = dict(all_passed=True, iso=str(candidate), sha256=build['sha256'],
                  bytes=candidate.stat().st_size, compared_files=len(new_paths),
                  unchanged_payload_count=len(unchanged), changed_payloads=changed,
                  iso9660_wims_match_udf=True, eltorito_catalog_present=True,
                  bootmgr_preserved=True, clean_installation_validated=False,
                  previous_iso_verified_before_cleanup=True)
    (ROOT/'work/winlogon-integration/candidate-verification.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
