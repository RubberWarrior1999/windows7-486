"""Verify the extracted documentation package without third-party modules."""
from pathlib import Path
import hashlib, json, re
from urllib.parse import unquote

def verify(root):
    root = Path(root).resolve()
    manifest = json.loads((root / 'MANIFEST.json').read_text(encoding='utf-8'))
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*')
              if p.is_file() and not any(part in {'.git', '__pycache__'} for part in p.relative_to(root).parts)
              and p.suffix != '.pyc'}
    if actual != set(manifest['files']) | {'MANIFEST.json'}:
        raise ValueError('File inventory differs from manifest')
    for name, row in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Invalid manifest path')
        raw = path.read_bytes()
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('File hash mismatch: ' + name)
        if path.suffix.lower() in {'.exe', '.dll', '.wim', '.iso', '.img', '.bin', '.pdb', '.evtx'}:
            raise ValueError('Unexpected binary payload: ' + name)
    links = 0
    for path in root.glob('*.md'):
        text = path.read_text(encoding='utf-8')
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', text):
            if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target) or target.startswith('#'):
                continue
            target = unquote(target.split('#', 1)[0].strip('<>'))
            if target and not (path.parent / target).is_file():
                raise ValueError('Broken local link: ' + path.name + ': ' + target)
            links += 1
    return {'status': 'pass', 'verified_files': len(manifest['files']), 'local_markdown_links': links}

if __name__ == '__main__':
    print(json.dumps(verify(Path(__file__).parent)))
