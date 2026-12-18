"""Fail the ISO build if stock SAM/RPC defaults or service DLLs are incomplete.

Reads extracted Windows 7 hives with Offreg. Never touches the host registry,
an installed VM, passwords, or user-selected OOBE credentials.
"""
from media_common import *
from guest_hive import Hive
import argparse

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wim',type=Path,required=True)
    parser.add_argument('--wimlib',type=Path,default=WIMEXE)
    parser.add_argument('--extract-dir',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args();folder=args.extract_dir.resolve()
    assert folder.is_relative_to((ROOT/'r4').resolve()) and not folder.exists()
    assert args.wim.resolve().is_relative_to(ROOT.resolve()) and args.wimlib.is_file()
    defaults=json.loads((ROOT/'installer-registry-defaults.json').read_text(encoding='utf-8'))
    paths=['Windows/System32/config/SYSTEM','Windows/System32/config/SAM','Windows/System32/config/SOFTWARE']+[r['path'] for r in defaults['service_dlls']]
    folder.mkdir(parents=True)
    result=subprocess.run([str(args.wimlib),'extract',str(args.wim),'1',*paths,'--dest-dir='+str(folder),'--no-acls','--quiet'],capture_output=True,timeout=180)
    if result.returncode:raise RuntimeError(result.stderr.decode(errors='replace'))
    checked=[]
    with Hive(folder/'SYSTEM') as hive:
        assert hive.get('Select','Current')==(4,struct.pack('<I',1))
        for row in defaults['values']:
            data=('\0'.join(row['strings'])+'\0\0' if row['kind']==7 else row['text']+'\0').encode('utf-16-le')
            actual=hive.get(row['key'],row['name'])
            assert actual==(row['kind'],data),'Missing or changed installer default: '+row['key']+'\\'+row['name']
            checked.append({'key':row['key'],'name':row['name'],'kind':row['kind'],'data_hex':data.hex(),'verified':True})
    dlls=[]
    for row in defaults['service_dlls']:
        source=folder/row['path'].split('/')[-1];assert digest(source)==row['sha256']
        dlls.append({'image_path':row['path'],'sha256':row['sha256'],'verified':True})
    names={}
    with Hive(folder/'SAM') as hive:
        key='SAM\\Domains\\Account\\Users\\Names'
        for name in hive.children(key):
            kind,data=hive.get(key+'\\'+name,'');assert data==b'';names[name]=kind
    assert names=={'Administrator':500,'Guest':501},'Refuse an installation image with precreated user accounts'
    with Hive(folder/'SOFTWARE') as hive:
        key='Microsoft\\Windows NT\\CurrentVersion\\ProfileList'
        for sid in hive.children(key):
            assert not sid.startswith('S-1-5-21-') or int(sid.rsplit('-',1)[-1])<1000
    listing=subprocess.run([str(args.wimlib),'dir',str(args.wim),'1','--path=/Windows/System32'],capture_output=True,timeout=180)
    assert listing.returncode==0
    tree=listing.stdout.decode(errors='replace').casefold()
    assert 'w7account.exe' not in tree and 'w7accountsvc.exe' not in tree
    report={'schema':1,'source':'/sources/install.wim index 1','source_wim_sha256':digest(args.wim),
        'SYSTEM_sha256':digest(folder/'SYSTEM'),'required_registry_values':checked,'service_dlls':dlls,
        'builtin_account_names_rids_only':names,'precreated_regular_accounts':False,'vm_recovery_helper_in_image':False,
        'user_name_and_password_chosen_by_native_oobe':True,'host_registry_modified':False,
        'values_already_present_in_rc4':True,'runtime_hive_corruption_repair_claimed':False,
        'note':'Build invariant verification; these stock defaults were missing in the recovered VM, not in the RC4 source image.'}
    args.report.write_text(json.dumps(report,indent=2,ensure_ascii=True,sort_keys=True)+'\n',encoding='utf-8')
    print(json.dumps({'installer_registry_verified':len(checked),'service_dlls_verified':len(dlls),'no_precreated_user':True}),flush=True)

if __name__=='__main__':main()
