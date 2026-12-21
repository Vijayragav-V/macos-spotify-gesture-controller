"""Run with the preview environment. No camera or Spotify required."""
import unittest
from unittest.mock import Mock, patch

from project import preview


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.camera = Mock()
        self.camera.isOpened.return_value = True
        self.frame = preview.np.zeros((4, 4, 3), dtype="uint8")

    @patch.object(preview.cv2, "waitKey", return_value=-1)
    def test_retries_empty_frames(self, wait):
        self.camera.read.side_effect = [(False, None), (True, self.frame[:0]),
                                        (True, self.frame)]
        frame, interrupted = preview.read_frame(self.camera, 0)
        self.assertIs(frame, self.frame)
        self.assertTrue(interrupted)
        self.camera.open.assert_not_called()

    @patch.object(preview.time, "monotonic", side_effect=[0, 3, 3])
    def test_reopens_selected_camera(self, clock):
        self.camera.read.side_effect = [(False, None), (True, self.frame)]
        frame, interrupted = preview.read_frame(self.camera, 1)
        self.assertIs(frame, self.frame)
        self.assertTrue(interrupted)
        self.camera.release.assert_called_once()
        self.camera.open.assert_called_once_with(1)

    def test_unavailable_camera_stops(self):
        self.camera.isOpened.return_value = False
        with self.assertRaisesRegex(SystemExit, "--camera 1"):
            preview.read_frame(self.camera, 0)
        self.camera.open.assert_called_once_with(0)

    @patch.object(preview.cv2, "waitKey", return_value=27)
    def test_escape_during_retry(self, wait):
        self.camera.read.return_value = False, None
        self.assertEqual(preview.read_frame(self.camera, 0), (None, True))
