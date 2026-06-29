import os
import re
import shutil
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from yt_dlp import YoutubeDL


class YouTubePlaylistDownloader:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("YouTube Playlist Downloader (MP4 / MP3)")
        self.root.geometry("960x660")

        self.playlist_url_var = tk.StringVar()
        self.format_var = tk.StringVar(value="MP4")
        self.output_dir_var = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Downloads"))

        self.video_entries = []
        self.video_map = {}

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Playlist URL:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=6)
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

        status_frame = ttk.LabelFrame(self.root, text="Status", padding=12)
        status_frame.pack(fill=tk.BOTH, expand=False, padx=12, pady=(0, 12))

        self.status_text = ScrolledText(status_frame, height=10, wrap=tk.WORD)
        self.status_text.pack(fill=tk.BOTH, expand=True)
        self.status_text.configure(state=tk.DISABLED)

    def choose_output_folder(self) -> None:
        folder = filedialog.askdirectory(initialdir=self.output_dir_var.get() or os.path.expanduser("~"))
        if folder:
            self.output_dir_var.set(folder)
            self.log(f"Output directory set to: {folder}")

    def log(self, message: str) -> None:
        self.status_text.configure(state=tk.NORMAL)
        self.status_text.insert(tk.END, message + "\n")
        self.status_text.see(tk.END)
        self.status_text.configure(state=tk.DISABLED)

    def submit_playlist(self) -> None:
        raw_input = self.playlist_url_var.get().strip()
        url = self._extract_first_url(raw_input)
        if not url:
            messagebox.showwarning("Missing URL", "Please enter a YouTube playlist URL.")
            return

        if not re.search(r"(youtube\.com|youtu\.be)", url, re.IGNORECASE):
            messagebox.showwarning("Invalid URL", "Please provide a valid YouTube URL.")
            return

        # Ensure this is a playlist URL (contains list=)
        if "list=" not in url:
            messagebox.showwarning("Invalid Playlist URL", "Please provide a YouTube playlist URL containing 'list='.")
            return

        # Normalize textbox value with cleaned URL for visibility.
        self.playlist_url_var.set(url)

        os.makedirs(self.output_dir_var.get(), exist_ok=True)
        self.set_buttons_state(fetching=True)
        self.log("Fetching playlist videos...")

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
                "extract_flat": "in_playlist",
                "skip_download": True,
            }

            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            entries = info.get("entries") or []
            videos = []
            for item in entries:
                if not item:
                    continue
                video_id = item.get("id")
                title = item.get("title") or f"Untitled ({video_id})"
                if video_id:
                    display_name = f"{title} [{video_id}]"
                    videos.append(
                        {
                            "id": video_id,
                            "title": title,
                            "display_name": display_name,
                            "url": f"https://www.youtube.com/watch?v={video_id}",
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
        self.video_entries = []
        self.video_map = {}
        self.video_listbox.delete(0, tk.END)
        self.download_selected_btn.configure(state=tk.DISABLED)
        self.download_all_btn.configure(state=tk.DISABLED)
        self.log("Cleared video list.")

    def download_selected(self) -> None:
        selection = self.video_listbox.curselection()
        if not selection:
            messagebox.showinfo("No Selection", "Please select one or more videos from the list.")
            return

        videos = [self.video_map.get(index) for index in selection]
        videos = [video for video in videos if video]
        if not videos:
            return

        self.log(f"Starting download for {len(videos)} selected video(s)...")
        self.set_buttons_state(fetching=True)
        threading.Thread(target=self._download_worker, args=(videos,), daemon=True).start()

    def download_all(self) -> None:
        if not self.video_entries:
            messagebox.showinfo("No Videos", "No videos available to download.")
            return

        self.log("Starting download of all videos...")
        self.set_buttons_state(fetching=True)
        threading.Thread(target=self._download_worker, args=(self.video_entries,), daemon=True).start()

    def _download_worker(self, videos: list[dict]) -> None:
        output_dir = self.output_dir_var.get().strip()
        selected_format = self.format_var.get().upper().strip()
        ffmpeg_location = self._resolve_ffmpeg_location()
        ffmpeg_available = ffmpeg_location is not None

        try:
            os.makedirs(output_dir, exist_ok=True)
            total = len(videos)

            if selected_format == "MP3" and not ffmpeg_available:
                self.root.after(
                    0,
                    lambda: self.log(
                        "FFmpeg not found. Falling back to audio-only download in original format (usually .m4a/.webm)."
                    ),
                )

            for idx, video in enumerate(videos, start=1):
                self.root.after(
                    0,
                    lambda i=idx, t=total, n=video["display_name"]: self.log(f"[{i}/{t}] Downloading: {n}"),
                )
                ydl_opts = self._ydl_download_options(
                    output_dir,
                    selected_format,
                    ffmpeg_available,
                    ffmpeg_location,
                )
                with YoutubeDL(ydl_opts) as ydl:
                    ydl.download([video["url"]])

                self.root.after(0, lambda n=video["display_name"]: self.log(f"Completed: {n}"))

            self.root.after(0, lambda: self.log("All requested downloads completed."))
        except Exception as ex:  # noqa: BLE001
            self.root.after(0, lambda err=str(ex): self.log(f"Download error: {err}"))
            self.root.after(0, lambda err=str(ex): messagebox.showerror("Download Error", err))
        finally:
            self.root.after(0, lambda: self.set_buttons_state(fetching=False))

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
            ffmpeg_bin = os.path.join(root, "ffmpeg", "bin")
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
    ) -> dict:

        base_opts = {
            "outtmpl": os.path.join(output_dir, "%(title)s [%(id)s].%(ext)s"),
            "restrictfilenames": False,
            "noplaylist": True,
            "ignoreerrors": True,
            "quiet": True,
            "no_warnings": True,
        }

        if ffmpeg_location:
            base_opts["ffmpeg_location"] = ffmpeg_location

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


def main() -> None:
    root = tk.Tk()
    YouTubePlaylistDownloader(root)
    root.mainloop()


if __name__ == "__main__":
    main()
