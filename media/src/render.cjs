// Renders the key visual (PNG) and the demo video (MP4) from the HTML sources in this folder.
//
//   node render.cjs still <page.html> <out.png> [t=<seconds>] [scale=2]
//   node render.cjs video <page.html> <out.mp4> [fps=30] [from=0] [to=<end>]
//   node render.cjs frames <page.html> <out-prefix> <t1,t2,...>     (preview frames, half size JPEG)
//
// Needs playwright-core (set PLAYWRIGHT_CORE to its folder if it is not resolvable) and ffmpeg.
// CHROME_CHANNEL=chrome renders with the installed Google Chrome when Playwright's own browser is missing.
const path = require("path");
const { spawn } = require("child_process");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const [mode, pageFile, out, ...rest] = process.argv.slice(2);
const opt = Object.fromEntries(rest.filter(a => a.includes("=")).map(a => a.split("=")));
const url = "file://" + path.resolve(__dirname, pageFile);

async function open(scale, query) {
  const browser = await chromium.launch(process.env.CHROME_CHANNEL ? { channel: process.env.CHROME_CHANNEL } : {});
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale });
  page.on("pageerror", e => console.error("page error:", e.message));
  await page.goto(url + query);
  await page.waitForFunction("window.READY === true");
  return { browser, page };
}

(async () => {
  if (mode === "still") {
    const { browser, page } = await open(+(opt.scale || 2), opt.t ? `?t=${opt.t}` : "?render");
    await page.screenshot({ path: out, type: "png" });
    await browser.close();
  } else if (mode === "frames") {
    const { browser, page } = await open(0.5, "?render");
    for (const t of rest[0].split(",")) {
      await page.evaluate(s => window.seek(s), +t);
      await page.screenshot({ path: `${out}-${String(t).padStart(5, "0")}.jpg`, type: "jpeg", quality: 82 });
    }
    await browser.close();
  } else if (mode === "video") {
    const fps = +(opt.fps || 30);
    const { browser, page } = await open(1, "?render");
    const from = +(opt.from || 0), to = +(opt.to || await page.evaluate("window.DURATION"));
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(fps), "-c:v", "png", "-i", "-",
      "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out],
      { stdio: ["pipe", "inherit", "inherit"] });
    const total = Math.round((to - from) * fps);
    for (let i = 0; i < total; i++) {
      await page.evaluate(s => window.seek(s), from + i / fps);
      const png = await page.screenshot({ type: "png" });
      if (!ff.stdin.write(png)) await new Promise(r => ff.stdin.once("drain", r));
      if (i % 150 === 0) console.log(`frame ${i}/${total}`);
    }
    ff.stdin.end();
    await new Promise(r => ff.on("close", r));
    await browser.close();
    console.log("wrote", out);
  } else {
    console.error("usage: node render.cjs still|video|frames <page.html> <out> [options]");
    process.exit(1);
  }
})().catch(e => { console.error(e); process.exit(1); });
