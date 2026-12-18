"""Select an exact supported original and create persistent, collision-free outputs."""
from pathlib import Path
import ctypes as C
from datetime import datetime
import json
import os
import tempfile
import uuid
from .util import digest,write_json


def identify(app,source):
    source=Path(source).resolve(strict=True)
    if not source.is_file():raise ValueError('Selecciona un archivo ISO original.')
    from .editions import load,expand,identify_iso
    candidates=[];profiles=[]
    for name in ('windows7','vista'):
        base=json.loads((Path(app)/'profiles'/(name+'.json')).read_text(encoding='utf-8'))
        profile=expand(base,load(app,base));profiles.append(profile)
        same_wims=all(profile['original_wims'][n]==base['original_wims'][n]for n in ('boot','install'))if '_edition_recipe'in profile else True
        if not same_wims:profiles.append(base)
        if source.stat().st_size==base['original_iso']['bytes']:candidates.append(profile if same_wims else base)
    if candidates:
        actual=digest(source)
        matches=[p for p in candidates if p['original_iso']['sha256']==actual]
        if len(matches)==1:return matches[0]
    try:return identify_iso(source,profiles)
    except Exception as error:
        raise ValueError('ISO no compatible. Se necesitan los WIM originales exactos de Vista SP2 x86 o Windows 7 SP1 x86 indicados en la documentación; consulta las ediciones y medios admitidos.')from error


def downloads_directory():
    if os.name!='nt':return Path.home()/'Downloads'
    ole=C.WinDLL('ole32');shell=C.WinDLL('shell32')
    ole.CoInitializeEx.argtypes=[C.c_void_p,C.c_ulong];ole.CoInitializeEx.restype=C.c_long
    ole.CoTaskMemFree.argtypes=[C.c_void_p];ole.CoTaskMemFree.restype=None
    ole.CoUninitialize.argtypes=[];ole.CoUninitialize.restype=None
    initialized=ole.CoInitializeEx(None,2)
    if initialized<0 and initialized!=-2147417850:raise OSError('No se pudo inicializar el acceso a Descargas.')
    pointer=C.c_wchar_p()
    try:
        guid=(C.c_ubyte*16).from_buffer_copy(uuid.UUID('374de290-123f-4565-9164-39c4925e467b').bytes_le)
        fn=shell.SHGetKnownFolderPath
        fn.argtypes=[C.c_void_p,C.c_ulong,C.c_void_p,C.POINTER(C.c_wchar_p)];fn.restype=C.c_long
        status=fn(C.byref(guid),0,None,C.byref(pointer))
        if status<0 or not pointer.value:raise OSError('No se pudo localizar la carpeta Descargas.')
        return Path(pointer.value)
    finally:
        if pointer:ole.CoTaskMemFree(C.cast(pointer,C.c_void_p))
        if initialized>=0:ole.CoUninitialize()


def run(app,source,results_root=None,log=print,on_plan=None,expected_profile=None):
    app=Path(app).resolve();source=Path(source).resolve(strict=True)
    log('Identificando la ISO original por tamaño y SHA-256…')
    profile=identify(app,source)
    if expected_profile is not None and expected_profile!=profile['id']:
        raise ValueError('El perfil indicado no corresponde a esta ISO original.')
    root=(Path(results_root) if results_root is not None else downloads_directory()/'Legacy ISO Builder').resolve()
    if root.is_relative_to(app):raise ValueError('Los resultados deben quedar fuera de los recursos de la aplicación.')
    root.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix=profile['id']+'-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'-',dir=root))
    edition='MultiEdition'if profile.get('_edition_recipe')else'Ultimate'
    output=folder/(('Windows7-'+edition+'-SP1-x86-486.iso')if profile['id']=='windows7'else('Vista-'+edition+'-SP2-x86-486.iso'))
    plan={'profile':profile['id'],'display_name':profile['display_name'],'folder':str(folder),
          'work':str(folder/'trabajo'),'output':str(output)}
    write_json(folder/'AUTOMATIC.json',{**plan,'status':'preparing'})
    if on_plan:on_plan(plan)
    log('Sistema detectado: '+profile['display_name'])
    log('Resultados: '+str(folder))
    try:
        from .engine import Builder
        result=Builder(app,profile['id'],source,app/'assets',app/'tools/wimlib/wimlib-imagex.exe',
                       Path(plan['work']),output,log=log).run()
        result['automatic']=plan
        write_json(folder/'AUTOMATIC.json',{**plan,'status':'completed','iso':result['iso']})
        return result
    except Exception as error:
        write_json(folder/'AUTOMATIC.json',{**plan,'status':'failed','error':str(error)})
        raise
