"""Verify stock SAM named-pipe aliases in RC4's installation image."""
from media_common import *
from guest_hive import Hive

def main():
    assert REVISION=='r4'
    source=R2/'iso-account-baseline/SYSTEM'
    key='ControlSet001\\services\\Npfs\\Aliases';rows=[]
    with Hive(source) as iso, Hive(R2/'second-phase-checkpoint-inputs/SYSTEM') as checkpoint:
        for name in ['lsass','ntsvcs']:
            kind,raw=iso.get(key,name);assert (kind,raw)==checkpoint.get(key,name) and kind==7
            rows.append({'name':name,'aliases':raw.decode('utf-16-le').rstrip('\0').split('\0'),'sha256':sha(raw)})
    record('iso-sam-alias-baseline.json',{'utc':now(),'source':'r96/media/wims/install.wim index 1 /Windows/System32/config/SYSTEM',
        'extracted_hive_sha256':digest(source),'read_only':True,'aliases_match_clean_second_phase_checkpoint':True,
        'aliases':rows,'account_repair_helper_not_integrated':True,'general_oobe_success_not_yet_validated':True})
    print(json.dumps({'iso_aliases_present':True,'rows':rows}))

if __name__=='__main__':main()
