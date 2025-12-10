Video Downloader
Overview
A password-protected Flask-based video downloader with rate limiting. Uses yt-dlp for downloading and FFmpeg for audio extraction. Downloads from any supported site with quality selection.

Features
Password protection (default: "bruh")
Downloads from any yt-dlp supported site (YouTube, Vimeo, Twitter, etc.)
Video preview with thumbnail and title before downloading
Video quality selection (4K, 2K, 1080p, 720p, 480p, 360p, 144p - based on availability)
Audio quality selection for MP3 (320kbps, 256kbps, 192kbps, 128kbps, 96kbps)
Auto-detection of available video qualities
Rate limiting (5 seconds between downloads per IP)
MP4 video and MP3 audio format support
Modern glassmorphism UI with gradient backgrounds and smooth animations
API Endpoints
GET / - Main downloader interface
GET /login - Login page
POST /login - Authenticate with password
POST /info - Fetch video metadata (title, thumbnail, available qualities)
POST /download - Download video with selected quality and format
Project Structure
.
├── main.py              # Flask application with all routes and logic
├── templates/
│   ├── login.html       # Password entry page
│   └── index.html       # Main downloader interface with preview
├── static/              # Static assets (if needed)
└── .gitignore           # Python gitignore

Configuration
Password: Edit PASSWORD variable in main.py
Rate Limit: Currently 5 seconds between requests per IP
Security Features
Required SESSION_SECRET environment variable (no insecure fallback)
Session-based authentication with login required decorator
Rate limiting to prevent abuse
Environment Variables
SESSION_SECRET: Required - Used for Flask session encryption (configured in Replit secrets)
Running
The app runs on port 5000 with python main.py

Recent Changes
December 2024: Initial implementation with password protection and rate limiting
December 2024: Removed domain whitelist - now accepts any URL
December 2024: Added video preview, quality selection, and format detection
December 2024: Added MP3 quality options (320kbps to 96kbps) and modern glassmorphism UI redesign
