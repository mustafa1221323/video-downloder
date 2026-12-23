"""Desktop app: its own window, downloading on this computer."""
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
import webbrowser
from pathlib import Path

# Bundled files are unpacked to _MEIPASS when running as an .exe.
BUNDLE = getattr(sys, "_MEIPASS", None)

import imageio_ffmpeg
from flask import Flask, abort, jsonify, request, send_from_directory
from yt_dlp import YoutubeDL

PORT = 5000
ROOT = Path(BUNDLE or Path(__file__).resolve().parent)
SAVE_DIR = Path.home() / "Downloads"
STATE_FILE = Path(os.environ.get("APPDATA") or Path.home()) / "VideoDownloader.json"
DEFAULT_SITES = [
    {"name": "YouTube", "url": "https://www.youtube.com/results?search_query={}"},
    {"name": "TikTok", "url": "https://www.tiktok.com/search?q={}"},
    {"name": "Spotify", "url": "https://open.spotify.com/search/{}"},
    {"name": "SoundCloud", "url": "https://soundcloud.com/search?q={}"},
    {"name": "Instagram", "url": "https://www.instagram.com/explore/search/keyword/?q={}"},
    {"name": "Google", "url": "https://www.google.com/search?q={}"},
]
jobs = {}
app = Flask(__name__, static_folder=None)


@app.before_request
def guard():
    # Only this app's own window may control the downloader.
    if request.host != f"127.0.0.1:{PORT}":
        abort(403)
    origin = request.headers.get("Origin")
    if origin in (None, f"http://127.0.0.1:{PORT}"):
        return
    # The browser extension may only start downloads and read their progress.
    from_extension = origin.startswith(("chrome-extension://", "moz-extension://"))
    if not (from_extension and (request.path == "/download" or request.path.startswith("/progress/"))):
        abort(403)


def body_with_url():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    if not url.lower().startswith(("http://", "https://")):
        abort(400)
    return data, url


def base_options():
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "color": "no_color",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
    }
    # The .exe carries QuickJS, a small JavaScript engine that YouTube support needs.
    if BUNDLE:
        options["js_runtimes"] = {"quickjs": {"path": os.path.join(BUNDLE, "qjs.exe")}}
    return options


def clean_error(error):
    return str(error).replace("ERROR: ", "")[:300]


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(**changes):
    try:
        STATE_FILE.write_text(json.dumps({**load_state(), **changes}), encoding="utf-8")
    except OSError:
        pass


def create_shortcut():
    script = (
        "$p = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Video Downloader.lnk';"
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($p);"
        "$s.TargetPath = $env:APP_EXE; $s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        env={**os.environ, "APP_EXE": sys.executable},
        stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


@app.get("/state")
def state():
    saved = load_state()
    can_ask = sys.platform == "win32" and bool(BUNDLE) and not saved.get("asked")
    sites = saved.get("sites", DEFAULT_SITES)
    return jsonify(ask_shortcut=can_ask, ask_extension=not saved.get("asked_extension"), sites=sites)


@app.post("/shortcut")
def shortcut():
    if (request.get_json(silent=True) or {}).get("create") is True:
        try:
            create_shortcut()
        except (OSError, subprocess.SubprocessError):
            return jsonify(error="Could not create the shortcut."), 500
    save_state(asked=True)
    return jsonify(ok=True)


def is_web_link(url):
    return url.lower().startswith(("http://", "https://"))


@app.post("/sites")
def save_sites():
    sites = (request.get_json(silent=True) or {}).get("sites")
    if not isinstance(sites, list):
        abort(400)
    cleaned = []
    for site in sites:
        name = str(site.get("name", "")).strip()
        url = str(site.get("url", "")).strip()
        if not name or not is_web_link(url):
            abort(400)
        cleaned.append({"name": name, "url": url})
    save_state(sites=cleaned)
    return jsonify(ok=True)


@app.post("/open")
def open_site():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", ""))
    if not is_web_link(url):
        abort(400)
    webbrowser.open(url)
    return jsonify(ok=True)


@app.post("/extension")
def extension():
    browser = (request.get_json(silent=True) or {}).get("browser")
    save_state(asked_extension=True)
    if browser not in ("chrome", "firefox"):
        return jsonify(ok=True)
    # Copy it somewhere permanent: the .exe's unpacked files vanish on exit.
    folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "VideoDownloader" / "extension"
    try:
        shutil.copytree(ROOT / "extension", folder, dirs_exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
    except OSError:
        return jsonify(error="Could not copy the extension."), 500
    return jsonify(folder=str(folder))


@app.get("/")
def index():
    return send_from_directory(ROOT, "app.html")


@app.post("/info")
def info():
    _, url = body_with_url()
    try:
        with YoutubeDL(base_options()) as ydl:
            data = ydl.extract_info(url, download=False)
    except Exception as e:
        return jsonify(error=clean_error(e)), 500

    heights = sorted({f["height"] for f in data.get("formats", []) if f.get("height")}, reverse=True)
    names = {2160: "4K (2160p)", 1440: "2K (1440p)"}
    qualities = [{"height": h, "label": names.get(h, f"{h}p")} for h in heights]

    duration = int(data.get("duration") or 0)
    hours, rest = divmod(duration, 3600)
    mins, secs = divmod(rest, 60)
    text = f"{hours}:{mins:02d}:{secs:02d}" if hours else f"{mins}:{secs:02d}"

    return jsonify(
        title=data.get("title", "Unknown Title"),
        thumbnail=data.get("thumbnail", ""),
        duration=text if duration else "",
        qualities=qualities or [{"height": 0, "label": "Best Available"}],
    )


def run_job(job, url, options):
    def on_progress(d):
        job.update(
            done=d.get("downloaded_bytes") or 0,
            total=d.get("total_bytes") or d.get("total_bytes_estimate") or 0,
            speed=d.get("speed") or 0,
            state="downloading" if d["status"] == "downloading" else "processing",
        )

    options["progress_hooks"] = [on_progress]
    try:
        with YoutubeDL(options) as ydl:
            ydl.extract_info(url, download=True)
        job["state"] = "finished"
    except Exception as e:
        job.update(state="error", error=clean_error(e))


@app.post("/download")
def download():
    data, url = body_with_url()
    try:
        height = int(data.get("quality", 0))
        bitrate = int(data.get("audio_quality", 192))
    except (TypeError, ValueError):
        abort(400)

    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    options = base_options()
    if data.get("format") == "mp3":
        options.update(
            format="bestaudio/best",
            outtmpl=str(SAVE_DIR / f"%(title).150B [%(id)s] {bitrate}k.%(ext)s"),
            postprocessors=[{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(bitrate),
            }],
        )
    else:
        limit = f"[height<={height}]" if height > 0 else ""
        options.update(
            format=f"bestvideo{limit}+bestaudio/best{limit}/best",
            format_sort=["res", "vcodec:h264", "acodec:aac"],
            merge_output_format="mp4",
            outtmpl=str(SAVE_DIR / "%(title).150B [%(id)s] %(height&{}p|)s.%(ext)s"),
        )

    job_id = uuid.uuid4().hex
    jobs[job_id] = {"state": "starting", "folder": str(SAVE_DIR)}
    threading.Thread(target=run_job, args=(jobs[job_id], url, options), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/progress/<job_id>")
def progress(job_id):
    return jsonify(jobs.get(job_id) or abort(404))


def has_webview2():
    """The app window needs Microsoft's WebView2, which some older PCs lack."""
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    places = [
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\" + key),
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\" + key),
        (winreg.HKEY_CURRENT_USER, "SOFTWARE\\" + key),
    ]
    for hive, path in places:
        try:
            with winreg.OpenKey(hive, path) as handle:
                if winreg.QueryValueEx(handle, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False


if __name__ == "__main__":
    if sys.platform == "win32" and not has_webview2():
        import ctypes
        message = "This PC needs Microsoft WebView2 to run the app. Download it now?\n\nInstall it, then open the app again."
        if ctypes.windll.user32.MessageBoxW(None, message, "Video Downloader", 0x24) == 6:
            webbrowser.open("https://go.microsoft.com/fwlink/p/?LinkId=2124703")
        sys.exit()

    import webview

    # A windowed .exe has no console to write to.
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull, "w")
    threading.Thread(target=app.run, kwargs={"host": "127.0.0.1", "port": PORT}, daemon=True).start()
    webview.create_window("Video Downloader", f"http://127.0.0.1:{PORT}", width=700, height=850)
    webview.start()
