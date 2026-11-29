// makethisbigger's website: copy buttons, a calm video for people who prefer less motion, and the
// visitor's own cursor wearing makethisbigger's red ring, tied to the word "this" by a dotted line.
(() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = matchMedia("(hover: hover) and (pointer: fine)").matches;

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

  // count the first play of the filmed session (the demo above plays by itself)
  const real = document.getElementById("real");
  if (real) real.addEventListener("play", () => window.umami && umami.track("video-play", { video: "real-session" }), { once: true });

  // no moving video unless asked for
  const video = document.getElementById("demo");
  if (video && calm) {
    video.removeAttribute("autoplay");
    video.pause();
  }

  if (!finePointer || calm) return;

  const word = document.getElementById("this");
  const ring = document.createElement("div");
  ring.className = "cursor-ring";
  ring.setAttribute("aria-hidden", "true");
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", "wire");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(NS, "path");
  const dot = document.createElementNS(NS, "circle");
  dot.setAttribute("r", "7");
  svg.append(path, dot);
  document.body.append(svg, ring);

  let mx = 0, my = 0, x = 0, y = 0, seen = false, scale = 1, target = 1;
  addEventListener("pointermove", e => {
    if (e.pointerType && e.pointerType !== "mouse") return;
    mx = e.clientX; my = e.clientY;
    if (!seen) { seen = true; x = mx; y = my; ring.style.opacity = 1; }
    target = e.target.closest && e.target.closest("a, button, video") ? 1.3 : 1;
  }, { passive: true });
  addEventListener("pointerdown", () => { scale = 0.8; }, { passive: true });
  document.addEventListener("mouseleave", () => { ring.style.opacity = 0; svg.style.opacity = 0; seen = false; });

  const R = 32;
  function frame() {
    if (seen) {
      x += (mx - x) * 0.3; y += (my - y) * 0.3;
      scale += (target - scale) * 0.2;
      ring.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
      const r = word.getBoundingClientRect();
      const visible = r.bottom > 0 && r.top < innerHeight;
      const ax = r.left + r.width * 0.33, ay = r.top + r.height * 0.14;
      const dx = x - ax, dy = y - ay, d = Math.hypot(dx, dy);
      if (visible && d > R * scale + 40) {
        // end the line on the ring's edge, bowing upward like a pointing gesture
        const k = (d - R * scale - 6) / d, ex = ax + dx * k, ey = ay + dy * k;
        const lift = Math.min(260, d * 0.35);
        path.setAttribute("d", `M ${ax} ${ay} Q ${(ax + ex) / 2} ${Math.min(ay, ey) - lift} ${ex} ${ey}`);
        dot.setAttribute("cx", ax); dot.setAttribute("cy", ay);
        svg.style.opacity = 1;
      } else {
        svg.style.opacity = 0;
      }
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();
