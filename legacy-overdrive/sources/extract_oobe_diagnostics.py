"""WSL: extract exact stock diagnostic binaries, resolving WIM path case."""
from pathlib import Path
import os,subprocess
root=Path('/mnt/c/Users/user/Downloads/windows7-overdrive-acpi')
tools=Path('/mnt/c/Users/user/Downloads/vista-overdrive-acpi/tools/root')
env=dict(os.environ,LD_LIBRARY_PATH=str(tools/'usr/lib/x86_64-linux-gnu'))
command=[str(tools/'usr/bin/wimlib-imagex')]
wim=str(root/'work/source/sources/install.wim')
result=subprocess.check_output(command+['dir',wim,'5','--path=/Windows/System32'],env=env,text=True)
paths={line.strip().casefold():line.strip() for line in result.splitlines() if line.strip().startswith('/')}
names=['ntdll.dll','kernel32.dll','kernelbase.dll','user32.dll','duser.dll','win32k.sys','gdi32.dll','oobe/msoobe.exe','oobe/msoobeui.dll','winlogon.exe','logonui.exe','authui.dll','services.exe','rpcrt4.dll']
selected=[paths['/windows/system32/'+name] for name in names]
out=root/'work/oobe-diagnosis';out.mkdir(exist_ok=True)
subprocess.run(command+['extract',wim,'5',*selected,'--dest-dir='+str(out),'--no-acls','--no-attributes'],env=env,check=True)
