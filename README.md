# YouTube Playlist Downloader (MP4 / MP3)

Simple Python desktop app (Tkinter UI) to:
- Paste a YouTube playlist link
- Pick output format (MP4 or MP3)
- See all available videos in the playlist
- Download either one selected video or all videos

This project now supports **both**:
- Running locally from Python source (`python app.py`)
- Building a Windows app (`.exe`) and installable Windows setup (`.exe installer`)

It is also prepared for GitHub publishing with:
- `.gitignore`
- `LICENSE` (MIT)
- `.gitattributes`
- GitHub Actions Windows build workflow

## Why `.venv` is in `.gitignore`

`.venv` is machine-specific and should not be committed.
Each user creates their own local virtual environment after cloning.

## First-time setup for new users (Windows)

After cloning the repo:

1. Create virtual environment:

	py -3 -m venv .venv

2. Activate virtual environment:

	.\.venv\Scripts\Activate.ps1

3. Install dependencies:

	python -m pip install -r requirements.txt

4. Run app:

	python app.py

### One-command setup (optional)

You can run:

	.\setup_windows.ps1

This script creates `.venv` (if missing), activates it, and installs dependencies.

## Run Locally (Python)

1. Open PowerShell in this project folder.
2. Install dependency (important: use the same Python that runs the app):

	python -m pip install -r requirements.txt

3. Start app:

	python app.py

If `python` is not recognized, use your full Python path:

C:/Users/hmaru/AppData/Local/Programs/Python/Python314/python.exe app.py

If you still get `ModuleNotFoundError: No module named 'yt_dlp'`, it means package was installed in a different Python version.
Run this and try again:

	python -m pip install yt-dlp

## Build Windows App (.exe)

This creates a standalone app users can run without opening Python manually.

1. (Optional) Add a custom icon:

	assets\app.ico

2. Run the build script:

	.\build_windows.ps1 -Clean -AppVersion "1.0.0"

3. Output executable will be created at:

	dist\YouTube Playlist Downloader.exe

4. FFmpeg is automatically downloaded and bundled to:

	dist\ffmpeg\bin

So MP3 conversion and best MP4 merge work without needing global FFmpeg installation.

### Build options

- Skip FFmpeg bundle:

	.\build_windows.ps1 -Clean -SkipFfmpeg

- Change version metadata:

	.\build_windows.ps1 -AppVersion "1.2.0"

### Manual build (optional)

	python -m pip install -r requirements.txt
	python -m pip install -r requirements-build.txt
	python -m PyInstaller --noconfirm --clean --windowed --onefile --name "YouTube Playlist Downloader" app.py

## Create Windows Installer (optional)

Use Inno Setup so users can install from a Setup wizard.

1. Install **Inno Setup**.
2. Build the app executable first (section above).
3. Open:

	installer\YouTubePlaylistDownloader.iss

4. Click **Build** in Inno Setup.

Installer output:

	dist\YouTubePlaylistDownloader-Setup.exe

The installer includes:
- App executable
- Bundled FFmpeg binaries (`ffmpeg.exe`, `ffprobe.exe`)
- Optional icon (if `assets\app.ico` exists)

## Prerequisites

- Python 3.10+
- Internet connection
- Inno Setup (only if creating installer)

## FFmpeg behavior

- Local Python run:
	- Uses system FFmpeg if available on PATH
	- If not available, MP3 falls back to audio-only original format
- Built Windows app / installer:
	- Build script bundles FFmpeg automatically
	- App auto-detects bundled FFmpeg in `ffmpeg\bin`

### Optional: install FFmpeg globally on Windows

1. Download from https://www.gyan.dev/ffmpeg/builds/
2. Extract to a folder (example: `C:\ffmpeg`)
3. Add `C:\ffmpeg\bin` to system PATH
4. Open a new terminal and run:

	ffmpeg -version

### Why FFmpeg is needed

- MP3 mode: required (audio conversion uses FFmpeg)
- MP4 mode: optional
	- with FFmpeg: app can merge best video + best audio
	- without FFmpeg: app falls back to direct MP4 stream quality

Without FFmpeg, if you choose MP3, the app falls back to audio-only download in original format (usually `.m4a` or `.webm`).

## How to use the app

1. Paste YouTube playlist URL in Playlist URL field.
2. Choose MP4 or MP3 from dropdown.
3. Optionally choose output folder with Browse.
4. Click Submit to load videos.
5. Select one or multiple videos (Ctrl/Shift + click) and use Download Selected, or use Download All.
6. Watch progress in the Status panel.

Saved file name format is the same display style used in the list/status:

`Video Title [VideoID].ext`

## Notes

- Private/blocked videos may fail and be skipped.
- YouTube behavior can change over time.
- Use for personal/educational purposes and follow YouTube Terms.

## GitHub upload (ready checklist)

1. Initialize git repo (if not already):

	git init

2. Commit files:

	git add .
	git commit -m "Initial release: local app + Windows build + installer"

3. Create GitHub repo and push:

	git branch -M main
	git remote add origin https://github.com/<your-username>/<your-repo>.git
	git push -u origin main

4. Optional release assets to upload under GitHub Releases:
	- `dist\YouTube Playlist Downloader.exe`
	- `dist\YouTubePlaylistDownloader-Setup.exe`