# Changelog

What changed for you in each version of /visual. `visual-mode update` brings you the latest.

## 1.12.0 (2026-12-02)

- The widget's Log shows what became of each batch: being implemented, done, or a question in the terminal,
  with a button that opens its pull request (also in the batch's window). The agent reports it with
  `visual-mode outcome`.
- A screen is always selected: when the selected display is unplugged, another one is (a recording of the one
  that went away pauses). "No screen" is gone; pause with Record/Pause instead.

## 1.11.2 (2026-12-02)

- Voice processing and recording the call are checkboxes under Microphone in the options, so you see whether
  they are on.

## 1.11.1 (2026-12-02)

- The widget no longer freezes for 2 seconds when recording starts, and switching the screen or microphone
  while recording no longer loses what you say meanwhile.

## 1.11.0 (2026-12-02)

- Voice processing and recording the call are on by default. Turn them off in the options' microphone list, or
  with `visual-mode voice off` and `visual-mode call off`; tell the people in a call they are recorded.

## 1.10.0 (2026-12-02)

- Record the call too: the other people in a Zoom, Teams or Meet call (or a video you show) are transcribed as
  `CALL` lines next to what you say, with frames of where you pointed. Options → microphone list, or
  `visual-mode call on`.

## 1.9.0 (2026-12-02)

- Voice processing, like in calls: less background noise and an even level from your microphone. Options →
  microphone list, or `visual-mode voice on`.

## 1.8.0 (2026-12-02)

- A quiet microphone is raised to a normal level before transcribing, and the widget tells you when your voice
  was too quiet to understand well.
- Play video in the batch window (or `visual-mode video <n>`) to watch and hear a batch again.

## 1.7.0 (2026-12-02)

- The widget warns when the microphone you picked is not connected and lets you choose another; a new choice
  applies at once, even while recording.
- Batch numbers never repeat.

## 1.6.3 (2026-12-01)

- Web pages can no longer control the widget. Batch videos are deleted on time even when you record nothing new.

## 1.6.2 (2026-12-01)

- Quitting while a batch is processed no longer loses it: it is made at the next start.

## 1.6.1 (2026-12-01)

- Batches are ready about three times faster after Implement.

## 1.6.0 (2026-12-01)

- Saying "here" or "look" while pointing adds a frame of exactly that moment.
- The widget no longer stalls while a batch is processed.
- OpenAI: a banner when your key has no credits left or is invalid, and better sentence times.

## 1.5.0 (2026-12-01)

- The batch window shows the screenshots next to each sentence, and which model transcribed it.
- ⌘V works in text fields, such as the OpenAI key.

## 1.4.1 (2026-12-01)

- Clicking a batch in the Log opens it again.

## 1.4.0 (2026-12-01)

- Click a batch in the Log to read what was said, sentence by sentence.
- Pause responds at once, and the widget stays quick while a batch is processed.
- A Test button checks your OpenAI key.

## 1.3.0 (2026-12-01)

- Transcribe a batch again when the transcript came out wrong: `visual-mode retranscribe <n>`, or the batch
  window.

## 1.2.1 (2026-12-01)

- Batch videos keep their sound for 24 hours, to listen again or transcribe anew.

## 1.2.0 (2026-12-01)

- Choose who transcribes: whisper on your Mac, the Mac's own speech recognition, or OpenAI with your key.
- Whisper makes up less text in silences.

## 1.1.1 (2026-12-01)

- After an update, your agent follows the new skill right away.

## 1.1.0 (2026-12-01)

- The widget and your agent tell you when a new version is out; `visual-mode update` installs it.

## 1.0.6 (2026-11-30)

- An orange Paused badge on the recorded screen.

## 1.0.5 (2026-11-30)

- Batches reach Claude Code again when /visual is started from the plugin.
- Frame and cursor ring turn orange while paused with something not sent.

## 1.0.4 (2026-11-30)

- Works with any app on the screen, not only the browser.

## 1.0.3 (2026-11-30)

- A shorter widget: Deliver picker first, the display as a button next to the gear, and a Log.

## 1.0.2 (2026-11-30)

- The agent's latest message folds away with the batches sent.

## 1.0.1 (2026-11-30)

- Send is now Implement, and the widget shows its version.

## 1.0.0 (2026-11-30)

- /visual as a plugin for Claude Code, Codex and GitHub Copilot.
