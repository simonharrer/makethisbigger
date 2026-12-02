# /visual: visual mode for Claude Code

Show Claude what you mean. Type `/visual`, press **Record** in the small floating widget, talk while pointing at
your screen with the mouse, and press **Implement**. Claude gets what you said and, for every sentence, a frame of where
the mouse cursor pointed, and changes the code of the app you were showing. Free and open source (MIT), for macOS.
Website: https://visual-mode.com · source: https://github.com/simonharrer/visual-mode

## Install

In Claude Code, once the tool below is installed:

```
/plugin install visual-mode --marketplace simonharrer/visual-mode
```

The `/` menu lists the skill as `/visual-mode:visual`, as Claude Code does for every plugin skill; typing `/visual`
works all the same.

## What this plugin contains

- **The `/visual` skill** (`skills/visual/SKILL.md`): tells Claude how to start the tool, read each batch and
  apply the feedback.
- **A monitor** (`monitors/monitors.json`, `scripts/watch.sh`): when you use `/visual`, it runs
  `visual-mode watch --follow` for the rest of the session. That command reads `~/.visual-mode` on your Mac and
  prints one line per batch you send, which reaches Claude as a notification. It sends nothing anywhere.

## It needs the visual-mode tool

The plugin does not bring the recorder. Install the tool first (macOS with Homebrew, tested on Apple Silicon):

```sh
curl -fsSL https://visual-mode.com/install.sh | sh
```

The installer installs `ffmpeg`, `whisper-cpp` and `uv` with Homebrew if they are missing, downloads the whisper
speech model (about 1.6 GB, from Hugging Face), clones the tool from GitHub into `~/.local/share/visual-mode`,
links the `visual-mode` command into `~/.local/bin`, and installs this plugin when it finds the `claude` command.
The app your terminal runs in needs **Screen Recording** and **Microphone** permission.

## What runs, and what goes where

- **Recording happens only after you press Record** (or a shortcut you set), on the display you picked. The
  display shows a red frame while it is recorded. The tool records the screen, the microphone and the mouse
  cursor.
- **Everything is processed on your Mac.** Speech is transcribed locally with whisper.cpp, unless you pick
  OpenAI's transcription in the options (then the sound is sent to OpenAI, with your own API key). Batches (a
  `timeline.md`, frames as JPEG) are kept in `~/.visual-mode/batches` until you delete them. Each batch's video is
  kept with its sound for 24 hours (configurable, or off), then deleted.
- **What Claude reads goes to Anthropic**, like any file Claude reads: the transcript and the frames of each batch,
  which show whatever was on the recorded screen.
- **What Claude runs**, as the skill tells it: `visual-mode` commands (`launch`, `say`, `outcome`, `status`, `frames`, …),
  your project's tests, and `git`. Depending on the Deliver mode you pick in the widget, Claude commits, pushes to
  your repository's remote and opens pull requests with `gh`, with before/after screenshots cropped to the part
  of the UI that changed, stored on a `pr-screenshots` branch of your repository. With **No branch instructions**,
  it does none of that by itself.
- **Network use by the tool itself:** it downloads a speech model from Hugging Face only when you pick another
  one in its options window, and to suggest pull requests in the Deliver picker it runs `gh pr list` in your
  repository (GitHub, with your own `gh` login). It sends no telemetry and no recordings.

## Uninstall

`claude plugin uninstall visual-mode@visual-mode` removes the plugin. The tool and its data:
`rm -rf ~/.local/share/visual-mode ~/.local/bin/visual-mode ~/.visual-mode`.

## License

MIT, see [LICENSE](LICENSE).
