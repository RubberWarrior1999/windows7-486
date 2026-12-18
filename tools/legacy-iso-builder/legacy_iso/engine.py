"""Build from original installation files and an explicit, pinned resource bundle."""
from contextlib import ExitStack
from pathlib import Path
from datetime import datetime, timezone
import ctypes as C
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from .util import check_file, digest, sha, within, read_json, write_json, independent_paths
from . import delta, media


class Builder:
    def __init__(self, app, profile, source, assets, wimlib, work, output, log=print):
        self.app = Path(app).resolve()
        self.profile_id=profile
        self.profile = read_json(within(self.app / 'profiles', profile + '.json'))
        if self.profile.get('id')!=profile:raise ValueError('Selected OS and profile identity differ')
        if self.profile.get('status') != 'buildable':
            raise ValueError(self.profile.get('reason', 'Profile is not ready'))
        from .profile import validate
        validate(self.profile)
        if sys.platform != 'win32' or sys.version_info < (3, 12):
            raise ValueError('Windows and Python 3.12+ are required')
        self.source, self.work, self.output = independent_paths(source, work, output)
        self.assets, self.wimlib = Path(assets).resolve(), Path(wimlib).resolve()
        self.log = log
        self.state = {'profile': profile, 'status': 'preflight', 'completed_stages': [],
                      'started_utc': datetime.now(timezone.utc).isoformat(),
                      'clean_install_validated': False, 'VM_started': False,
                      'host_registry_or_BCD_modified': False}
        for name, row in self.profile['packages'].items():
            check_file(within(self.app, row['path']), row)
        for name, row in self.profile['assets'].items():
            check_file(within(self.assets, name), row)
        check_file(self.wimlib, self.profile['wimlib'])
        # Resolve the native APIs before allocating multi-gigabyte scratch files.
        C.WinDLL('C:\\Windows\\System32\\offreg.dll')
        C.WinDLL('C:\\Windows\\System32\\wimgapi.dll')
        import pycdlib
        needed = 16 * 2**30 + (0 if self.source.is_dir() else self.source.stat().st_size)
        for path in {self.work.parent, self.output.parent}:
            if shutil.disk_usage(path).free < needed + 10 * 2**30:
                raise ValueError('Insufficient scratch space; need workspace plus 10 GiB reserve')

    def event(self, message):
        self.log(message)
        if self.work.exists():
            with (self.work / 'BUILD.log').open('a', encoding='utf-8') as stream:
                stream.write(datetime.now(timezone.utc).isoformat() + ' ' + message + '\n')

    def checkpoint(self, stage):
        self.state['completed_stages'].append(stage)
        self.state['status'] = stage
        self.state['updated_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(self.work / 'BUILD-STATE.json', self.state)

    def command(self, args, label, stdin=None):
        logs = self.work / 'logs'
        logs.mkdir(exist_ok=True)
        self.event(label)
        with (logs / (label + '.stdout.txt')).open('xb') as out, (logs / (label + '.stderr.txt')).open('xb') as err:
            process = subprocess.Popen([str(self.wimlib), *map(str, args)], stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                                       stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                if stdin:
                    process.stdin.write(stdin.encode('utf-8'))
                    process.stdin.close()
                started, notice = time.monotonic(), time.monotonic()
                while process.poll() is None:
                    if time.monotonic() - started > 3600:
                        process.terminate()
                        process.wait(timeout=30)
                        raise TimeoutError(label)
                    if time.monotonic() - notice >= 30:
                        self.event(label + ': working')
                        notice = time.monotonic()
                    time.sleep(0.25)
                if process.returncode:
                    raise RuntimeError(label + ': wimlib failed; see logs')
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=30)

    @staticmethod
    def unpack_bootmgr(raw):
        header = raw.index(b'BMCI')
        _, compressed, expanded, offset = struct.unpack_from('<4I', raw, header)
        start = header + offset
        if not 0 < expanded < 8 * 1024 * 1024 or start + compressed > len(raw):
            raise ValueError('Invalid BOOTMGR envelope')
        src, dst, size = C.create_string_buffer(raw[start:start + compressed]), C.create_string_buffer(expanded), C.c_ulong()
        fn = C.WinDLL('ntdll').RtlDecompressBuffer
        fn.argtypes = [C.c_ushort, C.c_void_p, C.c_ulong, C.c_void_p, C.c_ulong, C.POINTER(C.c_ulong)]
        fn.restype = C.c_long
        if fn(2, dst, expanded, src, compressed, C.byref(size)) or size.value != expanded:
            raise ValueError('BOOTMGR decompression failed')
        return dst.raw[:expanded]

    def run(self):
        self.work.mkdir(exist_ok=False)
        self.cache = self.work / 'resources'
        self.cache.mkdir()
        try:
            self.event('Reading original media')
            before = (self.source.stat().st_size, self.source.stat().st_mtime_ns)
            self.tree = media.original_tree(self.source, self.work)
            self.original = {name: media.lookup(self.tree, 'sources/' + name + '.wim') for name in ('boot', 'install')}
            from .editions import select,expand
            self.profile=expand(self.profile,select(self.app,self.profile,self.original))
            from .profile import validate
            validate(self.profile)
            if self.profile.get('_edition_recipe'):
                self.state['edition_recipe']=self.profile['_edition_recipe']
                self.state['editions']=[{'source_index':i['source_index'],'edition_id':i['edition_id']}for i in self.profile['images']['486']if i['wim']=='install']
            for name, path in self.original.items():
                check_file(path, self.profile['original_wims'][name])
            self.source_wim_identity = {n: (p.stat().st_size, p.stat().st_mtime_ns) for n, p in self.original.items()}
            self.checkpoint('original_media_verified')
            from .wim import Wim
            if self.profile.get('embedded_winre_path'):
                with Wim(self.original['install'], self.work / 'scratch') as w:
                    raw = w.read(w.image(self.profile['install_index']), self.profile['embedded_winre_path'], limit=512 * 1024 * 1024)
                recovery = self.cache / 'original-winre.wim'
                recovery.write_bytes(raw)
                check_file(recovery, self.profile['original_wims']['winre'])
                self.original['winre'] = recovery
            self.sources = {}
            with ExitStack() as stack:
                for name, path in self.original.items():
                    w = stack.enter_context(Wim(path, self.work / 'scratch'))
                    for index in ({1, 2} if name == 'boot' else {i['source_index']for i in self.profile['images']['486']if i['wim']=='install'} if name == 'install' else {1}):
                        self.sources[(name, index)] = (w, w.image(index))
                self.restore_components()
                self.checkpoint('all_component_deltas_verified')
                # Resolve all original/guest-hive inputs before touching output WIMs.
                prepared = {}
                for profile in ('486', 'native'):
                    prepared[profile] = []
                    for image in self.profile['images'][profile]:
                        current = dict(image)
                        for op in image['operations']:
                            if 'before_sha256' in op:
                                w,h=self.sources[(image['wim'],image['source_index'])]
                                if sha(w.read(h,op['path'])) != op['before_sha256']:
                                    raise ValueError('Original driver differs at '+op['path'])
                        for row in image.get('deletions',[]):
                            w,h=self.sources[(image['wim'],image['source_index'])]
                            info=w.stat(h,row['path'])
                            if info['sha1']!=row['sha1'] or info['bytes']!=row['bytes']:
                                raise ValueError('Deleted-file original identity differs')
                        current['resolved'] = [(op, None if op['resource']['type'] == 'embedded' else self.resolve(op['resource'])) for op in image['operations']]
                        prepared[profile].append(current)
                dvd = {name: self.resolve(resource) for name, resource in self.profile['dvd'].items()}
            self.checkpoint('integration_resources_prepared')
            built = {}
            for profile in ('486', 'native'):
                built[profile] = self.build_profile(profile, prepared[profile])
                self.checkpoint(profile + '_wims_integrated_verified')
            files = dict(self.tree)
            def put(name, path):
                matches = [n for n in files if n.casefold() == name.casefold()]
                for n in matches:
                    del files[n]
                files[name] = path
            for name in list(files):
                if name.casefold() == 'autounattend.xml' or name.casefold() in {n.casefold()for n in self.profile.get('remove_dvd_files',[])}:
                    del files[name]
            for name, path in dvd.items():
                put(name, path)
            put('sources/boot.wim', built['486']['boot'])
            put('sources/install.wim', built['486']['install'])
            put('NATIVEX/boot.wim', built['native']['boot'])
            put('NATIVEX/install.wim', built['native']['install'])
            for name, resource in self.profile['extra_files'].items():
                put(name, self.resolve(resource))
            for name, row in self.profile['original_wims'].items():
                if name in self.source_wim_identity:
                    p = self.original[name]
                    if (p.stat().st_size, p.stat().st_mtime_ns) != self.source_wim_identity[name]:
                        raise ValueError('Original source WIM changed during build')
                    check_file(p, row)
            if self.source.is_file() and before != (self.source.stat().st_size, self.source.stat().st_mtime_ns):
                raise ValueError('Source ISO changed during build')
            save_master_inputs(self.app, self.work, files, self.profile['epoch'],self.profile_id,self.profile.get('iso_options'),self.profile.get('_edition_recipe'))
            self.checkpoint('iso_inputs_verified')
            self.event('Mastering ISO and verifying every file through all namespaces')
            self.state['iso'] = media.master(files, self.output, self.profile['epoch'], self.event,self.profile.get('iso_options'))
            self.state['iso']['path'] = str(self.output)
            self.checkpoint('iso_created_all_files_verified')
            self.output.with_suffix(self.output.suffix + '.sha256').write_text(self.state['iso']['sha256'] + '  ' + self.output.name + '\n', encoding='ascii')
            write_json(self.output.with_suffix(self.output.suffix + '.build.json'), self.state)
            self.event('Completed; boot and clean-install validation are separate')
            return self.state
        except BaseException as error:
            self.state['status'] = 'failed'
            self.state['error'] = type(error).__name__ + ': ' + str(error)
            write_json(self.work / 'BUILD-STATE.json', self.state)
            self.event(self.state['error'])
            raise

    def source_bytes(self, resource):
        if resource['type'] == 'dvd_original':
            raw = media.lookup(self.tree, resource['path']).read_bytes()
        elif resource['type'] == 'bootapp':
            raw = self.unpack_bootmgr(media.lookup(self.tree, 'bootmgr').read_bytes())
        else:
            w, h = self.sources[(resource['wim'], resource['index'])]
            raw = w.read(h, resource['path'], limit=64 * 1024 * 1024)
        if sha(raw) != resource['sha256']:
            raise ValueError('Original resource identity mismatch: ' + resource.get('path', resource['type']))
        return raw

    def cache_bytes(self, raw):
        path = self.cache / (sha(raw) + '.dat')
        if path.exists():
            if path.read_bytes() != raw:
                raise ValueError('Cache collision')
        else:
            path.write_bytes(raw)
        return path

    def restore_components(self):
        self.patched = {}
        for name, package in self.profile['packages'].items():
            originals = self.work / ('original-components-' + name)
            originals.mkdir()
            path = within(self.app, package['path'])
            for row in delta.manifest(path)['components']:
                raw = self.source_bytes(self.profile['component_sources'][row['source_sha256']])
                target = originals / row['source_name']
                if target.exists() and target.read_bytes() != raw:
                    raise ValueError('Ambiguous original component')
                target.write_bytes(raw)
            destination = self.work / ('patched-components-' + name)
            for row in delta.apply(path, originals, destination):
                self.patched[(name, row['output_name'])] = destination / row['output_name']

    def resolve(self, resource):
        kind = resource['type']
        if kind == 'patched':
            path = self.patched[(resource['package'], resource['name'])]
        elif kind == 'asset':
            path = within(self.assets, resource['name'])
            check_file(path, self.profile['assets'][resource['name']])
            # A one-file executable removes its extraction directory on exit.
            # Mastering checkpoints must retain their own exact resource bytes.
            path = self.cache_bytes(path.read_bytes())
            check_file(path, self.profile['assets'][resource['name']])
        elif kind == 'text':
            path = self.cache_bytes(bytes.fromhex(resource['hex']))
        elif kind in ('wim_original', 'dvd_original', 'bootapp'):
            path = self.cache_bytes(self.source_bytes(resource))
        elif kind == 'hive':
            from .hive import Hive
            source = self.cache_bytes(self.source_bytes(resource['original']))
            path = self.work / 'hives' / (sha(json.dumps(resource, sort_keys=True).encode()) + '.hive')
            if not path.exists():
                path.parent.mkdir(exist_ok=True)
                with Hive(source, self.work,self.profile.get('hive_save_version',(6,1))) as hive:
                    for change in resource['changes']:
                        actual = hive.get(change['key'], change['name']) if change['before'] is not None else None
                        expected = None if change['before'] is None else (change['before'][0], bytes.fromhex(change['before'][1]))
                        if expected is not None and actual != expected:
                            raise ValueError('Offline hive original value differs')
                        hive.put(change['key'], change['name'], change['kind'], bytes.fromhex(change['hex']))
                    for row in resource.get('delete_values',[]):hive.delete_value(row['key'],row['name'])
                    for key in resource.get('delete_keys',[]):hive.delete_key(key)
                    for key in resource.get('create_keys',[]):hive.create_key(key)
                    hive.save(path)
                with Hive(path, self.work) as hive:
                    for change in resource['changes']:
                        if hive.get(change['key'], change['name']) != (change['kind'], bytes.fromhex(change['hex'])):
                            raise ValueError('Offline hive readback differs')
                    for row in resource.get('delete_values',[]):
                        try:hive.get(row['key'],row['name'])
                        except OSError as error:
                            if error.winerror!=2:raise
                        else:raise ValueError('Deleted hive value remains')
        else:
            raise ValueError('Unknown resource type: ' + kind)
        if resource.get('sha256') and digest(path) != resource['sha256']:
            raise ValueError('Resolved resource hash differs')
        return path

    def build_profile(self, profile, images):
        from .wim import Wim
        folder = self.work / ('wims-' + profile)
        folder.mkdir()
        built = {}
        for name in self.profile.get('wim_order',('winre', 'boot', 'install')):
            target = folder / (name + '.wim')
            selected = [i for i in images if i['wim'] == name]
            index = 'all' if name == 'boot' or len(selected)>1 else selected[0]['source_index']
            self.command(['export', self.original[name], index, target, '--compress=LZX', '--check', '--threads=2'], profile + '-' + name + '-export')
            for image in selected:
                operations = []
                for op, source in image['resolved']:
                    source = built['winre'] if source is None else source
                    operations.append((op['path'], source, digest(source)))
                commands = ['add "' + p.as_posix() + '" "/' + path + '"' for path, p, _ in operations]
                commands += ['rename "/' + r['source'] + '" "/' + r['target'] + '"' for r in image['renames']]
                commands += ['delete "/'+r['path']+'"' for r in image.get('deletions',[])]
                self.command(['update', target, image['output_index'], '--check', '--no-acls', '--threads=2'], profile + '-' + name + '-' + str(image['output_index']) + '-update', '\n'.join(commands) + '\n')
                image['verified_operations'] = operations
            if name == 'boot':
                self.command(['info', target, 2, '--boot', '--check'], profile + '-boot-index')
            options = ['--recompress', '--compress=LZX:50', '--threads=1'] if name == 'boot' and profile == '486' else ['--threads=2']
            self.command(['optimize', target, '--check', *options], profile + '-' + name + '-optimize')
            self.command(['verify', target], profile + '-' + name + '-verify')
            with Wim(target, self.work / 'scratch') as w:
                for image in selected:
                    h = w.image(image['output_index'])
                    for path, _, expected in image['verified_operations']:
                        if sha(w.read(h, path, limit=512 * 1024 * 1024)) != expected:
                            raise ValueError('WIM integration readback mismatch: ' + path)
                    renamed = {r['source'].casefold() for r in image['renames']}
                    for row in image['preserved']:
                        if row['path'].casefold() not in renamed and sha(w.read(h, row['path'])) != row['sha256']:
                            raise ValueError('Preserved component changed')
                    for row in image['renames']:
                        if sha(w.read(h, row['target'])) != row['sha256']:
                            raise ValueError('Renamed microcode module mismatch')
                        try:
                            w.stat(h, row['source'])
                        except OSError as error:
                            if error.winerror not in (2, 3):
                                raise
                        else:
                            raise ValueError('Original microcode module remains active')
                    for row in image.get('deletions',[]):
                        try:w.stat(h,row['path'])
                        except OSError as error:
                            if error.winerror not in (2,3):raise
                        else:raise ValueError('Deleted original file remains in WIM')
                    if profile == 'native':
                        for path, expected in image.get('native_originals',self.profile['native_originals']).items():
                            if sha(w.read(h, path)) != expected:
                                raise ValueError('Native CPU component changed')
                if name == 'install':
                    for image in selected:
                        self.registry_invariants(w,w.image(image['output_index']),profile)
                        if 'edition_name'in image:
                            import xml.etree.ElementTree as ET
                            metadata=ET.fromstring(w.xml(w.image(image['output_index'])))
                            if metadata.findtext('NAME')!=image['edition_name']:
                                raise ValueError('Output edition name differs')
                            edition=metadata.findtext('WINDOWS/EDITIONID')
                            if edition is not None and edition!=image['edition_id']:
                                raise ValueError('Output edition identity differs')
                    if len(selected)>1:
                        import xml.etree.ElementTree as ET
                        if len(ET.fromstring(w.xml()).findall('IMAGE'))!=len(selected):
                            raise ValueError('Unexpected extra or missing output edition')
            if name == 'boot':
                with target.open('rb') as stream:
                    header = stream.read(208)
                if struct.unpack_from('<I', header, 0x78)[0] != 2:
                    raise ValueError('WIM boot index differs')
            built[name] = target
            self.event(profile + ' ' + name + ': all operations verified')
        return built

    def registry_invariants(self, w, h, profile):
        from .hive import Hive
        defaults = read_json(self.app / self.profile.get('registry_defaults','profiles/windows7-registry-defaults.json'))
        with Hive(self.cache_bytes(w.read(h, 'Windows/System32/config/SYSTEM', limit=64 * 1024 * 1024)), self.work) as hive:
            for row in defaults['values']:
                data = ('\0'.join(row['strings']) + '\0\0' if row['kind'] == 7 else row['text'] + '\0').encode('utf-16le')
                if hive.get(row['key'], row['name']) != (row['kind'], data):
                    raise ValueError('Installer registry invariant differs')
        for row in defaults['service_dlls']:
            if sha(w.read(h, row['path'])) != row['sha256']:
                raise ValueError('Installer service DLL differs')
        with Hive(self.cache_bytes(w.read(h, 'Windows/System32/config/SAM')), self.work) as hive:
            key = 'SAM\\Domains\\Account\\Users\\Names'
            accounts = {n: hive.get(key + '\\' + n, '') for n in hive.children(key)}
            if accounts != {'Administrator': (500, b''), 'Guest': (501, b'')}:
                raise ValueError('Installation image has unexpected precreated accounts')
        self.event(profile + ': stock SAM/RPC defaults and service DLLs verified')


def save_master_inputs(app, work, files, epoch,profile='windows7',iso_options=None,edition_recipe=None):
    rows = {name: {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': digest(path)} for name, path in files.items()}
    write_json(work / 'MASTER-INPUTS.json', {
        'format': 'legacy-iso-master-checkpoint-v1', 'wims_verified': True, 'epoch': epoch,
        'profile':profile,'iso_options':iso_options,'edition_recipe':edition_recipe,
        'profile_sha256': digest(within(app/'profiles',profile+'.json')), 'files': rows})


def resume_master(app, work, output, log=print):
    work, output = Path(work).resolve(strict=True), Path(output).resolve()
    if any(p.exists() for p in (output, output.with_suffix(output.suffix+'.partial'),
                               output.with_suffix(output.suffix+'.sha256'), output.with_suffix(output.suffix+'.build.json'))):
        raise ValueError('New ISO and sidecar paths are required')
    if not output.parent.is_dir() or output.is_relative_to(work):
        raise ValueError('New ISO must be outside the workspace')
    data = read_json(work / 'MASTER-INPUTS.json')
    if data['format'] != 'legacy-iso-master-checkpoint-v1' or not data['wims_verified']:
        raise ValueError('Verified master checkpoint required')
    if data['profile_sha256'] != digest(within(Path(app)/'profiles',data.get('profile','windows7')+'.json')):
        raise ValueError('Checkpoint profile differs')
    if data.get('edition_recipe'):check_file(within(Path(app),data['edition_recipe']['path']),data['edition_recipe'])
    state = read_json(work / 'BUILD-STATE.json')
    if 'iso_inputs_verified' not in state['completed_stages']:
        raise ValueError('Master inputs were not checkpointed')
    files = {}
    for name, row in data['files'].items():
        check_file(row['path'], row)
        files[name] = Path(row['path'])
    log('All master input hashes verified; reusing WIMs without modification')
    try:
        state['iso'] = media.master(files, output, data['epoch'], log,data.get('iso_options'))
    except BaseException as error:
        state['status'] = 'master_failed'
        state['error'] = type(error).__name__ + ': ' + str(error)
        state['updated_utc'] = datetime.now(timezone.utc).isoformat()
        write_json(work / 'BUILD-STATE.json',state)
        raise
    state['iso']['path'] = str(output)
    state['status'] = 'iso_created_all_files_verified'
    state['completed_stages'].append('iso_created_all_files_verified')
    state['master_resumed_from_verified_inputs'] = True
    state['updated_utc'] = datetime.now(timezone.utc).isoformat()
    state.pop('error',None)
    write_json(work / 'BUILD-STATE.json',state)
    output.with_suffix(output.suffix+'.sha256').write_text(state['iso']['sha256']+'  '+output.name+'\n',encoding='ascii')
    write_json(output.with_suffix(output.suffix+'.build.json'),state)
    return state
