from pathlib import Path
import hashlib
import json
import os
import re


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=True, sort_keys=True)
        stream.write('\n')
    os.replace(tmp, path)


def relative_name(name):
    # ISO/WIM names are data, never shell command fragments or host paths.
    if not isinstance(name, str) or not name or any(c in name for c in '\\:\x00\r\n"'):
        raise ValueError('Invalid relative resource name')
    if name.startswith('/') or any(p in ('', '.', '..') or p.endswith((' ', '.')) for p in name.split('/')):
        raise ValueError('Unsafe relative resource name: ' + name)
    for part in name.split('/'):
        if re.fullmatch(r'(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?', part):
            raise ValueError('Reserved Windows path: ' + name)
    return name


def within(root, name):
    root = Path(root).resolve()
    path = root.joinpath(*relative_name(name).split('/')).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Resource escapes its root')
    return path


def check_file(path, expected):
    path = Path(path)
    if not path.is_file() or path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
        raise ValueError('Input identity mismatch: ' + str(path))


def independent_paths(source, work, output):
    source, work, output = map(lambda p: Path(p).resolve(), (source, work, output))
    if work.exists() or any(p.exists() for p in (output, output.with_suffix(output.suffix + '.partial'),
                                               output.with_suffix(output.suffix + '.sha256'),
                                               output.with_suffix(output.suffix + '.build.json'))):
        raise ValueError('Workspace and output must be new; preserve previous results separately')
    if not source.exists() or not work.parent.is_dir() or not output.parent.is_dir():
        raise ValueError('Source and parent directories must exist')
    if source == output or source.is_relative_to(work) or work.is_relative_to(source):
        raise ValueError('Source and workspace must be separate')
    if output.is_relative_to(work) or work.is_relative_to(output):
        raise ValueError('Output must be outside the workspace')
    if source.is_dir() and output.is_relative_to(source):
        raise ValueError('Output cannot be written into the source tree')
    return source, work, output
