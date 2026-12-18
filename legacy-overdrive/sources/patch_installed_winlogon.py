"""WSL offline-only NTFS update with clean-volume probe and exact file guards.

Run ONLY after independently confirming no emulator is using this VM. No force,
ntfsfix, mounting, registry changes or authentication-policy changes are used.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, os, re, subprocess
ROOT = Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
TOOLS = ROOT.parent/'vista-overdrive-acpi/tools/root/usr'
ENV = dict(os.environ, LD_LIBRARY_PATH=str(TOOLS/'lib/x86_64-linux-gnu'))
DISK = ROOT/'vm/overdrive-256/disk.img'
OUT = ROOT/'work/winlogon-integration'
STOCK = 'be40e84a824cb201f9c54db4f860f3937630fda3423940d44fcf4ac5dff44271'
SIGNED = 'a75fd3213f5e8d2eddd3109bf9bf48bbd3f7a96862ae9e457c47b44cbd682692'
PATHS = ['/Windows/System32/winlogon.exe',
         '/Windows/winsxs/x86_microsoft-windows-winlogon_31bf3856ad364e35_6.1.7601.17514_none_71ca6b0233339500/winlogon.exe']

def run(program, *args, check=True):
    return subprocess.run([str(TOOLS/program), *map(str, args)], env=ENV,
                          capture_output=True, check=check)

def metadata(loop, path):
    text = run('bin/ntfsinfo', '-F', path, loop).stdout.decode()
    return dict(inode=int(re.search(r'Dumping Inode (\d+)', text)[1]),
                links=int(re.search(r'Number of Hard Links:\s*(\d+)', text)[1]),
                security_id=int(re.search(r'Security ID:\s*(\d+)', text)[1]))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['probe', 'apply', 'restore'], required=True)
    parser.add_argument('--vm-stopped-confirmed', action='store_true')
    args = parser.parse_args()
    if not args.vm_stopped_confirmed:
        parser.error('Independently confirm the emulator has exited before proceeding')
    source = OUT/'winlogon.exe' if args.mode != 'restore' else OUT/'installed-preflight/original-0.exe'
    expected_before, expected_after = (SIGNED, STOCK) if args.mode == 'restore' else (STOCK, SIGNED)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == expected_after
    attached = json.loads(subprocess.check_output(['/usr/sbin/losetup', '--json', '--list']))['loopdevices']
    assert not any(row.get('back-file') in (str(DISK), str(DISK).removeprefix('/mnt/c')) for row in attached)
    assert DISK.stat().st_size == 21474754560
    with DISK.open('rb') as stream:
        mbr = stream.read(512)
        assert mbr[510:512] == b'\x55\xaa'
        assert int.from_bytes(mbr[454:458], 'little') == 2048
        stream.seek(1048576)
        assert stream.read(11)[3:11] == b'NTFS    '
    loop = subprocess.check_output(['/usr/sbin/losetup', '--find', '--show', '--offset',
        '1048576', '--sizelimit', '21471690752', str(DISK)], text=True).strip()
    report = dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  mode=args.mode, disk=str(DISK), clean_probe_passed=False,
                  disk_written=False, completed=False, force_or_ntfsfix_used=False,
                  rollback_needed=False, files=[])
    journal = OUT/('installed-probe.json' if args.mode == 'probe' else 'installed-'+args.mode+'.json')
    def save():
        journal.write_text(json.dumps(report, indent=2))
    try:
        info = json.loads(subprocess.check_output(['/usr/sbin/losetup', '--json', '--list', loop]))['loopdevices']
        assert len(info) == 1 and not info[0]['ro'] and info[0]['offset'] == 1048576
        assert info[0]['back-file'] in (str(DISK), str(DISK).removeprefix('/mnt/c'))
        probe = run('bin/ntfs-3g.probe', '--readwrite', loop, check=False)
        report.update(probe_exit_code=probe.returncode,
                      probe_output=(probe.stdout+probe.stderr).decode(errors='replace'))
        save()
        if probe.returncode:
            raise ValueError('NTFS read-write probe rejected the volume; no repair/force will be attempted')
        report['clean_probe_passed'] = True
        for path in PATHS:
            data = run('bin/ntfscat', loop, path).stdout
            assert hashlib.sha256(data).hexdigest() == expected_before
            report['files'].append(dict(path=path, before_sha256=expected_before,
                                        before_metadata=metadata(loop, path)))
        save()
        if args.mode == 'probe':
            report['completed'] = True
            return
        touched = []
        try:
            for row in report['files']:
                # These paths may be hard links to the same inode. Avoid writing twice.
                data = run('bin/ntfscat', loop, row['path']).stdout
                if hashlib.sha256(data).hexdigest() == expected_after:
                    continue
                assert hashlib.sha256(data).hexdigest() == expected_before
                run('sbin/ntfscp', '-n', loop, source, row['path'])
                row['write_pending'] = True
                save()
                run('sbin/ntfscp', loop, source, row['path'])
                touched.append(row['path'])
                report['disk_written'] = True
                row['write_pending'] = False
                save()
            for row in report['files']:
                data = run('bin/ntfscat', loop, row['path']).stdout
                assert hashlib.sha256(data).hexdigest() == expected_after
                after = metadata(loop, row['path'])
                assert after == row['before_metadata']
                row.update(after_sha256=expected_after, after_bytes=len(data),
                           after_metadata=after, readback_verified=True)
            os.sync()
            report.update(completed=True, finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        except Exception:
            report['rollback_needed'] = bool(touched)
            save()
            if touched:
                restore = OUT/'installed-preflight/original-0.exe' if args.mode == 'apply' else OUT/'winlogon.exe'
                for path in touched:
                    run('sbin/ntfscp', loop, restore, path)
                report['rollback_verified'] = all(hashlib.sha256(run('bin/ntfscat', loop, path).stdout).hexdigest() == expected_before for path in PATHS)
                os.sync()
                save()
            raise
    finally:
        save()
        subprocess.run(['/usr/sbin/losetup', '--detach', loop], check=True)
        print(json.dumps(report, indent=2), flush=True)

if __name__ == '__main__':
    main()
