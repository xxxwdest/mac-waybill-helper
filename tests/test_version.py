# SPDX-License-Identifier: MIT
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from pe_version import fixed_version,VersionError
class Versions(unittest.TestCase):
 def test_rejects_non_pe(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.exe';p.write_bytes(b'not an executable')
   with self.assertRaises(VersionError):fixed_version(p)
 def test_rejects_truncated_pe(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.exe';p.write_bytes(b'MZ'+b'\0'*20)
   with self.assertRaises(VersionError):fixed_version(p)
if __name__=='__main__':unittest.main()
