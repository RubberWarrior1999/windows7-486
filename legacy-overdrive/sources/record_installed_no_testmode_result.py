"""Record only witnessed installed-trial milestones, separate from clean Setup."""
from pathlib import Path
import argparse,datetime,hashlib,json,re,shutil
ROOT=Path(__file__).resolve().parent;BASE=ROOT/'work/no-testmode-installed';OUT=BASE
parser=argparse.ArgumentParser();parser.add_argument('--epoch');args=parser.parse_args()
if args.epoch:
    assert re.fullmatch(r'reboot-[1-9][0-9]?',args.epoch)
    OUT=BASE/'epochs'/args.epoch
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
runtime=read(OUT/'runtime.json');ci=read(OUT/'integrity-runtime-audit.json');winlogon=read(OUT/'loaded-winlogon.json')
run=read(OUT/'run.json');build=read(BASE/'helper-build.json')
assert runtime['host_pid']==ci['pid']==winlogon['host_pid']==run['pid']
assert runtime['loader_seen_at_any_observation'] and runtime['loaded_custom_hal_matches']
assert all(x['all_calls_match'] for x in runtime['loaded_custom_hal_matches'])
assert ci['read_only'] and ci['runtime_testsigning_off_confirmed_from_live_state']
assert ci['ci_state']['g_CiOptions']=='0x4' and not ci['ci_state']['native_guest_query_invoked']
assert winlogon['fresh_process_loaded_persistent_patch'] and not winlogon['memory_written']
assert all(runtime['original_config_and_helper_unchanged'].values())
visual=read(OUT/'desktop-visual.json') if (OUT/'desktop-visual.json').exists() else {}
desktop=bool(visual.get('desktop_observed') and visual.get('host_pid')==run['pid'])
processes={p['name'].lower() for p in runtime['processes']}
assert not desktop or 'explorer.exe' in processes
report={'recorded_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'host_pid':run['pid'],
    'alternate_loader_branch_observed':True,'custom_tsc_hal_all_five_calls_verified':True,
    'persistent_winlogon_timeout_ms':winlogon['timeout_ms'],'runtime_testsigning_off_confirmed':True,
    'confirmation_method':'Read-only live CI options + exact relocated stock callback + two isolated conversion replays',
    'native_guest_ci_query_invoked':False,'runtime_memory_patch_used':False,
    'original_vm_config_and_helper_preserved':True,'installed_winload_overwritten':False,
    'alternate_loader_persistent_on_trial_helper':True,'logonui_running_now':'logonui.exe' in processes,
    'explorer_observed':'explorer.exe' in processes,'desktop_visually_observed':desktop,
    'installed_reboot_after_this_boot_validated':False,'candidate_iso_modified':False,'clean_install_validated':False,
    'trial_started_utc':run['started_utc'],'latest_process_observation_utc':runtime['observed_utc'],
    'evidence_files':['loader-first-seen.json','hal-first-seen.json','integrity-runtime-audit.json','loaded-winlogon.json','runtime.json']}
if desktop:
    report['desktop_visual_evidence']=visual
    start=datetime.datetime.fromisoformat(run['started_utc'].replace('Z','+00:00'))
    end=datetime.datetime.fromisoformat(visual.get('first_observed_no_later_than_utc',visual['observed_utc']).replace('Z','+00:00'))
    report['wall_minutes_start_to_desktop_observation']=round((end-start).total_seconds()/60,2)
    report['timing_is_observation_upper_bound_not_exact_draw_time']=True
(OUT/'runtime-validation.json').write_text(json.dumps(report,indent=2)+'\n')
status=read(ROOT/'implementation-status.json');status['updated_utc']=report['recorded_utc']
state=status['implemented']['no_testmode_installed_trial'];state['testsigning_off_confirmed_from_live_ci_state']=True
state['installed_desktop_validated']=desktop or (bool(args.epoch) and state.get('installed_desktop_validated',False));state['persistent_winlogon_verified_this_boot']=True
status['validation']['installed_testmode_off_confirmed_from_live_ci_state']=True
status['validation']['installed_no_testmode_desktop_observed']=desktop or (bool(args.epoch) and status['validation'].get('installed_no_testmode_desktop_observed',False))
if args.epoch and desktop:
    report['successful_normal_reboot']=True;report['epoch']=args.epoch
    epochs=status['validation'].get('installed_no_testmode_successful_reboot_epochs',[])
    if args.epoch not in epochs:epochs.append(args.epoch)
    status['validation']['installed_no_testmode_successful_reboot_epochs']=epochs
    (OUT/'runtime-validation.json').write_text(json.dumps(report,indent=2)+'\n')
status['runtime']['pid']=run['pid'];status['runtime']['stage']=(
    'Installed Windows reached a visually verified desktop with Test Mode off, persistent alternate helper loader/HAL/Winlogon and no RAM repair. Reboot and clean-install validation remain separate and pending.' if desktop else
    'Installed Windows has passed Welcome and started userinit/dwm/explorer with live Test Mode off confirmed and persistent Winlogon verified. Waiting for visual desktop confirmation. Original helper/config preserved; no RAM repair.')
(ROOT/'implementation-status.json').write_text(json.dumps(status,indent=2)+'\n')
if desktop:
    es='Se observó el escritorio completo con Test Mode apagado en esta prueba; ver runtime-validation.json. El cargador, HAL y Winlogon son persistentes y no hubo reparación en RAM. El reinicio posterior y la instalación desde cero siguen pendientes.'
    en='The complete desktop was observed with Test Mode off in this trial; see runtime-validation.json. Loader/HAL/Winlogon are persistent and no RAM repair was used. A subsequent reboot and clean installation remain unvalidated.'
    if args.epoch:
        es='También se observó el escritorio después del reinicio normal '+args.epoch+', con Test Mode apagado y sin reparación en RAM. Se conservan evidencias separadas de cada arranque. La instalación desde cero sigue pendiente.'
        en='The desktop was also observed after normal '+args.epoch+', with Test Mode off and no RAM repair. Each boot has separate evidence. Clean installation remains unvalidated.'
else:
    es='Ya pasó Welcome y se observaron userinit/dwm/explorer. Test Mode apagado y Winlogon persistente están verificados. Todavía no se da por confirmado el escritorio visible, el reinicio posterior ni una instalación limpia.'
    en='Welcome has been passed and userinit/dwm/explorer observed. Live Test Mode off and persistent Winlogon are verified. Visible desktop, subsequent reboot and clean installation are not yet claimed.'
heading='## Resultado actual de la prueba instalada / Current installed-trial result'
for name in ('NO-TESTMODE-IMPLEMENTATION-20261021.md','DOCUMENTATION-ES-20261021.md','DOCUMENTATION-EN-20261021.md'):
    path=ROOT/name;text=path.read_text(encoding='utf-8');title,rest=text.split('\n',1)
    if heading in rest:
        begin=rest.index(heading);end=rest.find('\n## ',begin+len(heading))
        rest=rest[:begin]+(rest[end:] if end>=0 else '')
    message=es+'\n\n'+en if name.startswith('NO-') else (es if '-ES-' in name else en)
    path.write_text(title+'\n\n'+heading+'\n\n'+message+'\n\n'+rest.lstrip('\n'),encoding='utf-8')
    shutil.copy2(path,ROOT/'documentation-windows7-20261021'/name)
print(json.dumps(report,indent=2))
