// Renders the link-preview images from social.html:  node social.cjs <outdir>
// Needs playwright-core (PLAYWRIGHT_CORE) and, without Playwright's own browser, CHROME_CHANNEL=chrome.
const path = require("path");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const sizes = { og: [1200, 630], github: [1280, 640], square: [1080, 1080] };
(async () => {
  const out = process.argv[2] || ".";
  const b = await chromium.launch(process.env.CHROME_CHANNEL ? { channel: process.env.CHROME_CHANNEL } : {});
  for (const [name, [w, h]] of Object.entries(sizes)) {
    const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await p.goto("file://" + path.resolve(__dirname, "social.html") + "?size=" + name);
    await p.waitForFunction("window.READY === true");
    await p.screenshot({ path: path.join(out, name + ".png") });
    await p.close();
  }
  await b.close();
})();
