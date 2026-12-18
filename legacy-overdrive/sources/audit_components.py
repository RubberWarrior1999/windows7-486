import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools' / 'python'))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32


def main():
    report = {'wim_images': {}, 'binaries': [], 'hal_io': []}
    for kind in ['boot', 'install']:
        tree = ET.fromstring((ROOT / f'work/{kind}-info.xml').read_bytes())
        report['wim_images'][kind] = [dict(index=i.attrib['INDEX'], name=i.findtext('NAME'),
            architecture=i.findtext('WINDOWS/ARCH'), edition=i.findtext('WINDOWS/EDITIONID'),
            version={c.tag: c.text for c in i.findall('WINDOWS/VERSION/*')}) for i in tree.findall('IMAGE')]
    for path in (ROOT / 'work/components').rglob('*'):
        if path.suffix.lower() not in ('.dll', '.exe') or not path.stat().st_size:
            continue
        data = path.read_bytes()
        pe = pefile.PE(data=data)
        ver = pe.VS_FIXEDFILEINFO[0]
        row = {'path': str(path.relative_to(ROOT)), 'bytes': len(data),
               'sha256': hashlib.sha256(data).hexdigest(), 'machine': pe.FILE_HEADER.Machine,
               'version': [ver.FileVersionMS >> 16, ver.FileVersionMS & 65535,
                           ver.FileVersionLS >> 16, ver.FileVersionLS & 65535]}
        report['binaries'].append(row)
        if path.name.lower() == 'halacpi.dll' and 'boot/1/' in path.as_posix():
            base = pe.OPTIONAL_HEADER.ImageBase
            row['image_base'] = base
            row['exports'] = [{'name': e.name.decode() if e.name else None, 'rva': e.address}
                              for e in pe.DIRECTORY_ENTRY_EXPORT.symbols]
            for section in pe.sections:
                if not section.Characteristics & 0x20000000:
                    continue
                decoder = Cs(CS_ARCH_X86, CS_MODE_32)
                decoder.skipdata = True
                ins = list(decoder.disasm(section.get_data(), base + section.VirtualAddress))
                for n, instruction in enumerate(ins):
                    if instruction.mnemonic in ('in', 'rdtsc'):
                        report['hal_io'].append({'rva': instruction.address-base,
                            'context': [{'rva': i.address-base, 'bytes': i.bytes.hex(),
                                         'asm': i.mnemonic + ' ' + i.op_str}
                                        for i in ins[max(0,n-9):n+7]]})
    path = ROOT / 'work/source/autounattend.xml'
    if path.exists():
        # Record component names only. Do not expose keys, credentials or scripts.
        tree = ET.fromstring(path.read_bytes())
        report['unattended_components'] = [e.attrib.get('name') for e in tree.iter() if e.tag.split('}')[-1] == 'component']
    (ROOT / 'component-audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'wim_images': report['wim_images'], 'hal_io_sites': len(report['hal_io']),
                      'binaries': len(report['binaries']),
                      'unattended_components': report.get('unattended_components')}, indent=2))


if __name__ == '__main__':
    main()
