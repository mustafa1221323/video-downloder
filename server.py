"""Local helper: runs on the user's own computer and does the downloading."""
import os
import sys
import threading
import uuid
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

# Lets yt-dlp find the deno binary installed next to this Python (needed for YouTube).
os.environ["PATH"] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")

import imageio_ffmpeg
from flask import Flask, abort, jsonify, request, send_from_directory
from yt_dlp import YoutubeDL

PORT = 5000
ROOT = Path(__file__).resolve().parent
SAVE_DIR = Path.home() / "Downloads"
LOCAL = {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}
jobs = {}
app = Flask(__name__, static_folder=None)


def allowed_origins():
    sites = set(LOCAL)
    config = ROOT / "allowed_sites.txt"
    if config.exists():
        for line in config.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                parts = urlsplit(line)
                sites.add(f"{parts.scheme}://{parts.netloc}".lower())
    return sites


@app.before_request
def guard():
    # Only this computer, and only approved pages, may control the downloader.
    if request.host not in {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}:
        abort(403)
    origin = request.headers.get("Origin")
    if origin and origin not in allowed_origins():
        print(f"Blocked {origin} - add it to allowed_sites.txt if this is your page.")
        abort(403)


@app.after_request
def cors(response):
    origin = request.headers.get("Origin")
    if origin in allowed_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Private-Network"] = "true"
        response.headers["Vary"] = "Origin"
    return response


def body_with_url():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    if not url.lower().startswith(("http://", "https://")):
        abort(400)
    return data, url


def base_options():
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "color": "no_color",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
    }


def clean_error(error):
    return str(error).replace("ERROR: ", "")[:300]


@app.get("/")
def index():
    return send_from_directory(ROOT, "index.html")


@app.get("/ping")
def ping():
    return jsonify(ok=True)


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


if __name__ == "__main__":
    address = f"http://127.0.0.1:{PORT}"
    print(f"Downloader is running at {address}\nKeep this window open. Files go to {SAVE_DIR}")
    threading.Timer(1, webbrowser.open, [address]).start()
    app.run(host="127.0.0.1", port=PORT)
