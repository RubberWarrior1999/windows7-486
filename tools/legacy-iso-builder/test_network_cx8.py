import json
from pathlib import Path
import unittest

from legacy_iso import delta, editions

APP = Path(__file__).resolve().parent


class NetworkDriverRoutes(unittest.TestCase):
    def test_every_network_target_has_an_original_and_a_native_control(self):
        for system in ('vista', 'windows7'):
            template = json.loads((APP / 'profiles' / (system + '.json')).read_bytes())
            for catalog in (None, editions.load(APP, template)):
                plan = editions.expand(template, catalog)
                package = plan['packages']['network_cx8']
                components = delta.manifest(APP / package['path'])['components']
                drivers = {r['output_name']: r for r in components}
                expected = {'netio.sys', 'rmcast.sys'} if system == 'vista' else {'netio.sys'}
                self.assertEqual(set(drivers), expected)
                for image in plan['images']['486']:
                    native = next(i for i in plan['images']['native'] if
                                  (i['wim'], i['output_index']) == (image['wim'], image['output_index']))
                    originals = {r['path']: r['sha256'] for r in native['preserved']}
                    self.assertFalse(any(o['resource'].get('package') == 'network_cx8'
                                         for o in native['operations']))
                    seen = set()
                    for op in image['operations']:
                        name = op['path'].rsplit('/', 1)[-1].lower()
                        if name not in drivers:
                            self.assertNotEqual(op['resource'].get('package'), 'network_cx8')
                            continue
                        data = drivers[name]
                        self.assertEqual(op['resource']['package'], 'network_cx8')
                        self.assertEqual(op['resource']['sha256'], data['output_sha256'])
                        self.assertEqual(op['before_sha256'], data['source_sha256'])
                        self.assertEqual(originals[op['path']], data['source_sha256'])
                        seen.add(name)
                    self.assertEqual(seen, expected if image['wim'] == 'install' else {'netio.sys'})
