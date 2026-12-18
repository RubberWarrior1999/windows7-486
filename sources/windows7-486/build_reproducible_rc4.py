"""Consolidate frozen RC4 payloads and verified stock registry defaults into a reproducible ISO.

Does not capture an installed VM or introduce accounts, passwords, or an untested
OOBE binary patch. The independent clean-checkpoint runtime test is separate.
"""
from media_common import *
import argparse,ast,shutil,zipfile,time

EPOCH=1298505600  # 2011-02-24 00:00:00 UTC

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))

def rebase(value):
    if isinstance(value,dict):return {k:rebase(v) for k,v in value.items()}
    if isinstance(value,list):return [rebase(v) for v in value]
    if isinstance(value,str):
        normalized=value.replace('\\','/')
        match=re.match(r'^[A-Za-z]:/Users/[^/]+/Downloads/(.*)$',normalized,re.I)
        if match:return str(WORKSPACE/match[1])
    return value

def source_bundle(path):
    seeds=['build_reproducible_rc4.py','verify_installer_registry.py','master_iso.py','iso_reproducible.py',
           'build_r4_rc4.py','patch_user_cas_alignment.py','test_user_cas_alignment.py','test_ci_policy.py']
    pending=list(seeds);selected=set()
    while pending:
        name=pending.pop()
        if name in selected:continue
        source=ROOT/name;assert source.is_file();selected.add(name)
        tree=ast.parse(source.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            modules=[node.module] if isinstance(node,ast.ImportFrom) and node.module else [a.name for a in node.names] if isinstance(node,ast.Import) else []
            for module in modules:
                candidate=module.split('.')[0]+'.py'
                if (ROOT/candidate).is_file() and candidate not in selected:pending.append(candidate)
    assert not any('account_recovery' in n or n.startswith('w7account') for n in selected)
    for name in ['installer-registry-defaults.json','inputs.json','bootmgr-input.json']:selected.add(name)
    entries={name:(ROOT/name).read_bytes() for name in sorted(selected)}
    manifest={name:{'bytes':len(raw),'sha256':sha(raw)} for name,raw in entries.items()}
    entries['SOURCE-MANIFEST.json']=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    stamp=time.gmtime(EPOCH)[:6]
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,raw in sorted(entries.items()):
            info=zipfile.ZipInfo('windows7-486/'+name,stamp);info.create_system=3;info.external_attr=0o100644<<16
            archive.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        for name,raw in entries.items():assert sha(archive.read('windows7-486/'+name))==sha(raw)
    return {'files':len(entries),'sha256':digest(path),'bytes':path.stat().st_size}

def main():
    assert REVISION=='r4'
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-revision',default='r97')
    parser.add_argument('--parent-workspace',type=Path,default=ROOT/'r96')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();assert re.fullmatch(r'r[2-9][0-9]*',args.build_revision)
    assert args.build_revision not in ['r2','r3','r4','r95','r96']
    work=ROOT/args.build_revision;output=args.output.resolve();parent=args.parent_workspace.resolve()
    assert parent.is_relative_to(ROOT.resolve()) and not work.exists() and not output.exists() and output.parent.is_dir()
    frozen=read(ROOT/'r4/rc4-build-check.json');assert frozen['status']=='pass'
    assert frozen['iso']['sha256']=='f846847e0c552a5ee12d1be11aa382d1b51e87f1542985e7f4a826e956234fcb'
    source=read(parent/'wim-build.json');assert source['status']=='final_wims_integrated_verified'
    rows=rebase(read(parent/'components.json'))
    assert rows['components']['ntoskrnl.exe']['sha256']==frozen['kernel_sha256']
    for row in rows['components'].values():assert digest(row['path'])==row['sha256']
    wims=[]
    for row in source['wims']:
        current=dict(row);candidate=parent/'media/wims'/(row['wim']+'.wim')
        if not candidate.exists():candidate=Path(rebase(row['path']))
        assert digest(candidate)==row['sha256'] and row['full_verify']=='pass'
        current['path']=str(candidate);wims.append(current)
    work.mkdir();media=work/'media';media.mkdir()
    for name in ['bootstrap.json','media-plan.json','admission-tests.json']:
        (work/name).write_text(json.dumps(rebase(read(parent/name)),indent=2)+'\n',encoding='utf-8')
    (work/'components.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8')
    (work/'wim-build.json').write_text(json.dumps({'status':'final_wims_integrated_verified','wims':wims,
        'frozen_rc4_wims_reused_without_changes':True,'clean_install_validated':False},indent=2)+'\n',encoding='utf-8')
    install=next(w for w in wims if w['wim']=='install')
    public_report=media/'486-CONFIG.JSON'
    subprocess.run([sys.executable,str(ROOT/'verify_installer_registry.py'),'--wim',install['path'],
        '--extract-dir',str(ROOT/'r4/repro-registry-checks'/args.build_revision),'--report',str(public_report)],check=True,timeout=240)
    verified=read(public_report);assert len(verified['required_registry_values'])==8
    bundle=media/'486-BUILD-SOURCES.ZIP';bundle_info=source_bundle(bundle)
    instructions=media/'486-INSTALL.TXT'
    instructions.write_text('''Windows 7 Ultimate SP1 x86 / 486 - RC4 reproducible

Esta imagen se construye desde los WIM RC4 verificados; no captura una VM instalada.
Incluye el kernel CAS4, las correcciones anteriores de CPU/HAL/cargador/CI y los
valores originales verificados de SAM/RPC: alias NPFS y DLL de servicios.
No contiene cuentas creadas para un usuario, contrasenas prefijadas ni el ayudante
temporal de recuperacion de la VM. OOBE conserva la eleccion de cada persona.

La imagen RC4 original ya contenia esos valores correctos. La nueva comprobacion
impide generar una ISO si faltan o cambian; no promete reparar corrupcion del
registro o de NTFS producida posteriormente durante la ejecucion.

Perfil de referencia: HOT-433A, 486 con FPU, un procesador, interprete, 256 MiB,
S3 Trio64, sin PAE. Las pruebas originales usaron Intel DX4 100 MHz. El usuario
eligio Am5x86 para acelerar la recuperacion posterior; ambos tramos se documentan
por separado. El primer inicio y el catalogo de busqueda pueden tardar mucho.

Para el perfil de 256 MiB, conservar el ayudante de intercambio marcado de
256 MiB en IDE 0:1, inactivo. Disco grande de destino en IDE 0:0, DVD en IDE 1:0.
El medio ACPI se necesita en cada arranque: elegir iniciar Windows instalado.
No seleccionar el disco pequeno de intercambio como destino de instalacion.

Se verifican todos los archivos en ISO9660, Joliet y UDF y el catalogo El Torito.
La prueba desde el checkpoint independiente y una instalacion desde disco vacio
todavia deben completarse; un escritorio recuperado no las sustituye.

486-CONFIG.JSON: ocho valores de registro y cinco DLL verificados en install.wim.
486-BUILD-SOURCES.ZIP: fuentes genericas de construccion, sin datos de la VM.
486-REBUILD.TXT: receta y requisitos de reconstruccion.
''',encoding='utf-8-sig')
    recipe=media/'486-REBUILD.TXT'
    recipe.write_text('''Reconstruccion de RC4 reproducible

Se requiere el proyecto windows7-486 y sus entradas originales conservadas,
los WIM RC4 con SHA-256 fijado por r96/wim-build.json, los componentes parcheados,
el bootstrap ACPI, las entradas de DVD originales, wimlib, Offreg y las librerias
Python del proyecto. Las fuentes no redistribuyen Windows, ROM ni las herramientas.

Desde el directorio padre del proyecto, en PowerShell:
$env:WINDOWS7_486_REVISION='r4'
python .\\windows7-486\\build_reproducible_rc4.py --build-revision r99 --output .\\Windows7-486-RC4-rebuild.iso

El espacio r99 y la salida deben ser nuevos. Se validan las identidades de los
WIM, los ocho componentes modificados, ocho valores de registro, cinco DLL de
servicios y la ausencia de cuentas de usuario prefijadas antes de generar la ISO.

Con las mismas entradas y versiones de herramientas, la imagen fija las fechas
ISO/UDF en 2011-02-24 UTC y usa una semilla UDF constante. El ZIP de fuentes tiene
orden, fechas y permisos fijos. La verificacion de dos reconstrucciones registra
si sus SHA-256 completos son identicos. No cambia la hora del equipo anfitrion.

Para regenerar los WIM CAS4 desde las entradas RC3 originales y el parche:
python .\\windows7-486\\patch_user_cas_alignment.py
python .\\windows7-486\\test_user_cas_alignment.py --alignment-candidate
python .\\windows7-486\\test_ci_policy.py --alignment-candidate
python .\\windows7-486\\build_r4_rc4.py --build-revision r100 --output .\\Windows7-486-CAS4-local.iso
El constructor reproducible admite --parent-workspace con ese nuevo espacio.
''',encoding='utf-8-sig')
    files={
        '/486-CONFIG.JSON':public_report,'/486-INSTALL.TXT':instructions,
        '/486-BUILD-SOURCES.ZIP':bundle,'/486-REBUILD.TXT':recipe}
    extras={'files':{name:{'path':str(path),'sha256':digest(path)} for name,path in files.items()}}
    manifest=work/'extra-files.json';manifest.write_text(json.dumps(extras,indent=2)+'\n',encoding='utf-8')
    env=dict(os.environ,WINDOWS7_486_REVISION=args.build_revision)
    subprocess.run([sys.executable,str(ROOT/'master_iso.py'),'--output',str(output),'--content-revision','r4',
        '--single-boot-entry','--source-date-epoch',str(EPOCH),'--extra-files-manifest',str(manifest)],env=env,check=True,timeout=3600)
    iso=read(work/'iso.json');old={r['path']:(r['bytes'],r['sha256']) for r in frozen['iso']['verified_files']}
    new={r['path']:(r['bytes'],r['sha256']) for r in iso['verified_files']}
    assert old.keys()<=new.keys() and all(new[p]==v for p,v in old.items())
    assert set(new)-set(old)==set(files)
    result={'generated_utc':now(),'candidate':'r4 RC4 reproducible','status':'all_payloads_verified',
        'iso':iso,'parent_rc4_payloads_unchanged':True,'added_files':sorted(files),'source_bundle':bundle_info,
        'installer_registry_verification':verified,'source_date_epoch':EPOCH,'runtime_oobe_binary_patch_added':False,
        'current_vm_disk_used_as_image_source':False,'precreated_accounts_or_passwords':False,
        'independent_checkpoint_oobe_validated':False,'clean_install_validated':False,
        'bit_reproducibility_requires_comparison_with_second_build':True}
    (work/'reproducible-build.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    record('rc4-reproducible-build.json',result)
    print(json.dumps({'reproducible_iso':str(output),'sha256':iso['sha256'],'bytes':iso['bytes'],
                      'registry_values_checked':8,'parent_payloads_unchanged':True}),flush=True)

if __name__=='__main__':main()
