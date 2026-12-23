// Shows a Download button once a video starts playing.
let box;

function createBox() {
  box = document.createElement("div");
  box.style.cssText = "position:fixed;right:20px;bottom:90px;z-index:2147483647;display:flex;gap:6px;align-items:center;font:14px sans-serif";
  const make = (tag, text) => {
    const node = document.createElement(tag);
    node.textContent = text;
    node.style.cssText = "padding:10px 14px;border:0;border-radius:20px;background:#667eea;color:#fff;cursor:pointer;max-width:320px";
    box.append(node);
    return node;
  };
  const main = make("button", "⬇ Download");
  const video = make("button", "Video (MP4)");
  const audio = make("button", "Audio (MP3)");
  const status = make("span", "");
  const close = make("button", "✕");
  video.hidden = audio.hidden = status.hidden = true;
  const show = (node, visible) => { node.hidden = !visible; node.style.display = visible ? "" : "none"; };
  [video, audio, status].forEach(node => show(node, false));

  main.onclick = () => { const open = video.hidden; show(video, open); show(audio, open); };
  close.onclick = () => box.remove();

  const start = async format => {
    [main, video, audio].forEach(node => show(node, false));
    show(status, true);
    status.textContent = "Starting...";
    let job = await chrome.runtime.sendMessage({ url: location.href, format });
    const id = job.id;
    while (id && job.state !== "finished" && job.state !== "error") {
      await new Promise(resolve => setTimeout(resolve, 1000));
      job = await chrome.runtime.sendMessage({ id });
      if (job.total) status.textContent = "Downloading " + Math.min(100, Math.round(job.done / job.total * 100)) + "%";
    }
    status.textContent = job.state === "finished" ? "Saved to Downloads" : job.error || "Download failed";
    show(main, true);
  };
  video.onclick = () => start("mp4");
  audio.onclick = () => start("mp3");
}

function showButton() {
  if (!box) createBox();
  if (!box.isConnected) document.documentElement.append(box);
}

document.addEventListener("play", e => { if (e.target.tagName === "VIDEO") showButton(); }, true);
document.addEventListener("click", e => { if (e.target.tagName === "VIDEO") showButton(); }, true);
