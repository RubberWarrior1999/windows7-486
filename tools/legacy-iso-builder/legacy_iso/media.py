from pathlib import Path
import hashlib
import posixpath
import shutil
import struct
from .util import within, relative_name, digest


def original_tree(source, work):
    """Return file paths; never mount, execute, or write the user's source."""
    if source.is_dir():
        result = {}
        for path in source.rglob('*'):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Source tree must not contain links/junctions')
            if path.is_file():
                name = relative_name(path.relative_to(source).as_posix())
                if name.casefold() in {p.casefold() for p in result}:
                    raise ValueError('Case-colliding source files')
                result[name] = path
        return result
    import pycdlib
    result = {}
    destination = work / 'original-iso'
    destination.mkdir()
    iso = pycdlib.PyCdlib()
    iso.open(str(source))
    try:
        namespace = 'udf_path' if iso.has_udf() else 'joliet_path' if iso.has_joliet() else 'iso_path'
        seen = set()
        for parent, _, files in iso.walk(**{namespace: '/'}):
            for leaf in files:
                original = posixpath.join(parent, leaf)
                name = original.lstrip('/')
                if namespace == 'iso_path':
                    name = name.rsplit(';', 1)[0]
                relative_name(name)
                if name.casefold() in seen:
                    raise ValueError('Case-colliding ISO files')
                seen.add(name.casefold())
                path = within(destination, name)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    iso.get_file_from_iso_fp(stream, **{namespace: original})
                result[name] = path
    finally:
        iso.close()
    return result


def lookup(tree, name):
    found = [p for n, p in tree.items() if n.casefold() == name.casefold()]
    if len(found) != 1:
        raise ValueError('Missing/ambiguous source file: ' + name)
    return found[0]


def master(files, output, epoch, log, options=None):
    import pycdlib
    from .fixed_dates import configure
    options=options or {}
    metadata = configure(epoch)
    class LongJolietIso(pycdlib.PyCdlib):
        def _joliet_name_and_parent_from_path(self,path):
            from pycdlib import utils
            parts=utils.split_path(path);name=parts.pop()
            if len(name.decode('utf-8'))>103:raise ValueError('Joliet name exceeds reference extension')
            parent=self._find_joliet_record(b'/'+b'/'.join(parts))
            return name.decode('utf-8').encode('utf-16_be'),parent
    iso = LongJolietIso() if options.get('preserve_long_joliet') else pycdlib.PyCdlib()
    udf=options.get('udf','2.60')
    creation=dict(interchange_level=3,joliet=3,vol_ident=options.get('volume_id','WIN7_486_AUTO'))
    if udf:creation['udf']=udf
    iso.new(**creation)
    names = {'/': '/'}
    aliases, occupied, expected = {}, set(), {}

    def alias(path, file):
        import re
        parent, name = path.rsplit('/', 1)
        if file and '.' in name:
            stem, extension = name.upper().rsplit('.', 1)
            candidate = re.sub('[^A-Z0-9_]', '_', stem) + '.' + re.sub('[^A-Z0-9_]', '_', extension)
        else:
            candidate = re.sub('[^A-Z0-9_]', '_', name.upper())
        if len(candidate) > 30:
            candidate = candidate[:21] + '_' + hashlib.sha256(name.encode()).hexdigest()[:7].upper()
        value = names[parent or '/'].rstrip('/') + '/' + candidate + (';1' if file else '')
        if value in occupied:
            raise ValueError('ISO9660 alias collision')
        occupied.add(value)
        return value

    directories = set()
    for name in files:
        relative_name(name)
        parent = posixpath.dirname('/' + name)
        while parent != '/':
            directories.add(parent)
            parent = posixpath.dirname(parent)
    for name in sorted(directories, key=lambda x: (x.count('/'), x)):
        names[name] = alias(name, False)
        args=dict(iso_path=names[name],joliet_path=name)
        if udf:args['udf_path']=name
        iso.add_directory(**args)
    for name, path in sorted(files.items()):
        p = '/' + name
        names[p] = alias(p, True)
        parent, leaf = p.rsplit('/', 1)
        joliet = p if len(leaf) <= 64 or options.get('preserve_long_joliet') else parent + '/' + leaf[:54] + '_' + hashlib.sha256(leaf.encode()).hexdigest()[:8]
        aliases[name] = {'iso_path': names[p], 'joliet_path': joliet}
        if udf:aliases[name]['udf_path']=p
        iso.add_file(str(path), **aliases[name])
        expected[name] = digest(path)
    optical = next(n for n in files if n.casefold() == 'boot/acpiboot.img')
    boot=dict(bootcatfile='/ACPIBOOT.CAT;1',joliet_bootcatfile='/ACPIBOOT.CAT',
              boot_load_size=1,boot_load_seg=0x7c0,media_name='hdemul',boot_info_table=False)
    if udf:boot['udf_bootcatfile']='/ACPIBOOT.CAT'
    iso.add_eltorito(names['/' + optical],**boot)
    partial = output.with_suffix(output.suffix + '.partial')
    if partial.exists():
        raise ValueError('Partial output exists')
    progress = [-10]
    def update(done, total, *_):
        percent = int(done * 100 / total)
        if percent >= progress[0] + 10:
            log('ISO write: %d%%' % percent)
            progress[0] = percent
    try:
        iso.write(str(partial), blocksize=1024 * 1024, progress_cb=update)
    finally:
        iso.close()
    check = pycdlib.PyCdlib()
    check.open(str(partial))
    try:
        for name, paths in aliases.items():
            for key, value in paths.items():
                with check.open_file_from_iso(**{key: value}) as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != expected[name]:
                    raise ValueError('ISO readback mismatch: ' + name)
        record = check.get_record(iso_path='/ACPIBOOT.CAT;1')
        with partial.open('rb') as stream:
            stream.seek(record.extent_location() * 2048)
            cat = stream.read(2048)
        if cat[30:32] != b'\x55\xaa' or sum(struct.unpack('<16H', cat[:32])) & 65535:
            raise ValueError('Invalid El Torito checksum')
        if cat[32:34] != b'\x88\x04' or struct.unpack_from('<H', cat, 38)[0] != 1:
            raise ValueError('Expected retained GRUB HDD-emulation boot entry')
        if struct.unpack_from('<I', cat, 40)[0] != check.get_record(iso_path=names['/' + optical]).extent_location():
            raise ValueError('Wrong El Torito boot image')
    finally:
        check.close()
    # rename() refuses replacement on Windows; output was required to be new.
    partial.rename(output)
    return {'sha256': digest(output), 'bytes': output.stat().st_size,
            'files': len(files), 'all_three_namespaces_verified': bool(udf),
            'all_namespaces_verified': True,
            'namespaces':['ISO9660','Joliet']+(['UDF'] if udf else []), 'metadata': metadata}
