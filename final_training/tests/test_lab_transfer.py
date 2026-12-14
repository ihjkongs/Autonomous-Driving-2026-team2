"""Pure-stdlib transfer/location/storage checks: no ML or simulation execution."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab_assets as assets
import lab_support as support
from recovery.location import require_lab, require_gpu_training


class TransferTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        source = self.root/'source.py'; source.write_text('example=1\n')
        second = self.root/'map.json'; second.write_text('{}\n')
        self.entries = {'final_training/upstream/example.py': source,
                        'final_training/recovery_work/maps/manifest.json': second}
        self.archive = self.root/'assets.tar.gz'
        self.expected = assets.build(self.entries, self.archive)
        self.project = self.root/'project'; self.project.mkdir()

    def test_verified_idempotent_install_and_hash_check(self):
        self.assertEqual(len(assets.verified_manifest(self.archive, self.expected)['files']), 2)
        assets.install(self.archive, self.project, self.expected)
        assets.install(self.archive, self.project, self.expected)
        self.assertEqual(assets.check_installation(self.project, self.expected)['verified_files'], 2)
        target = self.project/'final_training/upstream/example.py'
        target.write_text('changed')
        with self.assertRaises(ValueError):
            assets.check_installation(self.project, self.expected)
        with self.assertRaises(FileExistsError):
            assets.install(self.archive, self.project, self.expected)
        self.assertEqual(target.read_text(), 'changed')

    def test_conflict_stops_before_writing_other_assets(self):
        target = self.project/'final_training/upstream/example.py'
        target.parent.mkdir(parents=True); target.write_text('keep')
        with self.assertRaises(FileExistsError):
            assets.install(self.archive, self.project, self.expected)
        self.assertFalse((self.project/'final_training/recovery_work/maps/manifest.json').exists())

    def test_changed_archive_rejected_before_installation(self):
        with self.archive.open('ab') as f:
            f.write(b'corruption')
        with self.assertRaises(ValueError):
            assets.install(self.archive, self.project, self.expected)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_links_and_path_traversal_are_rejected(self):
        for name in ('/tmp/escape', 'final_training/upstream/../../escape',
                     'final_training/upstream//shadow.py', 'outside/file'):
            self.assertFalse(assets.safe_name(name))
        archive = self.root/'bad.tar.gz'
        with tarfile.open(archive, 'w:gz') as tar:
            info = tarfile.TarInfo('final_training/upstream/link')
            info.type = tarfile.SYMTYPE; info.linkname = '/tmp'
            tar.addfile(info)
        expected = dict(self.expected, bytes=archive.stat().st_size, sha256=assets.digest(archive))
        with self.assertRaisesRegex(ValueError, 'link'):
            assets.verified_manifest(archive, expected)

    def test_existing_destination_symlink_cannot_escape(self):
        outside = self.root/'outside'; outside.mkdir()
        (self.project/'final_training').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'escapes'):
            assets.install(self.archive, self.project, self.expected)


class LabLocationTest(unittest.TestCase):
    def test_nonlab_blocked_and_lab_cpu_training_blocked(self):
        with patch('recovery.location.socket.gethostname', return_value='local-laptop'), \
                patch('recovery.location.platform.release', return_value='linux'):
            with self.assertRaises(RuntimeError):
                require_lab()
        with patch('recovery.location.socket.gethostname', return_value='DESKTOP-G6LDQDH'), \
                patch('recovery.location.platform.release', return_value='microsoft-standard-WSL2'):
            require_lab()
            require_gpu_training('cuda:0')
            with self.assertRaises(RuntimeError):
                require_gpu_training('cpu')


class StorageTest(unittest.TestCase):
    def test_windows_storage_is_queried_separately_from_wsl_virtual_free(self):
        reply = subprocess.CompletedProcess([], 0, stdout=b'{"free_bytes":25000000000,"volume":"C:"}', stderr=b'')
        with patch('lab_support.shutil.which', return_value='powershell.exe'), \
                patch('lab_support.subprocess.run', return_value=reply) as run:
            self.assertEqual(support.windows_storage()['free_bytes'], 25_000_000_000)
            self.assertIn('Lxss', run.call_args[0][0][-1])

    def test_budget_stops_even_if_wsl_virtual_free_is_large(self):
        with patch('lab_support.require_lab'), \
                patch('lab_support.directory_bytes', return_value=41_000_000_000), \
                patch('lab_support.windows_storage', return_value={'free_bytes':100_000_000_000}), \
                patch('lab_support.shutil.disk_usage', return_value=SimpleNamespace(free=2_000_000_000_000)):
            with self.assertRaisesRegex(RuntimeError, '40GB'):
                support.storage_snapshot()
        with patch('lab_support.require_lab'), \
                patch('lab_support.directory_bytes', return_value=10_000_000_000), \
                patch('lab_support.windows_storage', return_value={'free_bytes':19_000_000_000}), \
                patch('lab_support.shutil.disk_usage', return_value=SimpleNamespace(free=2_000_000_000_000)):
            with self.assertRaisesRegex(RuntimeError, 'Windows'):
                support.storage_snapshot()


if __name__ == '__main__':
    unittest.main()
