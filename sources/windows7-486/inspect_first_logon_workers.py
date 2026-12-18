"""Read command lines of only stock first-logon helper processes in saved RAM."""
from ram_snapshot import Snapshot
from common import *

def main():
    label=sys.argv[1] if len(sys.argv)>1 else 'desktop-after-personalized-settings'
    s=Snapshot(label);allowed={'explorer.exe','userinit.exe','rundll32.exe','regsvr32.exe','ie4uinit.exe','unregmp2.exe'};rows=[]
    for process in s.state['processes']:
        if process['name'] not in allowed:continue
        address=int(process['address'],16)
        directory=s.dword(address+s.offset('_EPROCESS','Pcb')+s.offset('_KPROCESS','DirectoryTableBase'))&0xfffff000
        row={'process':process['name'],'pid':process['UniqueProcessId'],
             'parent_pid':s.field(address,'_EPROCESS','InheritedFromUniqueProcessId')}
        try:
            peb=s.field(address,'_EPROCESS','Peb')
            params=s.dword(peb+s.offset('_PEB','ProcessParameters'),directory)
            header=s.read(params+s.offset('_RTL_USER_PROCESS_PARAMETERS','CommandLine'),8,directory)
            length,maximum,pointer=struct.unpack('<HHI',header);assert length<=maximum and length<=4096 and length%2==0
            row['command_line']=s.read(pointer,length,directory).decode('utf-16-le')
        except (ValueError,AssertionError) as error:row['unavailable']=str(error)
        rows.append(row)
    result={'utc':now(),'snapshot':label,'read_only':True,'allowed_processes_only':True,'workers':rows,
            'credential_process_parameters_not_read':True}
    (ROOT/'r4/first-logon-worker-command-lines.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(rows))

if __name__=='__main__':main()
