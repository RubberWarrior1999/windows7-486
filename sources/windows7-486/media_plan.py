"""Inventory exact effective copies and prepare private guest hive modifications."""
from media_common import *
from wim_read import Wim
from guest_hive import Hive
import copy,importlib.util

INPUT=R2/'inputs';INPUT.mkdir(exist_ok=True)
HIVES=R2/'hives';HIVES.mkdir(exist_ok=True)
POLICY={'16000048':(3,b'\1'),'16000049':(3,b'\0')}
LOADER={**POLICY,'25000020':(3,(2).to_bytes(8,'little')),'25000021':(3,(2).to_bytes(8,'little')),
    '25000061':(3,(1).to_bytes(8,'little')),'22000011':(1,'nt486krn.exe\0'.encode('utf-16le')),
    '22000012':(1,'hal486.dll\0'.encode('utf-16le')),'26000010':(3,b'\0'),'16000009':(3,b'\0')}

def save_input(raw,name):
    p=INPUT/name
    if p.exists():assert p.read_bytes()==raw
    else:p.write_bytes(raw)
    return p

def bcd(source,name):
    target=HIVES/name;temporary=HIVES/(name+'.tmp')
    if temporary.exists():temporary.unlink()
    with Hive(source) as h:
        before=h.snapshot();expected=copy.deepcopy(before)
        for guid,obj in before.items():
            kind=int.from_bytes(obj['type'][1],'little')
            changes=LOADER if kind in [0x10200003,0x20200003] else POLICY if kind==0x10100002 else {}
            for element,(typ,data) in changes.items():
                h.put('Objects\\'+guid+'\\Elements\\'+element,'Element',typ,data)
                expected[guid]['elements'][element]=(typ,data)
        h.save(temporary)
    with Hive(temporary) as check:assert check.snapshot()==expected
    temporary.replace(target)
    return target

def system(source,name):
    target=HIVES/name;temp=HIVES/(name+'.tmp')
    if temp.exists():temp.unlink()
    with Hive(source) as h:
        sets=[n for n in h.children('') if n.startswith('ControlSet')]
        for cs in sets:h.put(cs+'\\Control\\CrashControl','AutoReboot',4,struct.pack('<I',0))
        h.save(temp)
    with Hive(temp) as h:
        for cs in sets:assert h.get(cs+'\\Control\\CrashControl','AutoReboot')==(4,struct.pack('<I',0))
    temp.replace(target);return target

def software(source,name):
    target=HIVES/name;temp=HIVES/(name+'.tmp')
    if temp.exists():temp.unlink()
    names=['csrss.exe','vds.exe','svchost.exe','setup.exe','services.exe','lsass.exe','sppsvc.exe',
        'SearchIndexer.exe','spoolsv.exe','msoobe.exe','WinSAT.exe','SearchProtocolHost.exe','explorer.exe','dwm.exe']
    with Hive(source) as h:
        for n in names:h.put('Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options\\'+n,
            'GlobalFlag',1,'0x00000010\0'.encode('utf-16le'))
        h.save(temp)
    with Hive(temp) as h:
        for n in names:assert h.get('Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options\\'+n,'GlobalFlag')==(1,'0x00000010\0'.encode('utf-16le'))
    temp.replace(target);return target

def main():
    rows=json.loads((R2/'components.json').read_text())['components']
    assert all(digest(v['path'])==v['sha256'] for v in rows.values())
    replacements={sha(pinned(n)):rows[n] for n in ['winload.exe','ntdll.dll','ci.dll']}
    packed=json.loads((ROOT/'bootmgr-input.json').read_text());replacements[packed['packed_sha256']]=rows['BOOTMGR']
    sys.path.insert(0,str(OLD));import patch_ram,patch_winlogon_timeout as wl
    ram_original=(OLD/'work/source/sources/winsetup.dll').read_bytes()
    ram,ram_meta=patch_ram.transform(ram_original);ram_path=BIN/'winsetup.dll';ram_path.write_bytes(ram)
    replacements[sha(ram_original)]={'path':str(ram_path),'sha256':sha(ram),'bytes':len(ram)}
    record('ram-patch.json',ram_meta)
    sources=[('boot',OLD/'work/source/sources/boot.wim',[1,2]),
             ('install',OLD/'work/source/sources/install.wim',[5])]
    plans=[];embedded=None
    for name,path,indices in sources:
        with Wim(path) as w:
            for index in indices:
                image=w.image(index);selected=[];preserved=[];operations=[];renames=[]
                for row in w.walk(image):
                    if row['attrs']&16:continue
                    leaf=row['name'].lower();image_path=row['path'].replace('\\','/')
                    if leaf not in ['winload.exe','ntdll.dll','ci.dll','bootmgr','winlogon.exe','winsetup.dll',
                                    'ntoskrnl.exe','halacpi.dll','mcupdate_genuineintel.dll','mcupdate_authenticamd.dll','winre.wim']:
                        continue
                    if leaf=='winre.wim':
                        if name=='install' and image_path.lower()=='windows/system32/recovery/winre.wim':
                            data=w.read(image,row['path'],limit=512*1024*1024)
                            p=save_input(data,'winre.wim');embedded={'source':str(p),'parent_path':image_path,'sha256':sha(data)}
                        continue
                    data=w.read(image,row['path']);key=sha(data)
                    if leaf=='winlogon.exe' and key==wl.STOCK_SHA256:
                        patched,_=wl.patch_bytes(data);p=BIN/'winlogon.exe';p.write_bytes(patched)
                        replacements[key]={'path':str(p),'sha256':sha(patched),'bytes':len(patched)}
                    replacement=replacements.get(key)
                    if replacement:
                        source=save_input(data,key[:16]+'-'+leaf)
                        operations.extend([
                            {'image_path':image_path+'.486-original','source':str(source),'sha256':key,'kind':'backup'},
                            {'image_path':image_path,'source':replacement['path'],'sha256':replacement['sha256'],'kind':'replacement','original_sha256':key}])
                        selected.append({'image_path':image_path,'source_sha256':key,'desired_sha256':replacement['sha256']})
                    else:
                        preserved.append({'image_path':image_path,'sha256':key,'reason':'canonical kernel/HAL or inactive revision preserved'})
                    if leaf.startswith('mcupdate_') and image_path.lower().startswith('windows/system32/'):
                        renames.append({'source':image_path,'target':image_path+'.486-original','sha256':key})
                for component,target in [('ntoskrnl.exe','Windows/System32/nt486krn.exe'),('halacpi.dll','Windows/System32/hal486.dll')]:
                    raw=w.read(image,'Windows/System32/'+('halacpi.dll' if component=='halacpi.dll' else 'ntoskrnl.exe'))
                    assert sha(raw)==sha(pinned(component))
                    operations.append({'image_path':target,'source':rows[component]['path'],'sha256':rows[component]['sha256'],'kind':'private_alias'})
                for hive,fn in [('BCD-Template',bcd),('SYSTEM',system),('SOFTWARE',software)]:
                    key=f'{name}-{index}-{hive}';image_path='Windows/System32/config/'+hive
                    raw=w.read(image,image_path,limit=64*1024*1024);original=save_input(raw,key)
                    target=fn(original,key)
                    operations.extend([{'image_path':image_path+'.486-original','source':str(original),'sha256':sha(raw),'kind':'backup'},
                        {'image_path':image_path,'source':str(target),'sha256':digest(target),'kind':'guest_hive'}])
                plans.append({'wim':name,'source_wim':str(path),'source_index':index,'output_index':1 if name=='install' else index,
                    'operations':operations,'selected':selected,'preserved':preserved,'renames':renames})
                record('media-plan.json',{'generated_utc':now(),'images':plans,'embedded_winre':embedded,'stage':'inventory'})
                print(json.dumps({'wim':name,'index':index,'operations':len(operations),'preserved':len(preserved)}),flush=True)
        if name=='install' and embedded:sources.append(('winre',Path(embedded['source']),[1]))
    # DVD BCD is a private input copy, never the host store.
    original=save_input((OLD/'work/source/boot/bcd').read_bytes(),'DVD-BCD')
    dvd=bcd(original,'DVD-BCD')
    record('media-plan.json',{'generated_utc':now(),'images':plans,'embedded_winre':embedded,
        'dvd_bcd':{'path':str(dvd),'sha256':digest(dvd)},'dvd_winsetup':{'path':str(ram_path),'sha256':sha(ram)},
        'stage':'ready','host_registry_or_bcd_modified':False,'lfh_adjustment_necessity_not_ab_proven':True})
    print('Effective WIM copies and guest hives prepared.')

if __name__=='__main__':main()
