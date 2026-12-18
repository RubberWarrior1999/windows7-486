"""Edition boundaries, native paths and full-media identity guards."""
from pathlib import Path
import copy,io,json,tempfile,unittest
from legacy_iso import editions
from legacy_iso.util import sha

APP=Path(__file__).resolve().parent

class EditionTests(unittest.TestCase):
    def profile(self):
        p=json.loads((APP/'profiles/windows7.json').read_text())
        return p,editions.load(APP,p)

    def test_every_edition_has_its_own_registry_and_both_cpu_routes(self):
        p,recipe=self.profile();expanded=editions.expand(p,recipe)
        for mode in ('486','native'):
            images=[i for i in expanded['images'][mode]if i['wim']=='install']
            self.assertEqual([i['source_index']for i in images],[1,2,3,4,5])
            for image,entry in zip(images,recipe['images']):
                self.assertEqual(image['output_index'],entry['source_index'])
                for op in image['operations']:
                    r=op['resource']
                    if r['type']=='hive':
                        self.assertEqual(r['original']['index'],entry['source_index'])
                        self.assertEqual(r['original']['sha256'],entry['hive_sha256'][r['original']['path']])
                self.assertFalse(set(entry['omit_operations'])&{o['path']for o in image['operations']})
                if mode=='native':
                    self.assertFalse(any(o['resource'].get('package')in ('rc4','drivers')and o['path'].lower().endswith(('/ntoskrnl.exe','/ntdll.dll','/ci.dll'))for o in image['operations']))
        self.assertEqual(p['install_index'],5)
        self.assertEqual(expanded['packages'],p['packages'])
        self.assertEqual(expanded['assets'],p['assets'])
        self.assertTrue(all(r['index']==5 for r in expanded['component_sources'].values()if r.get('wim')=='install'))
        self.assertNotIn('sources/ei.cfg',expanded['extra_files'])

    def test_required_kernel_patch_cannot_be_omitted(self):
        p,recipe=self.profile();recipe=copy.deepcopy(recipe)
        recipe['images'][0]['omit_operations'].append('Windows/System32/ntoskrnl.exe')
        with self.assertRaises(ValueError):editions.expand(p,recipe)

    def test_catalog_rejects_a_changed_patch_template(self):
        p,recipe=self.profile()
        with tempfile.TemporaryDirectory()as folder:
            root=Path(folder);(root/'profiles').mkdir()
            (root/'profiles/windows7.json').write_text('{}')
            (root/'profiles/windows7-editions.json').write_text(json.dumps(recipe))
            with self.assertRaises(ValueError):editions.load(root,p)

    def test_catalog_selection_keeps_legacy_media_and_rejects_unknown_pair(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory()as folder:
            root=Path(folder);boot=root/'boot.wim';install=root/'install.wim'
            boot.write_bytes(b'boot');install.write_bytes(b'legacy')
            identity=lambda data:{'bytes':len(data),'sha256':sha(data)}
            p={'original_wims':{'boot':identity(b'boot'),'install':identity(b'legacy')}}
            recipe={'original_wims':{'boot':identity(b'boot'),'install':identity(b'multi')}}
            with patch.object(editions,'load',return_value=recipe):
                self.assertIsNone(editions.select(root,p,{'boot':boot,'install':install}))
                install.write_bytes(b'multi')
                self.assertEqual(editions.select(root,p,{'boot':boot,'install':install}),recipe)
                install.write_bytes(b'other')
                with self.assertRaises(ValueError):editions.select(root,p,{'boot':boot,'install':install})

    def test_source_wim_pair_allows_edition_configuration_but_rejects_changed_payload(self):
        import pycdlib
        with tempfile.TemporaryDirectory()as folder:
            root=Path(folder)
            def make(name,install,udf):
                iso=pycdlib.PyCdlib();options={'joliet':3}
                if udf:options['udf']='2.60'
                iso.new(**options)
                directory={'iso_path':'/SOURCES','joliet_path':'/sources'}
                if udf:directory['udf_path']='/sources'
                iso.add_directory(**directory)
                for file,data in [('boot.wim',b'boot fixture'),('install.wim',install),('ei.cfg',b'Professional')]:
                    paths={'iso_path':'/SOURCES/'+file.upper()+';1','joliet_path':'/sources/'+file}
                    if udf:paths['udf_path']='/sources/'+file
                    iso.add_fp(io.BytesIO(data),len(data),**paths)
                path=root/name;iso.write(str(path));iso.close();return path
            profile={'id':'windows7','original_wims':{'boot':{'bytes':12,'sha256':sha(b'boot fixture')},'install':{'bytes':15,'sha256':sha(b'install fixture')}}}
            for udf in (False,True):
                good=make(str(udf)+'.iso',b'install fixture',udf)
                self.assertEqual(editions.identify_iso(good,[profile])['id'],'windows7')
            bad=make('modified.iso',b'changed fixture',True)
            with self.assertRaises(ValueError):editions.identify_iso(bad,[profile])

    def test_master_resume_rejects_a_changed_edition_catalog(self):
        from legacy_iso.engine import save_master_inputs,resume_master
        from legacy_iso.util import write_json
        with tempfile.TemporaryDirectory()as folder:
            root=Path(folder);app=root/'app';app.mkdir();(app/'profiles').mkdir()
            (app/'profiles/windows7.json').write_bytes((APP/'profiles/windows7.json').read_bytes())
            recipe=app/'profiles/windows7-editions.json';recipe.write_bytes(b'original recipe')
            identity={'path':'profiles/windows7-editions.json','bytes':15,'sha256':sha(b'original recipe')}
            work=root/'work';work.mkdir();file=root/'payload';file.write_bytes(b'exact payload')
            save_master_inputs(app,work,{'file':file},1298505600,edition_recipe=identity)
            write_json(work/'BUILD-STATE.json',{'completed_stages':['iso_inputs_verified']})
            recipe.write_bytes(b'modified recipe')
            with self.assertRaises(ValueError):resume_master(app,work,root/'result.iso')
            self.assertFalse((root/'result.iso').exists())

if __name__=='__main__':unittest.main()
