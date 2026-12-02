#!/usr/bin/env python3
"""Builds the website's changelog page (changelog/index.html) from CHANGELOG.md at the repository root.

    python3 site/build-changelog.py [out-folder]     (default: site/)

site/publish.sh runs it when the website is published, so CHANGELOG.md is the only place to edit. It reads the
small part of Markdown the changelog uses: "## <version> (<date>)" headings, "- " items (continued on indented
lines), paragraphs, `code`, **bold** and [links](url).
"""

import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHANGELOG = HERE.parent / "CHANGELOG.md"


def inline(text: str) -> str:
    out, last = [], 0
    for m in re.finditer(r"`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)\s]+)\)", text):
        out.append(html.escape(text[last:m.start()], quote=False))
        if m.group(1) is not None:
            out.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
        elif m.group(2) is not None:
            out.append(f"<b>{html.escape(m.group(2), quote=False)}</b>")
        else:
            out.append(f'<a href="{html.escape(m.group(4))}">{html.escape(m.group(3), quote=False)}</a>')
        last = m.end()
    out.append(html.escape(text[last:], quote=False))
    return "".join(out)


def parse(markdown: str) -> tuple[list[str], list[dict]]:
    """(the intro's paragraphs, [{"version", "date", "items"}]), newest first as in the file."""
    intro, versions, para = [], [], []
    for line in markdown.splitlines() + [""]:
        if line.startswith("# "):
            continue
        m = re.match(r"## (\S+)(?: \(([^)]*)\))?\s*$", line)
        if m:
            versions.append({"version": m.group(1), "date": m.group(2) or "", "items": []})
        elif line.startswith("- ") and versions:
            versions[-1]["items"].append(line[2:].strip())
        elif line.startswith("  ") and versions and versions[-1]["items"]:
            versions[-1]["items"][-1] += " " + line.strip()
        elif line.strip() and not versions:
            para.append(line.strip())
        elif not line.strip() and para:
            intro.append(" ".join(para))
            para = []
    return intro, versions


def page(intro: list[str], versions: list[dict]) -> str:
    entries = []
    for v in versions:
        anchor = "v" + v["version"].replace(".", "-")
        date = f' <time datetime="{html.escape(v["date"])}">{html.escape(v["date"])}</time>' if v["date"] else ""
        items = "".join(f"<li>{inline(i)}</li>" for i in v["items"])
        entries.append(f'  <section class="release" id="{anchor}">\n'
                       f'    <h2><a href="#{anchor}">{html.escape(v["version"])}</a>{date}</h2>\n'
                       f"    <ul>{items}</ul>\n  </section>")
    latest = versions[0]["version"] if versions else ""
    intro_html = "\n".join(f"  <p>{inline(p)}</p>" for p in intro)
    body = "\n".join(entries)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>/visual changelog</title>
<meta name="description" content="What changed in each version of /visual, visual mode for coding agents. Latest: {latest}.">
<meta name="robots" content="index, follow">
<meta name="author" content="Simon Harrer">
<link rel="canonical" href="https://visual-mode.com/changelog/">
<link rel="icon" href="../favicon.ico" sizes="48x48">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<meta name="theme-color" content="#0c0b0b">
<meta property="og:type" content="article">
<meta property="og:site_name" content="visual-mode.com">
<meta property="og:title" content="/visual changelog">
<meta property="og:description" content="What changed in each version of /visual. Latest: {latest}.">
<meta property="og:url" content="https://visual-mode.com/changelog/">
<meta property="og:image" content="https://visual-mode.com/assets/social-card.jpg">
<link rel="preload" href="../assets/fonts/inter.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="../styles.css">
<style>
  .changelog {{ padding-block: clamp(28px, 6vw, 72px); }}
  .changelog h1 {{ font-family: var(--serif); font-style: italic; font-weight: 400; font-size: clamp(40px, 6vw, 72px); line-height: 1.05; margin-bottom: 20px; }}
  .changelog > p {{ color: var(--soft); max-width: 72ch; line-height: 1.6; }}
  .release {{ margin-top: 40px; padding-top: 24px; border-top: 1px solid var(--line); }}
  .release h2 {{ font-size: clamp(22px, 2.4vw, 28px); margin: 0 0 12px; display: flex; gap: 14px; align-items: baseline; }}
  .release h2 a {{ color: var(--ink); text-decoration: none; }}
  .release time {{ color: var(--muted); font-size: 15px; font-weight: 400; }}
  .release ul {{ padding-left: 20px; }}
  .release li {{ color: var(--soft); max-width: 72ch; line-height: 1.6; }}
  .release li + li {{ margin-top: 6px; }}
  .changelog a {{ color: var(--ink); }}
</style>
<script defer src="https://cloud.umami.is/script.js" data-website-id="f9e2ac70-46d7-4293-8c31-76a94aecc902" data-domains="visual-mode.com,www.visual-mode.com"></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

<header class="top wrap">
  <a class="mark" href="../" aria-label="/visual, home"><img src="../favicon.svg" alt="" width="38" height="38"><span>/visual</span></a>
  <nav aria-label="Main">
    <a href="../#how">How it works</a>
    <a href="../#faq">Questions</a>
    <a class="pill" href="https://github.com/simonharrer/visual-mode" data-umami-event="github" data-umami-event-placement="nav">GitHub</a>
    <a class="pill primary" href="../#install" data-umami-event="install-cta">Install</a>
  </nav>
</header>

<main id="main" class="changelog wrap">
  <p class="eyebrow">Changelog</p>
  <h1>What's new in /visual</h1>
{intro_html}
{body}
</main>

<footer class="foot wrap">
  <a class="mark small" href="../" aria-label="/visual, home"><img src="../favicon.svg" alt="" width="28" height="28"><span>/visual</span></a>
  <p>An independent open-source project under the MIT licence. Claude and Claude Code are trademarks of Anthropic. This page sets no cookies. Visits are counted with <a href="https://umami.is">Umami</a>, without cookies and without profiles of single visitors.</p>
  <p><a href="https://simonharrer.com/legal.html">Imprint</a> · <a href="https://github.com/simonharrer/visual-mode/blob/main/CHANGELOG.md">CHANGELOG.md</a></p>
</footer>
</body>
</html>
"""


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    intro, versions = parse(CHANGELOG.read_text(encoding="utf-8"))
    if not versions:
        sys.exit(f"{CHANGELOG}: no versions (## <version> (<date>))")
    target = out / "changelog" / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page(intro, versions), encoding="utf-8")
    print(f"{target}: {len(versions)} versions, latest {versions[0]['version']}")


if __name__ == "__main__":
    main()
