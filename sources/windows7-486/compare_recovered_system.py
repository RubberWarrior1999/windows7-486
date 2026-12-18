"""Compare non-secret SYSTEM metadata with the preserved pre-corruption hive."""
from media_common import *
from guest_hive import Hive
from prepare_setup_retry0 import logical_snapshot

def main():
    baseline=R2/'hives/SYSTEM-cas4-recovery'; current=R2/'installed-readback/p1-28-SYSTEM'
    with Hive(baseline) as h: bk,bv=logical_snapshot(h)
    with Hive(current) as h: ck,cv=logical_snapshot(h)
    normalize=lambda vs:{tuple(s.casefold() for s in k):(k,v) for k,v in vs.items()}
    b=normalize(bv);c=normalize(cv)
    missing=[{'key':b[k][0][0],'name':b[k][0][1],'kind':b[k][1][0],'bytes':b[k][1][1]} for k in sorted(b.keys()-c.keys())]
    current_keys={x.casefold() for x in ck}
    missing_keys=sorted(k for k in bk if k.casefold() not in current_keys)
    result={'utc':now(),'baseline_sha256':digest(baseline),'current_sha256':digest(current),
            'missing_values':missing,'missing_keys':missing_keys,'credentials_read':False,
            'note':'Differences include legitimate Setup changes; not an automatic restore list.'}
    record('recovered-system-missing-metadata.json',result)
    print(json.dumps({'missing_keys':len(missing_keys),'missing_values':len(missing),
                      'active_service_missing':sum(r['key'].casefold().startswith('controlset001\\services\\') for r in missing)},ensure_ascii=False))

if __name__=='__main__':main()
