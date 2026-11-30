#!/bin/sh
# The visual-mode plugin's monitor: follows `visual-mode watch --follow`, which prints one line per batch the user
# sends (and per error). It reads ~/.visual-mode on this Mac and sends nothing anywhere. visual-mode itself is
# installed separately (https://visual-mode.com); without it, this prints one line saying so and ends.
if command -v visual-mode >/dev/null 2>&1; then
  exec visual-mode watch --follow
elif [ -x "$HOME/.local/bin/visual-mode" ]; then
  exec "$HOME/.local/bin/visual-mode" watch --follow
else
  echo "VISUAL-MODE ERROR the visual-mode command is not installed: see https://visual-mode.com"
fi
