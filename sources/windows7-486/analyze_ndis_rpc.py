"""Follow the NDIS worker's retained ALPC message to its server process."""
from ram_snapshot import *

def main():
    label=sys.argv[1];s=Snapshot(label);result={'generated_utc':now(),'read_only':True,'snapshot_sha256':s.proof['sha256'],'workers':[]}
    for p in s.state['processes']:
        if p['name']!='System':continue
        for t in p.get('threads',[]):
            if t['id']!=32:continue
            address=int(t['address'],16);candidates=[]
            for field in ['AlpcMessage','AlpcMessageId']:
                candidate=s.field(address,'_ETHREAD',field)&~7
                try:
                    if candidate and s.field(candidate,'_KALPC_MESSAGE','WaitingThread')==address:candidates.append((field,candidate))
                except ValueError:pass
            assert len(candidates)==1,candidates
            source_field,message=candidates[0]
            row={'thread_id':t['id'],'thread_address':t['address'],'alpc_message_id':s.field(address,'_ETHREAD','AlpcMessageId'),
                'message':hex(message),'message_pointer_source_field':source_field,'message_fields':{}}
            for field in ['WaitingThread','PortQueue','OwnerPort','CommunicationInfo','ConnectionPort','ServerThread']:
                row['message_fields'][field]=hex(s.field(message,'_KALPC_MESSAGE',field))
            assert s.field(message,'_KALPC_MESSAGE','WaitingThread')==address
            info=s.field(message,'_KALPC_MESSAGE','CommunicationInfo');row['ports']={}
            for field in ['ConnectionPort','ServerCommunicationPort','ClientCommunicationPort']:
                port=s.field(info,'_ALPC_COMMUNICATION_INFO',field)
                if not port:continue
                owner=s.field(port,'_ALPC_PORT','OwnerProcess')
                row['ports'][field]={'port':hex(port),'owner':s.process(owner),
                    'queue_lengths':{f:s.field(port,'_ALPC_PORT',f) for f in ['MainQueueLength','PendingQueueLength','WaitQueueLength']}}
            row['ndis_workitem_dwords']=[hex(s.dword(0x8362d220+at)) for at in range(0,64,4)]
            result['workers'].append(row)
    (s.work/(label+'-rpc-owner.json')).write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))

if __name__=='__main__':main()
