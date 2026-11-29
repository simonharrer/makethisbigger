# /visual

> [!WARNING]
> **After a day with /visual, it is hard to go back.** Describing a change in words, without being able
> to point at it, suddenly feels very cumbersome.

[![“Make this bigger.” Talk and point at your screen; your coding agent changes the code.](media/keyvisual.png)](https://makethisbigger.com)

**Show Claude what you mean.** Talk while pointing at your screen with the mouse, and /visual turns it
into batches your coding agent can act on. You start it by typing `/visual` in your agent.

[![A real session: talking and pointing at the example app; afterwards the agent's four changes and its pull request](media/makethisbigger-real-session.gif)](https://makethisbigger.com/assets/real-session.mp4)

*A real session on the [example app](example/), 64 seconds; click it for the version with sound. It is edited:
the start is recreated in a browser, the wait for the batch is sped up six times, and the changes and the
[pull request](https://github.com/simonharrer/makethisbigger/pull/1) at the end were recorded separately.*

Built for and tested with Claude Code; the skill also loads in other agents that read the Agent Skills format
(Codex, Gemini CLI, opencode, …).

## Install

```sh
curl -fsSL https://makethisbigger.com/install.sh | sh
```

For macOS with [Homebrew](https://brew.sh) (tested on Apple Silicon). The [installer](install.sh):

1. installs ffmpeg, whisper-cpp and uv with Homebrew, if they are missing
2. downloads the speech model (about 1.6 GB, once)
3. puts the tool in `~/.local/share/makethisbigger` and links the command into `~/.local/bin`
4. installs the skill for your coding agent

Run it again to update. You can also [install by hand](docs/reference.md#install-by-hand), and there is an
experimental [Windows version](docs/reference.md#windows-experimental).

## Use

Open your coding agent in the project you want to improve and type **`/visual`** (or say "start
makethisbigger"). A small floating widget appears. Press **Record**, talk and point, press **Send**. Your agent
reads the batch, changes the code, and reports back in the widget.

/visual needs **Screen Recording** and **Microphone** permission for the app your agent runs in, for
example the terminal (System Settings, Privacy & Security). The widget shows a banner while one is missing.

In the widget you also pick the display and the microphone, turn on automatic sending, and choose where the
agent puts its changes: a new pull request per batch (the default), commits on main, one branch or pull
request, or no instructions at all. **Discard** throws away what was recorded but not sent yet. The display
that is recorded has a frame around it, grey when ready and red while recording.

To try it, serve [`example/`](example/), a small orders page with a few flaws on purpose, and say what bothers
you while pointing at it:

```sh
python3 -m http.server 8770 --bind 127.0.0.1 --directory example   # then open http://127.0.0.1:8770
```

## How it works

The widget records the screen you pick, your microphone, and the mouse cursor. Every batch becomes a folder
with a `timeline.md`:

- **what you said**, transcribed locally with whisper.cpp (English and German by default; other languages
  can be set)
- **where you pointed while you said it**: for each sentence, the moment the cursor rested or clicked,
  as a zoomed crop and a full-screen frame with a red ring around the cursor
- **clicks** in between (navigation context) and an **end state** frame

Your agent watches for new batches, reads them, and changes the code of whatever you were showing.

## Three ways to work with it

- **Review it together.** Go through your product in a call and improve it as you talk. Every improvement
  becomes its own pull request (Deliver: *New PR per batch*).
- **Build a feature together.** Discuss a new feature, decide on the go, and watch it take shape in a single
  feature branch (Deliver: *Branch / PR*).
- **Polish it on your own.** Browse through your product and fix the small details you never reported, because
  describing them was too cumbersome.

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

## Reference

[docs/reference.md](docs/reference.md) has the rest: every control of the widget, the command line
(`makethisbigger help` lists it too), keyboard shortcuts, the skill, configuration, how recording works and why
no batch gets lost, Windows, installing by hand, and upgrading from screenfeed.

## License

MIT, see [LICENSE](LICENSE).
