"""Merge r1-RC4 documentation and generate a source-only publication package.

Requires retained local evidence and exact PE originals; never opens VM disks
or process memory and never changes ISO/WIM/binary inputs.
"""
from pathlib import Path
import argparse, csv, hashlib, importlib.util, io, json, os, re, sys, tempfile, zipfile, zlib
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
TEMPLATES = ROOT / 'documentation-templates'
sys.path.insert(0, str(WORKSPACE / 'windows7-overdrive-acpi/tools/python'))
import pefile

def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def json_bytes(value): return (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
def csv_bytes(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader(); writer.writerows(rows)
    return ('\ufeff' + stream.getvalue()).encode('utf-8')

def sanitize(value):
    if isinstance(value, dict): return {sanitize(k): sanitize(v) for k, v in value.items()}
    if isinstance(value, list): return [sanitize(v) for v in value]
    if isinstance(value, str):
        value = re.sub(r'[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+Downloads', '<WORKSPACE>', value, flags=re.I)
        value = re.sub(r'S-1-5-21-(?:\d+-){2,}\d+', '<GUEST-SID>', value)
        for guest_name in filter(None, os.environ.get('WINDOWS7_PRIVATE_GUEST_NAMES', '').split(';')):
            value = value.replace(guest_name, '<LOCAL-USER>')
        return value
    return value

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

def backup_old_texts():
    target = ROOT / 'documentation-private-history.zip'
    if target.exists():
        with zipfile.ZipFile(target) as archive:
            if archive.testzip() is not None: raise ValueError('Legacy documentation backup damaged')
        return target
    paths = [*ROOT.glob('README*.md')]
    paths += list((ROOT / 'documentacion-r3-primera-etapa').glob('*.txt'))
    paths += list(WORKSPACE.glob('Windows7-486-*-LEEME.txt'))
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as archive:
        manifest = {}
        for path in sorted(paths):
            name = path.relative_to(WORKSPACE).as_posix(); raw = path.read_bytes()
            archive.writestr(name, raw); manifest[name] = {'bytes': len(raw), 'sha256': sha(raw)}
        archive.writestr('MANIFEST.json', json_bytes(manifest))
    return target

def archive_superseded_packages():
    folder=ROOT/'documentation-history';folder.mkdir(exist_ok=True)
    rows=[]
    for path in sorted(WORKSPACE.iterdir()):
        if not path.is_file() or not re.fullmatch(r'Windows7-486-r[1-4](?:-rc4)?-(?:desarrollo|fuentes-evidencias)\.zip(?:\.sha256)?',path.name):continue
        target=(folder/path.name).resolve()
        if not target.is_relative_to(folder.resolve()):raise ValueError('Unsafe history destination')
        raw=path.read_bytes();row={'previous_name':path.name,'retained_path':target.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':sha(raw)}
        if target.exists():
            if target.read_bytes()!=raw:raise ValueError('Historical package collision')
            raise ValueError('Duplicate archive already exists; inspect before moving')
        path.rename(target);rows.append(row)
    index=folder/'index.json';previous=read(index) if index.exists() else []
    index.write_bytes(json_bytes(previous+rows))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=WORKSPACE / 'Windows7-486-documentation-and-reproduction')
    args = parser.parse_args(); destination = args.output.resolve()
    if not destination.is_relative_to(WORKSPACE.resolve()): raise ValueError('Output must stay in workspace')
    backup = backup_old_texts()
    archive_superseded_packages()
    files = {}; evidence_index = []; source_index = []
    def put(name, raw):
        if name in files: raise ValueError('Duplicate package path: ' + name)
        files[name] = raw
    def evidence(source, name, interpretation):
        source = Path(source); original = source.read_bytes(); public = json_bytes(sanitize(read(source)))
        put(name, public)
        evidence_index.append({'source': source.relative_to(ROOT).as_posix(), 'path': name,
            'original_sha256': sha(original), 'public_sha256': sha(public), 'interpretation': interpretation})
    iso = read(ROOT / 'r4/rc4-reproducibility-proof.json')['primary']
    replacements = {'@ISO_NAME@': Path(iso['path']).name, '@ISO_SHA@': iso['sha256'], '@ISO_BYTES@': f"{iso['bytes']:,}"}
    if (ROOT/'r5/cpu-auto-release.json').exists():
        iso5=read(ROOT/'r5/cpu-auto-release.json')['iso']
        replacements.update({'@R5_ISO_NAME@':Path(iso5['path']).name,'@R5_ISO_SHA@':iso5['sha256'],'@R5_ISO_BYTES@':f"{iso5['bytes']:,}"})
    if (ROOT/'r6/direct-driver-release.json').exists():
        iso6=read(ROOT/'r6/direct-driver-release.json')['iso']
        replacements.update({'@R6_ISO_NAME@':Path(iso6['path']).name,'@R6_ISO_SHA@':iso6['sha256'],'@R6_ISO_BYTES@':f"{iso6['bytes']:,}"})
    if (ROOT/'r6/benchmark/results.json').exists():
        bench_core=read(ROOT/'r6/benchmark/results.json')
        bench=read(ROOT/'r6/benchmark-full/results.json') if (ROOT/'r6/benchmark-full/results.json').exists() else bench_core
        def benchmark_table(result):
            table='| Alineación | Comparación | Directo, µs/op | #UD, µs/op | Factor | Menos tiempo |\n| --- | --- | ---: | ---: | ---: | ---: |\n'
            for row in result['summary']:
                comparison='igual' if row['comparison']=='equal' else 'distinta'
                table+=f"| {row['alignment']} bytes | {comparison} | {row['direct_guest_ns_median']/1000:.3f} | {row['UD_guest_ns_median']/1000:.3f} | {row['UD_over_direct_ratio']:.3f}× | {row['time_reduction_percent']:.2f}% |\n"
            return table
        totals=bench['storage_totals']
        replacements.update({'@BENCH_TABLE@':benchmark_table(bench),'@BENCH_CORE_TABLE@':benchmark_table(bench_core),'@BENCH_FREQ@':f"{bench['qpc_frequency']:,}".replace(',','.'),
            '@BENCH_RATIOS@':f"{min(r['UD_over_direct_ratio'] for r in bench['summary']):.2f}–{max(r['UD_over_direct_ratio'] for r in bench['summary']):.2f}×",
            '@BENCH_FILE_KIB@':f"{totals['file_delta_bytes']/1024:.2f}",'@BENCH_VIRTUAL_KIB@':f"{totals['image_virtual_delta_bytes']/1024:.0f}",
            '@BENCH_RESIDENT_KIB@':f"{totals['new_nonpageable_sections_page_rounded_bytes']/1024:.0f}"})
    for path in sorted(TEMPLATES.glob('*.md')):
        text = path.read_text(encoding='utf-8')
        for key, value in replacements.items(): text = text.replace(key, value)
        put(path.name, text.encode('utf-8'))
    for name in ('restore_components.py', 'verify_package.py'): put(name, (TEMPLATES / name).read_bytes())

    historical = read(ROOT / 'documentacion-r3-primera-etapa/COMPONENTES-HASHES.json')
    current = read(ROOT / 'r96/components.json')['components']
    inputs = read(ROOT / 'inputs.json')['components']; boot = read(ROOT / 'bootmgr-input.json')
    originals = {}; outputs = {}; components = []; patch_ranges = []; sections = []; labels = []
    delta_stream = io.BytesIO(); delta_manifest = {'format': 'windows7-486-rc4-xor-v1', 'revision': 'r4 RC4', 'components': []}
    with zipfile.ZipFile(delta_stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for old in historical:
            name = old['component']
            original_path = Path(boot['packed_source']) if name == 'BOOTMGR' else ROOT / 'sources' / (boot['file'] if name == 'bootmgr-app.exe' else inputs[name]['file']) if name not in ('winsetup.dll', 'winlogon.exe') else ROOT / 'r2/inputs' / (old['source_sha256'][:16] + '-' + name)
            original = original_path.read_bytes()
            if len(original) != old['source_bytes'] or sha(original) != old['source_sha256']: raise ValueError('Original mismatch: ' + name)
            row = current.get(name, {'path': old['payload_path'], 'sha256': old['output_sha256']})
            result = Path(row['path']).read_bytes()
            if sha(result) != row['sha256']: raise ValueError('Final component mismatch: ' + name)
            output_name = 'nt486krn.exe' if name == 'ntoskrnl.exe' else 'hal486.dll' if name == 'halacpi.dll' else name
            entry = {'component': name, 'source_name': name, 'source_bytes': len(original), 'source_sha256': sha(original),
                     'output_name': output_name, 'output_bytes': len(result), 'output_sha256': sha(result)}
            components.append(entry); originals[name] = original; outputs[name] = result
            member = f'delta/{len(components)-1}.zlib'
            baseline = original[:len(result)].ljust(len(result), b'\0')
            archive.writestr(member, zlib.compress(bytes(a ^ b for a, b in zip(baseline, result)), 9))
            delta_manifest['components'].append({**entry, 'delta_member': member})
            if name == 'BOOTMGR': continue
            source_pe = pefile.PE(data=original); final_pe = pefile.PE(data=result)
            blocks = [('PE_HEADERS', 0, original[:source_pe.OPTIONAL_HEADER.SizeOfHeaders], result[:source_pe.OPTIONAL_HEADER.SizeOfHeaders], 0, 0)]
            for section in source_pe.sections:
                if section.SizeOfRawData:
                    blocks.append((section.Name.rstrip(b'\0').decode(), section.VirtualAddress, section.get_data(),
                        final_pe.get_data(section.VirtualAddress, section.SizeOfRawData), section.PointerToRawData,
                        final_pe.get_offset_from_rva(section.VirtualAddress)))
            for section, rva, before, after, original_offset, final_offset in blocks:
                if len(before) != len(after): raise ValueError('Section length mismatch')
                at = 0
                while at < len(before):
                    if before[at] == after[at]: at += 1; continue
                    start = at
                    while at < len(before) and before[at] != after[at]: at += 1
                    patch_ranges.append({'revision': 'r4 RC4', 'component': name, 'output_sha256': sha(result), 'section': section,
                        'rva': hex(rva+start), 'original_file_offset': hex(original_offset+start), 'final_file_offset': hex(final_offset+start),
                        'length': at-start, 'before_hex': before[start:at].hex(), 'after_hex': after[start:at].hex()})
            old_rvas = {s.VirtualAddress for s in source_pe.sections}
            for section in final_pe.sections:
                sections.append({'component': name, 'revision': 'r4 RC4', 'section': section.Name.rstrip(b'\0').decode(),
                    'rva': hex(section.VirtualAddress), 'virtual_bytes': section.Misc_VirtualSize,
                    'file_offset': hex(section.PointerToRawData), 'raw_bytes': section.SizeOfRawData,
                    'characteristics': hex(section.Characteristics), 'added': section.VirtualAddress not in old_rvas,
                    'raw_sha256': sha(section.get_data())})
            for origin, mapping in [('labels', row.get('labels', {})), ('global_ud.labels', row.get('global_ud', {}).get('labels', {}))]:
                for label, rva in sorted(mapping.items()):
                    labels.append({'component': name, 'origin': origin, 'label': label, 'rva': hex(rva),
                                   'final_file_offset': hex(final_pe.get_offset_from_rva(rva))})
        archive.writestr('manifest.json', json_bytes(delta_manifest))
    put('Windows7-486-RC4-components.w7p', delta_stream.getvalue())
    restore_module = load_module('public_component_restore', TEMPLATES / 'restore_components.py')
    with tempfile.TemporaryDirectory(prefix='w7-doc-delta-', dir=WORKSPACE) as temporary:
        temporary = Path(temporary); original_dir = temporary / 'originals'; original_dir.mkdir()
        for name, raw in originals.items(): (original_dir / name).write_bytes(raw)
        package = temporary / 'patch.w7p'; package.write_bytes(delta_stream.getvalue())
        restored = temporary / 'restored'; restore_module.restore(package, original_dir, restored)
        for row in components:
            if sha((restored / row['output_name']).read_bytes()) != row['output_sha256']: raise ValueError('Delta roundtrip mismatch')
        rejected_existing = rejected_wrong = False
        try: restore_module.restore(package, original_dir, restored)
        except ValueError: rejected_existing = True
        (original_dir / 'halacpi.dll').write_bytes(b'incorrect original')
        wrong_output = temporary / 'wrong-must-not-exist'
        try: restore_module.restore(package, original_dir, wrong_output)
        except ValueError: rejected_wrong = True
        if not rejected_existing or not rejected_wrong or wrong_output.exists(): raise ValueError('Delta rejection test failed')
    put('tables/DELTA-VERIFICATION.json', json_bytes({'status': 'pass', 'components': len(components), 'exact_roundtrip': True,
        'wrong_source_rejected_before_output': rejected_wrong, 'existing_directory_rejected': rejected_existing,
        'delta_sha256': sha(delta_stream.getvalue())}))
    put('tables/COMPONENTS.json', json_bytes(components))
    put('tables/PATCH-BYTES.csv', csv_bytes(patch_ranges)); put('tables/SECTIONS.csv', csv_bytes(sections)); put('tables/LABELS.csv', csv_bytes(labels))
    offsets = []
    for entry in read(ROOT / 'documentacion-r3-primera-etapa/OFFSETS-CLAVE.json'):
        name = entry['component']; rva = int(entry['rva'], 16); pe = pefile.PE(data=outputs[name]); size = len(bytes.fromhex(entry['bytes_r3']))
        offsets.append({'revision': 'r3', 'component': name, 'label': entry['label'], 'rva': entry['rva'], 'file_offset': entry['file_offset_final'],
            'before_hex': entry['bytes_original_or_parent'], 'after_or_context_hex': entry['bytes_r3'], 'baseline_or_note': entry['baseline']})
        offsets.append({'revision': 'r4 RC4', 'component': name, 'label': entry['label'], 'rva': entry['rva'], 'file_offset': hex(pe.get_offset_from_rva(rva)),
            'before_hex': entry['bytes_original_or_parent'], 'after_or_context_hex': pe.get_data(rva, size).hex(), 'baseline_or_note': entry['baseline']})
    for label, entry in read(ROOT / 'r4/rc4-offsets.json')['offsets'].items():
        pe = pefile.PE(data=outputs['ntoskrnl.exe']); rva = int(entry['rva'], 16)
        if pe.get_offset_from_rva(rva) != int(entry['file_offset'], 16) or pe.get_data(rva, len(bytes.fromhex(entry['bytes']))).hex() != entry['bytes']:
            raise ValueError('RC4 offset verification failed: ' + label)
        offsets.append({'revision': 'r4 RC4', 'component': 'ntoskrnl.exe', 'label': label, 'rva': entry['rva'], 'file_offset': entry['file_offset'],
            'before_hex': '', 'after_or_context_hex': entry['bytes'], 'baseline_or_note': '16-byte context; not a replacement length'})
    offsets.append({'revision': 'r4 RC4', 'component': 'ntoskrnl.exe', 'label': 'g_CiEnabled', 'rva': '0x138ddc',
        'file_offset': '', 'before_hex': '', 'after_or_context_hex': '', 'baseline_or_note': 'BSS; no on-disk byte'})
    put('tables/OFFSETS.csv', csv_bytes(offsets))

    revisions = []
    for sidecar in sorted(WORKSPACE.glob('Windows7-SP1-x86-486*.iso.sha256')):
        path = sidecar.with_suffix(''); parts = sidecar.read_text().split()
        if not path.exists(): continue
        revisions.append({'file': path.name, 'bytes': path.stat().st_size, 'sha256': parts[0], 'source': 'retained ISO checksum sidecar; prior full readback recorded separately'})
    put('tables/REVISIONS.json', json_bytes(revisions))
    r5_release = ROOT / 'r5/cpu-auto-release.json'
    if r5_release.exists():
        release5=read(r5_release);native5=read(ROOT/'r5/native/native-profile.json')
        runtime5=read(ROOT/'r5/native-boot-validation.json') if (ROOT/'r5/native-boot-validation.json').exists() else {'status':'pending','native_boot_validated':False,'clean_install_validated':False}
        put('tables/R5-STATUS.json',json_bytes(sanitize({'release':release5,'functional_validation':runtime5,
            'complete_clean_install_validated':False,'existing_installation_auto_conversion':False})))
        put('tables/R5-ROUTES.json',json_bytes(release5['routes']))
        for filename in ('selector-native-tests.json','grub-selector-tests.json','native-hal.json','boot-failures.json','native-normalization-repair.json','native-loader-policy-fix.json','native-runtime-state-control.json','native-runtime-state.json','native-runtime-reader-correction.json','native-installer-registry-check.json','native-setup-screenshot.json','native-setup-image-source-proof.json','r5-reproducibility-proof.json','cpu-auto-release.json','native-boot-validation.json'):
            source=ROOT/'r5'/filename
            if source.exists():evidence(source,'evidence/r5/'+filename,'r5 candidate-specific result; consult current R5-STATUS.json')
        screenshot_meta=ROOT/'r5/native-setup-screenshot.json'
        if screenshot_meta.exists():
            screenshot=read(screenshot_meta);raw=Path(screenshot['evidence_path']).read_bytes()
            if sha(raw)!=screenshot['sha256']:raise ValueError('Native setup screenshot mismatch')
            put('screenshots/r5-overdrive-native-setup.jpg',raw)
        evidence(ROOT/'r5/native/native-profile.json','evidence/r5/native-profile.json','Native CPU profile, exact WIM identities and integration plans')
        offset5=[];hal5=(ROOT/'r5/native/halnat.dll').read_bytes();pe5=pefile.PE(data=hal5)
        for change in native5['hal']['changes']:
            rva=int(change['rva'],16)
            if pe5.get_data(rva,5).hex()!=change['after']:raise ValueError('Native HAL offset mismatch')
            offset5.append({'component':'halnat.dll','sha256':sha(hal5),'label':'P24T-gated PM read','rva':hex(rva),
                'file_offset':hex(pe5.get_offset_from_rva(rva)),'before_hex':change['before'],'after_or_context_hex':change['after']})
        for label,rva in native5['hal']['labels'].items():
            offset5.append({'component':'halnat.dll','sha256':sha(hal5),'label':label,'rva':hex(rva),
                'file_offset':hex(pe5.get_offset_from_rva(rva)),'before_hex':'','after_or_context_hex':pe5.get_data(rva,16).hex()})
        from stage2_prepare import unpack
        for component,path,rva in [('winload.exe',ROOT/'r5/native/winload.exe',0x29677),('BOOTNAT inner app',ROOT/'r5/native/BOOTNAT',0x21eba)]:
            raw=path.read_bytes()
            if component.startswith('BOOTNAT'):raw=unpack(raw)[0]
            pe=pefile.PE(data=raw)
            offset5.append({'component':component,'sha256':sha(raw),'label':'ImgpFilterValidationFailure INVALID_IMAGE_HASH only','rva':hex(rva),
                'file_offset':hex(pe.get_offset_from_rva(rva)),'before_hex':'f6450c20','after_or_context_hex':pe.get_data(rva,4).hex()})
            if component.startswith('BOOTNAT'):
                at=raw.index('\\Natv\\BCD'.encode('utf-16le'));rva=pe.get_rva_from_offset(at)
                offset5.append({'component':component,'sha256':sha(raw),'label':'Private DVD BCD path','rva':hex(rva),
                    'file_offset':hex(at),'before_hex':'\\Boot\\BCD'.encode('utf-16le').hex(),'after_or_context_hex':raw[at:at+18].hex()})
        put('tables/R5-GRUB-PATCH.json',json_bytes(release5['grub_selector']))
        put('tables/R5-NATIVE-OFFSETS.csv',csv_bytes(offset5))
        native_delta=io.BytesIO();manifest5={'format':'windows7-486-r5-native-xor-v1','revision':'r5 native CPU profile','components':[]}
        mapping5=[('halacpi.dll','halnat.dll',ROOT/'r5/native/halnat.dll'),('winload.exe','winload.exe',ROOT/'r5/native/winload.exe'),
                  ('BOOTMGR','BOOTMGR',ROOT/'r5/native/BOOTMGR'),('BOOTMGR','BOOTNAT',ROOT/'r5/native/BOOTNAT')]
        with zipfile.ZipFile(native_delta,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive5:
            for i,(source_name,output_name,path) in enumerate(mapping5):
                before=originals[source_name];after=path.read_bytes();size=len(after);member=f'delta/{i}.zlib'
                archive5.writestr(member,zlib.compress(bytes(a^b for a,b in zip(before[:size].ljust(size,b'\0'),after)),9))
                manifest5['components'].append({'source_name':source_name,'source_bytes':len(before),'source_sha256':sha(before),
                    'output_name':output_name,'output_bytes':size,'output_sha256':sha(after),'delta_member':member})
            archive5.writestr('manifest.json',json_bytes(manifest5))
        put('Windows7-486-R5-native-components.w7p',native_delta.getvalue())
        put('tables/R5-NATIVE-COMPONENTS.json',json_bytes(manifest5['components']))
        with tempfile.TemporaryDirectory(prefix='w7-doc-native-delta-',dir=WORKSPACE) as temporary:
            temporary=Path(temporary);source_dir=temporary/'originals';source_dir.mkdir()
            for name,raw in originals.items():(source_dir/name).write_bytes(raw)
            patch=temporary/'native.w7p';patch.write_bytes(native_delta.getvalue());output_dir=temporary/'outputs'
            restore_module.restore(patch,source_dir,output_dir)
            for row in manifest5['components']:
                if sha((output_dir/row['output_name']).read_bytes())!=row['output_sha256']:raise ValueError('Native delta roundtrip mismatch')
        for path in (ROOT/'r5').iterdir():
            if path.is_file() and path.suffix in {'.c','.sh'}:put('sources/windows7-486/r5/'+path.name,path.read_bytes())
    if (ROOT/'r6/direct-driver-release.json').exists():
        release6=read(ROOT/'r6/direct-driver-release.json')
        evidence(ROOT/'r6/direct-driver-release.json','tables/R6-STATUS.json','r6 current direct-driver release and validation limits')
        for name in ('direct-driver-components.json','direct-driver-tests.json','driver-wim-build.json','direct-driver-runtime-proof.json','driver-probe-validation.json','driver-probe-history.json','r6-reproducibility-proof.json','rc1-D1-diagnosis.json','rc2-fix-verification.json','runtime-reader-correction.json','rc2-setup-screenshot.json'):
            if (ROOT/'r6'/name).exists():evidence(ROOT/'r6'/name,'evidence/r6/'+name,'r6 direct-driver construction, tests or bounded runtime evidence')
        if (ROOT/'r6/rc2-setup-screenshot.json').exists():
            shot=read(ROOT/'r6/rc2-setup-screenshot.json');raw=Path(shot['path']).read_bytes()
            if sha(raw)!=shot['sha256']:raise ValueError('r6 setup screenshot changed')
            put('screenshots/r6-rc2-setup-language.jpg',raw)
        rows6=read(ROOT/'r6/direct-driver-components.json')['components'];delta6=io.BytesIO()
        manifest6={'format':'windows7-486-r6-drivers-xor-v1','revision':'r6 direct kernel drivers','components':[]};offsets6=[]
        with zipfile.ZipFile(delta6,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive6:
            for row in rows6:
                if not row['changes']:continue
                before=Path(row['source']).read_bytes();after=Path(row['path']).read_bytes()
                if sha(before)!=row['source_sha256'] or sha(after)!=row['sha256']:raise ValueError('r6 driver identity mismatch')
                if row.get('symbol_report'):
                    symbol_path=Path(row['symbol_report'])
                    evidence(symbol_path,'sources/windows7-486/reports/'+symbol_path.name,'Matched public symbol labels used to prove r6 driver hook boundaries; no PDB binary included')
                member=f'delta/{len(manifest6["components"])}.zlib';size=len(after)
                archive6.writestr(member,zlib.compress(bytes(a^b for a,b in zip(before[:size].ljust(size,b'\0'),after)),9))
                manifest6['components'].append({'source_name':row['name'],'source_bytes':len(before),'source_sha256':sha(before),
                    'output_name':row['name'],'output_bytes':size,'output_sha256':sha(after),'delta_member':member})
                pe6=pefile.PE(data=after)
                for change in row['changes']:
                    site=int(change['site'],16);hook=int(change.get('hook_site',change['site']),16)
                    offsets6.append({'driver':row['name'],'source_sha256':sha(before),'output_sha256':sha(after),'cas_rva':hex(site),
                        'hook_rva':hex(hook),'output_file_offset':hex(pe6.get_offset_from_rva(hook)),
                        'trampoline_rva':change['trampoline'],'length':change['length'],'function':change['function'],
                        'original_cas_bytes':change['source_bytes'],'hook_bytes':pe6.get_data(hook,change['length']).hex()})
            archive6.writestr('manifest.json',json_bytes(manifest6))
        put('Windows7-486-R6-driver-components.w7p',delta6.getvalue());put('tables/R6-DRIVER-OFFSETS.csv',csv_bytes(offsets6))
        put('tables/R6-DRIVER-COMPONENTS.json',json_bytes(manifest6['components']))
        if (ROOT/'r6/benchmark/results.json').exists():
            for name in ('results.json','harness-tests.json','driver.json','media.json','memory-cost.json'):
                evidence(ROOT/'r6/benchmark'/name,'evidence/r6/benchmark/'+name,'CAS64 benchmark in a separate actual DX4 VM; distinguish guest QPC timings from hardware or full-system performance')
            put('tables/R6-BENCHMARK-CORE-SAMPLES.csv',(ROOT/'r6/benchmark/samples.csv').read_bytes())
            if (ROOT/'r6/benchmark-full/results.json').exists():
                for name in ('results.json','harness-tests.json','driver.json','media.json'):
                    evidence(ROOT/'r6/benchmark-full'/name,'evidence/r6/benchmark-full/'+name,'Real DX4 comparison including representative site detour and register-preservation cost')
                put('tables/R6-BENCHMARK-SAMPLES.csv',(ROOT/'r6/benchmark-full/samples.csv').read_bytes())
            else:put('tables/R6-BENCHMARK-SAMPLES.csv',(ROOT/'r6/benchmark/samples.csv').read_bytes())
        with tempfile.TemporaryDirectory(prefix='w7-doc-driver-delta-',dir=WORKSPACE) as temporary:
            temporary=Path(temporary);source_dir=temporary/'originals';source_dir.mkdir()
            for row in rows6:
                if row['changes']:(source_dir/row['name']).write_bytes(Path(row['source']).read_bytes())
            patch=temporary/'drivers.w7p';patch.write_bytes(delta6.getvalue());output_dir=temporary/'outputs'
            restore_module.restore(patch,source_dir,output_dir)
            for row in manifest6['components']:
                if sha((output_dir/row['output_name']).read_bytes())!=row['output_sha256']:raise ValueError('r6 delta roundtrip mismatch')
    integration = read(ROOT / 'r96/final-media-plan.json')
    put('tables/INTEGRATION.json', json_bytes(sanitize(integration)))
    for path in (ROOT / 'documentacion-r3-primera-etapa').glob('*'):
        if path.is_file() and path.suffix.lower() in ('.json', '.csv'):
            if path.suffix.lower() == '.json': evidence(path, 'evidence/history/r3/' + path.name, 'Frozen r3 first-stage record; later progress is in the consolidated report')
            else: put('evidence/history/r3/' + path.name, path.read_bytes())
    r4_reports = [
        'rc4-offsets.json','ci-policy-correction.json','ci-policy-offsets.json','kernel-byte-diff-vs-r3.json',
        'ci-policy-runtime-evidence.json','process1-correction-runtime-proof.json','rc3-specialize-bcd-success.json','rc3-native-loader-paths.json',
        'pnp-ndis-remove-wait.json','pnp-continuation-analysis.json','cpu-control-outcome.json','setup-child-retry0.json','setup-child-retry-tests.json',
        'nsi-cas-fault-context.json','nsi-orphan-lock-analysis.json','retry0-pptp-rpc-owner.json','user-cas-alignment-candidate-tests.json',
        'ci-policy-tests-cas4.json','all-components-cas-classified.json','all-components-cas-audit.json',
        'temp-corruption-diagnosis.json','temp-corruption-cluster-owners.json','temp-corruption-raw-index-comparison.json',
        'post-chkdsk-system-recovery-plan.json','post-chkdsk-system-recovery-applied.json',
        'sam-alias-recovery-diagnosis.json','account-recovery-success.json','iso-sam-alias-baseline.json',
        'after-alias-check-reboot-proof.json','first-desktop-search-wait.json','first-logon-worker-command-lines.json',
        'current-vm-desktop-validated.json','dx2-native-cpuid-gate.json','86box-cpuid-gate-location.json',
        'dx2-no-cpuid-desktop-proof.json','desktop-session-identity-dx2-no-cpuid-explorer.json',
        'system-properties-screenshot.json','dx2-system-properties-screenshot.json','rc4-reproducibility-proof.json',
        'clean-checkpoint-cloned.json','clean-checkpoint-applied.json','clean-checkpoint-test-plan.json']
    for name in r4_reports:
        path = ROOT / 'r4' / name
        if path.exists(): evidence(path, 'evidence/r4/' + name, 'Time-specific observation; later observations may supersede pending flags')
    for name in ('r2/hal-tsc-failure-analysis.json','r3/process1-failure-analysis.json','reports/validation.json'):
        path = ROOT / name
        if path.exists(): evidence(path, 'evidence/' + name, 'Historical revision evidence')
    preserved = [
        ('r3/vm/disk.img','first stage completed','672daadfb1937c6a562fa00577cf87660cd88806f78fd3c72e340cf1947eeed4'),
        ('r4/vm/disk-before-nsi-trace.img','second-phase checkpoint','ab375078eb1b03e02e0090c0661850556f078905c9a7687c8649cbb35ada68cd'),
        ('r4/vm/disk-temp-corruption-preserved.img','cross-linked Temp/SYSTEM before CHKDSK','e2c6132c6689f668c3869ef9de1f8e98f2d8cd63aaa1642e108587e2b5efc599'),
        ('r4/vm/disk-post-chkdsk-preserved.img','SYSTEM zero bytes','5fbd994a7dc29f394e5c2a54513db34f5813adc85c4ec18ff0be6bc6634a1c71'),
        ('r4/vm/disk-post-oobe-no-user-preserved.img','OOBE completed without account','93219a239ad3b4cc80d61608c552abc61afb5077b82d558a6db8b8d4853d5fe6'),
        ('r4/vm/disk-before-sam-alias-repair-preserved.img','before NPFS aliases repair','18c7d717bc3f35d4630f43c9bb7f96ad888822bd9263673b10328c8de6e43e97')]
    put('tables/PRESERVED-STATES.json', json_bytes([{'local_path': p, 'state': s, 'recorded_sha256': h, 'included_in_public_package': False} for p,s,h in preserved]))
    hardware=[]
    import configparser
    for label,relative in [('r3 first-stage saved configuration','r3/vm/86box.cfg'),('r4 before NSI tracing','r4/before-nsi-trace/86box.cfg'),('r4 configuration now, after user hardware changes','r4/vm/86box.cfg'),('r5 isolated probe configuration now','r5/vm/86box.cfg')]:
        path=ROOT/relative
        if path.exists():
            config=configparser.ConfigParser(interpolation=None);config.read(path,encoding='utf-8-sig')
            hardware.append({'label':label,'configuration':relative,'configuration_sha256':sha(path.read_bytes()),
                'cpu_family':config['Machine']['cpu_family'],'cpu_speed':config['Machine']['cpu_speed'],
                'dynarec_in_configuration':config['Machine'].get('cpu_use_dynarec'),'ram_mib':int(config['Machine']['mem_size'])//1024,
                'video':config['Video']['gfxcard'],'not_proof_of_hardware_active_in_an_earlier_snapshot':True})
    put('tables/HARDWARE-PROFILES.json',json_bytes(hardware))
    status = {'date_caracas': '2026-11-30', 'revision': 'r4 RC4', 'recovered_desktop': True, 'dx2_without_native_cpuid_desktop': True,
        'clean_install_validated': False, 'independent_checkpoint_booted': False, 'original_ntfs_corruption_trigger_resolved': False,
        'hardware_validated': '86Box only', 'iso': {'file': Path(iso['path']).name, 'bytes': iso['bytes'], 'sha256': iso['sha256']},
        'iso_file_not_modified_by_documentation': True, 'new_cpu_dispatch_revision': 'r5 candidate built; see tables/R5-STATUS.json for actual functional result'}
    if (ROOT/'r6/direct-driver-release.json').exists():status['latest_release']=read(ROOT/'r6/direct-driver-release.json')['revision']+'; see tables/R6-STATUS.json for actual runtime validation'
    put('STATUS.json', json_bytes(status))
    exclusions = []
    private_source_names = {'w7account.c','w7account_service.c','build_w7account.sh','build_w7account_service.sh',
        'prepare_account_recovery.py','prepare_account_recovery2.py','prepare_account_service.py','apply_account_recovery_wsl.py',
        'finalize_account_recovery.py','finalize_recovered_desktop.py','finalize_dx2_no_cpuid.py',
        'finalize_rc4.py','finalize_revision4.py','finalize_revision3.py','finalize_release.py','document_first_stage_r3.py'}
    for path in sorted(ROOT.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {'.py','.ps1','.sh','.c'}: continue
        if path.name in private_source_names:
            exclusions.append({'source': path.name, 'reason': 'Local account-specific helper or superseded local documentary generator; retained privately'}); continue
        name = 'sources/windows7-486/' + path.name; raw = path.read_bytes(); put(name, raw)
        source_index.append({'source': path.name, 'path': name, 'sha256': sha(raw)})
    for name in ('inputs.json','bootmgr-input.json','installer-registry-defaults.json'):
        evidence(ROOT / name, 'sources/windows7-486/' + name, 'Original input identities; public path markers are informational')
    for template in sorted(TEMPLATES.iterdir()):
        if template.is_file() and template.suffix in {'.md','.py'}:
            put('sources/windows7-486/documentation-templates/'+template.name,template.read_bytes())
    for revision in ('r2','r3','r4'):
        for name in ('components.json','bootstrap.json','media-plan.json','final-media-plan.json','source-wims.json','wim-build.json','admission-tests.json'):
            path = ROOT / revision / name
            if path.exists(): evidence(path, 'sources/windows7-486/' + revision + '/' + name, 'Historical build manifest; requires retained original payloads')
        for path in (ROOT / revision).glob('*'):
            if path.is_file() and path.suffix in {'.c','.sh'} and 'account' not in path.name:
                put('sources/windows7-486/' + revision + '/' + path.name, path.read_bytes())
    frozen_recipe = ROOT / 'r97/media/486-BUILD-SOURCES.ZIP'
    put('frozen-iso-recipe/486-BUILD-SOURCES.ZIP', frozen_recipe.read_bytes())
    put('Windows7-486-r3-componentes.w7p', (ROOT / 'Windows7-486-r3-componentes.w7p').read_bytes())
    reconstruction = {'originals': read(ROOT / 'documentacion-r3-primera-etapa/CONSTRUCCION-ENTRADAS.json'),
        'rc4_wims': read(ROOT / 'r96/wim-build.json'), 'iso_recipe_source_bundle_sha256': sha(frozen_recipe.read_bytes()),
        'parent_rc4_components': 'tables/COMPONENTS.json', 'requires_retained_workspace_payloads': True,
        'frozen_iso_sources_not_regenerated_for_new_documentation': True}
    put('RECONSTRUCTION-INPUTS.json', json_bytes(sanitize(reconstruction)))
    for metadata, name in [('system-properties-screenshot.json','am5x86-system-properties.jpg'),('dx2-system-properties-screenshot.json','dx2-sin-cpuid.jpg')]:
        row = read(ROOT / 'r4' / metadata); raw = Path(row['evidence_path']).read_bytes()
        if sha(raw) != row['sha256']: raise ValueError('Screenshot identity mismatch')
        put('screenshots/' + name, raw)
    put('EVIDENCE-INDEX.json', json_bytes(evidence_index)); put('SOURCE-INDEX.json', json_bytes({'included': source_index, 'excluded': exclusions}))
    index = '# Índice de evidencias\n\nEl informe vigente es [DOCUMENTACION-ES.md](DOCUMENTACION-ES.md). Los JSON son registros de su momento: un campo pending de una captura antigua no invalida una comprobación posterior. Los derivados públicos y originales locales tienen hashes distintos si hubo sustitución de identificadores.\n\n'
    for row in evidence_index: index += f"- [{row['source']}]({row['path']}): {row['interpretation']}.\n"
    put('EVIDENCIAS.md', index.encode('utf-8'))
    put('.gitignore', b'__pycache__/\n*.pyc\n*.iso\n*.wim\n*.img\n*.bin\n*.exe\n*.dll\n*.pdb\n*.evtx\n')
    manifest = {'format': 'windows7-486-documentation-v1', 'scope': 'public sources and evidence; no Windows media',
        'files': {name: {'bytes': len(raw), 'sha256': sha(raw)} for name,raw in sorted(files.items())}}
    previous = read(destination / 'MANIFEST.json')['files'] if (destination / 'MANIFEST.json').exists() else {}
    destination.mkdir(exist_ok=True)
    existing = {p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file()}
    if existing - set(previous) - {'MANIFEST.json'}: raise ValueError('Untracked files in publication folder; refusing overwrite')
    for name, row in previous.items():
        path = destination / name
        if path.exists() and sha(path.read_bytes()) != row['sha256']: raise ValueError('Publication file edited outside generator: ' + name)
    for name, raw in files.items():
        path = destination / name
        if not path.resolve().is_relative_to(destination): raise ValueError('Unsafe publication path')
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
    for name in set(previous) - set(files): (destination / name).unlink()
    (destination / 'MANIFEST.json').write_bytes(json_bytes(manifest))
    verifier = load_module('publication_verify', TEMPLATES / 'verify_package.py'); verification = verifier.verify(destination)
    archive_path = WORKSPACE / (destination.name + '.zip')
    temporary_zip = archive_path.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temporary_zip, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(destination.rglob('*')):
            if path.is_file(): archive.writestr(destination.name + '/' + path.relative_to(destination).as_posix(), path.read_bytes())
    with zipfile.ZipFile(temporary_zip) as archive:
        if archive.testzip() is not None: raise ValueError('Public archive CRC failed')
        for name, row in manifest['files'].items():
            if sha(archive.read(destination.name + '/' + name)) != row['sha256']: raise ValueError('Public archive hash failed')
    temporary_zip.replace(archive_path)
    archive_sha = sha(archive_path.read_bytes()); archive_path.with_suffix('.zip.sha256').write_text(archive_sha + '  ' + archive_path.name + '\n', encoding='ascii')
    canonical = {'folder': str(destination), 'document': str(destination / 'DOCUMENTACION-ES.md'), 'archive': str(archive_path),
        'sha256': archive_sha, 'private_legacy_backup': str(backup), 'verification': verification, 'component_deltas_verified': 9}
    if r5_release.exists():canonical['native_component_deltas_verified']=4
    if (ROOT/'r6/direct-driver-release.json').exists():canonical['direct_driver_deltas_verified']=len(manifest6['components'])
    (ROOT / 'documentation-canonical.json').write_bytes(json_bytes(canonical))
    pointer = '# Documentación consolidada\n\nLa referencia vigente integra r1–r4, offsets, revisiones y el arranque sin CPUID:\n\n[Windows 7 486: informe y reproducción](../' + destination.name + '/README.md).\n\nLos textos parciales originales están preservados una sola vez en `documentation-private-history.zip`. Las tablas históricas conservan su revisión.\n'
    for path in ROOT.glob('README*.md'): path.write_text(pointer, encoding='utf-8')
    for path in (ROOT / 'documentacion-r3-primera-etapa').glob('*.txt'):
        path.write_text('Documento integrado en ../../' + destination.name + '/DOCUMENTACION-ES.md y REPRODUCCION.md.\nLas tablas de esta carpeta siguen siendo evidencia histórica de r3.\nOriginal preservado en ../documentation-private-history.zip.\n', encoding='utf-8')
    for path in WORKSPACE.glob('Windows7-486-*-LEEME.txt'):
        path.write_text('Documentación unificada: ' + destination.name + '/README.md\nInforme completo: ' + destination.name + '/DOCUMENTACION-ES.md\nReproducción: ' + destination.name + '/REPRODUCCION.md\n', encoding='utf-8')
    print(json.dumps({**canonical, 'archive_bytes': archive_path.stat().st_size, 'changed_ranges': len(patch_ranges), 'offsets': len(offsets)}, ensure_ascii=False))

if __name__ == '__main__': main()
