# Video Downloader

A web page (hosted on GitHub Pages) plus a small helper that runs on your own computer.
Videos are downloaded by your computer and saved to your Downloads folder. No password, no hosting costs.

## Put the page on GitHub Pages
1. Create a repository and upload all these files to its top level (including `.nojekyll`).
2. Open **Settings → Pages**, choose **Deploy from a branch**, then `main` and `/ (root)`.
3. Put your address, such as `https://yourname.github.io`, in `allowed_sites.txt` and commit.

## Use it (each user, on Windows, macOS or Linux)
1. Install [Python](https://www.python.org/downloads/) 3.11 or newer (on Windows, tick "Add Python to PATH").
2. On the repository page, choose **Code → Download ZIP** and unzip it.
3. Windows: double-click `start.bat`. macOS/Linux: run `sh start.sh` in a terminal.
4. Keep that window open and use your GitHub Pages site, or `http://127.0.0.1:5000`.

If the browser asks to let the site access apps or devices on your computer or network, choose **Allow**.
Safari may block the Pages site from reaching the helper; use `http://127.0.0.1:5000` instead.
Phones are not supported.

Download only videos you have the right to save.
