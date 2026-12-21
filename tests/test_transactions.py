# SPDX-License-Identifier: MIT
import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from upgrade_manager import Manager,UpdateError,atomic,digest,trusted_url

OLD='Program Files/PddPrint/1.8.9.1080909/PDDPrintClient.exe'
NEW='Program Files/PddPrint/2.0.0.100/PDDPrintClient.exe'
SETTINGS={'printer':'SNBC_BTP_L530','width_mm':76,'height_mm':130,'rotation':180}

class FakeRuntime:
 def __init__(self):self.stops=0;self.queue_busy=False;self.failure=None;self.running=False;self.cancel_install=False
 def idle(self):
  if self.queue_busy:raise UpdateError('busy print queue')
 def stop(self):self.stops+=1
 def installer(self,prefix,path):
  if not self.cancel_install:
   p=Path(prefix)/'drive_c'/NEW;p.parent.mkdir(parents=True);p.write_bytes(b'new-client')
  return 999
 def installer_running(self):return self.running
 def start(self,prefix,client):pass
 def verify(self,prefix,client,settings):
  if settings!=SETTINGS:raise UpdateError('settings changed')
  if client==NEW and self.failure=='stage' and 'stage-' in str(prefix):raise UpdateError('stage validation failed')
  if client==NEW and self.failure=='final' and Path(prefix).name=='prefix' and 'stage-' not in str(prefix):raise UpdateError('final validation failed')
  if self.failure=='all':raise UpdateError('all validation failed')
  return ['connection','printer','paper','rotation']

class TestManager(Manager):
 def discover(self,prefix):
  p=Path(prefix)/'drive_c'/NEW
  if not p.exists():raise UpdateError('new client not installed')
  return {'client_relative':NEW,'version':'2.0.0.100','version_tuple':[2,0,0,100],'client_sha256':digest(p)}

class Transactions(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  p=self.root/'prefix/drive_c'/OLD;p.parent.mkdir(parents=True);p.write_bytes(b'old-client')
  private=self.root/'prefix/drive_c/users/test/AppData/Roaming/PrintClient';private.mkdir(parents=True);(private/'synthetic-private-cache.txt').write_text('fixture only')
  (self.root/'printing').mkdir();(self.root/'printing/label.ppd').write_text('76x130')
  (self.root/'printing/spool.sh').write_text('rotation=180')
  atomic(self.root/'settings.json',SETTINGS)
  atomic(self.root/'active.json',{'client_relative':OLD,'version':'1.8.9.9','version_tuple':[1,8,9,9],'client_sha256':digest(p)})
  self.runtime=FakeRuntime();self.m=TestManager(self.root,self.runtime)
  downloads=self.m.updates/'downloads';downloads.mkdir();self.package=downloads/'candidate.exe';self.package.write_bytes(b'fixture installer')
  self.candidate={'available':True,'path':str(self.package),'version':'2.0.0.100','version_tuple':[2,0,0,100],'sha256':digest(self.package)}
  atomic(self.m.updates/'candidate.json',self.candidate)
  self.version_patch=patch('upgrade_manager.fixed_version',return_value=(2,0,0,100));self.version_patch.start()
 def tearDown(self):self.version_patch.stop();self.tmp.cleanup()
 def prepared(self):
  r=self.m.prepare();self.assertTrue(r['ok']);return self.m.state['transaction']
 def test_success_then_manual_rollback(self):
  t=self.prepared();b=Path(t['backup']);self.assertTrue((b/'COMPLETE').exists())
  self.assertFalse((b/'prefix/drive_c/users/test/AppData/Roaming/PrintClient').exists())
  self.assertEqual((self.root/'prefix/drive_c'/OLD).read_bytes(),b'old-client')
  self.assertTrue((self.m.updates/'printing-paused').exists())
  self.assertTrue(self.m.validate()['ok']);self.assertEqual(self.m.active['client_relative'],NEW)
  self.assertEqual(self.m.settings,SETTINGS);self.assertFalse((self.m.updates/'printing-paused').exists())
  self.assertTrue(self.m.rollback()['ok']);self.assertEqual(self.m.active['client_relative'],OLD)
  self.assertEqual((self.root/'prefix/drive_c'/OLD).read_bytes(),b'old-client');self.assertEqual(self.m.settings,SETTINGS)
 def test_stage_failure_automatically_restores(self):
  self.prepared();self.runtime.failure='stage';r=self.m.validate()
  self.assertFalse(r['ok']);self.assertTrue(r['rolled_back']);self.assertEqual(self.m.active['client_relative'],OLD)
  self.assertFalse((self.m.updates/'printing-paused').exists())
 def test_post_promotion_failure_restores_old_prefix(self):
  self.prepared();self.runtime.failure='final';r=self.m.validate()
  self.assertTrue(r['rolled_back']);self.assertEqual(self.m.active['client_relative'],OLD)
  self.assertFalse((self.root/'prefix/drive_c'/NEW).exists())
 def test_busy_queue_never_stops_component(self):
  self.runtime.queue_busy=True
  with self.assertRaises(UpdateError):self.m.prepare()
  self.assertEqual(self.runtime.stops,0);self.assertFalse((self.m.updates/'printing-paused').exists())
 def test_changed_installer_rejected_before_backup(self):
  self.package.write_bytes(b'changed')
  with self.assertRaises(UpdateError):self.m.prepare()
  self.assertEqual(self.runtime.stops,0)
 def test_incomplete_backup_rejected(self):
  t=self.prepared();b=Path(t['backup']);(b/'COMPLETE').unlink()
  with self.assertRaises(UpdateError):self.m.verify_snapshot(b)
 def test_corrupt_backup_rejected(self):
  t=self.prepared();b=Path(t['backup']);(b/'prefix/drive_c'/OLD).write_bytes(b'broken')
  with self.assertRaises(UpdateError):self.m.verify_snapshot(b)
 def test_installer_still_open_does_not_validate_or_restore(self):
  self.prepared();self.runtime.running=True;stops=self.runtime.stops
  with self.assertRaises(UpdateError):self.m.validate()
  self.assertEqual(stops,self.runtime.stops);self.assertEqual(self.m.state['phase'],'installing')
 def test_cancelled_install_restores(self):
  self.runtime.cancel_install=True;self.prepared();self.assertTrue(self.m.validate()['rolled_back'])
 def test_interrupted_promotion_recovery(self):
  t=self.prepared();previous=Path(t['previous']);previous.parent.mkdir(parents=True)
  self.m.prefix.rename(previous);Path(t['stage']).rename(self.m.prefix)
  self.m.write_state(phase='promoting')
  r=self.m.recover();self.assertTrue(r['rolled_back']);self.assertEqual(self.m.active['client_relative'],OLD)
 def test_interrupted_staging_recovery(self):
  self.prepared();self.m.write_state(phase='staging')
  self.assertTrue(self.m.recover()['rolled_back']);self.assertEqual(self.m.state['phase'],'idle')
 def test_backup_failure_restarts_original(self):
  with patch.object(self.m,'snapshot',side_effect=OSError('disk full')):
   r=self.m.prepare()
  self.assertTrue(r['rolled_back']);self.assertEqual(self.m.active['client_relative'],OLD)
 def test_restore_failure_keeps_printing_paused(self):
  self.prepared();self.runtime.failure='all';r=self.m.validate()
  self.assertFalse(r['rolled_back']);self.assertEqual(self.m.state['phase'],'rollback_error')
  self.assertTrue((self.m.updates/'printing-paused').exists())
 def test_concurrent_operation_rejected(self):
  with self.m.lock():
   with self.assertRaises(UpdateError):
    with self.m.lock():pass
 def test_https_allowlist(self):
  self.assertTrue(trusted_url('https://cd.pddpic.com/file.exe'))
  self.assertFalse(trusted_url('http://cd.pddpic.com/file.exe'))
  self.assertFalse(trusted_url('https://cd.pddpic.com.evil.example/file.exe'))
 def test_path_traversal_rejected(self):
  with self.assertRaises(UpdateError):self.m.checked_path(self.root/'outside',self.m.updates)
 def test_orphan_gate_recovered_when_no_upgrade(self):
  self.m.gate(True);self.m.recover();self.assertFalse((self.m.updates/'printing-paused').exists())

if __name__=='__main__':unittest.main()
