#!/bin/sh
# visual-mode installer · https://visual-mode.com
#
#   curl -fsSL https://visual-mode.com/install.sh | sh
#
# What it does, and nothing else:
#   1. installs ffmpeg, whisper-cpp and uv with Homebrew, if they are missing
#   2. downloads the speech model (about 1.6 GB, once) to ~/.local/share/whisper-models
#   3. puts visual-mode in ~/.local/share/visual-mode and links the command into ~/.local/bin
#   4. Claude Code: adds this repository as a plugin marketplace and installs the visual-mode plugin
#      (the /visual skill and a monitor that hands Claude each batch); without the claude command, the skill
#      goes to ~/.claude/skills instead
#   5. installs the skill for other coding agents (~/.agents/skills: Codex, Gemini CLI, opencode, …)
# Run it again to update. Set VISUAL_MODE_APP or VISUAL_MODE_BIN to use other folders, and
# VISUAL_MODE_NO_PLUGIN=1 to keep the skill in ~/.claude/skills instead of the Claude Code plugin.
set -eu

say() { printf '\033[1m==>\033[0m %s\n' "$*"; }
die() { printf 'visual-mode: %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "macOS only for now."
command -v brew >/dev/null 2>&1 || die "Homebrew is needed first: https://brew.sh"
command -v git >/dev/null 2>&1 || die "git is needed: run xcode-select --install first."

APP="${VISUAL_MODE_APP:-$HOME/.local/share/visual-mode}"
BIN="${VISUAL_MODE_BIN:-$HOME/.local/bin}"
MODEL="${VISUAL_MODE_WHISPER_MODEL:-$HOME/.local/share/whisper-models/ggml-large-v3-turbo.bin}"
REPO="https://github.com/simonharrer/visual-mode.git"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin"

say "Tools: ffmpeg, whisper-cpp, uv"
need() { command -v "$1" >/dev/null 2>&1 || brew install "$2"; }
need ffmpeg ffmpeg
need whisper-cli whisper-cpp
need uv uv
xcrun -f swiftc >/dev/null 2>&1 || say "Note: without the Xcode Command Line Tools (xcode-select --install) the widget shows up in its own recordings."

if [ -s "$MODEL" ]; then
  say "Speech model: already there"
else
  say "Speech model: downloading about 1.6 GB (once)"
  mkdir -p "$(dirname "$MODEL")"
  curl -fL -C - --progress-bar -o "$MODEL.part" "$MODEL_URL"
  mv "$MODEL.part" "$MODEL"
fi

# The tool was called makethisbigger until the end of November 2026: take over an install of that name.
OLD_APP="$HOME/.local/share/makethisbigger"
if [ -d "$OLD_APP/.git" ] && [ ! -e "$APP" ]; then
  say "visual-mode: taking over the makethisbigger install"
  "$BIN/makethisbigger" quit >/dev/null 2>&1 || true   # a running widget would lose its files
  mv "$OLD_APP" "$APP"
  git -C "$APP" remote set-url origin "$REPO"
fi
old=$(readlink "$BIN/makethisbigger" 2>/dev/null || true)
if [ -n "$old" ] && [ ! -e "$old" ]; then rm -f "$BIN/makethisbigger"; fi   # the old command, now leading nowhere

# A command that already points at another checkout (a developer's clone) is left alone.
current=$(readlink "$BIN/visual-mode" 2>/dev/null || true)
if [ -n "$current" ] && [ -e "$current" ] && [ "$current" != "$APP/visual-mode.py" ]; then
  say "visual-mode: keeping your existing command ($current)"
else
  if [ -d "$APP/.git" ]; then
    say "visual-mode: updating $APP"
    git -C "$APP" pull --ff-only --quiet
  else
    say "visual-mode: downloading to $APP"
    mkdir -p "$(dirname "$APP")"
    git clone --quiet --depth 1 "$REPO" "$APP"
  fi
  mkdir -p "$BIN"
  ln -sfn "$APP/visual-mode.py" "$BIN/visual-mode"
fi

if command -v claude >/dev/null 2>&1 && [ -z "${VISUAL_MODE_NO_PLUGIN:-}" ]; then
  say "Claude Code: the visual-mode plugin (the first run also fetches the Python packages)"
  "$BIN/visual-mode" skill install plugin || say "Note: the plugin could not be installed; the skill goes to ~/.claude/skills instead"
fi

say "Skill for your coding agents"
"$BIN/visual-mode" skill install

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) say "Add $BIN to your PATH, for example: echo 'export PATH=\"$BIN:\$PATH\"' >> ~/.zshrc" ;;
esac

cat <<EOF

visual-mode is installed.

  1. Open your coding agent in the project you want to improve and type: /visual
     (a Claude Code session that was already open needs /reload-plugins first)
  2. Press Record, talk and point, press Implement.

The first recording asks for Screen Recording and Microphone permission for the app your agent runs in
(System Settings, Privacy & Security). More: https://visual-mode.com
EOF
