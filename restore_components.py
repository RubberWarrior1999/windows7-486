"""Restore hash-pinned RC4 or r5 native components; standard library only."""
from pathlib import Path
import argparse, hashlib, json, zipfile, zlib

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def restore(package, inputs, output):
    inputs = Path(inputs).resolve(strict=True)
    output = Path(output).resolve()
    if output.exists() or output == inputs or inputs.is_relative_to(output):
        raise ValueError('Output must be a new directory separate from inputs')
    prepared = []
    with zipfile.ZipFile(package) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        if manifest['format'] not in {'windows7-486-rc4-xor-v1','windows7-486-r5-native-xor-v1','windows7-486-r6-drivers-xor-v1'}:
            raise ValueError('Unknown patch format')
        for row in manifest['components']:
            for key in ('source_name', 'output_name'):
                if Path(row[key]).name != row[key] or '/' in row[key] or '\\' in row[key]:
                    raise ValueError('Invalid component name')
            original = (inputs / row['source_name']).read_bytes()
            if len(original) != row['source_bytes'] or sha(original) != row['source_sha256']:
                raise ValueError('Source identity mismatch: ' + row['source_name'])
            delta = zlib.decompress(archive.read(row['delta_member']))
            size = row['output_bytes']
            if len(delta) != size:
                raise ValueError('Delta length mismatch')
            baseline = original[:size].ljust(size, b'\0')
            result = bytes(a ^ b for a, b in zip(baseline, delta))
            if sha(result) != row['output_sha256']:
                raise ValueError('Result hash mismatch: ' + row['output_name'])
            prepared.append((row['output_name'], result))
    if len({name.casefold() for name, _ in prepared}) != len(prepared):
        raise ValueError('Duplicate output names')
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in prepared:
        with (output / name).open('xb') as stream:
            stream.write(raw)
    return manifest

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--patch', type=Path, default=Path(__file__).with_name('Windows7-486-RC4-components.w7p'))
    parser.add_argument('--input-dir', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    result = restore(args.patch, args.input_dir, args.output_dir)
    print(json.dumps({'status': 'pass', 'components': len(result['components']), 'output': str(args.output_dir)}))
