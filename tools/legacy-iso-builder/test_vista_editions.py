"""Vista image identity, original registry ownership and legacy-input compatibility."""
from pathlib import Path
import copy,hashlib,json,tempfile,unittest,uuid
from legacy_iso import automatic,editions
from legacy_iso.util import sha

APP=Path(__file__).resolve().parent
EXPECTED=['Business','HomeBasic','HomePremium','Ultimate','HomeBasicN','BusinessN','Starter']

class VistaEditionTests(unittest.TestCase):
    def fixture(self):
        p=json.loads((APP/'profiles/vista.json').read_text())
        return p,editions.load(APP,p)

    def test_seven_images_keep_own_registry_and_exact_cpu_routes(self):
        p,recipe=self.fixture();expanded=editions.expand(p,recipe)
        self.assertEqual([i['edition_id']for i in recipe['images']],EXPECTED)
        self.assertEqual(expanded['install_index'],4)
        for mode in ('486','native'):
            images=[i for i in expanded['images'][mode]if i['wim']=='install']
            template=next(i for i in p['images'][mode]if i['wim']=='install')
            self.assertEqual([i['source_index']for i in images],list(range(1,8)))
            for image,entry in zip(images,recipe['images']):
                self.assertEqual(len(image['operations']),len(template['operations']))
                self.assertEqual(image['output_index'],entry['source_index'])
                for op in image['operations']:
                    r=op['resource']
                    if r['type']=='hive'and r['original'].get('wim')=='install':
                        self.assertEqual(r['original']['index'],entry['source_index'])
                        self.assertEqual(r['original']['sha256'],entry['hive_sha256'][r['original']['path']])
                if mode=='native':self.assertEqual(image['native_originals'],template['native_originals'])
        self.assertEqual(expanded['assets'],p['assets']);self.assertEqual(expanded['packages'],p['packages'])
        self.assertEqual(p['install_index'],1)
        self.assertTrue(all(r['index']==4 for r in expanded['component_sources'].values()if r.get('wim')=='install'))

    def test_boot_images_and_legacy_profile_are_unchanged(self):
        p,recipe=self.fixture();before=copy.deepcopy(p);expanded=editions.expand(p,recipe)
        self.assertEqual(p,before)
        self.assertEqual(p['original_wims']['boot'],expanded['original_wims']['boot'])
        self.assertNotEqual(p['original_wims']['install'],expanded['original_wims']['install'])
        for mode in ('486','native'):
            self.assertEqual([i for i in expanded['images'][mode]if i['wim']=='boot'],[i for i in p['images'][mode]if i['wim']=='boot'])

    def test_legacy_original_hash_selects_legacy_ultimate_not_new_multiimage_recipe(self):
        p,recipe=self.fixture();raw=b'legacy-vista-fixture'
        with tempfile.TemporaryDirectory()as folder:
            root=Path(folder);(root/'profiles').mkdir()
            p['original_iso']={'bytes':len(raw),'sha256':sha(raw)}
            text=json.dumps(p).encode();(root/'profiles/vista.json').write_bytes(text)
            recipe=copy.deepcopy(recipe);recipe.pop('_identity')
            recipe['template_sha256']=sha(text)
            (root/'profiles/vista-editions.json').write_text(json.dumps(recipe))
            (root/'profiles/windows7.json').write_text(json.dumps({'id':'windows7','original_iso':{'bytes':123,'sha256':'0'*64}}))
            source=root/'arbitrary.iso';source.write_bytes(raw)
            actual=automatic.identify(root,source)
            self.assertEqual(actual['id'],'vista');self.assertEqual(actual['install_index'],1)
            self.assertNotIn('_edition_recipe',actual)

    def test_vista_catalog_does_not_change_win7_edition_recipe(self):
        seven=json.loads((APP/'profiles/windows7.json').read_text())
        recipe=editions.load(APP,seven);expanded=editions.expand(seven,recipe)
        self.assertEqual([i['edition_id']for i in expanded['images']['486']if i['wim']=='install'],['Starter','HomeBasic','HomePremium','Professional','Ultimate'])
        self.assertEqual(recipe['original_wims'],seven['original_wims'])

    def test_BCD_bindings_change_keys_without_changing_patch_values_or_preconditions(self):
        p,recipe=self.fixture();expanded=editions.expand(p,recipe)
        path='Windows/System32/config/BCD-Template'
        for mode in ('486','native'):
            template=next(o['resource']for i in p['images'][mode]if i['wim']=='install'for o in i['operations']if o['path']==path)
            for image,entry in zip([i for i in expanded['images'][mode]if i['wim']=='install'],recipe['images']):
                result=next(o['resource']for o in image['operations']if o['path']==path)
                self.assertEqual([{k:v for k,v in c.items()if k!='key'}for c in result['changes']],[{k:v for k,v in c.items()if k!='key'}for c in template['changes']])
                all_keys=[c['key']for c in result['changes']]+result.get('create_keys',[])
                for old,new in entry.get('hive_object_bindings',{}).get(path,{}).items():
                    self.assertFalse(any(old in key for key in all_keys))
                    self.assertTrue(any(new in key for key in all_keys))

    def test_BCD_binding_refuses_other_registry_hives(self):
        resource={'type':'hive','original':{'wim':'install','path':'Windows/System32/config/SOFTWARE'},'changes':[]}
        with self.assertRaises(ValueError):editions.bind_bcd_objects(resource,{'{11111111-1111-1111-1111-111111111111}':'{22222222-2222-2222-2222-222222222222}'})

    def test_BCD_binding_refuses_payload_object_references(self):
        old='{11111111-1111-1111-1111-111111111111}';new='{22222222-2222-2222-2222-222222222222}'
        resource={'type':'hive','original':{'wim':'install','path':'Windows/System32/config/BCD-Template'},'changes':[{'key':'Objects\\'+old+'\\Elements\\23000003','hex':uuid.UUID(old.strip('{}')).bytes_le.hex(),'before':None}]}
        with self.assertRaises(ValueError):editions.bind_bcd_objects(resource,{old:new})

    def test_Win7_expanded_recipe_is_identical_to_accepted_release(self):
        p=json.loads((APP/'profiles/windows7.json').read_text());expanded=editions.expand(p,editions.load(APP,p))
        digest=sha(json.dumps(expanded,sort_keys=True,separators=(',',':')).encode())
        self.assertEqual(digest,'02d6fdd4102c1a23252bf1c882ecd6341f9779416ddb6dba3eb186310abe4ee5')

if __name__=='__main__':unittest.main()
