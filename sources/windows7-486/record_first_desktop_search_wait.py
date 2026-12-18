"""Document the first-user shell wait and the search worker's observed progress."""
from common import *

def main():
    work=ROOT/'r4'
    first=json.loads((work/'search-indexer-first-user-wait-state.json').read_text())
    last=json.loads((work/'runtime-progress.json').read_text())
    assert first['pid']==last['pid']==json.loads((work/'trial-process.json').read_text())['pid']
    def worker(state):
        p=next(p for p in state['processes'] if p['UniqueProcessId']==1520 and p['name']=='SearchIndexer.')
        t=next(t for t in p['threads'] if t['id']==680)
        return {'utc':state['observed_utc'],'state':t['state'],'context_switches':t['context_switches'],
                'frames':[f['function'] for f in t.get('user_frame_chain',[])]}
    a,b=worker(first),worker(last);assert b['context_switches']>a['context_switches']
    frames=[('shell32.dll',0x3b6442),('shell32.dll',0x36a8),('shell32.dll',0x23bba5),
            ('mssrch.dll',0x72f0),('mssrch.dll',0x7059),('mssrch.dll',0xbac19),
            ('tquery.dll',0xa1e3),('tquery.dll',0x2bee4),('tquery.dll',0x2c529)]
    labels=[]
    for name,rva in frames:
        report=json.loads((REPORTS/('symbols-'+name+'.json')).read_text());assert report['pdb_identity_verified']
        syms=report['symbols'];at=max(v['rva'] for v in syms.values() if v['rva']<=rva)
        labels.append({'module':name,'rva':hex(rva),'nearest_public_symbols':[n for n,v in syms.items() if v['rva']==at],
                       'displacement':hex(rva-at),'source_image_sha256':report['source_sha256'],'pdb_sha256':report['pdb_sha256']})
    result={'utc':now(),'read_only':True,'snapshot_not_atomic':True,'host_vm_pid':first['pid'],
        'cpu':'AMD Am5x86 160 MHz interpreter, chosen by user','account_logon_validated_separately':True,
        'chain':['explorer1068 RunInstallUninstallStubsWorker / ShellExecuteRegApp',
                 'regsvr32 580: /s /n /i:U shell32.dll; DllInstall / ReindexProfile waits for COM reply',
                 'SearchIndexer1520 project lookup waits for catalog initialization',
                 'SearchIndexer worker680: InitializeNew / InitSchema / AddParser / PropertyToPropid / Flush / Commit'],
        'worker_observations':[a,b],'forward_execution_observed':True,
        'public_symbol_mapping':labels,'related_native_check_index_inode':14786,
        'related_native_check_directory':'/ProgramData/Microsoft/Search/Data/Applications/Windows/Projects/SystemIndex/Indexer/CiFiles',
        'search_reset_events_also_observed':True,'long_initialization_not_proven_deadlock':True,
        'search_service_or_catalog_not_disabled_or_deleted':True,'first_desktop_ui_not_yet_complete':True}
    (work/'first-desktop-search-wait.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'shell_wait_documented':True,'worker_context_switches':[a['context_switches'],b['context_switches']],
                      'catalog_schema_initialization_in_progress':True}))

if __name__=='__main__':main()
