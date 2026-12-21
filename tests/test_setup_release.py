# SPDX-License-Identifier: MIT
import argparse, importlib.util, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
setup=module('setup');release=module('release')
class Packaging(unittest.TestCase):
    def test_source_tree_passes(self):self.assertGreater(len(release.files()),20)
    def test_binary_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);(r/'src').mkdir();p=r/'src/x.py';p.write_bytes(b'MZfixture')
            with self.assertRaises(ValueError):release.files(r)
            p.unlink();p.symlink_to('/tmp/nonexistent-source-fixture')
            with self.assertRaises(ValueError):release.files(r)
    def test_unknown_file_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'customer.txt').write_text('synthetic fixture')
            with self.assertRaises(ValueError):release.files(p)
    def test_personal_home_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'README.md').write_text('/'+'Users'+'/example-local-name/private')
            with self.assertRaises(ValueError):release.files(p)
    def test_generated_config_keeps_size_rotation_and_print_gate(self):
        with tempfile.TemporaryDirectory(prefix='setup test ') as d:
            p=Path(d);setup.generate(p,Path('/usr/bin/python3'))
            spool=(p/'printing/spool.sh').read_text()
            self.assertIn('--width 76 --height 130 --rotate 180',spool)
            self.assertIn('printing/ENABLED',spool);self.assertIn('updates/printing-paused',spool)
            self.assertFalse((p/'printing/ENABLED').exists())
            self.assertIn(str(p/'printing/label.ppd'),(p/'prefix/drive_c/printing.reg').read_text())
            self.assertIn('微软雅黑',(p/'prefix/drive_c/fonts.reg').read_text(encoding='utf-16'))
    def test_prepare_new_root_without_running_dependencies(self):
        with tempfile.TemporaryDirectory(prefix='dependency fixture ') as d:
            r=Path(d);wine=r/'engine';(wine/'bin').mkdir(parents=True)
            for name in ['wine','wineserver']:(wine/'bin'/name).write_text('fixture, never executed')
            gs=r/'gs';gs.write_text('fixture, never executed')
            font=r/'font.ttf';font.write_text('fixture font')
            tools=r/'tools';tools.mkdir()
            for name in ['rotate-pdf','pdf-inspect','printer-keeper.exe']:(tools/name).write_text('fixture helper')
            root=r/'new environment'
            setup.prepare(argparse.Namespace(root=root,wine_bundle=wine,gs=gs,font=font,tools=tools,extra_libs=None))
            self.assertTrue((root/'.mac-waybill-helper').is_file())
            self.assertTrue((root/'prefix/drive_c/fonts.reg').is_file())
            self.assertFalse((root/'active.json').exists())
            self.assertFalse((root/'printing/ENABLED').exists())
            self.assertTrue((root/'runtime/gs').is_symlink())
    def test_prepare_refuses_existing_root(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):setup.prepare(argparse.Namespace(root=Path(d)))
    def test_regstring_escaping(self):
        self.assertEqual(setup.regstring('a"b\\c'),'a\\"b\\\\c')
if __name__=='__main__':unittest.main()
