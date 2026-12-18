"""Validate declarative paths before creating or modifying any output."""
from .util import relative_name


def validate(profile):
    if profile.get('format') != 'legacy-iso-build-profile-v1':
        raise ValueError('Unsupported build profile')
    if 'registry_defaults' in profile:relative_name(profile['registry_defaults'])
    label=profile.get('iso_options',{}).get('volume_id','WIN7_486_AUTO')
    if not isinstance(label,str) or not 1<=len(label)<=16 or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' for c in label):
        raise ValueError('Volume identifier must fit the 16-character Joliet field')
    if 'wim_order' in profile:
        order=profile['wim_order']
        if len(order)!=len(set(order)) or not {'boot','install'}<=set(order) or not set(order)<={'boot','install','winre'}:
            raise ValueError('Invalid WIM construction order')
        if ('winre' in order)!=bool(profile.get('embedded_winre_path')):
            raise ValueError('WinRE recipe and WIM order disagree')
    for name in profile['assets']:
        relative_name(name)
    for row in profile['packages'].values():
        relative_name(row['path'])
    def resource(row):
        kind=row['type']
        if kind in ('wim_original','dvd_original'):
            relative_name(row['path'])
        elif kind=='asset':
            relative_name(row['name'])
            if row['name'] not in profile['assets']:raise ValueError('Undeclared asset')
        elif kind=='patched':
            relative_name(row['name'])
            if row['package'] not in profile['packages']:raise ValueError('Undeclared patch package')
        elif kind=='hive':
            resource(row['original'])
            for change in row['changes']:
                bytes.fromhex(change['hex'])
                if change['before'] is not None:bytes.fromhex(change['before'][1])
        elif kind=='text':bytes.fromhex(row['hex'])
        elif kind not in ('embedded','bootapp'):raise ValueError('Unknown resource type')
    for row in profile['component_sources'].values():resource(row)
    for group in ('dvd','extra_files'):
        for path,row in profile[group].items():relative_name(path);resource(row)
    for images in profile['images'].values():
        for image in images:
            seen=set()
            for op in image['operations']:
                relative_name(op['path']);resource(op['resource'])
                key=op['path'].casefold()
                if key in seen:raise ValueError('Duplicate WIM target')
                seen.add(key)
            for row in image['preserved']:relative_name(row['path'])
            for row in image['renames']:
                relative_name(row['source']);relative_name(row['target'])
            for row in image.get('deletions',[]):relative_name(row['path'])
    return profile
