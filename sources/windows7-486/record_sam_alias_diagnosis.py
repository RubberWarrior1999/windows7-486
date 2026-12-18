"""Record the evidence for the recovered VM's SAM transport failure."""
from media_common import *
from guest_hive import Hive

def main():
    assert REVISION=='r4';key='ControlSet001\\services\\Npfs\\Aliases'
    helper_log=(R2/'before-sam-alias-repair-evidence/installed-readback/p1-42-W7AccountService.log').read_text()
    assert 'system_setup_in_progress=0x00000000' in helper_log
    assert 'samss_listening=0x00000000' in helper_log and 'epmapper_listening=0x00000000' in helper_log
    assert 'add_user=0x000006ba' in helper_log and 'No automatic reboot requested' in helper_log
    source=R2/'hives/SYSTEM-before-account-service2'
    with Hive(source) as hive:
        for name in ['lsass','ntsvcs']:
            try:hive.get(key,name)
            except OSError:pass
            else:raise AssertionError('Expected missing alias')
    plan=json.loads((R2/'account-service2-plan.json').read_text())
    result={'utc':now(),'scope':'current recovered VM; not a proven general OOBE defect',
        'current_hive_before_repair_sha256':digest(source),'system_setup_in_progress':0,
        'rpc_and_sam_listening_probe_status':0,'net_user_query_and_add_status':1722,
        'missing_alias_key':key,'restored_alias_values':plan['restored_npfs_aliases'],
        'baseline_and_second_phase_checkpoint_agree':True,'rc4_install_wim_aliases_already_present':True,
        'samlib_client':{'rva':'0x3FE5','function':'PSAMPR_SERVER_NAME_bind','calls':'RpcpBindRpc',
                        'endpoint_string_rva':'0x3FD4','transport_string_rva':'0x414C','transport':'ncacn_np','path':'\\PIPE\\samr'},
        'samsrv_server':{'transport_registration_rva':'0x10EFC','named_pipe':'\\pipe\\lsass','lpc_endpoint':'samss lpc'},
        'causal_repair_runtime_result_pending':True,'account_password_fields_read':False,
        'system_hive_full_diff':'recovered-system-missing-metadata.json',
        'filesystem_warning':'NTFS 55 events and 128 tmp.edb clusters marked free; native autochk running',
        'original_corruption_trigger_still_unknown':True,'general_iso_fix_validated':False}
    record('sam-alias-recovery-diagnosis.json',result);print(json.dumps({'diagnosis_recorded':True,'causal_runtime_validation_pending':True}))

if __name__=='__main__':main()
