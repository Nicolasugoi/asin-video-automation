"""Unit tests for duration calculation, subtitle formatting, and script word counting."""

import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _install_missing_optional_stubs() -> None:
    """Stub optional third-party modules only if absent in the test environment."""
    if "cv2" not in sys.modules:
        try:
            import cv2  # noqa: F401
        except ImportError:
            sys.modules["cv2"] = types.ModuleType("cv2")

    if "google.generativeai" not in sys.modules:
        try:
            import google.generativeai  # noqa: F401
        except ImportError:
            google_mod = sys.modules.setdefault("google", types.ModuleType("google"))
            genai_mod = types.ModuleType("google.generativeai")
            genai_types_mod = types.ModuleType("google.generativeai.types")
            genai_mod.types = genai_types_mod
            google_mod.generativeai = genai_mod
            sys.modules["google.generativeai"] = genai_mod
            sys.modules["google.generativeai.types"] = genai_types_mod

    if "moviepy.editor" not in sys.modules:
        try:
            import moviepy.editor  # noqa: F401
        except ImportError:
            moviepy_mod = sys.modules.setdefault("moviepy", types.ModuleType("moviepy"))
            editor_mod = types.ModuleType("moviepy.editor")
            for attr in (
                "VideoFileClip",
                "ImageClip",
                "AudioFileClip",
                "concatenate_videoclips",
                "concatenate_audioclips",
                "CompositeAudioClip",
                "CompositeVideoClip",
                "TextClip",
                "vfx",
            ):
                setattr(editor_mod, attr, object)
            moviepy_mod.editor = editor_mod
            sys.modules["moviepy.editor"] = editor_mod

    for mod_name in ("librosa", "soundfile"):
        if mod_name not in sys.modules:
            try:
                __import__(mod_name)
            except ImportError:
                sys.modules[mod_name] = types.ModuleType(mod_name)


_install_missing_optional_stubs()

import get_add  # noqa: E402
import script_gemini  # noqa: E402
import sub  # noqa: E402
import video  # noqa: E402


class TestSubtitleFormatting(unittest.TestCase):
    def test_fmt_duration_zero_and_fractional(self):
        self.assertEqual(sub.fmt_duration(0.0), "00:00:00,000")
        self.assertEqual(sub.fmt_duration(0.5), "00:00:00,500")

    def test_fmt_duration_minutes_and_hours(self):
        self.assertEqual(sub.fmt_duration(65.25), "00:01:05,250")
        self.assertEqual(sub.fmt_duration(3661.75), "01:01:01,750")

    def test_fmt_duration_rounding_and_carry_over(self):
        self.assertEqual(sub.fmt_duration(43.9), "00:00:43,900")
        self.assertEqual(sub.fmt_duration(59.9999), "00:01:00,000")

    def test_write_srt_normalizes_crlf_and_adds_trailing_blank_line(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            srt_path = os.path.join(tmpdir, "sample.srt")
            sub.write_srt("Line one\r\nLine two", srt_path, 43.9)

            with open(srt_path, "r", encoding="utf-8") as f:
                content = f.read()

            self.assertEqual(
                content,
                "1\n00:00:00,000 --> 00:00:43,900\nLine one\nLine two\n\n",
            )


class TestDurationAndSorting(unittest.TestCase):
    def test_natural_sort_key_orders_numeric_suffixes(self):
        files = ["clip_10.mp4", "clip_2.mp4", "clip_1.mp4"]
        self.assertEqual(
            sorted(files, key=get_add.natural_sort_key),
            ["clip_1.mp4", "clip_2.mp4", "clip_10.mp4"],
        )

    def test_get_media_durations_images_missing_and_videos(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = os.path.join(tmpdir, "product.jpg")
            vid_path = os.path.join(tmpdir, "demo.mp4")
            missing_path = os.path.join(tmpdir, "missing.mp4")
            Path(img_path).write_bytes(b"")
            Path(vid_path).write_bytes(b"")

            with patch.object(get_add, "get_video_duration", return_value=12.5) as mock_dur:
                durations = get_add.get_media_durations([img_path, vid_path, missing_path])

            self.assertEqual(durations, [3, 12.5, 0])
            mock_dur.assert_called_once_with(vid_path)

    def test_calculate_body_duration_cut_media2_enabled(self):
        with patch.object(video, "get_duration", side_effect=[14.0, 50.0, 4.5]):
            total = video.calculate_body_duration(
                ["clip0.mp4", "clip1.mp4", "clip2.mp4"],
                cut_media2=True,
            )
        # clip 0 forced to 5.0s, clip 1 capped at 38.9s, clip 2 added raw (4.5s)
        self.assertAlmostEqual(total, 48.4)

    def test_calculate_body_duration_cut_media2_disabled(self):
        with patch.object(video, "get_duration", side_effect=[14.0, 25.0]):
            total = video.calculate_body_duration(
                ["clip0.mp4", "clip1.mp4"],
                cut_media2=False,
            )
        # clip 0 uses raw duration (14.0s), clip 1 below 38.9s cap uses raw (25.0s)
        self.assertAlmostEqual(total, 39.0)


class TestWordCount(unittest.TestCase):
    def test_count_words_standard_and_punctuated_text(self):
        self.assertEqual(script_gemini.count_words("Simple product ad script."), 4)
        self.assertEqual(script_gemini.count_words("3406107 Dryer Door Switch — fast, easy install!"), 7)
        self.assertEqual(script_gemini.count_words(""), 0)


if __name__ == "__main__":
    unittest.main()
