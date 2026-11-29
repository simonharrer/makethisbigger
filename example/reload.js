// Reloads the page when a file changes, so a change made by your coding agent shows up at once.
(() => {
  if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) return;
  let last = null;
  const files = ["index.html", "styles.css"];
  setInterval(async () => {
    try {
      const texts = await Promise.all(files.map(f => fetch(f, { cache: "no-store" }).then(r => r.text())));
      const now = texts.join("\u0000");
      if (last !== null && now !== last) location.reload();
      last = now;
    } catch { /* server gone: keep the page as it is */ }
  }, 700);
})();
