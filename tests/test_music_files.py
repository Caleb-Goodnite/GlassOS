import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "overlay/usr/lib/glassos"))
from music_files import display_title, is_audio_name  # noqa: E402


class MusicFileTests(unittest.TestCase):
    def test_audio_detection_handles_mime_types_and_case(self):
        self.assertTrue(is_audio_name("recording.MP3"))
        self.assertTrue(is_audio_name("track-without-extension", "audio/x-custom"))
        self.assertFalse(is_audio_name("cover.jpg", "image/jpeg"))

    def test_display_title_keeps_names_readable(self):
        self.assertEqual(display_title("01 - First Light.FLAC"), "01 - First Light")


if __name__ == "__main__":
    unittest.main()
