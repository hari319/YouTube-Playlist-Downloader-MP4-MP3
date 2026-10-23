import os
import re
import shutil
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


class DownloadCancelled(Exception):
    """Raised when user cancels an active download job."""


class YouTubePlaylistDownloader:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("YouTube Playlist Downloader (MP4 / MP3)")
        self.root.geometry("960x660")

        self.playlist_url_var = tk.StringVar()
        self.format_var = tk.StringVar(value="MP4")
        self.output_dir_var = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Downloads"))
        self.live_progress_var = tk.StringVar(value="Ready.")

        self.video_entries = []
        self.video_map = {}
        self.is_downloading = False
        self.pause_event = threading.Event()
        self.cancel_event = threading.Event()

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Playlist / Video URL:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=6)
        ttk.Entry(top, textvariable=self.playlist_url_var, width=70).grid(
            row=0, column=1, sticky="ew", padx=(0, 8), pady=6
        )

        ttk.Label(top, text="Format:").grid(row=0, column=2, sticky="e", padx=(0, 8), pady=6)
        format_combo = ttk.Combobox(
            top,
            textvariable=self.format_var,
            values=["MP4", "MP3"],
            width=8,
            state="readonly",
        )
        format_combo.grid(row=0, column=3, sticky="w", padx=(0, 8), pady=6)

        ttk.Button(top, text="Submit", command=self.submit_playlist).grid(row=0, column=4, padx=(0, 8), pady=6)

        ttk.Label(top, text="Save To:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=6)
        ttk.Entry(top, textvariable=self.output_dir_var, width=70).grid(
            row=1, column=1, sticky="ew", padx=(0, 8), pady=6
        )
        ttk.Button(top, text="Browse", command=self.choose_output_folder).grid(row=1, column=4, padx=(0, 8), pady=6)

        top.columnconfigure(1, weight=1)

        list_frame = ttk.LabelFrame(self.root, text="Playlist Videos", padding=12)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

        self.video_listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED, height=15)
        self.video_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        list_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.video_listbox.yview)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.video_listbox.configure(yscrollcommand=list_scroll.set)

        actions = ttk.Frame(self.root, padding=(12, 0, 12, 12))
        actions.pack(fill=tk.X)

        self.download_selected_btn = ttk.Button(
            actions, text="Download Selected", command=self.download_selected, state=tk.DISABLED
        )
        self.download_selected_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.download_all_btn = ttk.Button(actions, text="Download All", command=self.download_all, state=tk.DISABLED)
        self.download_all_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.clear_btn = ttk.Button(actions, text="Clear", command=self.clear_list)
        self.clear_btn.pack(side=tk.LEFT)

        self.pause_resume_btn = ttk.Button(actions, text="Pause", command=self.toggle_pause, state=tk.DISABLED)
        self.pause_resume_btn.pack(side=tk.LEFT, padx=(12, 8))

        self.cancel_btn = ttk.Button(actions, text="Cancel", command=self.cancel_download, state=tk.DISABLED)
        self.cancel_btn.pack(side=tk.LEFT)

        status_frame = ttk.LabelFrame(self.root, text="Status", padding=12)
        status_frame.pack(fill=tk.BOTH, expand=False, padx=12, pady=(0, 12))

        self.status_text = ScrolledText(status_frame, height=10, wrap=tk.WORD)
        self.status_text.pack(fill=tk.BOTH, expand=True)
        self.status_text.configure(state=tk.DISABLED)

        ttk.Separator(status_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=(8, 6))
        ttk.Label(status_frame, text="Live Progress:").pack(anchor="w")
        ttk.Label(status_frame, textvariable=self.live_progress_var).pack(anchor="w", pady=(0, 2))

    def _get_sanitized_output_dir(self) -> str:
        raw = self.output_dir_var.get().strip()
        if not raw:
            default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            self.output_dir_var.set(default_dir)
            return default_dir

        normalized = os.path.abspath(os.path.expanduser(raw))
        if normalized != raw:
            self.output_dir_var.set(normalized)
        return normalized

    def choose_output_folder(self) -> None:
        current = self._get_sanitized_output_dir()
        folder = filedialog.askdirectory(initialdir=current or os.path.expanduser("~"))
        if folder:
            normalized = os.path.abspath(folder)
            self.output_dir_var.set(normalized)
            self.log(f"Output directory set to: {normalized}")

    def log(self, message: str) -> None:
        self.status_text.configure(state=tk.NORMAL)
        self.status_text.insert(tk.END, message + "\n")
        self.status_text.see(tk.END)
        self.status_text.configure(state=tk.DISABLED)

    def set_live_progress(self, message: str) -> None:
        self.live_progress_var.set(message)

    def submit_playlist(self) -> None:
        raw_input = self.playlist_url_var.get().strip()
        url = self._extract_first_url(raw_input)
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a YouTube playlist or video URL.")
            return

        if not re.search(r"(youtube\.com|youtu\.be)", url, re.IGNORECASE):
            messagebox.showwarning("Invalid URL", "Please provide a valid YouTube URL.")
            return

        # Normalize textbox value with cleaned URL for visibility.
        self.playlist_url_var.set(url)

        output_dir = self._get_sanitized_output_dir()
        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError:
            pass

        self.set_buttons_state(fetching=True)
        self.log("Fetching video(s)...")

        thread = threading.Thread(target=self._fetch_playlist_worker, args=(url,), daemon=True)
        thread.start()

    @staticmethod
    def _extract_first_url(text: str) -> str:
        if not text:
            return ""

        match = re.search(r"https?://\S+", text)
        if not match:
            return text.strip()

        return match.group(0).strip().rstrip(",.;)")

    def _fetch_playlist_worker(self, url: str) -> None:
        try:
            ydl_opts = {
                "quiet": True,
                "extract_flat": True,
                "skip_download": True,
            }

            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            videos = []

            entries = (info or {}).get("entries") or []
            if entries:
                for item in entries:
                    if not item:
                        continue
                    video_id = item.get("id")
                    title = item.get("title") or f"Untitled ({video_id or 'unknown'})"
                    if video_id:
                        video_url = item.get("url") or f"https://www.youtube.com/watch?v={video_id}"
                        if not str(video_url).startswith("http"):
                            video_url = f"https://www.youtube.com/watch?v={video_id}"
                    else:
                        video_url = item.get("webpage_url") or item.get("url") or url

                    display_name = f"{title} [{video_id}]" if video_id else title
                    videos.append(
                        {
                            "id": video_id or "unknown",
                            "title": title,
                            "display_name": display_name,
                            "url": video_url,
                        }
                    )
            else:
                video_id = info.get("id") if info else None
                title = (info.get("title") if info else None) or f"Untitled ({video_id or 'unknown'})"
                video_url = (
                    (info.get("webpage_url") if info else None)
                    or (info.get("url") if info else None)
                    or url
                )
                if video_id and (not str(video_url).startswith("http") or "youtube" not in str(video_url)):
                    video_url = f"https://www.youtube.com/watch?v={video_id}"

                display_name = f"{title} [{video_id}]" if video_id else title
                videos.append(
                    {
                        "id": video_id or "unknown",
                        "title": title,
                        "display_name": display_name,
                        "url": video_url,
                    }
                )

            self.root.after(0, lambda: self._on_playlist_loaded(videos))
        except Exception as ex:  # noqa: BLE001
            self.root.after(0, lambda err=str(ex): self._on_playlist_error(err))

    def _on_playlist_loaded(self, videos: list[dict]) -> None:
        self.video_entries = videos
        self.video_map = {i: v for i, v in enumerate(videos)}
        self.video_listbox.delete(0, tk.END)

        for video in videos:
            self.video_listbox.insert(tk.END, video["display_name"])

        if videos:
            self.log(f"Loaded {len(videos)} videos.")
            self.download_selected_btn.configure(state=tk.NORMAL)
            self.download_all_btn.configure(state=tk.NORMAL)
        else:
            self.log("No videos found in the provided playlist.")
            self.download_selected_btn.configure(state=tk.DISABLED)
            self.download_all_btn.configure(state=tk.DISABLED)

        self.set_buttons_state(fetching=False)

    def _on_playlist_error(self, error_message: str) -> None:
        self.log(f"Error while fetching playlist: {error_message}")
        messagebox.showerror("Fetch Error", error_message)
        self.set_buttons_state(fetching=False)

    def set_buttons_state(self, fetching: bool) -> None:
        state = tk.DISABLED if fetching else tk.NORMAL
        for child in self.root.winfo_children():
            if isinstance(child, ttk.Frame):
                for widget in child.winfo_children():
                    if isinstance(widget, (ttk.Button, ttk.Entry, ttk.Combobox)):
                        try:
                            widget.configure(state=state)
                        except tk.TclError:
                            pass

        if not fetching:
            self.download_selected_btn.configure(state=tk.NORMAL if self.video_entries else tk.DISABLED)
            self.download_all_btn.configure(state=tk.NORMAL if self.video_entries else tk.DISABLED)

    def clear_list(self) -> None:
        if self.is_downloading:
            messagebox.showinfo("Download in progress", "Please cancel the current download before clearing the list.")
            return

        self.video_entries = []
        self.video_map = {}
        self.video_listbox.delete(0, tk.END)
        self.download_selected_btn.configure(state=tk.DISABLED)
        self.download_all_btn.configure(state=tk.DISABLED)
        self.log("Cleared video list.")

    def download_selected(self) -> None:
        if self.is_downloading:
            messagebox.showinfo("Download in progress", "A download is already running.")
            return

        selection = self.video_listbox.curselection()
        if not selection:
            messagebox.showinfo("No Selection", "Please select one or more videos from the list.")
            return

        videos = [self.video_map.get(index) for index in selection]
        videos = [video for video in videos if video]
        if not videos:
            return

        self._start_download(videos, f"Starting download for {len(videos)} selected video(s)...")

    def download_all(self) -> None:
        if self.is_downloading:
            messagebox.showinfo("Download in progress", "A download is already running.")
            return

        if not self.video_entries:
            messagebox.showinfo("No Videos", "No videos available to download.")
            return

        self._start_download(self.video_entries, "Starting download of all videos...")

    def _start_download(self, videos: list[dict], message: str) -> None:
        self.log(message)
        self.is_downloading = True
        self.pause_event.clear()
        self.cancel_event.clear()
        self.set_buttons_state(fetching=True)
        self.pause_resume_btn.configure(text="Pause")
        self._set_download_controls(active=True)
        threading.Thread(target=self._download_worker, args=(videos,), daemon=True).start()

    def _set_download_controls(self, active: bool) -> None:
        if active:
            self.pause_resume_btn.configure(state=tk.NORMAL)
            self.cancel_btn.configure(state=tk.NORMAL)
        else:
            self.pause_resume_btn.configure(state=tk.DISABLED, text="Pause")
            self.cancel_btn.configure(state=tk.DISABLED)

    def toggle_pause(self) -> None:
        if not self.is_downloading:
            return

        if self.pause_event.is_set():
            self.pause_event.clear()
            self.pause_resume_btn.configure(text="Pause")
            self.log("Resumed download.")
            self.set_live_progress("Download resumed.")
        else:
            self.pause_event.set()
            self.pause_resume_btn.configure(text="Resume")
            self.log("Download paused.")
            self.set_live_progress("Download paused. Click Resume to continue.")

    def cancel_download(self) -> None:
        if not self.is_downloading:
            return

        self.cancel_event.set()
        self.pause_event.clear()
        self.pause_resume_btn.configure(text="Pause")
        self.log("Cancelling download...")
        self.set_live_progress("Cancelling current download...")

    def _download_worker(self, videos: list[dict]) -> None:
        output_dir = self._get_sanitized_output_dir()
        selected_format = self.format_var.get().upper().strip()
        ffmpeg_location = self._resolve_ffmpeg_location()
        ffmpeg_available = ffmpeg_location is not None

        try:
            os.makedirs(output_dir, exist_ok=True)
            # Verify directory is writable
            test_file = os.path.join(output_dir, f".perm_check_{os.getpid()}_{int(time.time()*1000)}.tmp")
            try:
                with open(test_file, "w") as f:
                    f.write("ok")
                os.remove(test_file)
            except Exception as write_err:
                err_msg = f"Save folder is not writable ({output_dir}): {write_err}"
                self.root.after(0, lambda: self.log(f"Error: {err_msg}"))
                self.root.after(0, lambda: self.set_live_progress(f"Error: {err_msg}"))
                self.root.after(0, lambda: messagebox.showerror("Save Directory Error", err_msg))
                return

            total = len(videos)
            completed_count = 0
            failed_count = 0

            if selected_format == "MP3" and not ffmpeg_available:
                self.root.after(
                    0,
                    lambda: self.log(
                        "FFmpeg not found. Falling back to audio-only download in original format (usually .m4a/.webm)."
                    ),
                )

            for idx, video in enumerate(videos, start=1):
                if self.cancel_event.is_set():
                    raise DownloadCancelled("Cancelled by user")

                self._wait_if_paused(video["display_name"], idx, total)

                self.root.after(
                    0,
                    lambda i=idx, t=total, n=video["display_name"]: self.log(f"[{i}/{t}] Downloading: {n}"),
                )
                self.root.after(
                    0,
                    lambda i=idx, t=total, n=video["display_name"]: self.set_live_progress(
                        f"[{i}/{t}] {n}: Starting..."
                    ),
                )

                progress_hook = self._build_progress_hook(video["display_name"], idx, total)
                postprocessor_hook = self._build_postprocessor_hook(video["display_name"], idx, total)
                ydl_opts = self._ydl_download_options(
                    output_dir,
                    selected_format,
                    ffmpeg_available,
                    ffmpeg_location,
                    progress_hook,
                    postprocessor_hook,
                )

                try:
                    with YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(video["url"], download=True)

                    if self.cancel_event.is_set():
                        raise DownloadCancelled("Cancelled by user")

                    # Verify that output file actually exists on disk
                    saved_files = []
                    if info:
                        for d in info.get("requested_downloads") or []:
                            fp = d.get("filepath")
                            if fp and os.path.isfile(fp) and os.path.getsize(fp) > 0:
                                saved_files.append(fp)
                        if not saved_files:
                            fn = info.get("_filename")
                            if fn and os.path.isfile(fn) and os.path.getsize(fn) > 0:
                                saved_files.append(fn)

                    if not saved_files:
                        raise RuntimeError("No media file was created on disk after download.")

                    completed_count += 1
                    saved_basename = os.path.basename(saved_files[0])
                    self.root.after(
                        0,
                        lambda n=video["display_name"], f=saved_basename: self.log(f"Completed: {n} -> {f}"),
                    )
                except DownloadCancelled:
                    raise
                except Exception as ex:  # noqa: BLE001
                    if self.cancel_event.is_set():
                        raise DownloadCancelled("Cancelled by user") from ex
                    failed_count += 1
                    err_clean = str(ex).replace("\n", " ").strip()
                    if len(err_clean) > 140:
                        err_clean = err_clean[:137] + "..."
                    self.root.after(
                        0,
                        lambda i=idx, t=total, n=video["display_name"], err=err_clean: self.log(
                            f"[{i}/{t}] Failed: {n} ({err})"
                        ),
                    )
                    self.root.after(
                        0,
                        lambda n=video["display_name"]: self.set_live_progress(f"Failed: {n}"),
                    )

            if failed_count == 0:
                summary_msg = f"All {completed_count} requested download(s) completed successfully."
            elif completed_count > 0:
                summary_msg = f"Finished with issues: {completed_count} completed, {failed_count} failed."
            else:
                summary_msg = f"Download batch failed: 0/{total} completed ({failed_count} failed)."

            self.root.after(0, lambda m=summary_msg: self.log(m))
            self.root.after(0, lambda m=summary_msg: self.set_live_progress(m))
        except DownloadCancelled:
            self.root.after(0, lambda: self.log("Download cancelled by user."))
            self.root.after(0, lambda: self.set_live_progress("Download cancelled."))
        except Exception as ex:  # noqa: BLE001
            self.root.after(0, lambda err=str(ex): self.log(f"Download error: {err}"))
            self.root.after(0, lambda err=str(ex): self.set_live_progress(f"Download error: {err}"))
            self.root.after(0, lambda err=str(ex): messagebox.showerror("Download Error", err))
        finally:
            self.is_downloading = False
            self.pause_event.clear()
            self.cancel_event.clear()
            self.root.after(0, lambda: self.set_buttons_state(fetching=False))
            self.root.after(0, lambda: self._set_download_controls(active=False))

    @staticmethod
    def _resolve_ffmpeg_location() -> str | None:
        system_ffmpeg = shutil.which("ffmpeg")
        if system_ffmpeg:
            return os.path.dirname(system_ffmpeg)

        search_roots: list[str] = []

        # PyInstaller onefile runtime temp dir.
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            search_roots.append(meipass)

        # Frozen executable directory.
        if getattr(sys, "frozen", False):
            search_roots.append(os.path.dirname(sys.executable))

        # Script directory (local Python run).
        search_roots.append(os.path.dirname(os.path.abspath(__file__)))

        for root in search_roots:
            for rel_bin in [os.path.join("ffmpeg", "bin"), os.path.join("dist", "ffmpeg", "bin")]:
                ffmpeg_bin = os.path.join(root, rel_bin)
                ffmpeg_exe = os.path.join(ffmpeg_bin, "ffmpeg.exe")
                if os.path.exists(ffmpeg_exe):
                    return ffmpeg_bin

        return None

    def _ydl_download_options(
        self,
        output_dir: str,
        selected_format: str,
        ffmpeg_available: bool,
        ffmpeg_location: str | None,
        progress_hook=None,
        postprocessor_hook=None,
    ) -> dict:

        base_opts = {
            "outtmpl": os.path.join(output_dir, "%(title)s [%(id)s].%(ext)s"),
            "restrictfilenames": False,
            "noplaylist": True,
            "ignoreerrors": False,
            "quiet": True,
            "no_warnings": True,
            "extractor_args": {
                "youtube": {
                    "player_client": ["android", "web"],
                }
            },
        }

        if shutil.which("node"):
            base_opts["js_runtimes"] = {"node": {}}

        if ffmpeg_location:
            base_opts["ffmpeg_location"] = ffmpeg_location

        if progress_hook:
            base_opts["progress_hooks"] = [progress_hook]

        if postprocessor_hook:
            base_opts["postprocessor_hooks"] = [postprocessor_hook]

        if selected_format == "MP3":
            if not ffmpeg_available:
                base_opts.update(
                    {
                        "format": "bestaudio[ext=m4a]/bestaudio/best",
                    }
                )
                return base_opts

            base_opts.update(
                {
                    "format": "bestaudio/best",
                    "postprocessors": [
                        {
                            "key": "FFmpegExtractAudio",
                            "preferredcodec": "mp3",
                            "preferredquality": "192",
                        }
                    ],
                }
            )
        else:
            if ffmpeg_available:
                base_opts.update(
                    {
                        "format": "bestvideo+bestaudio/best",
                        "merge_output_format": "mp4",
                    }
                )
            else:
                # FFmpeg not available: fallback to progressive MP4 (single stream, no merging).
                base_opts.update(
                    {
                        "format": "best[ext=mp4]/best",
                    }
                )

        return base_opts

    def _build_progress_hook(self, video_name: str, index: int, total: int):
        state = {"last_percent": -5, "last_ts": 0.0}

        def hook(data: dict) -> None:
            if self.cancel_event.is_set():
                raise DownloadCancelled("Cancelled by user")

            while self.pause_event.is_set() and not self.cancel_event.is_set():
                self.root.after(
                    0,
                    lambda i=index, t=total, n=video_name: self.set_live_progress(
                        f"[{i}/{t}] {n}: Paused. Click Resume to continue."
                    ),
                )
                time.sleep(0.2)

            if self.cancel_event.is_set():
                raise DownloadCancelled("Cancelled by user")

            status = data.get("status")
            if status == "downloading":
                now = time.time()
                downloaded = data.get("downloaded_bytes") or 0
                total_bytes = data.get("total_bytes") or data.get("total_bytes_estimate")
                speed = data.get("speed")
                eta = data.get("eta")

                if total_bytes:
                    percent = int((downloaded / total_bytes) * 100)
                    should_log = percent >= state["last_percent"] + 5 or (now - state["last_ts"]) >= 2
                    if should_log:
                        message = (
                            f"[{index}/{total}] {video_name}: {percent}% "
                            f"({self._format_bytes(downloaded)}/{self._format_bytes(total_bytes)})"
                        )
                        if speed:
                            message += f", {self._format_bytes(speed)}/s"
                        if eta is not None:
                            message += f", ETA {self._format_eta(eta)}"

                        self.root.after(0, lambda m=message: self.set_live_progress(m))
                        state["last_percent"] = percent
                        state["last_ts"] = now
                else:
                    # Unknown total size: log periodic bytes downloaded.
                    if (now - state["last_ts"]) >= 2:
                        message = f"[{index}/{total}] {video_name}: Downloaded {self._format_bytes(downloaded)}"
                        if speed:
                            message += f", {self._format_bytes(speed)}/s"
                        self.root.after(0, lambda m=message: self.set_live_progress(m))
                        state["last_ts"] = now

            elif status == "finished":
                self.root.after(
                    0,
                    lambda: self.set_live_progress(f"[{index}/{total}] {video_name}: Download finished, processing..."),
                )

        return hook

    def _wait_if_paused(self, video_name: str, index: int, total: int) -> None:
        while self.pause_event.is_set() and not self.cancel_event.is_set():
            self.root.after(
                0,
                lambda i=index, t=total, n=video_name: self.set_live_progress(
                    f"[{i}/{t}] {n}: Paused. Click Resume to continue."
                ),
            )
            time.sleep(0.2)

        if self.cancel_event.is_set():
            raise DownloadCancelled("Cancelled by user")

    def _build_postprocessor_hook(self, video_name: str, index: int, total: int):
        def hook(data: dict) -> None:
            status = data.get("status")
            postprocessor = data.get("postprocessor")
            if status == "started":
                if postprocessor:
                    self.root.after(
                        0,
                        lambda p=postprocessor: self.set_live_progress(
                            f"[{index}/{total}] {video_name}: Processing with {p}..."
                        ),
                    )
            elif status == "finished":
                self.root.after(0, lambda: self.set_live_progress(f"[{index}/{total}] {video_name}: Processing complete."))

        return hook

    @staticmethod
    def _format_bytes(value: float | int | None) -> str:
        if value is None:
            return "?"

        num = float(value)
        units = ["B", "KB", "MB", "GB", "TB"]
        for unit in units:
            if num < 1024 or unit == units[-1]:
                return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} {unit}"
            num /= 1024

        return f"{num:.1f} TB"

    @staticmethod
    def _format_eta(seconds: float | int) -> str:
        secs = max(0, int(seconds))
        minutes, sec = divmod(secs, 60)
        hours, minute = divmod(minutes, 60)
        if hours:
            return f"{hours:02d}:{minute:02d}:{sec:02d}"
        return f"{minute:02d}:{sec:02d}"


def main() -> None:
    root = tk.Tk()
    YouTubePlaylistDownloader(root)
    root.mainloop()


if __name__ == "__main__":
    main()
