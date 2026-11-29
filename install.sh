#!/bin/sh
# makethisbigger installer · https://makethisbigger.com
#
#   curl -fsSL https://makethisbigger.com/install.sh | sh
#
# What it does, and nothing else:
#   1. installs ffmpeg, whisper-cpp and uv with Homebrew, if they are missing
#   2. downloads the speech model (about 1.6 GB, once) to ~/.local/share/whisper-models
#   3. puts makethisbigger in ~/.local/share/makethisbigger and links the command into ~/.local/bin
#   4. installs the skill for your coding agent (Claude Code, and ~/.agents/skills for Codex, Gemini CLI, …)
# Run it again to update. Set MAKETHISBIGGER_APP or MAKETHISBIGGER_BIN to use other folders.
set -eu

say() { printf '\033[1m==>\033[0m %s\n' "$*"; }
die() { printf 'makethisbigger: %s\n' "$*" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "macOS only for now."
command -v brew >/dev/null 2>&1 || die "Homebrew is needed first: https://brew.sh"
command -v git >/dev/null 2>&1 || die "git is needed: run xcode-select --install first."

APP="${MAKETHISBIGGER_APP:-$HOME/.local/share/makethisbigger}"
BIN="${MAKETHISBIGGER_BIN:-$HOME/.local/bin}"
MODEL="${MAKETHISBIGGER_WHISPER_MODEL:-$HOME/.local/share/whisper-models/ggml-large-v3-turbo.bin}"
REPO="https://github.com/simonharrer/makethisbigger.git"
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

# A command that already points at another checkout (a developer's clone) is left alone.
current=$(readlink "$BIN/makethisbigger" 2>/dev/null || true)
if [ -n "$current" ] && [ -e "$current" ] && [ "$current" != "$APP/makethisbigger.py" ]; then
  say "makethisbigger: keeping your existing command ($current)"
else
  if [ -d "$APP/.git" ]; then
    say "makethisbigger: updating $APP"
    git -C "$APP" pull --ff-only --quiet
  else
    say "makethisbigger: downloading to $APP"
    mkdir -p "$(dirname "$APP")"
    git clone --quiet --depth 1 "$REPO" "$APP"
  fi
  mkdir -p "$BIN"
  ln -sfn "$APP/makethisbigger.py" "$BIN/makethisbigger"
fi

say "Skill for your coding agent (the first run also fetches the Python packages)"
"$BIN/makethisbigger" skill install

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) say "Add $BIN to your PATH, for example: echo 'export PATH=\"$BIN:\$PATH\"' >> ~/.zshrc" ;;
esac

cat <<EOF

makethisbigger is installed.

  1. Open your coding agent in the project you want to improve and say: start makethisbigger
  2. Press Record, talk and point, press Send.

The first recording asks for Screen Recording and Microphone permission for the app your agent runs in
(System Settings, Privacy & Security). More: https://makethisbigger.com
EOF
