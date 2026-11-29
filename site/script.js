// makethisbigger's website: copy buttons, click counting, and a calm video for people who prefer less motion.
(() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // copy buttons on the install commands
  for (const fig of document.querySelectorAll(".cmd")) {
    const code = fig.querySelector("code");
    if (!code || !navigator.clipboard) continue;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "copy";
    b.textContent = "Copy";
    b.dataset.umamiEvent = "install-copy";
    b.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        b.textContent = "Copied";
      } catch {
        b.textContent = "Select and copy";
      }
      setTimeout(() => (b.textContent = "Copy"), 1600);
    });
    fig.append(b);
  }

  // count the first play of the filmed session (the animated demo further down plays by itself)
  const real = document.getElementById("real");
  if (real) real.addEventListener("play", () => window.umami && umami.track("video-play", { video: "real-session" }), { once: true });

  // no moving video unless asked for
  const video = document.getElementById("demo");
  if (video && calm) {
    video.removeAttribute("autoplay");
    video.pause();
  }
})();
