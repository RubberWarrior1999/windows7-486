"""Read endpoint object names and non-secret SAM startup state from saved RAM."""
from ram_snapshot import Snapshot
from common import *


def main():
    s=Snapshot('rpc-after-recovery2');kernel=int(s.state['kernel_base'],16);syms=s.kernel['symbols']
    root=s.dword(kernel+syms['ObpRootDirectoryObject']['rva']);table=kernel+syms['ObpInfoMaskToOffset']['rva'];errors=[]
    def directory_entries(directory):
        rows=[];seen=set()
        for bucket in range(37):
            link=s.dword(directory+bucket*4)
            while link and link not in seen and len(seen)<4096:
                seen.add(link)
                try:
                    obj=s.dword(link+s.offset('_OBJECT_DIRECTORY_ENTRY','Object'));header=obj-s.offset('_OBJECT_HEADER','Body')
                    mask=s.read(header+s.offset('_OBJECT_HEADER','InfoMask'),1)[0]
                    if mask&2:
                        off=s.read(table+(mask&3),1)[0];nameinfo=header-off;assert off>=16
                        assert s.dword(nameinfo+s.offset('_OBJECT_HEADER_NAME_INFO','Directory'))==directory
                        unistr=nameinfo+s.offset('_OBJECT_HEADER_NAME_INFO','Name');length,maximum=struct.unpack('<HH',s.read(unistr,4));assert length<=maximum and length<=512 and length%2==0
                        name=s.read(s.dword(unistr+4),length).decode('utf-16-le')
                        rows.append({'name':name,'object':hex(obj),'type_index':s.read(header+s.offset('_OBJECT_HEADER','TypeIndex'),1)[0]})
                    link=s.dword(link+s.offset('_OBJECT_DIRECTORY_ENTRY','ChainLink'))
                except (ValueError,AssertionError) as e:errors.append({'link':hex(link),'error':str(e)});break
        return rows
    rootrows=directory_entries(root);rpc=next(r for r in rootrows if r['name']=='RPC Control');ports=directory_entries(int(rpc['object'],16))
    processes={int(p['address'],16):p for p in s.state['processes']}
    for port in ports:
        try:
            owner=s.field(int(port['object'],16),'_ALPC_PORT','OwnerProcess')
            if owner in processes:port['owner']={k:processes[owner][k] for k in ['name','UniqueProcessId']}
        except ValueError:pass
    lsass=next(p for p in s.state['processes'] if p['name']=='lsass.exe');proc=int(lsass['address'],16)
    directory=s.dword(proc+s.offset('_EPROCESS','Pcb')+s.offset('_KPROCESS','DirectoryTableBase'))&0xfffff000
    module=next(m for m in lsass['user_modules'] if m['name'].lower()=='samsrv.dll')
    report=json.loads((REPORTS/'symbols-samsrv.dll.json').read_text(encoding='utf-8'));assert report['pdb_identity_verified']
    values={}
    for name in ['SampServiceState','SampDsInitializationFailed','SampRidManagerInitialized']:
        try:values[name]=hex(s.dword(module['base']+report['symbols'][name]['rva'],directory))
        except ValueError as e:values[name]={'not_resident_in_snapshot':str(e)}
    result={'utc':now(),'read_only':True,'snapshot_not_atomic':True,'root_directory':hex(root),'rpc_directory':rpc,
        'rpc_port_count':len(ports),'ports':ports,'sam_startup_state_raw':values,'errors':errors,'credentials_read':False}
    (ROOT/'r4/rpc-port-and-sam-state.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'ports':[p for p in ports if any(x in p['name'].lower() for x in ['sam','lsa','epmapper','ntsvcs','rpcss'])],'sam':values,'port_count':len(ports),'errors':len(errors)}))


if __name__=='__main__':main()
