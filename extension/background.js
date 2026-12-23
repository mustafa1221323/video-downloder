// Talks to the app, because web pages are not allowed to.
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  const app = "http://127.0.0.1:5000";
  const request = message.id
    ? fetch(app + "/progress/" + encodeURIComponent(message.id))
    : fetch(app + "/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: message.url, format: message.format })
      });
  request.then(r => { if (!r.ok) throw new Error(); return r.json(); })
    .then(reply)
    .catch(() => reply({ state: "error", error: "Open the Video Downloader app, then try again." }));
  return true;
});
