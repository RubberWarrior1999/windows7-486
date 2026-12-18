"""Read the independent FAT log only after QEMU has exited."""
from pathlib import Path
import json,sys
from fat_image import FatImage
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'work/winlogon-integration/maintenance'
run=json.loads((OUT/'run.json').read_text())
peek='--peek' in sys.argv
if not peek:assert run['completed'] and run['exit_code']==0
image=FatImage(OUT/'logdisk.img')
if peek and not any(row['path'].lower()=='/odwl.log' for row in image.list()):
    print('Native repair log has not been created yet.');raise SystemExit
text=image.read('/ODWL.LOG').decode('ascii')
if peek:print(text);raise SystemExit
(OUT/'guest-repair.log').write_text(text,encoding='utf-8')
print(text)
if 'SUCCESS_SIGNED_PAYLOAD_BOTH_PATHS_AND_HARD_LINKS_VERIFIED' not in text or 'REQUEST_NATIVE_WINPE_SHUTDOWN' not in text or 'FAIL_' in text:
    raise ValueError('Native repair did not report verified success; backing disk must remain unchanged')
