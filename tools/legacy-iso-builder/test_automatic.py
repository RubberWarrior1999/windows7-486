"""The automatic frontend must identify exact originals and never reuse outputs."""
from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from legacy_iso import automatic


class AutomaticTests(unittest.TestCase):
    def fixture(self,root):
        app=root/'app';(app/'profiles').mkdir(parents=True)
        for name,data in [('windows7',b'original-seven'),('vista',b'original-vista')]:
            (app/'profiles'/(name+'.json')).write_text(json.dumps({'id':name,'display_name':name,
                'original_iso':{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}}))
        source=root/'arbitrary-filename.iso';source.write_bytes(b'original-vista')
        return app,source

    def test_edition_is_detected_by_bytes_not_filename(self):
        with tempfile.TemporaryDirectory()as d:
            app,source=self.fixture(Path(d))
            self.assertEqual(automatic.identify(app,source)['id'],'vista')
            source.write_bytes(b'original-seven')
            self.assertEqual(automatic.identify(app,source)['id'],'windows7')

    def test_same_size_modified_original_is_refused_without_output(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);app,source=self.fixture(root);source.write_bytes(b'original-XXXXX')
            with self.assertRaisesRegex(ValueError,'ISO no compatible'):
                automatic.run(app,source,root/'results',log=lambda _:None)
            self.assertFalse((root/'results').exists())

    def test_unique_outputs_preserve_input_and_previous_result(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);app,source=self.fixture(root);before=source.read_bytes()
            class FakeBuilder:
                def __init__(self,app,profile,source,assets,wimlib,work,output,log):
                    self.work=work;self.output=output
                def run(self):
                    self.work.mkdir();self.output.write_bytes(b'generated ISO fixture')
                    return {'iso':{'path':str(self.output),'sha256':hashlib.sha256(self.output.read_bytes()).hexdigest()}}
            with patch('legacy_iso.engine.Builder',FakeBuilder):
                first=automatic.run(app,source,root/'results',log=lambda _:None)
                second=automatic.run(app,source,root/'results',log=lambda _:None)
            self.assertNotEqual(first['automatic']['folder'],second['automatic']['folder'])
            self.assertEqual(Path(first['iso']['path']).read_bytes(),b'generated ISO fixture')
            self.assertEqual(source.read_bytes(),before)
            self.assertFalse(Path(first['iso']['path']).is_relative_to(Path(first['automatic']['work'])))

    def test_wrong_explicit_profile_creates_no_result(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);app,source=self.fixture(root)
            with self.assertRaisesRegex(ValueError,'no corresponde'):
                automatic.run(app,source,root/'results',log=lambda _:None,expected_profile='windows7')
            self.assertFalse((root/'results').exists())

    def test_failure_keeps_diagnostic_folder(self):
        with tempfile.TemporaryDirectory()as d:
            root=Path(d);app,source=self.fixture(root)
            with patch('legacy_iso.engine.Builder',side_effect=RuntimeError('fixture failure')):
                with self.assertRaisesRegex(RuntimeError,'fixture failure'):
                    automatic.run(app,source,root/'results',log=lambda _:None)
            folders=list((root/'results').iterdir());self.assertEqual(len(folders),1)
            self.assertEqual(json.loads((folders[0]/'AUTOMATIC.json').read_text())['status'],'failed')


if __name__=='__main__':unittest.main()
