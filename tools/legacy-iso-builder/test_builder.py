"""Guardrails and media tests; never patch or boot an installed system."""
from pathlib import Path
import copy
import io
import json
import struct
import tempfile
import unittest
import zipfile
import zlib
import sys
import hashlib
from legacy_iso import delta, media
from legacy_iso.util import independent_paths, relative_name, sha
from legacy_iso.profile import validate


class GuardTests(unittest.TestCase):
    def test_asset_checkpoint_survives_temporary_bundle_removal(self):
        from legacy_iso.engine import Builder
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);assets=root/'temporary-bundle';assets.mkdir()
            cache=root/'persistent-work';cache.mkdir()
            data=b'Exact frozen boot-resource fixture'
            source=assets/'boot.img';source.write_bytes(data)
            builder=Builder.__new__(Builder)
            builder.assets=assets;builder.cache=cache
            builder.profile={'assets':{'boot.img':{'bytes':len(data),'sha256':sha(data)}}}
            resolved=builder.resolve({'type':'asset','name':'boot.img'})
            source.unlink()
            self.assertTrue(resolved.is_relative_to(cache))
            self.assertEqual(resolved.read_bytes(),data)

    @unittest.skipUnless(sys.platform=='win32','Offline registry test requires Windows')
    def test_offline_registry_edits_preserve_unrelated_data(self):
        import ctypes as C
        from ctypes import wintypes as W
        from legacy_iso.hive import Hive
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'source.hive';target=root/'target.hive'
            api=C.WinDLL('C:\\Windows\\System32\\offreg.dll')
            api.ORCreateHive.argtypes=[C.POINTER(W.HANDLE)];api.ORCreateHive.restype=W.DWORD
            api.ORSaveHive.argtypes=[W.HANDLE,W.LPCWSTR,W.DWORD,W.DWORD];api.ORSaveHive.restype=W.DWORD
            api.ORCloseHive.argtypes=[W.HANDLE];api.ORCloseHive.restype=W.DWORD
            handle=W.HANDLE();self.assertEqual(api.ORCreateHive(C.byref(handle)),0)
            try:self.assertEqual(api.ORSaveHive(handle,str(source),6,1),0)
            finally:api.ORCloseHive(handle)
            with Hive(source,root) as h:
                h.put('Settings','keep',3,b'unchanged')
                h.put('Settings','remove',4,b'\1\0\0\0')
                h.create_key('OldEmpty')
                base=root/'base.hive';h.save(base)
            before=base.read_bytes()
            with Hive(base,root) as h:
                self.assertEqual(h.values('Settings')['keep'],(3,b'unchanged'))
                h.delete_value('Settings','remove');h.delete_key('OldEmpty')
                h.put('New','enabled',4,b'\1\0\0\0');h.save(target)
            with Hive(target,root) as h:
                self.assertEqual(h.values('Settings'),{'keep':(3,b'unchanged')})
                self.assertEqual(h.get('New','enabled'),(4,b'\1\0\0\0'))
                self.assertNotIn('OldEmpty',h.children(''))
            self.assertEqual(base.read_bytes(),before)
    def test_host_paths_cannot_enter_wim_commands(self):
        for name in ('../x','/x','C:/x','a\\b','a/../../b','a\nadd x y','CON','nul.exe','a/../b','a"b'):
            with self.subTest(name=name),self.assertRaises(ValueError):relative_name(name)

    def test_profile_preserves_all_three_existing_patch_sets(self):
        app=Path(__file__).parent
        profile=validate(json.loads((app/'profiles/windows7.json').read_text()))
        self.assertEqual(set(profile['packages']),{'rc4','native','drivers','network_cx8'})
        self.assertEqual(profile['assets']['ACPIBOOT.IMG']['sha256'],'4cf4c918310ad1ab4adaf3fe45bea8a7ddb9cecea8381e232786f29dd7247a02')
        driver_targets=[o['path'].lower() for i in profile['images']['486'] for o in i['operations'] if o['resource'].get('package')=='drivers']
        self.assertFalse(any(p.endswith(('/msrpc.sys','/storvsc.sys')) for p in driver_targets))
        self.assertFalse(any(o['resource'].get('package') in ('drivers','rc4') and o['path'].lower().endswith(('/ntoskrnl.exe','/ntdll.dll','/ci.dll')) for i in profile['images']['native'] for o in i['operations']))
        broken=copy.deepcopy(profile)
        broken['images']['486'][0]['operations'][0]['path']='../../outside'
        with self.assertRaises(ValueError):validate(broken)

    def test_vista_profile_is_separate_and_keeps_reference_grub(self):
        app=Path(__file__).parent
        profile=validate(json.loads((app/'profiles/vista.json').read_text()))
        self.assertEqual(profile['id'],'vista')
        self.assertEqual(set(profile['packages']),{'vista','network_cx8'})
        self.assertEqual(profile['wim_order'],['boot','install'])
        self.assertIsNone(profile['embedded_winre_path'])
        self.assertEqual(profile['registry_defaults'],'profiles/vista-registry-defaults.json')
        self.assertEqual(profile['assets']['vista/ACPIBOOT.IMG']['sha256'],'9c1076a6ce7579b1d339a31b6ac81bd31454a0e929856eec3bf9631321c685d7')
        self.assertTrue(all(i['native_originals'] for i in profile['images']['native']))
        self.assertEqual(hashlib.sha256((app/'profiles/windows7.json').read_bytes()).hexdigest(),'40512ad987c1271b14eb9402bb8d2a87b4b0a86c992d905390639baa690376ef')

    def test_volume_identifier_rejected_before_any_build(self):
        app=Path(__file__).parent
        profile=json.loads((app/'profiles/vista.json').read_text())
        profile['iso_options']['volume_id']='VISTA486_SP2_AUTO'
        with self.assertRaises(ValueError):validate(profile)

    def test_existing_output_and_overlapping_input_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'source';source.mkdir()
            with self.assertRaises(ValueError):independent_paths(source,source/'scratch',root/'new.iso')
            output=root/'new.iso';output.with_suffix('.iso.sha256').write_text('old')
            with self.assertRaises(ValueError):independent_paths(source,root/'work',output)

    def test_delta_roundtrip_and_wrong_original_fail_before_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);originals=root/'originals';originals.mkdir()
            raw=b'original';result=b'changed component with extension'
            baseline=raw.ljust(len(result),b'\0')
            row=dict(source_name='x.dll',output_name='y.dll',source_bytes=len(raw),source_sha256=sha(raw),output_bytes=len(result),output_sha256=sha(result),delta_member='delta/0.zlib')
            package=root/'patch.w7p'
            with zipfile.ZipFile(package,'w') as z:
                z.writestr('manifest.json',json.dumps(dict(format='windows7-486-rc4-xor-v1',components=[row])))
                z.writestr(row['delta_member'],zlib.compress(bytes(a^b for a,b in zip(baseline,result))))
            (originals/'x.dll').write_bytes(raw)
            delta.apply(package,originals,root/'good')
            self.assertEqual((root/'good/y.dll').read_bytes(),result)
            (originals/'x.dll').write_bytes(b'wrong')
            with self.assertRaises(ValueError):delta.apply(package,originals,root/'bad')
            self.assertFalse((root/'bad').exists())

    def test_real_iso_extraction_and_retained_grub_catalog(self):
        import pycdlib
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);work=root/'work';work.mkdir()
            iso=pycdlib.PyCdlib();iso.new(joliet=3,udf='2.60')
            data=b'original media payload'
            iso.add_fp(io.BytesIO(data),len(data),iso_path='/PAYLOAD.TXT;1',joliet_path='/payload.txt',udf_path='/payload.txt')
            source=root/'original.iso';iso.write(str(source));iso.close()
            files=media.original_tree(source,work)
            self.assertEqual(media.lookup(files,'payload.txt').read_bytes(),data)
            dotfile=root/'extra.txt';dotfile.write_bytes(b'preserve this file')
            files['directory.with.dots/file.with.dots.txt']=dotfile
            # A minimal HDD-emulation test image, not a boot claim.
            boot=root/'test.img';raw=bytearray(2*1024*1024)
            raw[446+4]=0x06;struct.pack_into('<II',raw,446+8,1,len(raw)//512-1);raw[510:512]=b'\x55\xaa';boot.write_bytes(raw)
            files['boot/ACPIBOOT.IMG']=boot
            a=media.master(files,root/'a.iso',1298505600,lambda _:None)
            b=media.master(files,root/'b.iso',1298505600,lambda _:None)
            self.assertEqual(a['sha256'],b['sha256'])
            self.assertTrue(a['all_three_namespaces_verified'])

    def test_master_resume_rejects_changed_input(self):
        from legacy_iso.engine import save_master_inputs, resume_master
        from legacy_iso.util import write_json
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);work=root/'work';work.mkdir()
            asset=root/'input';asset.write_bytes(b'original')
            save_master_inputs(Path(__file__).parent,work,{'file.txt':asset},1298505600)
            write_json(work/'BUILD-STATE.json',{'completed_stages':['iso_inputs_verified']})
            asset.write_bytes(b'changed')
            with self.assertRaises(ValueError):resume_master(Path(__file__).parent,work,root/'new.iso')
            self.assertFalse((root/'new.iso').exists())

    def test_vista_joliet_names_and_two_namespace_master(self):
        import pycdlib
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);payload=root/'manifest';payload.write_bytes(b'Vista manifest fixture')
            boot=root/'test.img';raw=bytearray(2*1024*1024)
            raw[446+4]=0x06;struct.pack_into('<II',raw,446+8,1,len(raw)//512-1);raw[510:512]=b'\x55\xaa';boot.write_bytes(raw)
            long_name='a'*74+'.manifest'
            files={'sources/'+long_name:payload,'boot/ACPIBOOT.IMG':boot}
            options={'volume_id':'VISTA486_TEST','udf':None,'preserve_long_joliet':True}
            result=media.master(files,root/'vista.iso',1242691200,lambda _:None,options)
            self.assertEqual(result['namespaces'],['ISO9660','Joliet'])
            self.assertTrue(result['all_namespaces_verified'])
            iso=pycdlib.PyCdlib();iso.open(str(root/'vista.iso'))
            try:
                self.assertFalse(iso.has_udf())
                with iso.open_file_from_iso(joliet_path='/sources/'+long_name) as stream:
                    self.assertEqual(stream.read(),payload.read_bytes())
            finally:iso.close()


if __name__=='__main__':unittest.main()
