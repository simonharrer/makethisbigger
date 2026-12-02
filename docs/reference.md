# /visual reference

The details behind the [README](../README.md): every control of the widget, the command line, keyboard
shortcuts, the skill, configuration, how recording works, Windows, installing by hand, and upgrading.

## The widget

| Control | What it does |
|---|---|
| **Record / Pause / Resume** | Start recording, pause (unsent content is kept), resume |
| Timer | Recorded time not sent yet; frozen while paused (red = recording, orange = paused) |
| **Implement** | Cut the current batch and hand it to your agent, which implements it (`visual-mode send`) |
| **Discard** | Throw away what was recorded but not sent yet; it never reaches the agent |
| Deliver picker | Where the agent puts each batch's changes: a new pull request per batch from main, commits on main, one branch / pull request (asks for its name or #number), or no branch instructions (the batch says nothing about branches, commits or pull requests) |
| Display button | Left of the gear: its menu picks the recorded display; one is always picked, and when it is unplugged, another is (a recording of it pauses); remembered across restarts |
| Gear button | Opens the options window (below) |
| Log | Folded away; click the heading to show (and again to hide) the agent's latest message (✨, with how long ago it came: "1 min ago") and the last 4 batches: how long ago ("just now", "3 min ago", in whole minutes), number, length, and whether they reached the agent, then what the agent made of them (implementing, done, a question, not done: `visual-mode outcome`), with a button that opens the batch's pull request. Click a batch to see it in a window: which model transcribed it, when it was recorded, and what was said, sentence by sentence; **Screenshots** adds the frames to each sentence (where you pointed or clicked, what the screen did; a picture's line opens the whole screen); with Show in Finder, Open timeline, **Play video** (the batch's video with its sound, while it is kept: `visual-mode video <n>`) and Transcribe again (`visual-mode show <n>`) |
| Banner | Appears while Screen Recording or Microphone permission is missing, the microphone picked is not connected (it says what records instead; **Choose…** offers the inputs connected now), the last batch's voice was very quiet on the microphone still in use (**Settings** opens Sound, with the input volume; it goes when a batch is loud enough), the capture falls back, OpenAI is picked but refused (no credits left, or the key is not valid), or the agent skill is missing or outdated, or a newer visual-mode is out; its button opens Settings or the options, offers the microphones, updates the skill, or updates visual-mode (`visual-mode update`) |
| Status, right of "Log" | What the tool is doing (sending, processing) and errors; shown folded too |
| Small arrow under the name | Compact mode: the widget shrinks to the timer and the three buttons; the arrow brings the rest back |
| Name and links | `/visual` at the top, which is what you type in your agent to start the tool; at the bottom the version (`v1.0.1`, `+` = uncommitted changes; the tooltip has the build time and commit, a click opens that commit on GitHub) and visual-mode.com |
| Power button | Quit (asks for a second click if there is unsent content) |
| Menu-bar icon | The mark in the menu bar, grey and red while recording; its menu shows or hides the widget, opens the options, records or pauses, implements (sends), and quits |

## The options window

The gear in the widget, **Options…** in the menu-bar menu, or `visual-mode options` open it. Everything in it
applies at once and is remembered in `~/.visual-mode/config.json`.

| Option | What it does |
|---|---|
| Microphone | The system's input, one you pick, or none. A close microphone transcribes much better than a display's or laptop's built-in one: a quiet voice is raised for transcription (like a video call's automatic gain), but the noise of the room is raised with it. When the voice was very quiet, the batch's timeline says so (`Sound:`) and the banner too. **Voice processing, like calls** (a checkbox under the microphone; on by default) records the microphone the way Zoom, Teams or FaceTime do: macOS's automatic gain, noise suppression and echo cancellation (what the speakers play is taken out), and Control Center's Mic Mode (Voice Isolation) applies too. It runs alongside a call. It works with the system's input only (pick the microphone in System Settings → Sound → Input); another one is recorded as it is, and the status says so. The video's sound is the processed one. While it runs, macOS lowers other apps' sound a little (as little as it allows). Record and Resume show Starting… for about 2 s while it gets ready; a screen or microphone switch while recording gets it ready while the old recording goes on, so nothing said in between is lost (`visual-mode voice on|off`). **Record the call too** (the checkbox below it; on by default) also records the sound the Mac plays, through ScreenCaptureKit: the other people in a Zoom, Teams or Meet call (with headphones too), or a video you show. It is a second sound track; each batch transcribes it on its own, as `CALL` lines next to your `SAID` lines, and both get frames of where you pointed. The call coming out of your speakers is heard by the microphone too: such sentences are dropped from `SAID` (they overlap a `CALL` sentence and mostly have its words). Tell the people in the call that they are recorded (`visual-mode call on|off`) A change applies at once, also while recording. When the one picked is not connected, the system's input records instead and the banner says so (`visual-mode audio`) |
| Send automatically | Off, every 30 s, 1, 2 or 5 min; batches without speech are skipped (`visual-mode auto`) |
| Ring around the mouse cursor | A ring follows the mouse cursor on screen, grey while not recording, red while recording and orange while paused with something not sent yet, so that people watching your screen see where you point (`visual-mode ring`) |
| Note on the recorded screen | The "Ready …" / "● REC …" note; the coloured frame stays (`visual-mode note`) |
| Spoken languages | English and German (default), one of them, French, Spanish, or any language; anything else whisper detects is transcribed again in an allowed one (`visual-mode languages`) |
| Speech | Who transcribes. The Mac's own speech recognition (macOS 26 or later; on this Mac, fast, weaker with jargon; macOS downloads a language on first use). Or a whisper model: Large v3 turbo (1.6 GB, best, installed by default), its compressed version (574 MB), Small (488 MB) or Base (148 MB, fastest). Picking one that is not there downloads it from Hugging Face, with the progress below the picker (`visual-mode model`). Or OpenAI's `gpt-transcribe` in the cloud: better with German and jargon, needs your OpenAI API key (pasted in the field below the picker, kept in the macOS Keychain), sends the sound to OpenAI and costs per minute; **Test** next to the key sends one second of silence and shows whether the key works and the account can transcribe (e.g. no credits left). The Mac's recognition needs a model per language, which macOS downloads once: the widget has it downloaded in the background as soon as the Mac (or OpenAI) is picked or the languages change, and a batch waits at most 15 s for a missing model before whisper takes over. A language is matched to the Mac's region or the language's usual one (de: de_DE, not Swiss German). OpenAI gives text without times: each sentence takes the times of its words as the Mac's speech recognition hears them meanwhile (macOS 26 or later; before, the times are estimated from the sentence's length). If the Mac's recognizer or OpenAI fails, the batch is transcribed with whisper. When OpenAI says there are no credits left or the key is not valid, it is not asked again until the key changes or its **Test** succeeds; until then whisper transcribes and the widget shows a banner (`visual-mode speech mac|whisper|openai`, `visual-mode openai-key`) |
| Words to expect | Names and terms whisper should spell right (product names, colleagues, jargon), given to whisper as its prompt, or to OpenAI as keywords (`visual-mode words`) |
| Shortcuts | System-wide keys for record/pause, send and send to clipboard (`visual-mode shortcut`) |
| Keep a batch's video | Not at all, 1 hour, 24 hours (default) or 7 days, for `visual-mode frames` |

While the app runs, the selected display shows a grey frame with a **Ready** badge, so you always
know which screen Rec will record. While recording, it turns into a pulsing red frame with a
**● REC** badge, and other displays show **Not recorded**. Paused with something not sent yet, the frame
and its **Paused** badge are orange, like the widget's timer. The frames are click-through and kept
out of the recording.

## CLI

```
visual-mode launch                  start the widget in the background
visual-mode start | stop            record / pause   (aliases: resume | pause)
visual-mode send                    send the current batch
visual-mode send --clipboard        send it, and put it on the clipboard instead of handing it to the agent (see
                                Paste into a chat)
visual-mode copy [n]                put batch n (default: the latest) on the clipboard
visual-mode frames <n> --at <0:12 | "words said"> | --from 0:10 --to 0:14  [--count 8] [--full]
                                a closer look: more frames around a moment of batch n, from its video (see
                                A closer look)
visual-mode retry <n>               process a failed batch again from the raw video it kept
visual-mode show [n]                open the window with batch n (default: the latest): what was said, when, how
                                    it was transcribed (also: click a batch in the widget's Log)
visual-mode video [n]               play batch n's video with its sound (default: the latest), while it is kept
visual-mode retranscribe <n> [mac|whisper|openai] [--send]   transcribe batch n again from its kept video
                                    (with sound): moments, frames and timeline anew; the first timeline
                                    stays as timeline-before.md; --send hands it to the agent again
visual-mode languages [en,de|auto]  show or set the spoken languages (default en,de)
visual-mode model [name]            show or pick the speech model (others are downloaded in the options window)
visual-mode words [text|off]        names and terms to expect: whisper spells them right
visual-mode speech [mac|whisper|openai]  who transcribes: the Mac's recognizer, whisper (default), OpenAI
visual-mode openai-key [<key>|off|test]  save the OpenAI API key in the Keychain (asks for it when not given);
                                    test: try it with one second of silence
visual-mode options                 open the options window
visual-mode audio [<name>|default|none]  show or pick the microphone (part of a name is enough); says when the
                                    one picked is not connected
visual-mode voice [on|off]          record the microphone through macOS voice processing, as calls do (the system's
                                    input only; on by default)
visual-mode call [on|off]           record the sound the Mac plays too (the others in a call): CALL lines; on by default
visual-mode deliver [pr|main|branch <name or #PR>|none]  where the agent puts each batch: a new PR per batch from
                                main (default), commits on main, one branch / pull request, or none (no
                                branch instructions in the batch); also in the widget
visual-mode discard                 throw away unsent content
visual-mode auto <seconds|off>      periodic sending
visual-mode screens                 list displays (* = selected)
visual-mode screen <n|name>         pick the recorded display (one is always picked)
visual-mode note [on|off|toggle]    show or hide the note on the recorded screen (the frame stays)
visual-mode ring [on|off|toggle]    show a ring around the mouse cursor on screen (red while recording, orange while paused, else grey)
visual-mode compact [on|off|toggle] make the widget small: only the timer and the three buttons
visual-mode shortcut [record|send|copy <keys|off>]  system-wide shortcuts for record/pause, send and
                                send to clipboard, e.g. visual-mode shortcut record ctrl+alt+r
visual-mode workdir [path]          the repository whose pull requests and branches the Deliver dialog suggests
visual-mode say "<text>"            show a message in the widget (used by the agent)
visual-mode outcome <n> working|done|question|failed [--pr <link>] [text]
                                    what became of batch n (used by the agent): on its log row and in its window
visual-mode status                  JSON state, including unsent time and history
visual-mode watch [--once | --follow]  one line per ready batch, for the agent to follow; --once ends after
                                the next batch (for agents that cannot follow a running command); --follow
                                never ends on its own (the Claude Code plugin's monitor)
visual-mode skill                   is the agent skill installed and current? (exit status 0 = yes)
visual-mode skill install [plugin|claude|agents|opencode|<folder>]  install or update the skill (plugin: the Claude Code plugin; opencode: its plugin)
visual-mode skill show              print the skill, for an agent without skill support
visual-mode version                 this version and the one on main (exit status 1 = a newer one is out)
visual-mode update [--force]        update to the latest version: git pull in the checkout visual-mode runs
                                from, update the skill and the Claude Code plugin, restart the widget unless
                                something is being recorded or processed (see Updates)
visual-mode quit                    unsent content is sent as a recovered batch on next start
```

The widget is controlled through a local HTTP API on `127.0.0.1:47811`, for its command line only: it answers
only on this computer, and refuses requests from web pages (a browser marks them with `Origin` or
`Sec-Fetch-Site`, and a page that reaches the port through DNS rebinding names another host), so that a page you
visit cannot start a recording. Other programs of your user account can use it, like they can run the command.

## Keyboard shortcuts

Record/pause, send and send to clipboard can have system-wide shortcuts, so you never have to reach for the
widget:

```sh
visual-mode shortcut record ctrl+alt+r
visual-mode shortcut send ctrl+alt+s
visual-mode shortcut copy ctrl+alt+c   # send, and put the batch on the clipboard
visual-mode shortcut            # show them; "off" removes one
```

Use ctrl, alt, cmd and shift with a letter, digit or function key (function keys also work alone). They apply
within a few seconds, need no extra permission, and keys are read by their position on a US keyboard.

## The skill

The skill is called `visual`: type `/visual` in your agent, in the project you want to improve. Saying "start
visual mode" works too.

**Claude Code** gets it from the visual-mode plugin. This repository is its marketplace, and the installer
installs it when it finds the `claude` command. By hand:

```sh
claude plugin install visual-mode --marketplace simonharrer/visual-mode
```

or in a session: `/plugin marketplace add simonharrer/visual-mode`, then `/plugin install visual-mode@visual-mode`
(or simply `visual-mode skill install plugin`). The plugin brings
the skill and a monitor. The `/` menu lists the skill as `/visual-mode:visual`, as Claude Code lists every
plugin skill with its plugin's name, but typing `/visual` runs it too. When the skill runs, the monitor starts
`visual-mode watch --follow`, and every batch reaches Claude as a notification, for the rest of the session. A
session that was already open needs `/reload-plugins`. Updates: `visual-mode skill install`, or
`claude plugin update visual-mode@visual-mode`. The plugin needs the `visual-mode` command from the installer:
it does not bring the recorder, ffmpeg or the speech model itself. Monitors don't start in `claude -p`.

**Codex** loads the same plugin: `codex plugin marketplace add simonharrer/visual-mode`, then
`codex plugin add visual-mode@visual-mode`. Without it, Codex reads the skill from `~/.agents/skills`.

**GitHub Copilot** loads the same plugin: Copilot reads the marketplace in `.claude-plugin/` and the plugin in `plugins/visual-mode/`. In the Copilot CLI:
`copilot plugin marketplace add simonharrer/visual-mode`, then `copilot plugin install visual-mode@visual-mode`.
In VS Code: **Chat: Install Plugin from Source** with `simonharrer/visual-mode` (agent plugins enabled). Copilot
has no monitors: the skill tells it to run `visual-mode watch --once` in the background and to start it again
after each batch.

**opencode 1.x** can have visual-mode's plugin (`integrations/opencode/visual-mode.js`, copied to
`~/.config/opencode/plugin/visual-mode.js` by `visual-mode skill install opencode`, or by `skill install` when
opencode is set up). It adds a `visual_mode_watch` tool: called once, it launches the widget, follows
`visual-mode watch --follow` and puts every batch and error line into that session as a message. opencode 2.x
changed its plugin API, so there `skill install` leaves the plugin out and the agent follows `watch --once`.

**Codex, Gemini CLI, opencode and others** read the skill from `~/.agents/skills`; without the plugin, Claude Code
reads it from `~/.claude/skills`:

```sh
visual-mode skill install   # the plugin (through Claude Code) and ~/.agents/skills, or ~/.claude/skills
visual-mode skill           # check: is it installed, and is it this version?
```

`skill install` updates every copy it finds, replaces a skill of an earlier name (`makethisbigger`, `screenfeed`), and installs for
the agents it finds on your machine; name a target (`plugin`, `claude`, `agents`, `opencode` or a skills folder) to choose.
With the plugin installed, a personal copy in `~/.claude/skills` is removed, because it would take `/visual` from
the plugin. When a copy is missing or outdated, the widget shows a banner with an Update button, and
`visual-mode watch` says so. An agent without skill support can read `visual-mode skill show` and follow it.

Without the plugin, the agent launches the widget, follows `visual-mode watch` itself, reads each `timeline.md`
and its images, makes the changes, and reports back in the widget with `visual-mode say`.

## Words that point

A sentence gets a moment where the cursor rested or clicked while it was said. A word that points adds one more:
when you say **here**, **look**, **now** or **watch** (German: **hier**, **schau**, **guck**), the frame shows where
the cursor was at that word, marked `said "here"` in the timeline. Words that are as often filler (**this**,
**that**, **there**, **dieser**, **da**, **dort**, **jetzt**) count only when the screen changed within a second of
them. When a moment of the sentence already shows that spot, it only gets the mark. The words' times come from
the transcription (whisper's word times, or the Mac's speech recognition).

## What the screen did

Besides the moments you pointed at, a batch shows what the screen did by itself. visual-mode compares the
frames of the video (with the mouse cursor masked out) and finds every burst of change:

- **after a click**: a frame of what the click changed, cropped to that area, or the note *no visible change
  on screen within 1.5 s*, because a button that does nothing can be the bug you mean
- **SCREEN CHANGED**: a page that loaded, a dialog that opened, a scroll, when it did not follow a click
- **SHOWN BRIEFLY**: something that was gone again soon, such as a toast or an error message

Screen changes take at most a third of a batch's 24 moments; what you said comes first. They are not detected
with the AVFoundation fallback capture, because the widget and its timer are in that picture.

The video's timing is checked against the mouse cursor: a chunk's start time is estimated from when its file
was written, so the picture tends to run about 0.8 s behind the cursor data. visual-mode measures that lag for
each batch (where the cursor drawn in the video matches the recorded cursor positions best) and takes the
frames at the right moment, so the red ring sits on the cursor.

## A closer look

Each batch keeps its video for 24 hours, with sound (`VISUAL_MODE_VIDEO_HOURS`), and is deleted then: the widget
looks every 10 minutes and when it starts (while it is not running, at its next start). When
the frames do not show enough (a hover state, an animation, a moment between two frames), the agent renders more:

```sh
visual-mode frames 12 --at 0:14                  # 8 frames from 0:12 to 0:16
visual-mode frames 12 --at "the save button"     # around the sentence in which this was said
visual-mode frames 12 --from 0:10 --to 0:20 --count 12 --full
```

It prints each frame (a crop around the cursor and the full screen) and one sheet with all of them, labelled
with their time, in the batch's `closer` folder.

## Paste into a chat

`visual-mode send --clipboard` sends the batch like Implement, waits until it is processed, and puts it on the
clipboard instead of handing it to the agent: one image (a contact sheet with up to 12 numbered frames:
what you said first, then screen changes and what clicks changed) and the timeline as text that refers to the
frame numbers. Paste it into a chat (claude.ai, ChatGPT, Cursor, …) with ⌘V. The watching agent does not see
these batches. `visual-mode copy [n]` copies an earlier batch (the latest without a number), and
`visual-mode shortcut copy <keys>` makes it one key press. The text is also saved as `paste.md` in the batch
folder.

Both go onto the clipboard as one item, because browsers take only the first image when there are several,
and drop the text when files are pasted. macOS only for now.

## Configuration

| Variable | Default |
|---|---|
| `VISUAL_MODE_LANG` | one fixed language, e.g. `de` (overrides `VISUAL_MODE_LANGUAGES`) |
| `VISUAL_MODE_AUDIO` | system default input; a device name or `none`. `visual-mode audio <name>` picks one for good and wins over this |
| `VISUAL_MODE_WHISPER_MODEL` | `~/.local/share/whisper-models/ggml-large-v3-turbo.bin`; the speech model picked in the options window wins over it while its file exists |
| `VISUAL_MODE_FPS` | `5` |
| `VISUAL_MODE_MAX_MOMENTS` | `24` frames per batch |
| `VISUAL_MODE_VIDEO_HOURS` | `24`: how long a batch keeps its video (with sound) for `visual-mode frames`; `0` = not at all. The options window wins over it |
| `VISUAL_MODE_KEEP_VIDEO` | unset; `1` keeps the video of each batch with sound, for good |
| `VISUAL_MODE_LANGUAGES` | `en,de`: spoken languages; anything else whisper detects is transcribed again in the last allowed one. Change at runtime with `visual-mode languages en,de` (or `auto`) |
| `VISUAL_MODE_HOME` | `~/.visual-mode` |
| `VISUAL_MODE_SHOW_IN_CAPTURES` | unset; `1` lets other screen recorders see the frame and badges (to film a demo) |
| `VISUAL_MODE_PORT` | `47811` |
| `VISUAL_MODE_UPDATE_CHECK_HOURS` | `12`: how often visual-mode asks GitHub for the latest version; `0` = never |

## Updates

`visual-mode launch`, `visual-mode watch` and the widget tell you when a newer visual-mode is out: the agent gets
a line `visual-mode 1.2.0 is available (this is 1.1.0)` and offers to update, and the widget shows a banner with
an Update button. There are no releases: the latest version is what is on the main branch. To know it,
visual-mode reads the version in the plugin manifest there (`raw.githubusercontent.com`) at most every 12 hours and remembers the answer in
`~/.visual-mode/latest.json`; the request carries nothing else. Set `VISUAL_MODE_UPDATE_CHECK_HOURS=0` to turn it
off.

`visual-mode update` (or the banner's button) pulls the new version into the checkout visual-mode runs from
(`~/.local/share/visual-mode` after the installer), updates the skill for every agent, and restarts the widget,
unless something is being recorded or processed. A checkout with local changes or on another branch is left
alone. Running the installer again updates too, including the Homebrew tools.

Claude Code installs the plugin from its marketplace by version, not from that checkout. So `visual-mode update`
(and `visual-mode skill install`, also when visual-mode itself is current) runs, when the installed plugin is
older or its skill differs:

```sh
claude plugin marketplace update visual-mode
claude plugin update visual-mode@visual-mode
```

Then run `/reload-plugins` in open Claude Code sessions, or start a new one: no command can reload a plugin for
you. Until then a session keeps the old skill and monitor; the agent reads the new skill right after the update
with `visual-mode skill show`, so it can go on with it. Codex and GitHub Copilot update their copy of the plugin through their own plugin commands.

## visual-mode stays out of the picture

The screen is recorded with ScreenCaptureKit through a small Swift helper (`vmcapture.swift`, built with
`xcrun swiftc` into `~/.visual-mode/bin` on first start, about 25 s). It leaves its own widget,
recording frame and badges out of the video, and draws the cursor. ffmpeg adds the microphone and cuts the
chunks. If the helper cannot be built or cannot capture, /visual falls back to ffmpeg's AVFoundation
capture, which records whatever is on screen; `visual-mode status` shows `capture` and `capture_problem`.
`VISUAL_MODE_CAPTURE=avfoundation` forces the fallback.

When Screen Recording or Microphone permission is missing for the app /visual runs in (for example
the terminal), or the capture falls back, the widget shows a banner with a button that opens the right
Settings page. Needs Xcode or the Command Line Tools.

## No lost batches

The recorder is built so that a batch cannot get lost:

- **Batch numbers only go up.** On this machine a number is never handed out twice: not after a batch
  was skipped (its folder is deleted), batch folders were deleted, or visual-mode restarted.
  `~/.visual-mode/batch-counter` holds the last one; a batch folder or event with a higher number also counts.
- **One recorder per recording session.** It runs from Rec until Pause (or a screen switch) and writes
  2-second chunks to `~/.visual-mode/raw`. **Implement (send) only cuts by time**: it never stops or starts the
  recorder, so a recorder that hangs on stop or fails to start cannot take a batch with it. Only one
  recorder runs at a time.
- **Watchdog.** A recorder that exits or captures no frame for 8 s (ffmpeg's own frame counter) is stopped (q, then SIGTERM, then
  SIGKILL) and replaced. The batch notes the gap ("Recording gaps … anything said then is missing").
  After 3 failures in a row recording stops and the agent gets an error event.
- **Each batch is made in a process of its own** (`visual-mode.py process-batch`): cutting the video, the
  frames and the transcription do not slow the widget down. The frames are rendered several at a time (up to four, half the processor cores). When the widget quits, an unfinished batch is stopped
  and made again from its chunks at the next start.
- **Chunks stay until their batch is processed.** If processing fails, the batch folder keeps its raw
  video and `job.json`, and the agent gets an error with the hint `visual-mode retry <n>`.
- **Transcribe again.** While a batch keeps its video (with sound, 24 hours by default),
  `visual-mode retranscribe <n>` transcribes it again, with the speech picked or the one named (`mac`, `whisper`,
  `openai`), and makes its moments, frames and timeline anew; the first timeline stays as `timeline-before.md`.
  The batch is not handed to the agent again unless `--send` is given.
- **Crash and quit recovery.** Chunks that never made it into a processed batch are sent as a
  recovered batch on the next start (without cursor data, so without pointing frames).

A recorder that captures but cannot finish chunks is left running; batches then read its unfinished
chunk file. Screen frames get wall-clock timestamps, because AVFoundation on recent macOS hands out
frames with timestamp 0.

The only content that can be lost is the chunk being written when a recorder has to be killed
(at most 2 s), and whatever is said while a recorder is hung, which the batch reports as a gap.

## Windows (experimental)

There is a first Windows version. It was written without a Windows machine at hand and has not been run on
one, so expect rough edges and please report what breaks.

- **What it has:** a plain window with the timer, Record/Pause, Implement, Discard and the pickers for display,
  auto-send, deliver mode and microphone; the same batches, command line and skill as on macOS.
- **What it lacks:** the frame around the recorded display, the ring around the cursor, the menu-bar icon,
  shortcuts and compact mode.
- **How it records:** ffmpeg's `gdigrab` for the display and DirectShow for the microphone. The window asks
  Windows to leave it out of captures (Windows 10 version 2004 or later).

You need `ffmpeg`, `uv`, `git` and whisper.cpp's `whisper-cli` on your PATH, and the speech model at
`%USERPROFILE%\.local\share\whisper-models\ggml-large-v3-turbo.bin` (or set `VISUAL_MODE_WHISPER_MODEL`). Then:

```
git clone https://github.com/simonharrer/visual-mode.git
uv run visual-mode\visual-mode.py skill install
uv run visual-mode\visual-mode.py launch
```

## Install by hand

```sh
brew install ffmpeg whisper-cpp uv
mkdir -p ~/.local/share/whisper-models
curl -L -o ~/.local/share/whisper-models/ggml-large-v3-turbo.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin

git clone https://github.com/simonharrer/visual-mode.git
ln -s "$PWD/visual-mode/visual-mode.py" ~/.local/bin/visual-mode   # any directory on your PATH
visual-mode skill install
```

Python dependencies (PyObjC, Pillow) are installed by `uv` on first run.

## Upgrading from makethisbigger or screenfeed

The tool was called *screenfeed* until November 2026 and *makethisbigger* until the end of that month. Now it is
*visual-mode*, and its skill is `visual`: you start it by typing `/visual`. The command, the `VISUAL_MODE_*`
variables, the data folder and the website were renamed with it; makethisbigger.com forwards to visual-mode.com.

Run the [installer](../install.sh) again. It takes over an install of the earlier name and removes the old
command. `~/.makethisbigger` (or `~/.screenfeed`) is taken over as `~/.visual-mode` on the first start (a link
stays behind), and `visual-mode skill install` replaces a skill of an earlier name. Variables you have set as
`MAKETHISBIGGER_*` need the new prefix.
