"""Read a previously extracted private guest BCD; never commit hive changes."""
import ctypes as C
import hashlib
import json
import sys
from pathlib import Path
from prepare_hives import Hive, ROOT, lib

path = Path(sys.argv[1]).resolve()
if not path.is_relative_to(ROOT.resolve()) or path.read_bytes()[:4] != b'regf':
    raise ValueError('Expected a private guest hive inside this experiment')

class ReadOnlyHive(Hive):
    def __init__(self, source):
        self.h = lib.hivex_open(str(source).encode(), 0)
        if not self.h:
            raise OSError(C.get_errno(), 'Read-only hivex_open failed')

hive = ReadOnlyHive(path)
objects = {}
try:
    for guid in hive.children('Objects'):
        elements = 'Objects\\' + guid + '\\Elements'
        if not hive.node(elements):
            continue
        values = {}
        for element in hive.children(elements):
            value = hive.get(elements + '\\' + element, 'Element')
            if value:
                kind, data = value
                values[element] = {'type': kind, 'hex': data.hex()}
                if kind in (1, 2, 7):
                    values[element]['text'] = data.decode('utf-16le').rstrip('\0')
        objects[guid] = values
finally:
    lib.hivex_close(hive.h)
print(json.dumps({'source': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                  'read_only': True, 'objects': objects}, indent=2))
