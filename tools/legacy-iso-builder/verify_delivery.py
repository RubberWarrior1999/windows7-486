"""Verify the source delivery; does not start a build or load third-party modules."""
from pathlib import Path
import hashlib
import json


def verify(root):
    root=Path(root)
    expected=json.loads((root/'MANIFEST-SHA256.json').read_text(encoding='utf-8'))
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()
            and '__pycache__' not in p.relative_to(root).parts and p.suffix!='.pyc'}
    if actual != set(expected)|{'MANIFEST-SHA256.json'}:
        raise ValueError('Delivery inventory differs')
    for name,row in expected.items():
        p=(root/name).resolve()
        if not p.is_relative_to(root.resolve()):raise ValueError('Invalid manifest path')
        raw=p.read_bytes()
        if len(raw)!=row['bytes'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise ValueError('Delivery file differs: '+name)
    return {'status':'pass','files':len(actual)}


if __name__=='__main__':
    print(json.dumps(verify(Path(__file__).resolve().parent)))
