# /visual

> [!WARNING]
> **After a day with /visual, it is hard to go back.** Describing a change in words, without being able
> to point at it, suddenly feels very cumbersome.

[![“Make this bigger.” Talk and point at your screen; your coding agent changes the code.](media/keyvisual.png)](https://makethisbigger.com)

**Show Claude what you mean.** Talk while pointing at your screen with the mouse, and /visual turns it
into batches your coding agent can act on. You start it by typing `/visual` in your agent; its command and its
website are called makethisbigger ([makethisbigger.com](https://makethisbigger.com)).

[![A real session: talking and pointing at the example app; afterwards the agent's four changes and its pull request](media/makethisbigger-real-session.gif)](https://makethisbigger.com/assets/real-session.mp4)

*A real session on the [example app](example/), 64 seconds. The talk is a screen recording; the wait for the
batch is sped up six times. The start (typing `/visual`, pressing Record) is recreated in a browser. The changes and the [pull request](https://github.com/simonharrer/makethisbigger/pull/1)
at the end were recorded separately in a browser, because the example had left the screen before the agent was
done; the pull request was opened from an earlier take of the same remarks and updated with this one. Menu bar
and Dock are cropped and labels are added. Click it for the version with sound. An animated explainer is on [makethisbigger.com](https://makethisbigger.com).*

Built for and tested with Claude Code; the skill also loads in other agents that read the Agent Skills format
(Codex, Gemini CLI, opencode, …).

## Install

```sh
curl -fsSL https://makethisbigger.com/install.sh | sh
```

For macOS with [Homebrew](https://brew.sh) (tested on Apple Silicon); for Windows see the experimental notes
below. The [installer](install.sh):

1. installs ffmpeg, whisper-cpp and uv with Homebrew, if they are missing
2. downloads the speech model (about 1.6 GB, once)
3. puts the tool in `~/.local/share/makethisbigger` and links the command into `~/.local/bin`
4. installs the skill for your coding agent

Run it again to update. Then open your coding agent in the project you want to improve and type
**`/visual`** (or say "start makethisbigger"). Press Record, talk and point, press Send.

makethisbigger needs **Screen Recording** and **Microphone** permission for the app your agent runs in, for
example the terminal (System Settings, Privacy & Security). The widget shows a banner while one is missing.

<details>
<summary>Install by hand</summary>

```sh
brew install ffmpeg whisper-cpp uv
mkdir -p ~/.local/share/whisper-models
curl -L -o ~/.local/share/whisper-models/ggml-large-v3-turbo.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin

git clone https://github.com/simonharrer/makethisbigger.git
ln -s "$PWD/makethisbigger/makethisbigger.py" ~/.local/bin/makethisbigger   # any directory on your PATH
makethisbigger skill install
```

Python dependencies (PyObjC, Pillow) are installed by `uv` on first run.

</details>

## Windows (experimental)

There is a first Windows version. It was written without a Windows machine at hand and has not been run on
one, so expect rough edges and please report what breaks.

- **What it has:** a plain window with the timer, Record/Pause, Send, Discard and the pickers for display,
  auto-send, deliver mode and microphone; the same batches, command line and skill as on macOS.
- **What it lacks:** the frame around the recorded display, the ring around the cursor, the menu-bar icon,
  shortcuts and compact mode.
- **How it records:** ffmpeg's `gdigrab` for the display and DirectShow for the microphone. The window asks
  Windows to leave it out of captures (Windows 10 version 2004 or later).

You need `ffmpeg`, `uv`, `git` and whisper.cpp's `whisper-cli` on your PATH, and the speech model at
`%USERPROFILE%\.local\share\whisper-models\ggml-large-v3-turbo.bin` (or set `MAKETHISBIGGER_WHISPER_MODEL`). Then:

```
git clone https://github.com/simonharrer/makethisbigger.git
uv run makethisbigger\makethisbigger.py skill install
uv run makethisbigger\makethisbigger.py launch
```

## How it works

A small floating widget records the screen you pick, your microphone, and the mouse cursor. Every
batch becomes a folder with a `timeline.md`:

- **what you said**, transcribed locally with whisper.cpp (English and German by default; other languages
  can be set)
- **where you pointed while you said it**: for each sentence, the moment the cursor rested or clicked,
  as a zoomed crop and a full-screen frame with a red ring around the cursor
- **clicks** in between (navigation context) and an **end state** frame

Your agent watches for new batches, reads them, and changes the code of whatever you were showing.

## Try it on the example

[`example/`](example/) is a small orders page with a few flaws on purpose. Serve it, open it, and say what bothers
you while pointing at it:

```sh
python3 -m http.server 8770 --bind 127.0.0.1 --directory example   # then open http://127.0.0.1:8770
```

## Three ways to work with it

- **Review it together.** Go through your product in a call and improve it as you talk. Every improvement
  becomes its own pull request (Deliver: *New PR per batch*).
- **Build a feature together.** Discuss a new feature, decide on the go, and watch it take shape in a single
  feature branch (Deliver: *Branch / PR*).
- **Polish it on your own.** Browse through your product and fix the small details you never reported, because
  describing them was too cumbersome.

## The widget

| Control | What it does |
|---|---|
| **Record / Pause / Resume** | Start recording, pause (unsent content is kept), resume |
| Timer | Recorded time not sent yet; frozen while paused (red = recording, orange = paused) |
| **Send** | Cut the current batch and hand it to your agent |
| **Discard** | Throw away what was recorded but not sent yet; it never reaches the agent |
| Display picker | Which display is recorded, or "No screen" to disable recording; remembered across restarts |
| Deliver picker | Where the agent puts each batch's changes: a new pull request per batch from main, commits on main, one branch / pull request (asks for its name or #number), or no branch instructions (the batch says nothing about branches, commits or pull requests) |
| Auto-send picker | Off, every 30 s, 1, 2 or 5 min (batches without speech are skipped) |
| Microphone picker | Which microphone records: the system's input, one you pick, or none. A close microphone transcribes much better than a display's built-in one; a change applies from the next Record or Resume |
| ✨ line | The latest status message from the agent, with how long ago it came ("1 min ago") |
| Sent to your agent | The last 4 batches: how long ago ("just now", "3 min ago", in whole minutes), number, length, and whether they reached the agent |
| Cursor button | Shows the mark with or without its ring. With it, a ring follows the mouse cursor on screen, grey while not recording and red while recording, so that people watching your screen see where you point |
| Eye button | Show or hide the note on the recorded screen ("Ready …", "● REC …"); the coloured frame stays |
| Banner | Appears while Screen Recording or Microphone permission is missing, the capture falls back, or the agent skill is missing or outdated; its button opens Settings or updates the skill |
| Small arrow under the name | Compact mode: the widget shrinks to the timer and the three buttons; the arrow brings the rest back |
| Name and links | `/visual` at the top, which is what you type in your agent to start the tool; at the bottom the build (click it to open that commit on GitHub) and makethisbigger.com |
| Power button | Quit (asks for a second click if there is unsent content) |
| Menu-bar icon | The mark in the menu bar, grey and red while recording; its menu shows or hides the widget, records or pauses, sends, and quits |

While the app runs, the selected display shows a grey frame with a **Ready** badge, so you always
know which screen Rec will record. While recording, it turns into a pulsing red frame with a
**● REC** badge, and other displays show **Not recorded**. The frames are click-through and kept
out of the recording.

## CLI

```
makethisbigger launch                  start the widget in the background
makethisbigger start | stop            record / pause   (aliases: resume | pause)
makethisbigger send                    send the current batch
makethisbigger retry <n>               process a failed batch again from the raw video it kept
makethisbigger languages [en,de|auto]  show or set the spoken languages (default en,de)
makethisbigger audio [<name>|default|none]  show or pick the microphone (part of a name is enough)
makethisbigger deliver [pr|main|branch <name or #PR>|none]  where the agent puts each batch: a new PR per batch from
                                   main (default), commits on main, one branch / pull request, or none (no
                                   branch instructions in the batch); also in the widget
makethisbigger discard                 throw away unsent content
makethisbigger auto <seconds|off>      periodic sending
makethisbigger screens                 list displays (* = selected)
makethisbigger screen <n|name|none>    pick the recorded display (none = recording disabled)
makethisbigger note [on|off|toggle]    show or hide the note on the recorded screen (the frame stays)
makethisbigger ring [on|off|toggle]    show a ring around the mouse cursor on screen (red while recording, else grey)
makethisbigger compact [on|off|toggle] make the widget small: only the timer and the three buttons
makethisbigger shortcut [record|send <keys|off>]  system-wide shortcuts for record/pause and send,
                                   e.g. makethisbigger shortcut record ctrl+alt+r
makethisbigger workdir [path]          the repository whose pull requests and branches the Deliver dialog suggests
makethisbigger say "<text>"            show a message in the widget (used by the agent)
makethisbigger status                  JSON state, including unsent time and history
makethisbigger watch [--once]          one line per ready batch, for the agent to follow; --once ends after the
                                   next batch (for agents that cannot follow a running command)
makethisbigger skill                   is the agent skill installed and current? (exit status 0 = yes)
makethisbigger skill install [claude|agents|<folder>]  install or update the skill
makethisbigger skill show              print the skill, for an agent without skill support
makethisbigger quit                    unsent content is sent as a recovered batch on next start
```

The widget is controlled through a local HTTP API on `127.0.0.1:47811` (no authentication, local
processes only).

## Keyboard shortcuts

Record/pause and send can have system-wide shortcuts, so you never have to reach for the widget:

```sh
makethisbigger shortcut record ctrl+alt+r
makethisbigger shortcut send ctrl+alt+s
makethisbigger shortcut            # show them; "off" removes one
```

Use ctrl, alt, cmd and shift with a letter, digit or function key (function keys also work alone). They apply
within a few seconds, need no extra permission, and keys are read by their position on a US keyboard.

## Use with your coding agent

Install the skill, called `visual`, and type `/visual` in your agent, in the project you want to improve.
Saying "start makethisbigger" works too:

```sh
makethisbigger skill install   # Claude Code: ~/.claude/skills · Codex, Gemini CLI, opencode, …: ~/.agents/skills
makethisbigger skill           # check: is it installed, and is it this version?
```

`skill install` updates every copy it finds, replaces a skill of an earlier name (`makethisbigger`, `screenfeed`), and installs for
the agents it finds on your machine; name a target (`claude`, `agents` or a skills folder) to choose. When a copy
is missing or outdated, the widget shows a banner with an Update button, and `makethisbigger watch` says so.
An agent without skill support can read `makethisbigger skill show` and follow it.

The agent launches the widget, follows `makethisbigger watch`, reads each `timeline.md` and its images,
makes the changes, and reports back in the widget with `makethisbigger say`.

## Configuration

| Variable | Default |
|---|---|
| `MAKETHISBIGGER_LANG` | one fixed language, e.g. `de` (overrides `MAKETHISBIGGER_LANGUAGES`) |
| `MAKETHISBIGGER_AUDIO` | system default input; a device name or `none`. `makethisbigger audio <name>` picks one for good and wins over this |
| `MAKETHISBIGGER_WHISPER_MODEL` | `~/.local/share/whisper-models/ggml-large-v3-turbo.bin` |
| `MAKETHISBIGGER_FPS` | `5` |
| `MAKETHISBIGGER_MAX_MOMENTS` | `24` frames per batch |
| `MAKETHISBIGGER_KEEP_VIDEO` | unset; `1` keeps the raw video of each batch |
| `MAKETHISBIGGER_LANGUAGES` | `en,de`: spoken languages; anything else whisper detects is transcribed again in the last allowed one. Change at runtime with `makethisbigger languages en,de` (or `auto`) |
| `MAKETHISBIGGER_HOME` | `~/.makethisbigger` |
| `MAKETHISBIGGER_SHOW_IN_CAPTURES` | unset; `1` lets other screen recorders see the frame and badges (to film a demo) |
| `MAKETHISBIGGER_PORT` | `47811` |

## makethisbigger stays out of the picture

The screen is recorded with ScreenCaptureKit through a small Swift helper (`mtbcapture.swift`, built with
`xcrun swiftc` into `~/.makethisbigger/bin` on first start, about 25 s). It leaves its own widget,
recording frame and badges out of the video, and draws the cursor. ffmpeg adds the microphone and cuts the
chunks. If the helper cannot be built or cannot capture, /visual falls back to ffmpeg's AVFoundation
capture, which records whatever is on screen; `makethisbigger status` shows `capture` and `capture_problem`.
`MAKETHISBIGGER_CAPTURE=avfoundation` forces the fallback.

When Screen Recording or Microphone permission is missing for the app /visual runs in (for example
the terminal), or the capture falls back, the widget shows a banner with a button that opens the right
Settings page. Needs Xcode or the Command Line Tools.

## No lost batches

The recorder is built so that a batch cannot get lost:

- **One recorder per recording session.** It runs from Rec until Pause (or a screen switch) and writes
  2-second chunks to `~/.makethisbigger/raw`. **Send only cuts by time**: it never stops or starts the
  recorder, so a recorder that hangs on stop or fails to start cannot take a batch with it. Only one
  recorder runs at a time.
- **Watchdog.** A recorder that exits or captures no frame for 8 s (ffmpeg's own frame counter) is stopped (q, then SIGTERM, then
  SIGKILL) and replaced. The batch notes the gap ("Recording gaps … anything said then is missing").
  After 3 failures in a row recording stops and the agent gets an error event.
- **Chunks stay until their batch is processed.** If processing fails, the batch folder keeps its raw
  video and `job.json`, and the agent gets an error with the hint `makethisbigger retry <n>`.
- **Crash and quit recovery.** Chunks that never made it into a processed batch are sent as a
  recovered batch on the next start (without cursor data, so without pointing frames).

A recorder that captures but cannot finish chunks is left running; batches then read its unfinished
chunk file. Screen frames get wall-clock timestamps, because AVFoundation on recent macOS hands out
frames with timestamp 0.

The only content that can be lost is the chunk being written when a recorder has to be killed
(at most 2 s), and whatever is said while a recorder is hung, which the batch reports as a gap.

## Troubleshooting

Every action is logged to `~/.makethisbigger/makethisbigger.log` (rotated to `.log.1` at 5 MB): widget
clicks, CLI calls, each recorder (ffmpeg) start and stop with its pid, exit code and file size, sends,
batch processing, and uncaught errors with tracebacks. When a batch does not arrive, look there first.
`~/.makethisbigger/app.log` has the app's raw stdout and stderr.

## Privacy

Everything runs locally; transcription uses a local whisper model. Raw video is deleted after each
batch is processed, but batch folders in `~/.makethisbigger/batches` (frames and transcripts) stay until
you delete them, and they contain whatever was on screen. Whatever your agent reads from a batch is sent
to its model provider like any other file it reads.

## Upgrading from screenfeed

The tool was called *screenfeed* until November 2026. The command, the `MAKETHISBIGGER_*` variables and the
skill were renamed. `~/.screenfeed` is taken over as `~/.makethisbigger` on the first start (a link stays
behind), and `makethisbigger skill install` replaces the old skill.

Since the end of November 2026 the tool is called */visual*, and its skill `visual` (before: `makethisbigger`).
The command, the variables, the data folder and the website keep the name makethisbigger.
`makethisbigger skill install` replaces the old skill folder.

## License

MIT, see [LICENSE](LICENSE).
