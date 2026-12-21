import unittest
from unittest.mock import patch
import spotifyctl


class OverlayTests(unittest.TestCase):
    @patch.object(spotifyctl.sys, "platform", "darwin")
    @patch.object(spotifyctl.subprocess, "Popen")
    @patch.object(spotifyctl.subprocess, "run")
    def test_successful_commands_show_overlay(self, run, launch):
        run.return_value.returncode = 0
        run.return_value.stdout = "52\n"
        for args in (["toggle"], ["next"], ["previous"], ["volume-up"],
                     ["volume-down"], ["seek-forward", "10"], ["seek-back", "10"]):
            with self.subTest(args=args):
                launch.reset_mock()
                self.assertEqual(spotifyctl.main(args), 0)
                launch.assert_called_once()
                command = launch.call_args.args[0]
                self.assertTrue(command[0].endswith("/NowPlaying"))
                self.assertEqual(command[1:], ["--volume", "52"] if args[0].startswith("volume-") else [])

    @patch.object(spotifyctl.sys, "platform", "darwin")
    @patch.object(spotifyctl, "show_now_playing")
    @patch.object(spotifyctl.subprocess, "run")
    def test_failed_command_does_not_show_overlay(self, run, show):
        run.return_value.returncode = 1
        run.return_value.stderr = "permission denied"
        with patch("sys.stderr"):
            self.assertEqual(spotifyctl.main(["next"]), 1)
        show.assert_not_called()
