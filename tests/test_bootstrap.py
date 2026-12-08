"""Local launcher port conflicts must never open another application's page."""
import socket
import hashlib
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bootstrap
import server


class LauncherPortTests(unittest.TestCase):
    def test_old_environment_is_backed_up_without_touching_research(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);old=root/'.venv';binary=old/('Scripts/python.exe' if bootstrap.os.name=='nt' else 'bin/python');binary.parent.mkdir(parents=True);binary.write_bytes(b'old environment')
            (root/'requirements-core.txt').write_text('requests');(root/'research.txt').write_text('private work')
            def create(path):
                binary.parent.mkdir(parents=True);binary.write_bytes(b'new environment')
            with patch.object(bootstrap,'ROOT',root),patch.object(bootstrap.venv,'EnvBuilder') as builder,patch.object(bootstrap.subprocess,'run',side_effect=[SimpleNamespace(returncode=1),SimpleNamespace(returncode=0),SimpleNamespace(returncode=0)]):
                builder.return_value.create.side_effect=create
                bootstrap.prepare()
            backups=list(root.glob('.venv-python-backup-*'))
            self.assertEqual(len(backups),1)
            self.assertEqual((backups[0]/('Scripts/python.exe' if bootstrap.os.name=='nt' else 'bin/python')).read_bytes(),b'old environment')
            self.assertEqual((root/'research.txt').read_text(),'private work')

    def test_marker_does_not_prevent_repair_of_missing_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);binary=root/'.venv'/('Scripts/python.exe' if bootstrap.os.name=='nt' else 'bin/python');binary.parent.mkdir(parents=True);binary.write_bytes(b'python')
            requirements=root/'requirements-core.txt';requirements.write_text('requests')
            marker=root/'.venv/.allusion-requirements';marker.write_text(hashlib.sha256(requirements.read_bytes()).hexdigest())
            with patch.object(bootstrap,'ROOT',root),patch.object(bootstrap.subprocess,'run',side_effect=[SimpleNamespace(returncode=0),subprocess.CalledProcessError(1,['import']),SimpleNamespace(returncode=0),SimpleNamespace(returncode=0)]) as run:
                bootstrap.prepare()
            self.assertIn('--force-reinstall',run.call_args_list[2].args[0])
    def test_other_app_is_skipped_and_running_allusion_is_reused(self):
        with patch.object(bootstrap, 'health', side_effect=[{'app':'other'}, {'app':'allusion','workspace':__import__('app_paths').workspace_id()}]), patch.object(bootstrap, 'port_available', return_value=False) as available:
            self.assertEqual(bootstrap.choose_port(8765), (8766, True))
            available.assert_called_once_with(8765)

    def test_free_alternate_port_is_selected(self):
        with patch.object(bootstrap, 'health', return_value=None), patch.object(bootstrap, 'port_available', side_effect=[False, True]):
            self.assertEqual(bootstrap.choose_port(8765), (8766, False))

    def test_all_ports_busy_has_actionable_error(self):
        with patch.object(bootstrap, 'health', return_value=None), patch.object(bootstrap, 'port_available', return_value=False):
            with self.assertRaisesRegex(RuntimeError, '--port 8800'):
                bootstrap.choose_port(8765, attempts=2)

    def test_invalid_port_is_rejected(self):
        for port in (0, -1, 65536):
            with self.assertRaises(ValueError):
                bootstrap.choose_port(port)

    def test_unidentified_legacy_server_requires_restart_instead_of_duplicate_engine(self):
        with patch.object(bootstrap,'health',return_value={'app':'allusion'}):
            with self.assertRaisesRegex(RuntimeError,'older Allusion server'):
                bootstrap.choose_port(8765)

    def test_real_listener_is_not_available(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0));listener.listen()
            self.assertFalse(bootstrap.port_available(listener.getsockname()[1]))

    def test_server_cannot_share_an_existing_port(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0));listener.listen()
            with self.assertRaises(OSError):
                server.BoundedHTTPServer(listener.getsockname(), server.Handler)

    def test_health_rejects_non_object_json(self):
        with patch.object(bootstrap.urllib.request, 'urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value=b'[]'
            self.assertIsNone(bootstrap.health(8765))


if __name__ == '__main__':
    unittest.main()
