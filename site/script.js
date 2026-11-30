// visual-mode's website: copy buttons, click counting, and a calm video for people who prefer less motion.
(() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // copy buttons on the install commands
  // tabs: one per coding agent (without the script all of them show, one below the other)
  for (const list of document.querySelectorAll('[role="tablist"]')) {
    const tabs = [...list.querySelectorAll('[role="tab"]')];
    const select = (tab, focus) => {
      for (const t of tabs) {
        const on = t === tab;
        t.setAttribute("aria-selected", on);
        t.tabIndex = on ? 0 : -1;
        document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
      }
      if (focus) tab.focus();
    };
    select(tabs.find((t) => t.getAttribute("aria-selected") === "true") || tabs[0], false);
    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => {
        select(tab, false);
        if (window.umami) umami.track("install-tab", { agent: tab.textContent.trim() });
      });
      tab.addEventListener("keydown", (e) => {
        const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
        if (step) select(tabs[(i + step + tabs.length) % tabs.length], true);
        else if (e.key === "Home") select(tabs[0], true);
        else if (e.key === "End") select(tabs[tabs.length - 1], true);
        else return;
        e.preventDefault();
      });
    });
  }

  for (const fig of document.querySelectorAll(".cmd")) {
    // in a tabbed block, the visible tab's commands
    const current = () => fig.querySelector(".panel:not([hidden]) code") || fig.querySelector("code");
    if (!current() || !navigator.clipboard) continue;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "copy";
    b.textContent = "Copy";
    b.dataset.umamiEvent = "install-copy";
    b.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(current().textContent);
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
