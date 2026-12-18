"""Expand a fixed patch recipe only for independently identified source images."""
import copy
import hashlib
import json
import posixpath
import uuid
from pathlib import Path
from .util import check_file,digest,relative_name


def bind_bcd_objects(resource,mapping):
    """Rebind only BCD key identifiers; retain patch data and original preconditions."""
    original=resource.get('original',{})
    if resource.get('type')!='hive'or original.get('wim')!='install'or not original.get('path','').casefold().endswith('/bcd-template'):
        raise ValueError('Edition object bindings are restricted to install BCD templates')
    canonical=lambda value:'{'+str(uuid.UUID(value.strip('{}')))+'}'
    bindings={canonical(k):canonical(v)for k,v in mapping.items()}
    if len(set(bindings.values()))!=len(bindings):raise ValueError('BCD object bindings must be one-to-one')
    used=set()
    def key(path):
        parts=path.split('\\')
        if len(parts)>1 and parts[0].casefold()=='objects':
            guid=parts[1].casefold()
            if guid in bindings:used.add(guid);parts[1]=bindings[guid]
        return '\\'.join(parts)
    for change in resource['changes']:
        for guid in bindings:
            token=uuid.UUID(guid.strip('{}')).bytes_le
            if token in bytes.fromhex(change['hex'])or(change['before']is not None and token in bytes.fromhex(change['before'][1])):
                raise ValueError('BCD payload object references require a separate verified recipe')
        change['key']=key(change['key'])
    for change in resource.get('delete_values',[]):change['key']=key(change['key'])
    for name in ('delete_keys','create_keys'):
        if name in resource:resource[name]=[key(path)for path in resource[name]]
    if used!=set(bindings):raise ValueError('Unused BCD object binding')


def load(app,profile):
    path=Path(app)/'profiles'/(profile['id']+'-editions.json')
    if not path.is_file():return None
    recipe=json.loads(path.read_text(encoding='utf-8'))
    if recipe['format']!='legacy-iso-editions-v1' or recipe['profile']!=profile['id']:
        raise ValueError('Edition catalog and OS profile differ')
    if digest(Path(app)/'profiles'/(profile['id']+'.json'))!=recipe['template_sha256']:
        raise ValueError('Edition catalog requires its exact patch template')
    indices=[i['source_index']for i in recipe['images']]
    if indices!=list(range(1,len(indices)+1))or len({i['edition_id']for i in recipe['images']})!=len(indices):
        raise ValueError('Edition catalog must cover every source image exactly once')
    for name in recipe.get('remove_dvd_files',[]):relative_name(name)
    recipe['_identity']={'path':path.relative_to(app).as_posix(),'bytes':path.stat().st_size,'sha256':digest(path)}
    return recipe


def expand(profile,recipe):
    if recipe is None:return copy.deepcopy(profile)
    result=copy.deepcopy(profile)
    result['original_wims']=copy.deepcopy(recipe['original_wims'])
    result['_edition_recipe']=recipe['_identity']
    result['display_name']=profile['display_name'].replace('Ultimate ','')+' / multiedición'
    result['remove_dvd_files']=recipe.get('remove_dvd_files',[])
    driver_targets={op['path']for image in profile['images']['486']if image['wim']=='install'for op in image['operations']if op['resource'].get('type')=='patched'and op['resource'].get('package')=='drivers'}
    for entry in recipe['images']:
        if not set(entry['omit_operations'])<=driver_targets:
            raise ValueError('Only explicitly declared optional driver targets may be omitted')
    original_index=profile['install_index'];result['install_index']=recipe['base_install_index']
    def rebind(value,index=None,hives=None):
        if isinstance(value,dict):
            if value.get('type')=='wim_original'and value.get('wim')=='install'and value['index']==original_index:
                value['index']=index if index is not None else result['install_index']
                if hives is not None and value['path']in hives:value['sha256']=hives[value['path']]
            for child in value.values():rebind(child,index,hives)
        elif isinstance(value,list):
            for child in value:rebind(child,index,hives)
    rebind(result)
    for mode in ('486','native'):
        images=[]
        for template in profile['images'][mode]:
            if template['wim']!='install':
                image=copy.deepcopy(template);rebind(image);images.append(image);continue
            declared={o['path']:o for o in template['operations']}
            for entry in recipe['images']:
                image=copy.deepcopy(template)
                image['source_index']=entry['source_index'];image['output_index']=entry['source_index']
                image['edition_id']=entry['edition_id'];image['edition_name']=entry['name']
                omitted=set(entry['omit_operations'])
                # Omission is allowed only for explicitly audited absent driver targets.
                # The native recipe has no direct driver substitutions to omit.
                for path in omitted & declared.keys():
                    res=declared[path]['resource']
                    if res.get('type')!='patched'or res.get('package')!='drivers':
                        raise ValueError('Only audited optional driver targets may be omitted')
                image['operations']=[o for o in image['operations']if o['path']not in omitted]
                for op in image['operations']:
                    resource=op['resource']
                    if resource.get('type')=='hive':
                        mapping=entry.get('hive_object_bindings',{}).get(resource['original']['path'])
                        if mapping:bind_bcd_objects(resource,mapping)
                rebind(image,entry['source_index'],entry['hive_sha256'])
                images.append(image)
        result['images'][mode]=images
    # Do not let the Ultimate-only media setting replace the source edition chooser.
    removals={n.casefold()for n in result['remove_dvd_files']}
    for group in ('dvd','extra_files'):
        result[group]={n:r for n,r in result[group].items()if n.casefold()not in removals}
    return result


def identify_iso(source,profiles):
    """Recognize edition DVDs by both complete WIM hashes, ignoring their filename."""
    import pycdlib
    iso=pycdlib.PyCdlib();iso.open(str(source))
    try:
        namespace='udf_path'if iso.has_udf()else'joliet_path'if iso.has_joliet()else'iso_path'
        found={}
        for parent,_,files in iso.walk(**{namespace:'/'}):
            for leaf in files:
                path=posixpath.join(parent,leaf)
                name=path.lstrip('/').rsplit(';',1)[0].casefold()
                if name not in ('sources/boot.wim','sources/install.wim'):continue
                if name in found:raise ValueError('Ambiguous installation WIM')
                record=iso.get_record(**{namespace:path})
                size=record.get_data_length()
                if not any(p['original_wims'][name.split('/')[-1][:-4]]['bytes']==size for p in profiles):
                    raise ValueError('Unsupported original WIM size')
                with iso.open_file_from_iso(**{namespace:path})as stream:
                    value=hashlib.file_digest(stream,'sha256').hexdigest()
                found[name]={'bytes':size,'sha256':value}
        matches=[p for p in profiles if all(found.get('sources/'+n+'.wim')==p['original_wims'][n]for n in ('boot','install'))]
        if len(matches)!=1:raise ValueError('Unsupported original boot/install WIM pair')
        return matches[0]
    finally:iso.close()


def select(app,profile,originals):
    """Select a catalog only after both full source WIMs match its identity."""
    recipe=load(app,profile)
    actual={name:{'bytes':originals[name].stat().st_size,'sha256':digest(originals[name])}for name in ('boot','install')}
    if recipe is not None and all(actual[n]==recipe['original_wims'][n]for n in actual):return recipe
    if all(actual[n]==profile['original_wims'][n]for n in actual):return None
    raise ValueError('Original boot/install WIM pair is not supported')
