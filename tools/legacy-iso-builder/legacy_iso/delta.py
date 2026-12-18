"""Replay the existing exact-byte deltas without importing laboratory generators."""
import json
import zipfile
import zlib
from .util import sha, relative_name


def manifest(package):
    with zipfile.ZipFile(package) as archive:
        data = json.loads(archive.read('manifest.json'))
    if data['format'] not in {'windows7-486-rc4-xor-v1', 'windows7-486-r5-native-xor-v1', 'windows7-486-r6-drivers-xor-v1','vista-486-r14-xor-v1','legacy-network-cx8-xor-v1'}:
        raise ValueError('Unsupported patch format')
    seen = set()
    for row in data['components']:
        for key in ('source_name', 'output_name'):
            relative_name(row[key])
            if '/' in row[key]:
                raise ValueError('Component must be a leaf name')
        key = row['output_name'].casefold()
        if key in seen or not 0 < row['output_bytes'] <= 16 * 1024 * 1024:
            raise ValueError('Duplicate or oversized component')
        seen.add(key)
    return data


def apply(package, originals, destination):
    rows = manifest(package)['components']
    prepared = []
    with zipfile.ZipFile(package) as archive:
        for row in rows:
            raw = (originals / row['source_name']).read_bytes()
            if len(raw) != row['source_bytes'] or sha(raw) != row['source_sha256']:
                raise ValueError('Original component mismatch: ' + row['source_name'])
            info = archive.getinfo(row['delta_member'])
            if info.file_size > 32 * 1024 * 1024:
                raise ValueError('Oversized compressed delta')
            decoder = zlib.decompressobj()
            delta = decoder.decompress(archive.read(info), row['output_bytes'] + 1)
            if len(delta) != row['output_bytes'] or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                raise ValueError('Invalid delta stream')
            base = raw[:len(delta)].ljust(len(delta), b'\0')
            result = bytes(a ^ b for a, b in zip(base, delta))
            if sha(result) != row['output_sha256']:
                raise ValueError('Patched component mismatch')
            prepared.append((row['output_name'], result))
    destination.mkdir(exist_ok=False)
    for name, data in prepared:
        with (destination / name).open('xb') as stream:
            stream.write(data)
    return rows
