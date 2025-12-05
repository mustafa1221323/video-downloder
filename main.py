from flask import Flask, request, send_file, render_template, jsonify, send_from_directory
from yt_dlp import YoutubeDL
import tempfile
import os
import uuid
import re
from time import time

app = Flask(__name__)

last_request = {}

def get_friendly_error(error_msg):
    error_str = str(error_msg).lower()
    
    if "is not a valid url" in error_str or "invalid url" in error_str:
        return "Invalid link. Please enter a valid video URL."
    elif "unsupported url" in error_str:
        return "This website is not supported."
    elif "video unavailable" in error_str or "not available" in error_str:
        return "Video not found or unavailable."
    elif "private video" in error_str:
        return "This video is private."
    elif "age" in error_str and "restrict" in error_str:
        return "This video is age-restricted."
    elif "removed" in error_str or "deleted" in error_str:
        return "This video has been removed."
    elif "copyright" in error_str:
        return "This video is blocked due to copyright."
    elif "geo" in error_str or "country" in error_str:
        return "This video is not available in your region."
    elif "no video" in error_str or "unable to extract" in error_str:
        return "Could not find a video at this link."
    elif "network" in error_str or "connection" in error_str:
        return "Connection error. Please try again."
    else:
        return "Could not load video. Please check the link and try again."

def rate_limit(ip):
    global last_request
    now = time()
    if ip in last_request and now - last_request[ip] < 5:
        return False
    last_request[ip] = now
    return True


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/info", methods=["POST"])
def get_info():
    url = request.form.get("url")
    
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
    }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            title = info.get("title", "Unknown Title")
            thumbnail = info.get("thumbnail", "")
            duration = info.get("duration", 0)
            
            formats = info.get("formats", [])
            
            quality_options = []
            seen_heights = set()
            
            for f in formats:
                height = f.get("height")
                if height and height not in seen_heights:
                    seen_heights.add(height)
                    label = f"{height}p"
                    if height >= 2160:
                        label = "4K (2160p)"
                    elif height >= 1440:
                        label = "2K (1440p)"
                    quality_options.append({
                        "height": height,
                        "label": label
                    })
            
            quality_options.sort(key=lambda x: x["height"], reverse=True)
            
            if not quality_options:
                quality_options = [{"height": 0, "label": "Best Available"}]
            
            duration_str = ""
            if duration:
                mins, secs = divmod(int(duration), 60)
                hours, mins = divmod(mins, 60)
                if hours:
                    duration_str = f"{hours}:{mins:02d}:{secs:02d}"
                else:
                    duration_str = f"{mins}:{secs:02d}"
            
            return jsonify({
                "title": title,
                "thumbnail": thumbnail,
                "duration": duration_str,
                "qualities": quality_options
            })

    except Exception as e:
        return jsonify({"error": get_friendly_error(e)}), 500


@app.route("/download", methods=["POST"])
def download():
    ip = request.remote_addr
    
    if not rate_limit(ip):
        return jsonify({"error": "Slow down (5 seconds between downloads)."}), 429

    url = request.form.get("url")
    fmt = request.form.get("format")
    quality = request.form.get("quality", "0")
    audio_quality = request.form.get("audio_quality", "192")

    if not url:
        return jsonify({"error": "No URL provided"}), 400

    temp_folder = tempfile.mkdtemp()
    output_base = os.path.join(temp_folder, str(uuid.uuid4()))

    try:
        quality_height = int(quality)
    except ValueError:
        quality_height = 0

    if fmt == "mp3":
        ydl_opts = {
            "outtmpl": output_base + ".%(ext)s",
            "format": "bestaudio/best",
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": audio_quality,
            }],
            "quiet": True,
        }
    else:
        if quality_height > 0:
            format_str = f"bestvideo[height<={quality_height}]+bestaudio/best[height<={quality_height}]/best"
        else:
            format_str = "bestvideo+bestaudio/best"
        
        ydl_opts = {
            "outtmpl": output_base + ".%(ext)s",
            "format": format_str,
            "merge_output_format": "mp4",
            "quiet": True,
        }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(url, download=True)

        for filename in os.listdir(temp_folder):
            return send_file(
                os.path.join(temp_folder, filename),
                as_attachment=True,
                download_name=filename
            )

        return jsonify({"error": "No output file created"}), 500

    except Exception as e:
        return jsonify({"error": get_friendly_error(e)}), 500


@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
