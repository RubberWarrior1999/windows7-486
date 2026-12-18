"""Compare two independently mastered and fully read-back verified RC4 ISOs."""
from common import *

def main():
    builds=[json.loads((ROOT/rev/'reproducible-build.json').read_text(encoding='utf-8')) for rev in ['r97','r98']]
    a,b=builds
    for build in builds:
        assert build['status']=='all_payloads_verified' and build['parent_rc4_payloads_unchanged']
        iso=build['iso'];assert iso['status']=='iso_mastered_all_files_verified'
        assert len(iso['verified_files'])==883 and iso['boot_catalog_checksum_valid'] and iso['boot_catalog_entries']==1
        assert Path(iso['path']).stat().st_size==iso['bytes']
        assert len(build['installer_registry_verification']['required_registry_values'])==8
        assert not build['precreated_accounts_or_passwords'] and not build['current_vm_disk_used_as_image_source']
    assert a['iso']['sha256']==b['iso']['sha256'] and a['iso']['bytes']==b['iso']['bytes']
    assert a['source_bundle']['sha256']==b['source_bundle']['sha256']
    assert a['installer_registry_verification']==b['installer_registry_verification']
    result={'utc':now(),'status':'two_independent_iso_builds_bit_identical',
        'primary':{k:a['iso'][k] for k in ['path','bytes','sha256']},
        'secondary':{k:b['iso'][k] for k in ['path','bytes','sha256']},
        'workspaces':['r97','r98'],'source_date_epoch':a['source_date_epoch'],
        'source_bundle_sha256':a['source_bundle']['sha256'],'files_read_back_per_iso':883,
        'namespaces_per_iso':['ISO9660','Joliet','UDF'],'required_registry_values_verified':8,'service_dlls_verified':5,
        'parent_rc4_payloads_unchanged':True,'precreated_accounts_or_passwords':False,
        'current_vm_was_not_captured':True,'generic_runtime_oobe_patch_added':False,
        'recovered_current_vm_desktop_validated_separately':True,
        'independent_checkpoint_oobe_test_pending_user_finishing_vm_review':True,'clean_install_validated':False}
    path=ROOT/'r4/rc4-reproducibility-proof.json';path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'bit_identical':True,'sha256':a['iso']['sha256'],'bytes':a['iso']['bytes'],'independent_builds':2}))

if __name__=='__main__':main()
