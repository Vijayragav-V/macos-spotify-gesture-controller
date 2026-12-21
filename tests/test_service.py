import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import gesture_cli as cli


class ServiceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name) / "App Support"
        root.mkdir()
        exe = root / "GesturePlayer"
        exe.touch()
        paths = patch.multiple(cli, ROOT=root, EXE=exe, LOGIN=root / "Agents/test.plist",
                               SESSION=root / "session.plist", LOG=root / "worker.log")
        paths.start()
        self.addCleanup(paths.stop)
        mock = patch.object(cli.subprocess, "run")
        self.run = mock.start()
        self.addCleanup(mock.stop)
        self.run.return_value.returncode = 1

    def test_session_only_by_default(self):
        cli.start(1, False)
        self.assertFalse(cli.LOGIN.exists())
        job = plistlib.loads(cli.SESSION.read_bytes())
        self.assertEqual(job["ProgramArguments"], [str(cli.EXE), "_worker", "--camera", "1"])
        self.assertTrue(job["RunAtLoad"])
        self.assertEqual(job["KeepAlive"], {"SuccessfulExit": False})

    def test_stop_disables_login(self):
        cli.start(0, True)
        self.assertTrue(cli.LOGIN.exists())
        self.run.return_value.returncode = 0
        cli.stop()
        self.run.assert_called_with(["launchctl", "bootout", cli.SERVICE], check=True)
        self.assertFalse(cli.LOGIN.exists())

    def test_failed_bootstrap_leaves_no_login_item(self):
        self.run.side_effect = lambda args, **kw: (
            subprocess.CompletedProcess(args, 1) if args[1] == "print" else
            self.fail_bootstrap(args))
        with self.assertRaises(subprocess.CalledProcessError):
            cli.start(0, True)
        self.assertFalse(cli.LOGIN.exists())

    def fail_bootstrap(self, args):
        raise subprocess.CalledProcessError(1, args)
