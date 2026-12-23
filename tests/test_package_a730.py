import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

from apply_patches import PATCHES, series
from a730_notes import KINDS, notes
from package_a730 import PREFIX, VARIANTS, a730_files, mesa_commit, package_name
from package_bundle import LIBRARY


class A730SeriesTest(unittest.TestCase):
    def test_every_patch_exists_and_is_listed_once(self):
        files = [entry['file'] for entry in series('a730')]
        self.assertEqual(len(files), len(set(files)))
        for name in files:
            self.assertTrue((PATCHES / name).is_file(), name)
        on_disk = {f'a730/{path.name}' for path in (PATCHES / 'a730').glob('*.patch')}
        self.assertEqual(on_disk, {name for name in files if name.startswith('a730/')})

    def test_other_targets_keep_the_main_series(self):
        main = json.loads((PATCHES / 'series.json').read_text())
        self.assertEqual(series('android'), [entry for entry in main if 'android' in entry['targets']])


class A730PackageTest(unittest.TestCase):
    def test_flat_adrenotools_package(self):
        files = a730_files('1.0.7', '27.0.0-devel', b'ELF', 30, {'LICENSES/mesa/license.rst': b'MIT'}, 'o/r', 'abc')
        self.assertFalse([name for name in files if '/' in name])
        self.assertEqual(files[LIBRARY], b'ELF')
        meta = json.loads(files['meta.json'])
        self.assertEqual(meta['libraryName'], LIBRARY)
        self.assertEqual(meta['driverVersion'], '1.0.7')
        self.assertIn(mesa_commit()[:10], meta['description'])
        self.assertIn('https://github.com/o/r/tree/abc', files['NOTICE'].decode())

    def test_variants_are_told_apart(self):
        self.assertEqual(package_name('1.0.7', 'lto'), 'DD-Turnip-A730-v1.0.7.zip')
        self.assertEqual(package_name('1.0.7', 'nolto'), 'DD-Turnip-A730-v1.0.7-noLTO.zip')
        names = {json.loads(a730_files('1.0.7', '27', b'', 30, {}, 'o/r', 'abc', variant)['meta.json'])['name'] for variant in VARIANTS}
        self.assertEqual(len(names), 2)

    def test_pin_is_a_full_commit(self):
        self.assertTrue(re.fullmatch(r'[0-9a-f]{40}', mesa_commit()))
        self.assertTrue(PREFIX.startswith('DD-Turnip-'))


class A730NotesTest(unittest.TestCase):
    def test_every_patch_is_in_the_notes(self):
        text = notes('1.0.7')
        self.assertFalse(re.search(r'@[A-Z_]+@', text))
        for variant in VARIANTS:
            self.assertIn(package_name('1.0.7', variant), text)
        for entry in series('a730'):
            self.assertEqual(text.count(f'- {entry["ru"]}.'), 1, entry['file'])
            self.assertIn(entry.get('kind', 'perf'), KINDS)
            self.assertEqual('kind' in entry, 'added_after' in entry, entry['file'])


if __name__ == '__main__':
    unittest.main()
