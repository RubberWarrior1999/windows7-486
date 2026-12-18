"""Read only the user SID of shell process tokens, using matching public PDB types."""
from ram_snapshot import Snapshot
from common import *

def main():
    label=sys.argv[1] if len(sys.argv)>1 else 'first-explorer-after-account-repair'
    s=Snapshot(label);assert s.kernel['pdb_identity_verified']
    rows=[]
    for process in s.state['processes']:
        if process['name'] not in ['explorer.exe','userinit.exe','dwm.exe']:continue
        token=s.field(int(process['address'],16),'_EPROCESS','Token')&0xfffffff8
        count=s.field(token,'_TOKEN','UserAndGroupCount');assert 1<=count<=2048
        groups=s.field(token,'_TOKEN','UserAndGroups');sid=s.field(groups,'_SID_AND_ATTRIBUTES','Sid')
        header=s.read(sid,8);assert header[0]==1 and header[1]<=15
        authority=int.from_bytes(header[2:8],'big')
        sub=struct.unpack('<'+'I'*header[1],s.read(sid+8,4*header[1]))
        value='S-1-'+str(authority)+''.join('-'+str(n) for n in sub)
        rows.append({'process':process['name'],'pid':process['UniqueProcessId'],'user_sid':value,'rid':sub[-1]})
    assert rows and any(p['process']=='explorer.exe' for p in rows)
    result={'utc':now(),'snapshot':label,'read_only':True,'matching_pdb_types':True,
        'token_fields_read':['UserAndGroupCount','UserAndGroups first SID'],
        'passwords_credentials_and_token_privileges_not_read':True,'process_user_sids':rows,
        'all_shell_processes_use_rid_1000':all(r['rid']==1000 for r in rows)}
    filename=('desktop-session-identity-'+label+'.json') if '--labelled-output' in sys.argv else 'desktop-session-identity.json'
    path=ROOT/'r4'/filename;path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'shell_user_sids':rows,'all_use_rid_1000':result['all_shell_processes_use_rid_1000']}))

if __name__=='__main__':main()
