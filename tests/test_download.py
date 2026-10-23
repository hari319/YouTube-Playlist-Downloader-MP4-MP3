import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from yt_dlp.utils import DownloadError

import app


class TestDownloadLogic(unittest.TestCase):
    def setUp(self):
        # Create headless instance of YouTubePlaylistDownloader without invoking mainloop
        self.temp_dir = tempfile.mkdtemp()
        self.downloader = app.YouTubePlaylistDownloader.__new__(app.YouTubePlaylistDownloader)
        self.downloader.output_dir_var = MagicMock()
        self.downloader.output_dir_var.get.return_value = self.temp_dir
        self.downloader.format_var = MagicMock()
        self.downloader.format_var.get.return_value = "MP4"
        self.downloader.cancel_event = MagicMock()
        self.downloader.cancel_event.is_set.return_value = False
        self.downloader.pause_event = MagicMock()
        self.downloader.pause_event.is_set.return_value = False
        self.downloader.root = MagicMock()
        # Immediately invoke after callbacks so assertions can inspect logs
        self.downloader.root.after = lambda delay, func: func()

        self.logs = []
        self.progress_updates = []
        self.downloader.log = lambda msg: self.logs.append(msg)
        self.downloader.set_live_progress = lambda msg: self.progress_updates.append(msg)
        self.downloader._wait_if_paused = MagicMock()
        self.downloader._build_progress_hook = MagicMock(return_value=None)
        self.downloader._build_postprocessor_hook = MagicMock(return_value=None)
        self.downloader.set_buttons_state = MagicMock()
        self.downloader._set_download_controls = MagicMock()

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_ffmpeg_resolution_includes_dist(self):
        ffmpeg_bin = self.downloader._resolve_ffmpeg_location()
        self.assertIsNotNone(ffmpeg_bin, "FFmpeg should be detected in dist/ffmpeg/bin or system PATH")
        self.assertTrue(os.path.exists(os.path.join(ffmpeg_bin, "ffmpeg.exe")))

    def test_ydl_options_configuration(self):
        opts = self.downloader._ydl_download_options(
            output_dir=self.temp_dir,
            selected_format="MP4",
            ffmpeg_available=True,
            ffmpeg_location=self.downloader._resolve_ffmpeg_location(),
        )
        self.assertFalse(opts.get("ignoreerrors"), "ignoreerrors must be False to prevent silent failures")
        self.assertIn("extractor_args", opts)
        self.assertIn("youtube", opts["extractor_args"])
        self.assertIn("player_client", opts["extractor_args"]["youtube"])

    def test_sanitized_output_dir_fallback(self):
        self.downloader.output_dir_var.get.return_value = "   "
        sanitized = self.downloader._get_sanitized_output_dir()
        expected_default = os.path.join(os.path.expanduser("~"), "Downloads")
        self.assertEqual(sanitized, expected_default)
        self.downloader.output_dir_var.set.assert_called_with(expected_default)

    def test_failure_is_reported_as_failed_not_completed(self):
        test_video = {
            "id": "vid123",
            "title": "Broken Video",
            "display_name": "Broken Video [vid123]",
            "url": "https://www.youtube.com/watch?v=vid123",
        }

        with patch("app.YoutubeDL") as mock_ydl_cls:
            mock_ydl = MagicMock()
            mock_ydl.extract_info.side_effect = DownloadError("HTTP Error 403: Forbidden")
            mock_ydl_cls.return_value.__enter__.return_value = mock_ydl

            self.downloader._download_worker([test_video])

        # Assert no false 'Completed' was logged
        completed_logs = [log for log in self.logs if "Completed: Broken Video" in log]
        self.assertEqual(len(completed_logs), 0, "Failed download must not log 'Completed'")

        # Assert clear 'Failed' was logged with error reason
        failed_logs = [log for log in self.logs if "Failed: Broken Video" in log]
        self.assertEqual(len(failed_logs), 1, "Failed download must log 'Failed'")
        self.assertIn("HTTP Error 403: Forbidden", failed_logs[0])

        # Assert summary reflects failure
        summary_logs = [log for log in self.logs if "0/1 completed (1 failed)" in log]
        self.assertEqual(len(summary_logs), 1)

    def test_file_verified_on_disk_before_completed(self):
        test_video = {
            "id": "vid456",
            "title": "Valid Video",
            "display_name": "Valid Video [vid456]",
            "url": "https://www.youtube.com/watch?v=vid456",
        }
        target_file = os.path.join(self.temp_dir, "Valid Video [vid456].mp4")

        with patch("app.YoutubeDL") as mock_ydl_cls:
            mock_ydl = MagicMock()
            # Scenario A: extract_info finishes but creates no file on disk
            mock_ydl.extract_info.return_value = {
                "requested_downloads": [{"filepath": target_file}]
            }
            mock_ydl_cls.return_value.__enter__.return_value = mock_ydl

            # Do not create the file yet -> worker must detect missing file
            self.downloader._download_worker([test_video])
            self.assertTrue(
                any("Failed: Valid Video" in log for log in self.logs),
                "Missing file on disk must be marked as Failed",
            )
            self.assertFalse(
                any("Completed: Valid Video" in log for log in self.logs),
                "Missing file on disk must never be marked as Completed",
            )

            # Scenario B: Actually create a valid non-empty file on disk
            with open(target_file, "wb") as f:
                f.write(b"dummy video data")

            self.logs.clear()
            self.downloader._download_worker([test_video])
            self.assertTrue(
                any("Completed: Valid Video" in log for log in self.logs),
                "Existing non-empty file must be marked as Completed",
            )
            self.assertTrue(
                any("All 1 requested download(s) completed successfully" in log for log in self.logs)
            )

    def test_real_download_end_to_end(self):
        # End-to-end verification with a known lightweight public video (MP4)
        test_video = {
            "id": "jNQXAC9IVRw",
            "title": "Me at the zoo",
            "display_name": "Me at the zoo [jNQXAC9IVRw]",
            "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        }
        self.downloader.output_dir_var.get.return_value = self.temp_dir
        self.downloader._download_worker([test_video])

        # Verify log output
        completed_logs = [log for log in self.logs if "Completed: Me at the zoo" in log]
        self.assertEqual(len(completed_logs), 1, f"Expected Completed log, got: {self.logs}")

        # Verify file actually exists on disk
        saved_files = os.listdir(self.temp_dir)
        self.assertTrue(len(saved_files) >= 1, "Expected at least 1 downloaded file on disk")
        for fn in saved_files:
            file_path = os.path.join(self.temp_dir, fn)
            self.assertGreater(os.path.getsize(file_path), 0, f"File {fn} on disk must not be empty")

    def test_real_download_mp3_end_to_end(self):
        # End-to-end verification with MP3 format + FFmpeg postprocessing
        test_video = {
            "id": "jNQXAC9IVRw",
            "title": "Me at the zoo",
            "display_name": "Me at the zoo [jNQXAC9IVRw]",
            "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        }
        self.downloader.format_var.get.return_value = "MP3"
        self.downloader.output_dir_var.get.return_value = self.temp_dir
        self.downloader._download_worker([test_video])

        # Verify log output
        completed_logs = [log for log in self.logs if "Completed: Me at the zoo" in log]
        self.assertEqual(len(completed_logs), 1, f"Expected Completed log, got: {self.logs}")

        # Verify MP3 file exists on disk
        saved_files = os.listdir(self.temp_dir)
        mp3_files = [fn for fn in saved_files if fn.endswith(".mp3")]
        self.assertTrue(len(mp3_files) >= 1, f"Expected .mp3 file on disk, got: {saved_files}")
        mp3_path = os.path.join(self.temp_dir, mp3_files[0])
        self.assertGreater(os.path.getsize(mp3_path), 0, "MP3 file must have non-zero size")


if __name__ == "__main__":
    unittest.main()
