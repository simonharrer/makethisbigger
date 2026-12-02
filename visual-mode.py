#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyobjc-framework-Cocoa; sys_platform == 'darwin'",
#   "pyobjc-framework-Quartz; sys_platform == 'darwin'",
#   "pyobjc-framework-AVFoundation; sys_platform == 'darwin'",
#   "pillow",
# ]
# ///
"""visual-mode: record screen + voice + mouse cursor, cut it into batches, hand them to your coding agent.
https://visual-mode.com

A floating widget (Record / Implement / Discard) sits on the screen being recorded. Every batch becomes a
folder with timeline.md: what you said (whisper), where the cursor pointed while you said it
(full frame with a red ring + zoomed crop), clicks, and the end state.

Commands:
  visual-mode app              run widget + recorder in the foreground
  visual-mode launch           start the app in the background (no-op if running)
  visual-mode start|stop|toggle  recording on/off (stop = pause; unsent content is kept)
  visual-mode pause|resume     aliases for stop|start
  visual-mode discard          throw away everything recorded but not sent
  visual-mode screens          list displays (* = selected)
  visual-mode screen <n|name>  record that display (switches immediately when recording); one is always
                           selected: when it is unplugged, another is (a recording of it pauses)
  visual-mode send             cut the current batch and send it to the agent (the Implement button)
  visual-mode send --clipboard  send it, and once processed put it on the clipboard instead of handing it to the
                           agent: one image with the numbered frames and the timeline as text, to paste into a
                           chat (claude.ai, ChatGPT, Cursor, …)
  visual-mode copy [n]         put batch n (default: the latest) on the clipboard the same way
  visual-mode frames <n> --at <0:12 | "words said"> | --from 0:10 --to 0:14  [--count 8] [--full]
                           a closer look: more frames around a moment, from the video a batch keeps for
                           VISUAL_MODE_VIDEO_HOURS (24); prints their paths and one sheet with all of them
  visual-mode show [n]         open the window with batch n (default: the latest): what was said, when, and
                           how it was transcribed (also: click a batch in the widget's Log)
  visual-mode voice [on|off]   record the microphone through macOS voice processing, as calls do (automatic
                           gain, noise suppression, echo cancellation; the system's input only); on by default
  visual-mode call [on|off]    record the sound the Mac plays too (the other people in a call), transcribed as
                           CALL lines next to what you said; on by default
  visual-mode video [n]        play the video of batch n (default: the latest), with sound, while it is kept
                           (VISUAL_MODE_VIDEO_HOURS, 24)
  visual-mode retry <n>        process a failed batch again from the raw video it kept
  visual-mode retranscribe <n> [mac|whisper|openai] [--send]   transcribe batch n again from its kept video
                           (with sound, from visual-mode 1.2.1 on) and make its frames and timeline anew;
                           the first timeline stays as timeline-before.md; --send hands it to the agent again
  visual-mode deliver [pr | main | branch <name or #PR> | none]   where Claude puts each batch's changes: a
                           new pull request per batch from main (default), commits on main, one branch/PR,
                           or none: the batch says nothing about branches, commits or pull requests
  visual-mode workdir [path]   show or set the repository whose pull requests and branches the Deliver picker
                           suggests (launch and watch remember the git repository they run in)
  visual-mode note [on|off|toggle]  show or hide the note on the recorded screen (the frame stays)
  visual-mode compact [on|off|toggle]  make the widget small: only the timer and the three buttons
  visual-mode shortcut [record|send|copy <keys|off>]  system-wide shortcuts for record/pause, send and send
                           to clipboard, e.g.
                           visual-mode shortcut record ctrl+alt+r (applies within a few seconds)
  visual-mode ring [on|off|toggle]  show a red ring around the mouse cursor on screen, like the one in the
                           frames, so that people watching your screen see where you point
  visual-mode audio [<name> | default | none]   show or pick the microphone (part of a name is enough);
                           default = the system's input, none = record without sound
  visual-mode languages [x,y|auto]  show or set the spoken languages (default en,de); others are re-read
                           in the last allowed one (whisper invents foreign text on silence)
  visual-mode model [name]     show or pick the speech model (others are downloaded in the options window)
  visual-mode words [text|off] names and terms to expect: whisper spells them right
  visual-mode speech [mac|whisper|openai]  how speech is transcribed: mac = the Mac's own speech recognition
                           (macOS 26+, fast, weaker with jargon), whisper = whisper.cpp on this Mac (default),
                           openai = OpenAI in the cloud (better with German and jargon; sends the sound to OpenAI,
                           costs per minute)
  visual-mode openai-key [<key>|off|test]  save the OpenAI API key in the Keychain (asks for it when not
                           given); test: try it with one second of silence
  visual-mode options          open the options window (microphone, auto-send, transcription, shortcuts, …)
  visual-mode auto <sec|off>   send automatically every <sec> seconds
  visual-mode say <text>       show a message from the agent in the widget
  visual-mode outcome <n> working|done|question|failed [--pr <link>] [text]   what became of batch n: shown on
                           its row in the widget's log (with a button that opens the pull request) and in its
                           batch window
  visual-mode status           JSON status
  visual-mode watch [--once | --follow]   print one line per ready batch, for the agent to follow; --once
                           ends after the next batch or error (for agents that cannot follow a running
                           command); --follow never ends on its own (the Claude Code plugin's monitor)
  visual-mode skill            is the agent skill installed, and is it this version? (exit status 0 = yes)
  visual-mode skill install [plugin | claude | agents | opencode | <skills folder>]   install or update it: the
                           Claude Code plugin (adds this repository as a marketplace and installs visual-mode from
                           it), Claude Code's personal skills (~/.claude/skills), Codex, Gemini CLI, opencode and
                           others (~/.agents/skills), the opencode 1.x plugin; without a target, wherever it is installed and for every
                           agent found. With the plugin, the skill is updated through Claude Code
  visual-mode skill show       print the skill (for an agent without skill support: read and follow it)
  visual-mode version          this version, and whether a newer one is out (exit status 1 = yes)
  visual-mode update [--force] update to the latest version (main on GitHub): pulls the checkout visual-mode runs
                           from, updates the skill and the plugins (Claude Code: from its marketplace), and restarts
                           the widget unless something is being recorded.
                           launch, watch and the widget tell when a newer version is out (asking GitHub at most
                           every VISUAL_MODE_UPDATE_CHECK_HOURS, 12; 0 = never)
  visual-mode quit             stop the app (unsent content is sent as a recovered batch on next start)

No batch is lost: one recorder runs per recording session and writes 2-second chunks; Send only cuts
by time. Chunks stay in ~/.visual-mode/raw until their batch is processed; a failed batch keeps its
raw video for `retry`; content left by a crash or quit becomes a recovered batch on the next start.
A watchdog restarts a recorder that dies or stalls and the gap is noted in the batch.
Every action is logged to ~/.visual-mode/visual-mode.log.
"""
from __future__ import annotations

import bisect
import difflib
import hashlib
import json
import math
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOME = Path(os.environ.get("VISUAL_MODE_HOME", Path.home() / ".visual-mode"))
# The tool was called screenfeed, then makethisbigger (both until November 2026): take over the data folder of
# an earlier name once. The link left behind keeps the image paths in earlier batches valid.
OLD_HOMES = (Path.home() / ".makethisbigger", Path.home() / ".screenfeed")
if "VISUAL_MODE_HOME" not in os.environ and not HOME.exists():
    for old_home in OLD_HOMES:
        if old_home.is_dir() and not old_home.is_symlink():
            try:
                old_home.rename(HOME)
                old_home.symlink_to(HOME)
            except OSError:
                pass
            break
PORT = int(os.environ.get("VISUAL_MODE_PORT", "47811"))
TOOL_LABEL = "/visual"  # the name the widget shows: what one types in a coding agent to start the tool
MODEL = os.environ.get(
    "VISUAL_MODE_WHISPER_MODEL",
    str(Path.home() / ".local/share/whisper-models/ggml-large-v3-turbo.bin"),
)
LANG = os.environ.get("VISUAL_MODE_LANG", "auto")  # one fixed language; overrides the default list below
DEFAULT_LANGUAGES = os.environ.get("VISUAL_MODE_LANGUAGES", "en,de")
AUDIO = os.environ.get("VISUAL_MODE_AUDIO", "")  # device name, "none", or "" = system default input
FPS = int(os.environ.get("VISUAL_MODE_FPS", "5"))
KEEP_VIDEO = os.environ.get("VISUAL_MODE_KEEP_VIDEO") == "1"  # keep each batch's video, for good
# Otherwise a batch keeps its video (with sound) this many hours, for `visual-mode frames` and to listen again
# (0 = not at all).
VIDEO_HOURS = float(os.environ.get("VISUAL_MODE_VIDEO_HOURS", "24"))
MAX_MOMENTS = int(os.environ.get("VISUAL_MODE_MAX_MOMENTS", "24"))
# The watch ends after this many seconds with no screen picked and nothing unsent (see cmd_watch).
WATCH_IDLE_EXIT = int(os.environ.get("VISUAL_MODE_WATCH_IDLE_EXIT", "600"))
WINDOWS = sys.platform == "win32"  # experimental: see run_app_tk and WindowsPlatform
FFMPEG = shutil.which("ffmpeg") or ("ffmpeg" if WINDOWS else "/opt/homebrew/bin/ffmpeg")


def version() -> str:
    """visual-mode's version: the one of its plugin, which sits next to the script in the repository and the
    installed copy (see CLAUDE.md: raised with every release). Empty when the file is not there."""
    try:
        meta = Path(os.path.realpath(__file__)).parent / "plugins" / "visual-mode" / ".claude-plugin" / "plugin.json"
        return str(json.loads(meta.read_text()).get("version") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def build_info() -> str:
    """What runs, as the widget shows it: the version when there is one, else when it was built."""
    if not VERSION:
        return BUILD_DETAIL
    return f"v{VERSION}{'+' if BUILD_DETAIL.endswith('+') else ''}"  # + = uncommitted changes to the script


def build_detail() -> str:
    """When the running code was built: script mtime, plus git commit (+ if uncommitted changes)."""
    src = Path(os.path.realpath(__file__))
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(src.stat().st_mtime))
    try:
        git = ["git", "-C", str(src.parent)]
        rev = subprocess.run(git + ["rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, timeout=3).stdout.strip()
        dirty = subprocess.run(git + ["status", "--porcelain", "--", src.name], capture_output=True,
                               text=True, timeout=3).stdout.strip()
        if rev:
            return f"build {stamp} · {rev}{'+' if dirty else ''}"
    except (OSError, subprocess.SubprocessError):
        pass
    return f"build {stamp}"


def build_url() -> str:
    """Where the running version is on GitHub: its commit when the script sits in a git checkout with a
    GitHub remote, else the project's page."""
    fallback = "https://github.com/simonharrer/visual-mode"
    try:
        git = ["git", "-C", str(Path(os.path.realpath(__file__)).parent)]
        rev = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True, timeout=3).stdout.strip()
        remote = subprocess.run(git + ["remote", "get-url", "origin"], capture_output=True, text=True,
                                timeout=3).stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", remote)
        if rev and m:
            return f"https://github.com/{m.group(1)}/commit/{rev}"
    except (OSError, subprocess.SubprocessError):
        pass
    return fallback


VERSION = version()
BUILD_DETAIL = build_detail()
BUILD = build_info()
BUILD_URL = build_url()
FFPROBE = shutil.which("ffprobe") or ("ffprobe" if WINDOWS else "/opt/homebrew/bin/ffprobe")
WHISPER = shutil.which("whisper-cli") or ("whisper-cli" if WINDOWS else "/opt/homebrew/bin/whisper-cli")
AUTO_STEPS = [0, 30, 60, 120, 300]
CHUNK_SECONDS = 2  # the recorder writes chunks this long; a batch cut waits at most this for its last one
STALL_SECONDS = 8.0  # recorder captured no frame for this long while recording: the watchdog replaces it
MAX_RESTARTS = 3  # watchdog restarts in a row before recording stops with an error
END_MARGIN = 0.3  # the END STATE frame is taken this long before the cut

READY = HOME / "ready.jsonl"
BATCHES = HOME / "batches"
RAW = HOME / "raw"
CONSUMED = RAW / "consumed_until"
# Screen capture: "sck" (ScreenCaptureKit through the vmcapture helper, which leaves visual-mode's own widget,
# frame and badges out of the picture) or "avfoundation" (ffmpeg alone; records whatever is on screen).
CAPTURE = "gdigrab" if WINDOWS else os.environ.get("VISUAL_MODE_CAPTURE", "sck")
SCK_SOURCE = Path(os.path.realpath(__file__)).parent / "vmcapture.swift"
SCK_BINARY = HOME / "bin" / "vmcapture"
SCK = {"ready": False, "failed": None}  # failed: why the helper cannot be used (then: avfoundation)
# Voice processing (an option): vmvoice records the microphone as calls do, with automatic gain, noise suppression
# and echo cancellation, and hands ffmpeg the sound in place of the raw microphone
VOICE_SOURCE = Path(os.path.realpath(__file__)).parent / "vmvoice.swift"
VOICE_BINARY = HOME / "bin" / "vmvoice"
VOICE = {"ready": False, "failed": None}  # failed: why it cannot be used (then: the raw microphone)
VOICE_RATE = 48000
CALL = {"failed": None}  # why recording the call's sound failed (then: without it)
MAX_CAPTURE_WIDTH = 3840


def now() -> float:
    return time.time()


def fmt_ago(t: float) -> str:
    """How long ago, as the widget shows it: "just now", "1 min ago", "2 h ago". Whole minutes only, so
    that nothing in the widget ticks every second (the recorded-time timer is the only seconds counter)."""
    sec = max(0, int(now() - t))
    if sec < 60:
        return "just now"
    if sec < 3600:
        return f"{sec // 60} min ago"
    return f"{sec // 3600} h ago"


def fmt_dur(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def emit(event: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    with READY.open("a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    log("emit", event=json.dumps(event, ensure_ascii=False)[:300])


# --------------------------------------------------------------------------------------------
# Debug log: one line per action in ~/.visual-mode/visual-mode.log (rotated to .log.1 at 5 MB)
# --------------------------------------------------------------------------------------------

LOG = HOME / "visual-mode.log"
LOG_MAX = 5 * 1024 * 1024
_log_lock = threading.Lock()


def log(msg: str, detail: str | None = None, **fields) -> None:
    """Append `time [thread] msg key=value ...`; `detail` (e.g. a traceback) follows, indented."""
    t = now()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + f".{int(t * 1000) % 1000:03d}"
    parts = [f"{stamp} [{threading.current_thread().name}] {msg}"]
    for k, v in fields.items():
        v = f"{v:.2f}" if isinstance(v, float) else str(v)
        parts.append(f"{k}={json.dumps(v, ensure_ascii=False) if (not v or ' ' in v) else v}")
    text = " ".join(parts) + "\n"
    if detail:
        text += "".join(f"    {line}\n" for line in detail.rstrip().splitlines())
    with _log_lock:
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            if LOG.exists() and LOG.stat().st_size > LOG_MAX:
                LOG.replace(LOG.with_name(LOG.name + ".1"))
            with LOG.open("a") as f:
                f.write(text)
        except OSError:
            pass


def log_exc(msg: str, exc: BaseException, **fields) -> None:
    import traceback

    log(msg, detail="".join(traceback.format_exception(type(exc), exc, exc.__traceback__)), error=f"{type(exc).__name__}: {exc}", **fields)


def _log_uncaught(args: threading.ExceptHookArgs) -> None:
    """Exceptions that end a thread (e.g. a failed Send) would otherwise only reach app.log."""
    if args.exc_value is not None:
        log_exc("UNCAUGHT exception, thread ended", args.exc_value,
                thread=args.thread.name if args.thread else "?")
    threading.__excepthook__(args)


# --------------------------------------------------------------------------------------------
# Recording
# --------------------------------------------------------------------------------------------


WINDOWS_AUDIO = {"at": 0.0, "names": []}


def windows_audio_devices() -> list[str]:
    """Experimental (Windows): the DirectShow audio inputs ffmpeg lists. Asked at most every 10 s."""
    if now() - WINDOWS_AUDIO["at"] < 10:
        return WINDOWS_AUDIO["names"]
    names: list[str] = []
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                           capture_output=True, text=True, errors="replace", timeout=10)
        in_audio = False
        for line in r.stderr.splitlines():
            if "DirectShow audio devices" in line:
                in_audio = True
            elif "DirectShow video devices" in line:
                in_audio = False
            m = re.search(r'"([^"]+)"', line)
            if m and "Alternative name" not in line and (in_audio or "(audio)" in line) and m.group(1) not in names:
                names.append(m.group(1))
    except (OSError, subprocess.SubprocessError):
        pass
    WINDOWS_AUDIO.update(at=now(), names=names)
    return names


def audio_devices() -> list[str]:
    """The names of the microphones and other audio inputs the system offers."""
    if WINDOWS:
        return windows_audio_devices()
    try:
        import AVFoundation as AV

        return [str(d.localizedName()) for d in AV.AVCaptureDevice.devicesWithMediaType_(AV.AVMediaTypeAudio)]
    except Exception:
        return []


def system_audio_device() -> str:
    """The system's default input, or "none"."""
    if WINDOWS:  # DirectShow names no default: the first input stands in for it
        return (windows_audio_devices() or ["none"])[0]
    try:
        import AVFoundation as AV

        d = AV.AVCaptureDevice.defaultDeviceWithMediaType_(AV.AVMediaTypeAudio)
        return str(d.localizedName()) if d else "none"
    except Exception:
        return "none"


def default_audio_device() -> str:
    """The microphone a recording uses: the one picked in the widget or with `visual-mode audio` (if it is
    connected), else VISUAL_MODE_AUDIO, else the system's default input. Read at every recording start,
    so a change needs no restart."""
    picked = str(config_value("audio") or "")
    if picked == "none" or (picked and picked in audio_devices()):
        return picked
    if AUDIO:
        return AUDIO
    return system_audio_device()


def mic_problem(names: list[str] | None = None) -> str | None:
    """For the banner, `visual-mode audio` and the status: the microphone picked is not connected (a recording
    then uses another input, or none), or there is no audio input at all. None when the sound is recorded as
    picked. names: the inputs connected now (default: asked)."""
    picked = str(config_value("audio") or "")
    if picked == "none":
        return None  # no microphone, on purpose
    names = audio_devices() if names is None else names
    if picked and picked not in names:
        instead = AUDIO if AUDIO in names else system_audio_device()
        return (f"Microphone \u201c{picked}\u201d is not connected: " +
                (f"recording uses {instead}" if instead != "none" else "nothing you say is recorded"))
    if not names or default_audio_device() == "none":
        return "No microphone is connected: nothing you say is recorded"
    return None


def media_length(path: Path) -> float:
    """Length of a possibly unfinished (killed) Matroska file: its last packet time over all streams."""
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    ts = [float(x) for x in r.stdout.split() if x.replace(".", "", 1).isdigit()]
    return max(ts, default=0.0)


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def read_consumed() -> float:
    """Wall-clock time up to which recorded content has been processed into batches or discarded."""
    try:
        return float(CONSUMED.read_text().strip())
    except (OSError, ValueError):
        return 0.0


def write_consumed(t: float) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    tmp = CONSUMED.with_name(CONSUMED.name + ".tmp")
    tmp.write_text(f"{t:.3f}")
    tmp.replace(CONSUMED)


def ensure_voice() -> None:
    """Build the vmvoice helper when it is missing or older than its source (about 20 s, once)."""
    if WINDOWS:
        return
    try:
        if not VOICE_SOURCE.exists():
            raise RuntimeError(f"{VOICE_SOURCE} missing")
        if not VOICE_BINARY.exists() or VOICE_BINARY.stat().st_mtime < VOICE_SOURCE.stat().st_mtime:
            VOICE_BINARY.parent.mkdir(parents=True, exist_ok=True)
            log("vmvoice build", source=str(VOICE_SOURCE))
            r = subprocess.run(["xcrun", "swiftc", "-O", "-swift-version", "5", str(VOICE_SOURCE), "-o",
                                str(VOICE_BINARY)], capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"swiftc failed: {(r.stderr or r.stdout)[-300:]}")
        VOICE["ready"] = True
        log("vmvoice ready", binary=str(VOICE_BINARY))
    except Exception as e:  # noqa: BLE001
        VOICE["failed"] = str(e)
        log_exc("vmvoice unavailable, recording the microphone as it is", e)


def voice_processing() -> bool:
    """Whether the microphone is recorded through voice processing (`visual-mode voice on|off`, the options).
    On unless turned off."""
    return bool(config_value("voice_processing", True))


def call_recording() -> bool:
    """Whether the sound the Mac plays (the others in a call) is recorded too (`visual-mode call on|off`, the
    options). On unless turned off."""
    return bool(config_value("call_audio", True)) and not WINDOWS


def call_problem() -> str | None:
    """Why the call's sound cannot be recorded now (None: it can, or it is off)."""
    if not call_recording():
        return None
    if CALL["failed"]:
        return f"recording the call failed ({CALL['failed'][:120]})"
    if VOICE["failed"] and not VOICE_BINARY.exists():
        return f"its helper could not be built ({VOICE['failed'][:120]})"
    if not VOICE["ready"]:
        return "its helper is being built"
    return None


def voice_problem_for(audio: str, system: str | None = None) -> str | None:
    """Why a recording from microphone audio cannot use voice processing now (None: it can, or it is off). macOS
    does it only for the system's input: another microphone is recorded as it is."""
    if not voice_processing() or audio == "none" or WINDOWS:
        return None
    if VOICE["failed"]:
        return f"voice processing failed ({VOICE['failed'][:120]})"
    if not VOICE["ready"]:
        return "voice processing is not ready yet (its helper is being built)"
    system = system_audio_device() if system is None else system
    if audio != system:
        return (f"voice processing needs the system's input ({system}): pick {audio} in System Settings → Sound "
                f"→ Input, or pick the system's input here")
    return None


def ensure_sck() -> None:
    """Build the vmcapture helper when it is missing or older than its source (about 25 s, once)."""
    if CAPTURE != "sck" or WINDOWS:
        return
    try:
        if not SCK_SOURCE.exists():
            raise RuntimeError(f"{SCK_SOURCE} missing")
        if not SCK_BINARY.exists() or SCK_BINARY.stat().st_mtime < SCK_SOURCE.stat().st_mtime:
            SCK_BINARY.parent.mkdir(parents=True, exist_ok=True)
            log("vmcapture build", source=str(SCK_SOURCE))
            r = subprocess.run(["xcrun", "swiftc", "-O", "-swift-version", "5", str(SCK_SOURCE), "-o", str(SCK_BINARY)],
                               capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"swiftc failed: {(r.stderr or r.stdout)[-300:]}")
        SCK["ready"] = True
        log("vmcapture ready", binary=str(SCK_BINARY))
    except Exception as e:  # noqa: BLE001
        SCK["failed"] = str(e)
        log_exc("vmcapture unavailable, recording with avfoundation (visual-mode itself shows in the video)", e)


SETTINGS_PANES = {
    "screen": "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture",
    "microphone": "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
    "quiet": "x-apple.systempreferences:com.apple.Sound-Settings.extension",  # Sound, with the input volume
}


def permission_problems() -> list[dict]:
    """What keeps visual-mode from recording properly, for the widget's banner: missing Screen Recording or
    Microphone permission (granted to the app visual-mode was started from, e.g. the terminal), or a
    ScreenCaptureKit helper that cannot capture."""
    problems = []
    if WINDOWS:  # no permission system to ask; only the skill check applies
        try:
            skill = skill_problem()
        except OSError:
            skill = None
        if skill:
            return [{"kind": "skill", "text": skill}]
        update = update_problem()
        return [{"kind": "update", "text": update}] if update else []
    try:
        import Quartz

        if not Quartz.CGPreflightScreenCaptureAccess():
            problems.append({"kind": "screen", "text": "Allow Screen Recording for the app visual-mode runs in"})
    except Exception as e:  # noqa: BLE001
        log("permission check failed", what="screen", error=repr(e))
    if default_audio_device() != "none":
        try:
            import AVFoundation as AV

            # 3 = authorized; 0 = not asked yet (the first recording asks), 1/2 = restricted/denied
            if AV.AVCaptureDevice.authorizationStatusForMediaType_(AV.AVMediaTypeAudio) in (1, 2):
                problems.append({"kind": "microphone", "text": "Allow the Microphone for the app visual-mode runs in"})
        except Exception as e:  # noqa: BLE001
            log("permission check failed", what="microphone", error=repr(e))
    try:
        mic = mic_problem()
    except Exception as e:  # noqa: BLE001
        mic = None
        log("microphone check failed", error=repr(e))
    if mic and not any(p["kind"] == "microphone" for p in problems):
        problems.append({"kind": "mic", "text": mic})
    if not mic and not problems:
        try:
            quiet = voice_problem()
        except Exception as e:  # noqa: BLE001
            quiet = None
            log("voice check failed", error=repr(e))
        if quiet:
            problems.append({"kind": "quiet", "text": quiet})
    try:
        blocked = picked_speech() == "openai" and openai_key() and openai_blocked()
    except Exception as e:  # noqa: BLE001
        blocked = ""
        log("openai check failed", error=repr(e))
    if blocked:
        problems.append({"kind": "openai", "text": f"OpenAI: {blocked}, using whisper. Test the key when fixed"})
    if SCK["failed"] and not problems:
        problems.append({"kind": "screen", "text": "Screen capture falls back: visual-mode shows in the video"})
    if not problems:
        try:
            skill = skill_problem()
        except OSError:
            skill = None
        if skill:
            problems.append({"kind": "skill", "text": skill})
    if not problems:
        update = update_problem()
        if update:
            problems.append({"kind": "update", "text": update})
    return problems


def capture_size(screen: dict) -> tuple[int, int]:
    """The display in pixels, at most MAX_CAPTURE_WIDTH wide, even sizes (H.264 needs them)."""
    _, _, w, h = screen["frame"]
    scale = float(screen.get("scale") or 1.0)
    pw, ph = w * scale, h * scale
    if pw > MAX_CAPTURE_WIDTH:
        pw, ph = MAX_CAPTURE_WIDTH, ph * MAX_CAPTURE_WIDTH / pw
    return int(pw) // 2 * 2, int(ph) // 2 * 2


class Recorder:
    """One ffmpeg for one recording session: from Rec until Pause, a screen switch or a recorder failure.

    It writes CHUNK_SECONDS-long chunks and lists each finished one in chunks.csv. Sending a batch only
    cuts by time and never stops or starts the recorder, so a batch cannot be lost to a recorder that fails
    to stop or to start. Chunks stay on disk until every batch that uses them has been processed (or the
    content was discarded), so a crash, a quit or a failed processing step loses nothing either. Only one
    recorder runs at a time: a second capture of the same screen and microphone can hang.
    """

    def __init__(self, screen: dict, audio: str, folder: Path | None = None):
        if folder is None:
            stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{int(now() * 1000) % 1000:03d}"
            folder = RAW / f"rec-{stamp}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "meta.json").write_text(json.dumps({"screen": screen, "audio": audio}))
        self.dir = folder
        self.name = folder.name
        self.screen = screen
        self.audio = audio
        self.proc: subprocess.Popen | None = None
        self.helper: subprocess.Popen | None = None  # vmcapture, when capturing with ScreenCaptureKit
        self.voice: subprocess.Popen | None = None  # vmvoice, when the microphone goes through voice processing
        self.voice_note: str | None = None  # why voice processing is not used though it is on
        self.call: subprocess.Popen | None = None  # vmvoice --call, recording the sound the Mac plays
        self.call_on = False  # this recorder's chunks have a second sound track, the call
        self.call_note: str | None = None  # why the call is not recorded though it is on
        self._clock = 0.0  # with a sound helper: the wall-clock time of the recording's time 0 (see clock)
        self._prepared: tuple | None = None  # the sound helpers' (pipe, start), once prepare ran
        self.capture = "avfoundation"
        self.started_at = now()
        self.stopped_at: float | None = None
        self.origin: float | None = None  # wall-clock time of stream time 0
        self.seen_frames = 0  # watchdog: frames captured when last checked, and when that last grew
        self.grew_at = now()
        self.warned = False

    @classmethod
    def load(cls, folder: Path) -> "Recorder":
        """A recorder folder left by an earlier run (crash or quit), for recovery."""
        meta = json.loads((folder / "meta.json").read_text())
        r = cls(meta["screen"], meta["audio"], folder)
        r.call_on = bool(meta.get("call"))
        r.started_at = (folder / "meta.json").stat().st_mtime  # written when the recorder started
        ch = r.chunks(partial=True)
        r.started_at = ch[0]["start"] if ch else folder.stat().st_mtime
        r.stopped_at = ch[-1]["end"] if ch else r.started_at
        return r

    def start_windows(self) -> None:
        """Experimental (Windows): ffmpeg's gdigrab for the display and DirectShow for the microphone.
        visual-mode's own window is asked to stay out of captures (see WindowsPlatform)."""
        x, y, w, h = self.screen["pixels"]
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "warning", "-nostats", "-y",
               "-f", "gdigrab", "-framerate", str(FPS), "-draw_mouse", "1",
               "-offset_x", str(x), "-offset_y", str(y), "-video_size", f"{w}x{h}", "-i", "desktop"]
        if self.audio != "none":
            cmd += ["-f", "dshow", "-i", f"audio={self.audio}"]
        cmd += ["-vf", f"fps={FPS},scale='min(3840,trunc(iw/2)*2)':-2", "-c:v", "libx264", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-b:v", "5M", "-g", str(FPS * CHUNK_SECONDS)]
        if self.audio != "none":
            cmd += ["-c:a", "aac", "-b:a", "96k", "-ac", "1"]
        cmd += [
            "-f", "segment", "-segment_time", str(CHUNK_SECONDS), "-segment_format", "matroska",
            "-reset_timestamps", "1", "-segment_list", str(self.dir / "chunks.csv"),
            "-segment_list_type", "csv", "-segment_list_flags", "+live",
            str(self.dir / "chunk-%05d.mkv"),
            "-progress", str(self.dir / "progress.txt"), "-stats_period", "1",
        ]
        self.capture = "gdigrab"
        self.started_at = self.grew_at = now()
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=(self.dir / "ffmpeg.log").open("w"))
        log("recorder start", rec=self.name, pid=self.proc.pid, capture="gdigrab", size=f"{w}x{h}",
            screen=f"{self.screen['index']}:{self.screen.get('label', '')}", audio=self.audio)

    def start(self) -> None:
        if WINDOWS:
            return self.start_windows()
        if CAPTURE == "sck" and SCK["ready"] and not SCK["failed"] and self.screen.get("id") is not None:
            return self.start_sck()
        sound = self.sound_inputs(screen_input=True)
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "warning", "-nostats", "-y",
            # On some macOS versions AVFoundation hands out screen frames with pts 0 (and ignores
            # -framerate); without wall-clock timestamps the video time barely advances and no chunk is
            # ever finished. fps= then brings the frame rate down to FPS.
            "-use_wallclock_as_timestamps", "1", *sound["timed"],
            "-f", "avfoundation", "-capture_cursor", "1", "-capture_mouse_clicks", "1",
            "-framerate", str(FPS),
            "-i", f"Capture screen {self.screen['index']}:{sound['screen_audio']}",
            *sound["args"],
            "-vf", f"fps={FPS},scale='min(3840,iw)':-2",
            "-c:v", "h264_videotoolbox", "-b:v", "5M", "-g", str(FPS * CHUNK_SECONDS),
            *sound["codec"],
            "-f", "segment", "-segment_time", str(CHUNK_SECONDS), "-segment_format", "matroska",
            "-reset_timestamps", "1", "-segment_list", str(self.dir / "chunks.csv"),
            "-segment_list_type", "csv", "-segment_list_flags", "+live",
            str(self.dir / "chunk-%05d.mkv"),
            # frame counter once a second: the watchdog's sign of life, whatever the muxer buffers
            "-progress", str(self.dir / "progress.txt"), "-stats_period", "1",
        ]
        self.started_at = self.grew_at = now()
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=(self.dir / "ffmpeg.log").open("w"), pass_fds=sound["fds"],
        )
        for fd in sound["fds"]:
            os.close(fd)
        log("recorder start", rec=self.name, pid=self.proc.pid,
            screen=f"{self.screen['index']}:{self.screen.get('label', '')}", audio=self.audio,
            voice_processing=self.voice is not None, call=self.call_on)
        self.save_meta()

    def sound_inputs(self, screen_input: bool) -> dict:
        """ffmpeg's sound inputs, after the picture's (input 0): the microphone (raw, or through voice processing)
        and, with "record the call" on, the sound the Mac plays. screen_input: the picture comes from
        avfoundation, which can bring the raw microphone in the same input (as before vmvoice).
        Returns {"args": inputs and -map, "fds": pipes to pass, "timed": the picture's clock options,
        "screen_audio": the audio part of the avfoundation screen input, "codec": the sound's encoding}."""
        self.prepare()
        voice, call = self._prepared
        self.call_on = call is not None
        mic = self.audio != "none"
        codec = ["-c:a", "aac", "-b:a", "96k", "-ac", "1"] if (mic or call) else []
        if not voice and not call:  # as before: the raw microphone, timed by the wall clock
            if screen_input or not mic:
                return {"args": [], "fds": [], "timed": [], "screen_audio": self.audio, "codec": codec}
            return {"args": ["-use_wallclock_as_timestamps", "1", "-f", "avfoundation", "-i", f":{self.audio}",
                             "-map", "0:v", "-map", "1:a"],
                    "fds": [], "timed": [], "screen_audio": "none", "codec": codec}
        # One clock for all: time 0 is when the first sound helper started; pipes are timed by counting samples
        # from their start, the picture and a raw microphone by the wall clock (see clock)
        self._clock = min(x[1] for x in (voice, call) if x)
        args, fds, maps, n = [], [], ["-map", "0:v"], 1

        def pipe(fd: int, start: float) -> list[str]:
            # /dev/fd/N, not pipe:N: with an input called pipe:… ffmpeg stops listening for q, and could not be
            # stopped
            return ["-itsoffset", f"{start - self._clock:.6f}", "-f", "s16le", "-ar", str(VOICE_RATE), "-ac", "1",
                    "-i", f"/dev/fd/{fd}"]

        if voice:
            args += pipe(*voice)
            fds.append(voice[0])
        elif mic:
            args += ["-use_wallclock_as_timestamps", "1", "-itsoffset", self.clock(), "-f", "avfoundation",
                     "-i", f":{self.audio}"]
        if mic:
            maps += ["-map", f"{n}:a", "-metadata:s:a:0", "title=microphone"]
            n += 1
        if call:
            args += pipe(*call)
            fds.append(call[0])
            maps += ["-map", f"{n}:a", f"-metadata:s:a:{n - 1}", "title=call"]
        return {"args": args + maps, "fds": fds, "timed": ["-copyts", "-itsoffset", self.clock()],
                "screen_audio": "none", "codec": codec}

    def prepare(self) -> None:
        """Start the sound helpers (vmvoice for the microphone, vmvoice --call for the call) and wait until they
        record: about 2 s with voice processing. start() does it if it was not done; a recorder that replaces
        another prepares while the old one still records, so that nothing said in between is lost. Not under the
        controller's lock: the widget would stand still meanwhile."""
        if self._prepared is None:
            voice = self.start_voice() if self.audio != "none" and not WINDOWS else None
            call = self.start_call() if not WINDOWS else None
            self._prepared = (voice, call)

    def start_helper(self, kind: str, args: list[str]) -> tuple[subprocess.Popen, int, float] | None:
        """Start vmvoice (kind "vmvoice", the microphone; "vmcall", the Mac's sound) writing into a pipe, and wait
        until it records (about 2 s, so that no word is lost). (process, the pipe's reading end, when its first
        sample was recorded), or None when it failed (its log says why)."""
        read, write = os.pipe()
        proc = subprocess.Popen([str(VOICE_BINARY), *args, "--rate", str(VOICE_RATE)], stdin=subprocess.DEVNULL,
                                stdout=write, stderr=(self.dir / f"{kind}.log").open("w"))
        os.close(write)
        deadline = now() + 6
        first = None
        while now() < deadline and proc.poll() is None and first is None:
            time.sleep(0.05)
            m = re.search(r"first sound at (\d+\.\d+)", self.helper_log(kind))
            first = float(m.group(1)) if m else None
        if proc.poll() is not None or first is None:
            proc.kill()
            proc.wait()
            os.close(read)
            return None
        return proc, read, first

    def start_voice(self) -> tuple[int, float] | None:
        """With voice processing on: vmvoice records the microphone. (pipe, start) for sound_inputs; None: record
        the microphone as it is (voice processing off, not possible, or failed: voice_note says why)."""
        self.voice_note = voice_problem_for(self.audio)
        if not voice_processing() or self.audio == "none" or self.voice_note:
            if self.voice_note:
                log("voice processing not used", rec=self.name, why=self.voice_note)
            return None
        started = self.start_helper("vmvoice", [])
        if not started:
            why = self.helper_log("vmvoice") or "vmvoice did not start"
            VOICE["failed"] = why
            self.voice_note = f"voice processing failed ({why[:120]})"
            log("vmvoice failed, recording the microphone as it is", rec=self.name, error=why)
            return None
        self.voice, read, first = started
        return read, first

    def start_call(self) -> tuple[int, float] | None:
        """With "record the call" on: vmvoice --call records the sound the Mac plays (the others in a call), as a
        track of its own. (pipe, start) for sound_inputs, or None."""
        self.call_note = call_problem()
        if not call_recording() or self.call_note:
            if self.call_note:
                log("call not recorded", rec=self.name, why=self.call_note)
            return None
        started = self.start_helper("vmcall", ["--call", "--exclude-pid", str(os.getpid())])
        if not started:
            why = self.helper_log("vmcall") or "vmvoice --call did not start"
            CALL["failed"] = why
            self.call_note = f"recording the call failed ({why[:120]})"
            log("recording the call failed", rec=self.name, error=why)
            return None
        self.call, read, first = started
        return read, first

    def clock(self) -> str:
        """With a sound helper, the recording's time 0 is when the first helper started recording; a pipe's sound
        is timed by counting samples from its own start, the picture (and a raw microphone) keep their wall-clock
        times counted from time 0 (-copyts, -itsoffset). ffmpeg cannot tell when raw sound from a pipe starts:
        without this, it would start the sound and the picture together, a second or more apart."""
        return f"{-self._clock:.6f}"

    def helper_log(self, kind: str) -> str:
        try:
            return " | ".join((self.dir / f"{kind}.log").read_text(errors="replace").strip().splitlines()[-2:])
        except OSError:
            return ""

    def voice_tail(self) -> str:
        return self.helper_log("vmvoice")

    def start_sck(self) -> None:
        """ScreenCaptureKit: vmcapture writes raw frames into a FIFO that ffmpeg reads, without visual-mode's
        own windows; ffmpeg adds the microphone and cuts the chunks as before."""
        self.capture = "sck"
        width, height = capture_size(self.screen)
        fifo = self.dir / "screen.fifo"
        if not fifo.exists():
            os.mkfifo(fifo)
        sound = self.sound_inputs(screen_input=False)
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "warning", "-nostats", "-y",
            "-use_wallclock_as_timestamps", "1", *sound["timed"],
            "-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{width}x{height}", "-framerate", str(FPS),
            "-i", str(fifo),
            *sound["args"],
            "-vf", f"fps={FPS}", "-c:v", "h264_videotoolbox", "-b:v", "5M", "-g", str(FPS * CHUNK_SECONDS),
            *sound["codec"],
            "-f", "segment", "-segment_time", str(CHUNK_SECONDS), "-segment_format", "matroska",
            "-reset_timestamps", "1", "-segment_list", str(self.dir / "chunks.csv"),
            "-segment_list_type", "csv", "-segment_list_flags", "+live",
            str(self.dir / "chunk-%05d.mkv"),
            "-progress", str(self.dir / "progress.txt"), "-stats_period", "1",
        ]
        self.started_at = self.grew_at = now()
        # ffmpeg first: opening the FIFO for writing waits until a reader has it open.
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=(self.dir / "ffmpeg.log").open("w"), pass_fds=sound["fds"])
        for fd in sound["fds"]:
            os.close(fd)
        self.helper = subprocess.Popen(
            [str(SCK_BINARY), "--display", str(self.screen["id"]), "--width", str(width), "--height", str(height),
             "--fps", str(FPS), "--exclude-pid", str(os.getpid()), "--out", str(fifo)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=(self.dir / "vmcapture.log").open("w"))
        log("recorder start", rec=self.name, pid=self.proc.pid, helper=self.helper.pid, capture="sck",
            size=f"{width}x{height}", screen=f"{self.screen['id']}:{self.screen.get('label', '')}", audio=self.audio,
            voice_processing=self.voice is not None, call=self.call_on)
        self.save_meta()

    def save_meta(self) -> None:
        """meta.json with what this recorder records (for recovery after a crash)."""
        try:
            (self.dir / "meta.json").write_text(json.dumps({"screen": self.screen, "audio": self.audio,
                                                            "call": self.call_on}))
        except OSError:
            pass

    def alive(self) -> bool:
        if (self.voice is not None and self.voice.poll() is not None and self.stopped_at is None
                and self.proc is not None and self.proc.poll() is None):  # (ffmpeg gone first: not vmvoice's fault)
            # the sound stopped (a device change it could not follow): the watchdog starts a new recorder, which
            # records the microphone as it is
            VOICE["failed"] = self.voice_tail() or f"vmvoice exited with {self.voice.returncode}"
            log("vmvoice ended, recording the microphone as it is from the next recorder", rec=self.name,
                error=VOICE["failed"])
            return False
        if (self.call is not None and self.call.poll() is not None and self.stopped_at is None
                and self.proc is not None and self.proc.poll() is None):
            CALL["failed"] = self.helper_log("vmcall") or f"vmvoice --call exited with {self.call.returncode}"
            log("recording the call ended, the next recorder goes on without it", rec=self.name,
                error=CALL["failed"])
            return False
        if self.helper is not None and self.helper.poll() is not None:
            if self.helper.returncode != 0 and not SCK["failed"] and self.stopped_at is None:
                # cannot capture (e.g. no permission): every later recorder falls back to avfoundation.
                # A helper that was stopped on purpose (pause, screen switch) may end with a signal: no failure.
                SCK["failed"] = self.helper_tail() or f"vmcapture exited with {self.helper.returncode}"
                log("vmcapture failed, falling back to avfoundation", rec=self.name, error=SCK["failed"])
            return False
        return bool(self.proc and self.proc.poll() is None)

    def helper_tail(self) -> str:
        try:
            return " | ".join((self.dir / "vmcapture.log").read_text(errors="replace").strip().splitlines()[-2:])
        except OSError:
            return ""

    def chunks(self, partial: bool = False) -> list[dict]:
        """Chunks still on disk, oldest first, as {path, start, end} in wall-clock time. Finished chunks
        only, unless `partial`: then also chunk files ffmpeg never listed (the one being written, or the
        last one of a killed recorder), timed from their packets; those are never thrown away unread.

        A chunk file is last written when the chunk is finished, so its mtime minus its end in stream time is
        the wall-clock time of stream time 0 plus a small write latency; the smallest value seen is the best
        estimate of the origin.
        """
        try:
            rows = (self.dir / "chunks.csv").read_text().splitlines()
        except OSError:
            return []
        out = []
        for row in rows:
            cols = row.rsplit(",", 2)
            if len(cols) != 3:
                continue
            p = Path(cols[0]) if os.path.isabs(cols[0]) else self.dir / cols[0]
            try:
                a, b, m = float(cols[1]), float(cols[2]), p.stat().st_mtime
            except (OSError, ValueError):
                continue  # deleted (consumed) or not a chunk line
            self.origin = m - b if self.origin is None else min(self.origin, m - b)
            out.append((p, a, b))
        if self.origin is not None and self.origin - self.started_at > 2 * CHUNK_SECONDS + 3:
            # packet times far behind the wall clock (pts 0 from the capture): time chunks by when written
            res, at = [], self.started_at
            for p, a, b in out:
                end = max(at + (b - a), p.stat().st_mtime)
                res.append({"path": str(p), "start": at, "end": end})
                at = end
        else:
            res = [{"path": str(p), "start": self.origin + a, "end": self.origin + b} for p, a, b in out]
        if partial:
            listed = {Path(c["path"]).name for c in res}
            at = res[-1]["end"] if res else self.started_at
            for p in sorted(self.dir.glob("chunk-*.mkv")):
                if p.name in listed or p.stat().st_size == 0:
                    continue
                dur = media_length(p)
                if dur <= 0:
                    log("unreadable unlisted chunk kept", rec=self.name, chunk=p.name, bytes=p.stat().st_size)
                    continue
                # its packet times can be wrong (pts 0 from the capture); when it was last written is not
                end = max(at + dur, p.stat().st_mtime)
                res.append({"path": str(p), "start": at, "end": end, "partial": True})
                at = end
        return res

    def frames_captured(self) -> int:
        """Frames ffmpeg has encoded so far (from its -progress output), 0 before the first report."""
        try:
            with (self.dir / "progress.txt").open("rb") as f:
                f.seek(max(0, f.seek(0, 2) - 600))
                tail = f.read().decode(errors="replace")
        except OSError:
            return 0
        # frames encoded plus frames dropped: input still arriving is the sign of life
        last = lambda key: int((re.findall(rf"^{key}=(\d+)", tail, re.M) or ["0"])[-1])  # noqa: E731
        return last("frame") + last("drop_frames")

    def last_chunk_at(self) -> float:
        """When the newest chunk was finished; before the first one, when the recorder started."""
        try:
            return max(self.started_at, (self.dir / "chunks.csv").stat().st_mtime)
        except OSError:
            return self.started_at

    def stop(self) -> None:
        """Stop ffmpeg: q (finishes the current chunk), then SIGTERM, then SIGKILL. Never raises: at worst
        the chunk being written (CHUNK_SECONDS) is lost; everything before it is on disk already."""
        self.stopped_at = self.stopped_at or now()
        h = self.helper
        if h is not None and h.poll() is None:
            # Without new frames ffmpeg finishes the video at once; q below then ends the microphone.
            h.terminate()
            try:
                h.wait(timeout=3)
            except subprocess.TimeoutExpired:
                h.kill()
        self.stop_voice()  # its sound ends with the picture (ffmpeg does not stop on q while it waits for the pipe)
        p = self.proc
        if not p or p.poll() is not None:
            log("recorder stop: already ended", rec=self.name, exit=p.returncode if p else None)
            self.stop_voice()
            return
        log("recorder stop requested", rec=self.name, pid=p.pid, chunks=len(self.chunks()))
        try:
            p.stdin.write(b"q")
            p.stdin.flush()
        except Exception as e:  # noqa: BLE001
            log("recorder stop: sending q failed", rec=self.name, error=repr(e))
        for how, timeout in (("q", 6), ("SIGTERM", 3), ("SIGKILL", 3)):
            if how == "SIGTERM":
                p.terminate()
            elif how == "SIGKILL":
                p.kill()
            try:
                p.wait(timeout=timeout)
                break
            except subprocess.TimeoutExpired:
                log(f"recorder ignored {how} for {timeout}s", rec=self.name, pid=p.pid,
                    ffmpeg=self.log_tail())
        log("recorder stopped", rec=self.name, pid=p.pid, exit=p.returncode, chunks=len(self.chunks()),
            took=now() - self.stopped_at)
        self.stop_voice()

    def stop_voice(self) -> None:
        """End the sound helpers: each stops recording, writes the sound it still holds into its pipe (a second or
        two that ffmpeg has not read yet), and exits; ffmpeg then has the sound up to the end."""
        helpers = [v for v in (self.voice, self.call) if v is not None and v.poll() is None]
        for v in helpers:
            v.terminate()
        for v in helpers:
            try:
                v.wait(timeout=4)
            except subprocess.TimeoutExpired:
                v.kill()

    def log_tail(self) -> str:
        try:
            return " | ".join((self.dir / "ffmpeg.log").read_text(errors="replace").strip().splitlines()[-3:])
        except Exception:  # noqa: BLE001
            return ""

    def delete_chunks_until(self, t: float) -> int:
        n = 0
        for c in self.chunks(partial=not self.alive()):
            if c["end"] <= t + 0.01:
                Path(c["path"]).unlink(missing_ok=True)
                n += 1
        return n


class Clip:
    """The chunks of one recorder that a batch covers, joined into one file: what transcription and frame
    rendering read. Wall clock = actual_start + offset in the file."""

    def __init__(self, path: Path, screen: dict, audio: str, actual_start: float, duration: float,
                 clip_from: float, clip_to: float, capture: str | None = None, call: bool = False):
        self.path, self.screen, self.audio = path, screen, audio
        self.call = call  # a second sound track (or the only one, without a microphone): the call's sound
        self.capture = capture  # sck, avfoundation or gdigrab: how the screen was captured
        self.lag = 0.0  # how many seconds the picture runs behind the wall clock (see video_lag)
        self.actual_start, self.duration = actual_start, duration
        self.clip_from, self.clip_to = clip_from, clip_to


class Controller:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.recording = False
        self.rec: Recorder | None = None  # the running recorder
        self.recorders: list[Recorder] = []  # recorders whose chunks are not all consumed yet
        self.rec_since: float | None = None  # start of content not yet sent (the last cut)
        self.restarting = False  # a recorder is being replaced (screen switch or watchdog)
        self.stopping: threading.Thread | None = None  # a paused recorder finishing its last chunk
        self.restarts = 0  # watchdog restarts in a row without a new chunk
        self.next_watch = 0.0
        self.auto = 0
        self.next_auto: float | None = None
        self.sending = False  # kept for the widget; sending is instant now
        self.samples: deque = deque()  # (t, x, y, buttons, in_widget)
        self.apps: deque = deque()  # (t, frontmost app name)
        self.screen: dict | None = None  # the selected screen (recorded on next start / now)
        self.screens: list[dict] = []  # all connected screens, refreshed by the UI
        self.flash_until = 0.0  # show "this screen will be recorded" preview until then
        self.widget_frame = (0, 0, 0, 0)
        self.status = "Ready"
        self.claude_msg = ""
        self.claude_msg_at: float | None = None
        self.ui_tick_at: float | None = None  # the widget's last refresh: a frozen widget shows here
        self.permission_problems: list[dict] = []  # checked by the widget every few seconds
        self.last_batch: dict | None = None
        self.history: deque = deque(maxlen=20)  # newest first: sent batches and their fate
        self.busy = 0
        self.child: subprocess.Popen | None = None  # the process making the current batch (Controller._process)
        self.quitting = False  # set by shutdown: a batch it stops is made again at the next start
        self.starting = False  # a recorder is being started (Record or Resume): about 2 s with voice processing
        self.want_options = False  # `visual-mode options`: the widget shows the options window
        self.want_batch: int | None = None  # `visual-mode show <n>`: the widget shows the batch window
        self.jobs: queue.Queue = queue.Queue()
        self._recover()
        self.next_expire = now() + EXPIRE_EVERY  # and at once:
        threading.Thread(target=expire_videos, daemon=True, name="expire-videos").start()
        threading.Thread(target=self._worker, daemon=True, name="worker").start()


    def _recover(self) -> None:
        """Recorded content of an earlier run that never made it into a processed batch (crash, quit,
        processing interrupted) becomes a batch now instead of being deleted."""
        if not RAW.exists():
            return
        for p in RAW.glob("seg-*"):  # files of the old one-recorder-per-batch format
            log("old raw file deleted", file=p.name)
            p.unlink(missing_ok=True)
        consumed = read_consumed()
        recs = []
        for folder in sorted(RAW.glob("rec-*")):
            try:
                r = Recorder.load(folder)
            except Exception as e:  # noqa: BLE001
                log_exc("recover: unreadable recorder folder, kept as is", e, rec=folder.name)
                continue
            if any(c["end"] > consumed + 0.5 for c in r.chunks(partial=True)):
                recs.append(r)
            else:
                log("recover: nothing unsent, folder removed", rec=folder.name)
                shutil.rmtree(folder, ignore_errors=True)
        log("recover", consumed=consumed, recorders=",".join(r.name for r in recs) or "none")
        if recs:
            self.recorders = recs
            t0 = max(consumed, min(r.started_at for r in recs))
            t1 = max(r.stopped_at or r.started_at for r in recs)
            self.rec_since = t1
            no = self._queue(t0, t1, manual=True, samples=[], apps=[], recovered=True)
            self.status = f"Batch {no}: recovered from last run, processing…"

    # -- recording control ---------------------------------------------------------------

    def _recorded(self, t0: float, t1: float) -> float:
        """Seconds recorded between t0 and t1, over all recorders."""
        total = 0.0
        for r in self.recorders:
            a, b = max(t0, r.started_at), min(t1, r.stopped_at or now())
            total += max(0.0, b - a)
        return total

    def start(self) -> dict:
        log("action start", recording=self.recording, screen=self.screen and self.screen["label"])
        self.wait_stopped()  # Resume right after Pause: one recorder at a time
        while self.restarting:
            time.sleep(0.05)
        with self.lock:
            if self.recording or self.starting:
                return self.state()
            if not self.screen:
                self.status = "No screen selected · pick one to record"
                return {"ok": False, "error": "no screen selected"}
            fresh = not self.has_unsent()
            self.starting = True
            screen = self.screen
        # outside the lock: starting takes about 2 s with voice processing, and the widget refreshes meanwhile
        # (it shows Starting…); Pause waits until it is done
        rec = Recorder(screen, default_audio_device())
        try:
            rec.prepare()
            rec.start()
        except Exception:
            rec.stop_voice()
            with self.lock:
                self.starting = False
            raise
        with self.lock:
            self.starting = False
            self.rec = rec
            self.recorders.append(rec)
            self.recording = True
            self.restarts = 0
            if fresh or self.rec_since is None:
                self.rec_since = rec.started_at
            if self.auto:
                self.next_auto = now() + self.auto
            self.status = f"Recording {self.screen['label']} · mic: {rec.audio}"
            picked = str(config_value("audio") or "")
            if picked and picked != "none" and picked != rec.audio:
                self.status = f"Recording with {rec.audio}: {picked} is not connected"
                log("microphone not connected, using another", picked=picked, using=rec.audio)
            elif rec.voice_note:
                self.status = f"Recording {self.screen['label']} · mic: {rec.audio}, without {rec.voice_note}"
            elif rec.call_note:
                self.status = f"Recording {self.screen['label']} · mic: {rec.audio}, without the call: {rec.call_note}"
            elif rec.voice or rec.call_on:
                self.status = (f"Recording {self.screen['label']} · mic: {rec.audio}"
                               + (", voice processing" if rec.voice else "") + (" · and the call" if rec.call_on else ""))
        return self.state()

    def stop(self) -> dict:
        """Pause at once: the recorder finishes its last chunk in the background (up to 2 s). A batch sent
        meanwhile waits for that chunk (see _parts); Resume and quitting wait for the recorder to end."""
        log("action stop (pause)", recording=self.recording)
        while self.restarting or self.starting:
            time.sleep(0.05)
        with self.lock:
            if not self.recording:
                return self.state()
            rec, self.rec, self.recording, self.next_auto = self.rec, None, False, None
            rec.stopped_at = rec.stopped_at or now()  # the unsent time stops growing now, not when ffmpeg ends
            self.status = "Paused"
        self.stopping = threading.Thread(target=rec.stop, daemon=True, name=f"stop-{rec.name}")
        self.stopping.start()
        return self.state()

    def wait_stopped(self) -> None:
        """Wait for a recorder that is still finishing its last chunk after a pause."""
        stopping = getattr(self, "stopping", None)
        if stopping is not None and stopping.is_alive():
            stopping.join(timeout=15)

    def toggle(self) -> dict:
        return self.stop() if self.recording else self.start()

    def unsent_seconds(self) -> float:
        """Recorded (not wall-clock) seconds not yet sent; does not grow while paused."""
        return self._recorded(self.rec_since, now()) if self.rec_since is not None else 0.0

    def has_unsent(self) -> bool:
        return bool(self.recording or self.unsent_seconds() > 0.3)

    def paused_with_unsent(self) -> bool:
        return not self.recording and self.unsent_seconds() > 0.3

    def discard(self) -> dict:
        """Throw away everything not yet sent; a running recording keeps running."""
        log("action discard", recording=self.recording, unsent=self.unsent_seconds())
        with self.lock:
            t = now()
            self.rec_since = t
            self.samples.clear()
            if self.auto and self.recording:
                self.next_auto = now() + self.auto
            # the worker deletes the chunks once the batches queued before are done with them
            self.jobs.put({"discard_until": t})
            self.status = "Unsent content discarded"
        return self.state()

    def update_screens(self, screens: list[dict], prefer=None) -> None:
        """Called by the UI with the current display list; keeps a screen selected whenever there is one. When
        the selected display goes away, another is picked: prefer (the widget's display), else the first. A
        recording of the display that went away pauses: another display is never recorded without a click."""
        with self.lock:
            self.screens = screens
            old = self.screen
            self.screen = next((s for s in screens if old and s["id"] == old["id"]), None)
            if self.screen or not screens:
                return
            self.screen = next((s for s in screens if s["id"] == prefer), screens[0])
            if not old:  # nothing was selected yet (starting): no fuss
                return
            self.flash_until = now() + 2.0  # "This screen will be recorded" on the new one
            paused = self.recording
            self.status = (f"{old['label']} is gone · recording paused · {self.screen['label']} selected" if paused
                           else f"{old['label']} is gone · will record {self.screen['label']}")
        log("screen gone, another selected", gone=old["label"], selected=self.screen["label"], paused=paused)
        if paused:
            threading.Thread(target=self._pause_for_gone_screen, args=(self.status,), daemon=True,
                             name="screen gone").start()

    def _pause_for_gone_screen(self, status: str) -> None:
        self.stop()
        with self.lock:
            self.status = status

    def select_screen(self, which: str | int) -> dict:
        """Select by list position (1-based), display id, or (part of) the name. A screen is always selected:
        there is no "none" (pause with stop instead)."""
        w = str(which).strip()
        log("action select screen", which=w, recording=self.recording)
        if w.lower() in ("none", "0", "off", "no", "-"):
            return {"ok": False, "error": "a screen is always selected: pick one, or pause with visual-mode stop",
                    "screens": [s["label"] for s in self.screens]}
        with self.lock:
            scr = None
            if w.isdigit() and 1 <= int(w) <= len(self.screens):
                scr = self.screens[int(w) - 1]
            if not scr:
                scr = next((s for s in self.screens if str(s["id"]) == w), None)
            if not scr:
                scr = next((s for s in self.screens if w.lower() in s["label"].lower()), None)
            if not scr:
                return {"ok": False, "error": f"no screen matching {which!r}", "screens": self.screens}
            self.screen = scr
            self.flash_until = now() + 2.0
            try:
                (HOME / "state.json").write_text(json.dumps({"screen_id": scr["id"]}))
            except OSError:
                pass
            switch = self.recording and self.rec and self.rec.screen["id"] != scr["id"]
        if switch:
            self._replace_recorder("screen switch")
        with self.lock:
            self.status = (f"Recording {scr['label']}" if self.recording
                           else f"Will record {scr['label']}")
        return self.state()

    def select_mic(self, name: str) -> dict:
        """Pick the microphone: a name of audio_devices(), "" (the system's input) or "none". While recording, the
        recorder starts anew with it at once (what was recorded so far stays, like a screen switch)."""
        set_config("audio", name)
        using = default_audio_device()
        log("action select microphone", picked=name or "system input", using=using, recording=self.recording)
        with self.lock:
            switch = self.recording and self.rec and self.rec.audio != using
        if switch:
            self._replace_recorder("microphone switch")
        with self.lock:
            self.status = (f"Recording {self.screen['label']} · mic: {using}" if self.recording and self.screen
                           else f"Microphone: {using}" if using != "none" else "No microphone: sound is not recorded")
        return self.state()

    def set_voice(self, on: bool) -> dict:
        """Voice processing on or off. While recording, the recorder starts anew with it at once."""
        set_config("voice_processing", bool(on))
        if on and VOICE_BINARY.exists():
            VOICE["failed"] = None  # tried again
        log("action voice processing", on=bool(on), recording=self.recording)
        with self.lock:
            switch = self.recording and self.rec and bool(self.rec.voice) != bool(on)
        if switch:
            self._replace_recorder("voice processing " + ("on" if on else "off"))
        problem = voice_problem_for(default_audio_device())
        with self.lock:
            self.status = (f"Voice processing on, but {problem}" if on and problem else
                           "Voice processing on: less noise, an even level" if on else "Voice processing off")
        return self.state()

    def set_call(self, on: bool) -> dict:
        """Record the sound the Mac plays (the others in a call) too, or not. While recording, the recorder starts
        anew with it at once."""
        set_config("call_audio", bool(on))
        if on:
            CALL["failed"] = None  # tried again
        log("action record the call", on=bool(on), recording=self.recording)
        with self.lock:
            switch = self.recording and self.rec and self.rec.call_on != bool(on)
        if switch:
            self._replace_recorder("call recording " + ("on" if on else "off"))
        problem = call_problem()
        with self.lock:
            self.status = (f"Recording the call too, but {problem}" if on and problem else
                           "Recording the call too: the sound the Mac plays, as CALL lines" if on else
                           "Not recording the call")
        return self.state()

    def _replace_recorder(self, reason: str) -> None:
        """Stop the running recorder, then start a new one on the selected screen (screen switch, or the
        watchdog found it dead or stalled). What the old one recorded stays and is sent with the batch."""
        with self.lock:
            old = self.rec
            if not (self.recording and old) or self.restarting:
                return
            self.restarting = True
        log("recorder replace", reason=reason, old=old.name)
        new = None
        try:
            with self.lock:
                screen = self.screen
            if screen:  # the new one's sound helpers get ready while the old one still records (about 2 s)
                new = Recorder(screen, default_audio_device())
                new.prepare()
            old.stop()
            with self.lock:
                if not self.recording or self.rec is not old or not self.screen:
                    if new:
                        new.stop_voice()
                    if self.recording and self.rec is old:
                        self.recording, self.rec, self.next_auto = False, None, None
                        self.status = "Screen gone · recording paused"
                    return
            new.start()  # quick now: not under the lock
            with self.lock:
                # recording was meant to go on while the old one was being stopped: count that as its
                # span, so a recorder that had to be killed shows up as a gap, not as a pause
                old.stopped_at = new.started_at
                self.rec = new
                self.recorders.append(new)
        except Exception as e:  # noqa: BLE001
            if new:
                new.stop_voice()
            log_exc("recorder replace failed, recording stopped", e)
            with self.lock:
                self.recording, self.rec, self.next_auto = False, None, None
                self.status = f"Recorder failed to start · see {LOG}"[:140]
            emit({"error": f"recorder failed to start, recording stopped: {e}", "t": now()})
        finally:
            self.restarting = False

    def _watch(self) -> None:
        """Watchdog: a recorder that exited or has written no chunk for STALL_SECONDS is replaced at once.
        After MAX_RESTARTS failures in a row recording stops and Claude gets an error event."""
        with self.lock:
            rec = self.rec
            if not (self.recording and rec) or self.restarting:
                return
        dead = not rec.alive()
        frames = rec.frames_captured()
        if frames > rec.seen_frames:  # still capturing: never kill a recorder that makes progress
            rec.seen_frames, rec.grew_at = frames, now()
        idle = now() - rec.grew_at
        if not dead and idle < STALL_SECONDS:
            if frames and not rec.chunks() and now() - rec.started_at > 4 * CHUNK_SECONDS and not rec.warned:
                rec.warned = True  # captures, but finishes no chunk: batches fall back to the unfinished file
                log("recorder captures but finishes no chunk", rec=rec.name, frames=frames, ffmpeg=rec.log_tail())
            if rec.chunks():
                self.restarts = 0
            return
        self.restarts += 1
        why = (f"recorder exited ({rec.proc.returncode if rec.proc else '-'}): {rec.log_tail()}" if dead
               else f"captured no frame for {idle:.0f}s")
        log("watchdog", problem=why, rec=rec.name, attempt=self.restarts)
        if self.restarts > MAX_RESTARTS:
            with self.lock:
                self.recording, self.rec, self.next_auto = False, None, None
                self.status = f"Recorder keeps failing, recording stopped · see {LOG}"[:140]
            threading.Thread(target=rec.stop, daemon=True, name="stop-failed").start()
            emit({"error": f"recorder failed {MAX_RESTARTS} times in a row, recording stopped: {why}",
                  "t": now()})
            return
        self.status = f"Recorder restarted: {why}"[:140]
        threading.Thread(target=self._replace_recorder, args=(why,), daemon=True, name="watchdog").start()

    def set_auto(self, seconds: int) -> dict:
        log("action auto-send", seconds=seconds)
        with self.lock:
            self.auto = max(0, int(seconds))
            self.next_auto = now() + self.auto if (self.auto and self.recording) else None
        return self.state()

    def cycle_auto(self) -> None:
        i = AUTO_STEPS.index(self.auto) if self.auto in AUTO_STEPS else 0
        self.set_auto(AUTO_STEPS[(i + 1) % len(AUTO_STEPS)])

    def _queue(self, t0: float, t1: float, manual: bool, samples: list, apps: list,
               recovered: bool = False, deliver: dict | None = None, clipboard: bool = False) -> int:
        """Queue the batch t0..t1 for the worker (caller holds the lock). Recorders are not touched."""
        no = take_batch_number()
        entry = {"batch": no, "sent_at": now(), "auto": not manual, "state": "processing",
                 "seconds": round(self._recorded(t0, t1), 1)}
        self.history.appendleft(entry)
        recs = [r for r in self.recorders if r.started_at < t1 and (r.stopped_at or now()) > t0]
        self.jobs.put(dict(no=no, t0=t0, t1=t1, recs=recs, samples=samples, apps=apps, manual=manual,
                           recovered=recovered, entry=entry, deliver=deliver or deliver_mode(), clipboard=clipboard))
        log("batch queued", batch=no, t0=t0, t1=t1, recorders=",".join(r.name for r in recs) or "none",
            seconds=entry["seconds"], samples=len(samples), recovered=recovered)
        return no

    def send(self, manual: bool = True, clipboard: bool = False) -> dict:
        """Cut a batch at now. Only bookkeeping: the recorder keeps running, the worker collects the
        chunks, so nothing here can lose recorded content. clipboard: the batch is for pasting into a chat
        (`send --clipboard`), so the watching agent leaves it alone."""
        log("action send", manual=manual, recording=self.recording, unsent=self.unsent_seconds())
        with self.lock:
            if not self.has_unsent():
                self.status = "Nothing to send"
                return {"ok": False, "error": "nothing recorded"}
            t1 = now()
            t0 = self.rec_since if self.rec_since is not None else t1
            self.rec_since = t1
            samples = [s for s in self.samples if t0 - 1 <= s[0] <= t1 + 1]
            while self.samples and self.samples[0][0] < t1 - 2:
                self.samples.popleft()
            no = self._queue(t0, t1, manual, samples=samples, apps=list(self.apps), deliver=deliver_mode(),
                             clipboard=clipboard)
            if self.auto and self.recording:
                self.next_auto = now() + self.auto
            self.status = f"Batch {no}: processing…"
        return {"ok": True, "batch": no}

    def send_to_clipboard(self) -> None:
        """The copy shortcut: send the batch, and once it is processed put it on the clipboard (in a thread)."""
        since = len(READY.read_text().splitlines()) if READY.exists() else 0
        r = self.send(manual=True, clipboard=True)
        if not r.get("ok"):
            return
        e = wait_for_batch(r["batch"], since)
        if not e or not e.get("timeline"):
            self.status = f"Batch {r['batch']}: nothing to copy ({(e or {}).get('error') or (e or {}).get('skipped') or 'timed out'})"
            return
        try:
            from PyObjCTools import AppHelper

            done = threading.Event()
            result: dict = {}

            def copy():
                try:
                    result["text"] = copy_batch(r["batch"])
                except Exception as ex:  # noqa: BLE001
                    result["error"] = ex
                done.set()

            AppHelper.callAfter(copy)  # the pasteboard is used from the main thread
            done.wait(60)
            if "error" in result:
                raise result["error"]
            self.status = f"Batch {r['batch']} is on the clipboard: paste it into your chat"
        except Exception as ex:  # noqa: BLE001
            log_exc("copy to clipboard failed", ex, batch=r["batch"])
            self.status = f"Batch {r['batch']}: copying failed: {ex}"[:140]

    def retry(self, no: int) -> dict:
        """Process a failed batch again from the raw video and job it kept."""
        log("action retry", batch=no)
        d = next(iter(sorted(BATCHES.glob(f"{int(no):04d}-*"))), None)
        if not d or not (d / "job.json").exists():
            return {"ok": False, "error": f"batch {no} has nothing to retry (no job.json)"}
        job = json.loads((d / "job.json").read_text())
        missing = [c["path"] for p in job["parts"] for c in p["chunks"] if not Path(c["path"]).exists()]
        if missing:
            return {"ok": False, "error": f"batch {no}: {len(missing)} raw chunks missing"}
        with self.lock:
            entry = {"batch": no, "sent_at": now(), "auto": False, "state": "processing",
                     "seconds": round(job["t1"] - job["t0"], 1)}
            self.history.appendleft(entry)
            job.update(entry=entry, retry=True, dir=str(d))
            self.jobs.put(job)
            self.status = f"Batch {no}: retrying…"
        return {"ok": True, "batch": no}

    def retranscribe(self, no: int, service: str = "", send: bool = False) -> dict:
        """Transcribe a batch again from the video it kept (with sound), with service (mac, whisper, openai; empty:
        the one picked), and make its moments, frames and timeline anew. send: hand it to the agent again."""
        log("action retranscribe", batch=no, service=service or speech_service(), send=send)
        d = next(iter(sorted(BATCHES.glob(f"{int(no):04d}-*"))), None)
        if not d or not (d / "job.json").exists() or not (d / "video.json").exists():
            return {"ok": False, "error": f"batch {no} has no kept video to transcribe again"}
        video = json.loads((d / "video.json").read_text())
        files = [d / c["file"] for c in video.get("clips", [])]
        if not video.get("kept") or not files or not all(f.exists() for f in files):
            return {"ok": False, "error": f"batch {no}: its video was deleted (kept {video_hours():g} hours, "
                                         f"see the options)"}
        if not any(has_sound(f) for f in files):
            return {"ok": False, "error": f"batch {no}: its video has no sound (recorded before visual-mode 1.2.1)"}
        if service == "openai" and not openai_key():
            return {"ok": False, "error": "no OpenAI API key: visual-mode openai-key"}
        if service == "mac" and not apple_speech_available():
            return {"ok": False, "error": "the Mac's speech recognition needs macOS 26 or later"}
        job = json.loads((d / "job.json").read_text())
        with self.lock:
            entry = {"batch": no, "sent_at": now(), "auto": False, "state": "transcribing again",
                     "seconds": round(job["t1"] - job["t0"], 1)}
            self.history.appendleft(entry)
            job.update(entry=entry, retry=True, dir=str(d), from_video=True, service=service, send=send)
            self.jobs.put(job)
            self.status = f"Batch {no}: transcribing again…"
        return {"ok": True, "batch": no}

    # -- sampling (called from the UI thread at ~30 Hz) ------------------------------------

    def set_outcome(self, no: int, state: str, text: str = "", pr: str = "") -> dict:
        """The agent reports what became of batch no (`visual-mode outcome`): kept in the batch folder, shown on
        its log row (with its pull request) and as the agent's message."""
        try:
            o = make_outcome(state, text, pr)
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        d = batch_dir(no)
        with self.lock:
            entries = [h for h in self.history if h["batch"] == no]
            if not d and not entries:
                return {"ok": False, "error": f"there is no batch {no}"}
            for h in entries:
                h["outcome"] = o
            self.claude_msg = f"Batch {no}: {outcome_label(o)}"
            self.claude_msg_at = now()
        if d:
            (d / "outcome.json").write_text(json.dumps(o, ensure_ascii=False))
        log("batch outcome", batch=no, state=state, pr=o["pr"] or "-")
        return {"ok": True, "batch": no, "outcome": o}

    def sample(self, t, x, y, buttons, in_widget, app) -> None:
        if not self.recording:
            return
        self.samples.append((t, x, y, buttons, in_widget))
        if not self.apps or self.apps[-1][1] != app:
            self.apps.append((t, app))
            while len(self.apps) > 500:
                self.apps.popleft()

    def tick(self) -> None:
        t = now()
        if t >= self.next_watch:
            self.next_watch = t + 1.0
            self._watch()
        if t >= self.next_expire:  # a video's time also runs out while no batch is made
            self.next_expire = t + EXPIRE_EVERY
            threading.Thread(target=expire_videos, daemon=True, name="expire-videos").start()
        if self.auto and self.recording and self.next_auto and t >= self.next_auto:
            self.next_auto = t + self.auto
            threading.Thread(target=self.send, kwargs={"manual": False}, daemon=True, name="auto-send").start()

    # -- processing -----------------------------------------------------------------------

    def _parts(self, job: dict) -> list[dict]:
        """The chunks each recorder has for t0..t1. Waits until a running recorder has finished the chunk
        that covers t1 (at most CHUNK_SECONDS plus encoding), or gives up after STALL_SECONDS and reports
        the rest as a gap."""
        t0, t1 = job["t0"], job["t1"]
        deadline = now() + STALL_SECONDS + CHUNK_SECONDS
        for r in job["recs"]:
            target = min(t1, r.stopped_at or t1)  # a paused recorder finishes its last chunk on stopping
            while r.alive() and now() < deadline:
                ch = r.chunks()
                if ch and ch[-1]["end"] >= target - 0.05:
                    break
                time.sleep(0.2)
        parts = []
        for r in job["recs"]:
            chunks = [c for c in r.chunks(partial=True) if c["end"] > t0 and c["start"] < t1]
            if any(c.get("partial") for c in chunks):
                log("using unfinished chunk", rec=r.name, alive=r.alive())
            expect = [max(t0, r.started_at), min(t1, r.stopped_at or t1)]
            parts.append({"rec": r.name, "screen": r.screen, "audio": r.audio, "chunks": chunks,
                          "expected": expect, "capture": r.capture, "call": r.call_on})
        return parts

    def _consume(self, t: float) -> None:
        """Content up to t is in processed batches (or discarded): delete its chunks and finished recorders."""
        consumed = max(read_consumed(), t)
        write_consumed(consumed)
        with self.lock:
            for r in list(self.recorders):
                n = r.delete_chunks_until(consumed)
                if (r is not self.rec and not r.alive() and (r.stopped_at or 0) <= consumed + 0.01
                        and not any(r.dir.glob("chunk-*.mkv"))):
                    shutil.rmtree(r.dir, ignore_errors=True)
                    self.recorders.remove(r)
                    log("recorder folder removed", rec=r.name)
                elif n:
                    log("chunks deleted", rec=r.name, count=n)

    def _worker(self) -> None:
        while True:
            job = self.jobs.get()
            if "discard_until" in job:
                log("discard applied", until=job["discard_until"])
                self._consume(job["discard_until"])
                continue
            self.busy += 1
            expire_videos()
            log("batch processing", batch=job["no"])
            d = Path(job["dir"]) if job.get("dir") else (
                BATCHES / f"{job['no']:04d}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(job['t0']))}")
            try:
                d.mkdir(parents=True, exist_ok=True)
                if "parts" not in job:
                    job["parts"] = self._parts(job)
                save_job(job, d)
                result = self._process(job, d)
                log("batch done", batch=job["no"], skipped=bool(result.get("skipped")),
                    moments=result.get("moments"))
                with self.lock:
                    self.last_batch = result
                    if result.get("skipped"):
                        job["entry"]["state"] = "skipped (nothing said)"
                        self.status = f"Batch {job['no']}: nothing said, skipped"
                    elif job.get("from_video") and not job.get("send"):
                        job["entry"]["state"] = "✓ transcribed again"
                        self.status = f"Batch {job['no']}: transcribed again"
                    else:
                        shots = f"{result['moments']} screenshot{'' if result['moments'] == 1 else 's'}"
                        job["entry"]["state"] = f"→ agent · {shots}"
                        self.status = f"Batch {job['no']} → agent ({shots})"
                if not job.get("retry"):
                    self._consume(job["t1"])
            except Exception as e:  # noqa: BLE001
                if self.quitting:  # stopped by quitting: its chunks stay, and the next start makes it again
                    log("batch left for the next start (quitting)", batch=job["no"], error=str(e)[:200])
                    if not job.get("dir"):  # a new batch's half-made folder (not one made again from its video)
                        shutil.rmtree(d, ignore_errors=True)
                    continue
                log_exc("batch processing failed", e, batch=job["no"])
                kept = not job.get("from_video") and keep_raw(job, d)
                hint = f"; raw video kept, retry with: visual-mode retry {job['no']}" if kept else ""
                why = str(e) if isinstance(e, BatchFailed) else f"{type(e).__name__}: {e}"
                if job.get("from_video"):
                    emit({"batch": job["no"], "error": f"transcribing again failed: {why}",
                          "retranscribed": True, "send": bool(job.get("send")), "t": now()})
                else:
                    emit({"batch": job["no"], "error": f"{why}{hint}", "t": now()})
                job["entry"]["state"] = "failed"
                self.status = f"Batch {job['no']} failed: {e}"[:140]
                if kept and not job.get("retry"):
                    self._consume(job["t1"])
            finally:
                self.busy -= 1

    def _process(self, job: dict, d: Path) -> dict:
        """process_batch in a process of its own (`visual-mode.py process-batch`): the frames, ffmpeg and the
        transcription then do not hold the widget's Python while it draws."""
        global _last_language
        # outside the batch folder: a batch with nothing said deletes its folder
        work = HOME / "processing" / f"batch-{job['no']:04d}.json"
        work.parent.mkdir(parents=True, exist_ok=True)
        work.write_text(json.dumps({"job": {k: v for k, v in job.items() if k not in ("entry", "recs")}, "dir": str(d),
                                    "language": _last_language}, ensure_ascii=False))
        with (HOME / "app.log").open("a") as out:
            self.child = subprocess.Popen([sys.executable, os.path.realpath(__file__), "process-batch", str(work)],
                                          stdin=subprocess.DEVNULL, stdout=out, stderr=out)
            code = self.child.wait()
        self.child = None
        try:
            done = json.loads(work.read_text())
        except (OSError, ValueError):
            done = {}
        work.unlink(missing_ok=True)
        if "result" not in done:
            raise BatchFailed(done.get("error") or f"the batch process ended with code {code} (see app.log)")
        _last_language = done.get("language") or _last_language
        note_voice(done["result"])
        return done["result"]

    def state(self) -> dict:
        t = now()
        return {
            "ok": True,
            "recording": self.recording,
            "paused_with_unsent": self.paused_with_unsent(),
            "unsent_seconds": round(self.unsent_seconds(), 1),
            "auto_seconds": self.auto,
            "next_auto_in": round(self.next_auto - t, 1) if self.next_auto else None,
            "sending": self.sending,
            "restarting": self.restarting,
            "processing": self.busy + self.jobs.qsize(),
            "starting": self.starting,
            "next_batch": last_batch_number() + 1,
            "screen": self.screen and self.screen["label"],
            "recording_screen": self.rec.screen["label"] if (self.recording and self.rec) else None,
            "recorder": self.rec.name if self.rec else None,
            "screens": [f"{i}: {s['label']}" for i, s in enumerate(self.screens, 1)],
            "status": self.status,
            "claude_msg": self.claude_msg,
            "claude_msg_ago": fmt_ago(self.claude_msg_at) if self.claude_msg_at else None,
            "last_batch": self.last_batch,
            "build": BUILD_DETAIL, "version": VERSION, "latest_version": latest_version(),
            "log": str(LOG),
            "ui_tick_age": round(now() - self.ui_tick_at, 1) if self.ui_tick_at else None,
            "widget_frame": [round(v) for v in self.widget_frame],  # x, y (bottom-left), width, height in points
            "languages": languages() or "auto",
            "deliver": deliver_mode(),
            "deliver_label": deliver_label(deliver_mode()),
            "workdir": config_value("workdir"),
            "overlay_note": overlay_note_shown(),
            "audio": default_audio_device(),
            "voice_processing": voice_processing(),
            "voice_processing_used": bool(self.recording and self.rec and self.rec.voice),
            "call_recording": call_recording(),
            "call_recorded": bool(self.recording and self.rec and self.rec.call_on),
            "cursor_ring": cursor_ring_shown(),
            "capture": (self.rec.capture if self.rec else "gdigrab" if WINDOWS else
                        ("sck" if CAPTURE == "sck" and SCK["ready"] and not SCK["failed"] else "avfoundation")),
            "capture_problem": SCK["failed"],
            "permission_problems": [p["text"] for p in self.permission_problems],
            "skill": {s["target"]: s["state"] for s in skill_status()},
            "history": [dict(h, sent_at=time.strftime("%H:%M:%S", time.localtime(h["sent_at"])),
                             sent_ago=fmt_ago(h["sent_at"]))
                        for h in self.history],
        }

    def shutdown(self) -> None:
        """Stop recording. Unsent content stays on disk and is sent as a recovered batch on next launch."""
        log("shutdown", recording=self.recording, unsent=self.unsent_seconds())
        with self.lock:
            rec, self.rec, self.recording = self.rec, None, False
        if rec:
            rec.stop()
        self.quitting = True
        child = self.child
        if child and child.poll() is None:  # unfinished, it is made again from the recording at the next start
            log("shutdown: stopping the batch process", pid=child.pid)
            child.terminate()
        self.wait_stopped()  # paused just before: its last chunk is still being written


def process_alive(pid: int) -> bool:
    """Whether the process pid still runs. On Windows asked directly: there os.getppid() keeps naming a parent
    that has ended."""
    if not WINDOWS:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    import ctypes

    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    ok = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
    kernel.CloseHandle(handle)
    return bool(ok) and code.value == 259  # STILL_ACTIVE


class BatchFailed(RuntimeError):
    """The batch process failed; the message already names the error."""


def cmd_process_batch(path: str) -> None:
    """The batch process (Controller._process): make the batch the file names, and write the result into it.
    Ends when the widget that started it ends."""
    global _last_language
    threading.current_thread().name = "batch"
    work = Path(path)
    task = json.loads(work.read_text())
    _last_language = task.get("language")
    parent = os.getppid()

    def orphaned():
        while True:
            time.sleep(1)
            if not process_alive(parent) or (not WINDOWS and os.getppid() != parent):
                log("batch process: the widget ended, stopping", batch=task["job"].get("no"))
                os._exit(1)

    threading.Thread(target=orphaned, daemon=True, name="batch:parent").start()
    try:
        result = process_batch(task["job"], Path(task["dir"]))
        work.write_text(json.dumps({"result": result, "language": _last_language}, ensure_ascii=False))
    except Exception as e:  # noqa: BLE001
        log_exc("batch process failed", e, batch=task["job"].get("no"))
        work.write_text(json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        sys.exit(1)


# Batch numbers go up strictly on this machine: a number is never handed out twice, also not after a batch was
# skipped (its folder is deleted), batch folders were deleted, or visual-mode restarted. BATCH_COUNTER holds the
# last one handed out.
BATCH_COUNTER = HOME / "batch-counter"
_batch_number_lock = threading.Lock()


def last_batch_number() -> int:
    """The highest batch number handed out so far: the counter, or a higher batch folder (a counter lost or
    older than the folders); without a counter also the batch events, which outlive skipped batches."""
    try:
        counter = int(BATCH_COUNTER.read_text().strip() or 0)
    except (OSError, ValueError):
        counter = None
    folders = [int(m.group(1)) for p in BATCHES.glob("*") if (m := re.match(r"(\d+)-", p.name))] \
        if BATCHES.exists() else []
    events = []
    if counter is None and READY.exists():
        for line in READY.read_text(errors="replace").splitlines():
            m = re.search(r'"batch": (\d+)', line)
            if m:
                events.append(int(m.group(1)))
    return max([counter or 0, *folders, *events])


def take_batch_number() -> int:
    """The next batch number, written down before it is used (written in full or not at all)."""
    with _batch_number_lock:
        no = last_batch_number() + 1
        HOME.mkdir(parents=True, exist_ok=True)
        tmp = BATCH_COUNTER.with_name(BATCH_COUNTER.name + ".tmp")
        with tmp.open("w") as f:
            f.write(f"{no}\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, BATCH_COUNTER)
        return no


def save_job(job: dict, d: Path) -> None:
    """What a batch is made of, so that it can be processed again (visual-mode retry)."""
    keep = {k: job[k] for k in ("no", "t0", "t1", "samples", "apps", "manual", "recovered", "parts", "deliver") if k in job}
    (d / "job.json").write_text(json.dumps(keep, ensure_ascii=False))


def keep_raw(job: dict, d: Path) -> bool:
    """After a failure: copy the batch's chunks into the batch folder, so they survive the cleanup."""
    try:
        if "parts" not in job:
            return False
        raw = d / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        for part in job["parts"]:
            for c in part["chunks"]:
                src = Path(c["path"])
                dst = raw / f"{part['rec']}-{src.name}"
                if src != dst and src.exists():
                    shutil.copy2(src, dst)
                c["path"] = str(dst)
        save_job(job, d)
        log("raw video kept for retry", batch=job["no"], dir=str(raw))
        return True
    except Exception as e:  # noqa: BLE001
        log_exc("keeping raw video failed", e, batch=job.get("no"))
        return False


def join_chunks(part: dict, t0: float, t1: float, work: Path, i: int) -> Clip | None:
    """One file from a recorder's chunks (stream copy), with the wall-clock time it starts at."""
    chunks = [c for c in part["chunks"] if Path(c["path"]).exists()]
    if not chunks:
        return None
    lst = work / f"chunks-{i}.txt"
    lst.write_text("".join(f"file '{c['path']}'\n" for c in chunks))
    out = work / f"clip-{i}.mkv"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-map", "0", "-c", "copy", str(out)], check=True)  # every sound track
    start = chunks[0]["start"]
    duration = probe_duration(out)
    log("chunks joined", rec=part["rec"], chunks=len(chunks), duration=duration)
    # the span recorded is what the chunks cover in wall-clock time; an unfinished chunk can have broken
    # packet times, so the file may be shorter (frames and audio offsets are clamped to it)
    # the sound helpers record from before the recorder started (see Recorder.prepare): while a recorder was
    # replaced, the old one still recorded then, so that part is left to it (expected: when this one started)
    begin = max(t0, start, part.get("expected", [start])[0])
    return Clip(out, part["screen"], part["audio"], start, duration,
                begin, min(t1, max(start + duration, chunks[-1]["end"])), part.get("capture"),
                call=bool(part.get("call")))


def gaps_of(part: dict, min_len: float = 2.5) -> list[tuple[float, float]]:
    """Stretches the recorder should have covered but has no chunk for (stall, crash, killed recorder)."""
    a, b = part["expected"]
    out, at = [], a
    for c in sorted(part["chunks"], key=lambda c: c["start"]):
        if c["start"] - at >= min_len:
            out.append((at, c["start"]))
        at = max(at, c["end"])
    if b - at >= min_len:
        out.append((at, b))
    return out


# --------------------------------------------------------------------------------------------
# Batch processing: transcript + pointing moments + annotated frames + timeline.md
# --------------------------------------------------------------------------------------------

HALLUCINATIONS = {
    "thank you", "thanks for watching", "thank you for watching", "you", "vielen dank",
    "bye", "tschüss", "danke fürs zuschauen", "bis zum nächsten mal",
}


# Subtitle credits whisper invents on near-silence ("Untertitel im Auftrag des ZDF für funk, 2017", "Untertitel
# von Stephanie Geiges", "Subtitles by the Amara.org community", "Субтитры сделал DimaTorzok"): a segment that is
# nothing but such a credit. A sentence that only mentions subtitles or the ZDF is what someone said.
SUBTITLE_CREDIT = re.compile(r"(untertitel\w*|subtitles?|субтитр\w*|редактор субтитров|copyright)\b.*"
                             r"(zdf|amara\W*org|im auftrag|geiges|dimatorzok|синецкая|егорова|wdr)\b.*")


def is_junk(text: str) -> bool:
    """A segment whisper made up rather than heard: a sound note ("[Musik]"), a sign-off on its own ("Vielen
    Dank.") or a subtitle credit. Only for whisper: the Mac and OpenAI do not invent these."""
    t = text.strip()
    if not t:
        return True
    if re.fullmatch(r"[\[\(\*♪].*[\]\)\*♪]", t):
        return True
    low = re.sub(r"[^\w\s]", "", t.lower()).strip()
    if low in HALLUCINATIONS:
        return True
    if "ご視聴ありがとうございました" in t and len(t) < 30:  # "thanks for watching", whisper's favourite
        return True
    return len(t) < 90 and bool(SUBTITLE_CREDIT.fullmatch(t.lower()))


def has_sound(video: Path) -> bool:
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of",
                        "csv=p=0", str(video)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def max_volume(wav: Path) -> float:
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(wav), "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else -91.0


VOICE_TARGET = -20.0  # dB: a voice from a microphone close by (headset, USB), as voice_level measures it
VOICE_QUIET = -30.0  # below this the voice was very quiet: the timeline and the widget say so
VOICE_GAIN_MAX = 30.0  # dB: raised at most this much for transcription


def voice_level(wav: Path) -> float:
    """How loud the voice is in a 16 kHz sound file: the level (dB) of its loudest 2% of tenths of a second. Pauses
    do not count, so a batch with long silences still shows how loud the speaking was. -91: silent."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(wav), "-af",
                        "asetnsamples=n=1600:p=0,astats=metadata=1:reset=1:measure_perchannel=none:"
                        "measure_overall=RMS_level,ametadata=print:key=lavfi.astats.Overall.RMS_level",
                        "-f", "null", "-"], capture_output=True, text=True)
    levels = sorted(float(x) for x in re.findall(r"RMS_level=(-?\d+(?:\.\d+)?)\b", r.stderr))
    return levels[min(len(levels) - 1, int(len(levels) * 0.98))] if levels else -91.0


def raise_voice(wav: Path, level: float) -> float:
    """Raise a quiet voice to VOICE_TARGET for transcription, like the automatic gain of a video call (but for the
    whole file at once): the transcribers and the checks for silence then work as with a microphone close by. The
    loudest moments (a click, a cough) are limited instead of clipped. The batch's video keeps its sound as it was.
    Returns the gain in dB (0: loud enough already)."""
    gain = min(VOICE_GAIN_MAX, VOICE_TARGET - level)
    if gain < 3:
        return 0.0
    louder = wav.with_name(wav.stem + "-louder.wav")
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), "-af",
                    f"volume={gain:.1f}dB,alimiter=limit=0.9:level=false", str(louder)], check=True)
    louder.replace(wav)
    return round(gain, 1)


quiet_voice: dict | None = None  # the last batch's voice when it was very quiet: {"db", "mic", "batch"}


def note_voice(result: dict) -> None:
    """After a batch: remember its voice for the banner when it was very quiet, forget it when it was not. A batch
    transcribed again says nothing about the microphone now."""
    global quiet_voice
    voice = result.get("voice")
    if voice is None or result.get("retranscribed"):
        return
    quiet_voice = {"db": voice["db"], "mic": voice["mic"], "batch": result["batch"]} \
        if voice["db"] < VOICE_QUIET else None
    if quiet_voice:
        log("voice very quiet", **quiet_voice)


def voice_problem(mic: str | None = None) -> str | None:
    """For the banner: the last batch's voice was very quiet, and the microphone that recorded it is still used."""
    quiet = quiet_voice
    if not quiet or quiet.get("mic") != (default_audio_device() if mic is None else mic):
        return None
    return (f"Batch {quiet['batch']}: your voice was very quiet ({quiet['db']:.0f} dB) on {quiet['mic']}. "
            "Speak closer or raise its input volume")


CONFIG = HOME / "config.json"
_last_language: str | None = None  # the language of the last transcript, the fallback for the next one


def languages() -> list[str]:
    """The languages whisper may pick from; empty means any. `visual-mode languages` sets them (config.json,
    read on every batch), else VISUAL_MODE_LANG or VISUAL_MODE_LANGUAGES."""
    try:
        value = json.loads(CONFIG.read_text()).get("languages")
    except (OSError, ValueError):
        value = None
    if value is None:
        value = LANG if LANG != "auto" else DEFAULT_LANGUAGES
    value = str(value).strip().lower()
    return [] if value in ("", "auto", "any") else [x.strip() for x in value.split(",") if x.strip()]


DELIVER_MODES = ("pr", "main", "branch", "none")


def deliver_mode() -> dict:
    """Where Claude puts the changes of a batch: {"mode": "pr"} (default: a new branch and pull request from
    the default branch per batch), {"mode": "main"} (commit to the default branch and push),
    {"mode": "branch", "target": "<branch or #PR>"} (every batch onto that branch and its pull request) or
    {"mode": "none"} (no instructions: the batch says nothing about branches, commits or pull requests).
    Set with `visual-mode deliver` or the widget's Deliver picker; stored as "pr", "main", "none" or
    "branch:<target>"."""
    try:
        value = str(json.loads(CONFIG.read_text()).get("deliver") or "")
    except (OSError, ValueError):
        value = ""
    value = value or os.environ.get("VISUAL_MODE_DELIVER", "pr")
    if value.startswith("branch:") and value[len("branch:"):].strip():
        return {"mode": "branch", "target": value[len("branch:"):].strip()}
    return {"mode": value if value in ("pr", "main", "none") else "pr"}


def deliver_label(d: dict) -> str:
    return ({"pr": "New PR per batch", "main": "Commit to main", "none": "No branch instructions"}.get(d["mode"])
            or f"Branch / PR: {d.get('target')}")


def config_value(key: str, default=None):
    try:
        return json.loads(CONFIG.read_text()).get(key, default)
    except (OSError, ValueError):
        return default


def cursor_ring_shown() -> bool:
    """Whether a red ring follows the mouse cursor on screen. Toggled with the cursor button in the widget or
    `visual-mode ring on|off`."""
    return bool(config_value("cursor_ring", False))


def overlay_note_shown() -> bool:
    """Whether the recorded display shows its note ("Ready …", "● REC …", "Not recorded" on the others).
    The coloured frame stays either way. Toggled with the eye in the widget or `visual-mode note on|off`."""
    return bool(config_value("overlay_note", True))


def remember_workdir() -> None:
    """Remember the git repository Claude runs visual-mode from, for the Deliver picker's suggestions."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    if top and top != config_value("workdir"):
        set_config("workdir", top)
        log("workdir", path=top)


SUGGESTIONS: dict = {"repo": None, "at": 0.0, "items": [], "busy": False}


def branch_suggestions(repo: str) -> list[tuple[str, str]]:
    """(value, label) pairs for the Deliver dialog: the repository's open pull requests (newest first),
    then local branches by last commit, without the default branch and branches that have a pull request."""
    def run(cmd: list[str]) -> str:
        try:
            r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, timeout=8)
            return r.stdout if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            return ""

    items, heads = [], set()
    try:
        prs = json.loads(run(["gh", "pr", "list", "--limit", "15", "--json", "number,title,headRefName"]) or "[]")
    except ValueError:
        prs = []
    for pr in prs:
        heads.add(pr["headRefName"])
        items.append((f"#{pr['number']}", f"#{pr['number']}  {pr['title']}  ({pr['headRefName']})"))
    default = run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"]).strip().removeprefix("origin/")
    for b in run(["git", "for-each-ref", "--sort=-committerdate", "--count=15", "--format=%(refname:short)",
                  "refs/heads"]).split():
        if b not in heads and b not in (default, "main", "master"):
            items.append((b, b))
    return items


def refresh_suggestions(wait: bool = False) -> None:
    """Fetch the suggestions for the remembered repository in the background (at most once a minute)."""
    repo = config_value("workdir")
    if not repo or SUGGESTIONS["busy"]:
        return
    if SUGGESTIONS["repo"] == repo and now() - SUGGESTIONS["at"] < 60:
        return
    SUGGESTIONS["busy"] = True

    def work():
        try:
            items = branch_suggestions(repo)
            SUGGESTIONS.update(repo=repo, at=now(), items=items)
        finally:
            SUGGESTIONS["busy"] = False

    t = threading.Thread(target=work, daemon=True)
    t.start()
    if wait:
        t.join(10)


def set_config(key: str, value) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    try:
        cfg = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        cfg = {}
    cfg[key] = value
    CONFIG.write_text(json.dumps(cfg))


# -- how speech is transcribed, and how long videos stay (options window and CLI; config.json wins over the
# -- environment variables) -------------------------------------------------------------------------------------
WHISPER_MODELS = [  # whisper.cpp models offered: file, name, download size, what it is good for
    ("ggml-large-v3-turbo.bin", "Large v3 turbo", "1.6 GB", "best quality"),
    ("ggml-large-v3-turbo-q5_0.bin", "Large v3 turbo, compressed", "574 MB", "nearly as good, less memory"),
    ("ggml-small.bin", "Small", "488 MB", "faster, more mistakes"),
    ("ggml-base.bin", "Base", "148 MB", "fastest, most mistakes"),
]
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
MODEL_DOWNLOADS: dict[str, dict] = {}  # file -> {"done": bytes, "total": bytes, "error": str | None}
# Voice activity detection: whisper transcribes only where someone speaks, so it invents less on silence and
# on murmur in the background. A small model (under 1 MB), fetched on first use into the model folder.
VAD_FILE = "ggml-silero-v5.1.2.bin"
VAD_URL = "https://huggingface.co/ggml-org/whisper-vad/resolve/main/" + VAD_FILE
_vad_failed_at = 0.0  # when fetching the VAD model last failed: tried again after 10 minutes


def model_dir() -> Path:
    return Path(MODEL).expanduser().parent


def whisper_model() -> str:
    """The speech model: the one picked in the options (`visual-mode model`) while its file exists, else
    VISUAL_MODE_WHISPER_MODEL or the default."""
    picked = str(config_value("whisper_model") or "")
    if picked:
        path = Path(picked).expanduser() if "/" in picked else model_dir() / picked
        if path.exists():
            return str(path)
    return MODEL


def installed_models() -> list[str]:
    """File names of the whisper models in the model folder."""
    return sorted(p.name for p in model_dir().glob("ggml-*.bin")
                  if p.stat().st_size > 1_000_000 and p.name != VAD_FILE)


def vad_model() -> str | None:
    """The VAD model's path, fetched first if it is missing; None while it cannot be had (whisper then runs
    without VAD)."""
    global _vad_failed_at
    path = model_dir() / VAD_FILE
    if path.exists() and path.stat().st_size > 100_000:
        return str(path)
    if time.time() - _vad_failed_at < 600:
        return None
    part = path.with_name(VAD_FILE + ".part")
    try:
        model_dir().mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(VAD_URL, timeout=30) as r:
            part.write_bytes(r.read())
        if part.stat().st_size < 100_000:
            raise OSError(f"got only {part.stat().st_size} bytes")
        part.rename(path)
        log("vad model downloaded", file=VAD_FILE)
        return str(path)
    except Exception as e:  # noqa: BLE001
        part.unlink(missing_ok=True)
        _vad_failed_at = time.time()
        log_exc("vad model download failed, transcribing without VAD", e)
        return None


def download_model(file: str) -> None:
    """Fetch a model of WHISPER_MODELS into the model folder (in a thread) and pick it when it is there."""
    if file not in {m[0] for m in WHISPER_MODELS} or MODEL_DOWNLOADS.get(file, {}).get("running"):
        return
    state = MODEL_DOWNLOADS[file] = {"done": 0, "total": 0, "error": None, "running": True}

    def run():
        part = model_dir() / (file + ".part")
        try:
            model_dir().mkdir(parents=True, exist_ok=True)
            log("model download", file=file)
            with urllib.request.urlopen(MODEL_URL + file, timeout=60) as r, part.open("wb") as f:
                state["total"] = int(r.headers.get("Content-Length") or 0)
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    state["done"] += len(chunk)
            if state["total"] and state["done"] != state["total"]:
                raise OSError(f"got {state['done']} of {state['total']} bytes")
            part.rename(model_dir() / file)
            set_config("whisper_model", file)
            log("model downloaded", file=file, bytes=state["done"])
        except Exception as e:  # noqa: BLE001
            part.unlink(missing_ok=True)
            state["error"] = str(e)
            log_exc("model download failed", e, file=file)
        finally:
            state["running"] = False

    threading.Thread(target=run, daemon=True, name="model-download").start()


def transcription_words() -> str:
    """Names and terms to expect: given to whisper as a prompt, so it spells them right."""
    return str(config_value("words") or "").strip()


def video_hours() -> float:
    """How long a batch keeps its video (with sound) for `visual-mode frames`; 0 = not at all."""
    value = config_value("video_hours")
    return VIDEO_HOURS if value is None else float(value)


def run_whisper(wav: Path, out: Path, lang: str) -> dict:
    words = transcription_words()
    vad = vad_model()
    # -mc 32: little of the text so far as context, so whisper does not fall into repeating one sentence;
    # --carry-initial-prompt keeps the words to expect in every 30 s window all the same (a short context alone
    # would drop them)
    subprocess.run([WHISPER, "-m", whisper_model(), "-l", lang, "-ojf", "-of", str(out), "-np", "-ml", "90",
                    "-sow", "-sns", "-mc", "32", "-f", str(wav)]
                   + (["--prompt", words, "--carry-initial-prompt"] if words else [])
                   + (["--vad", "-vm", vad] if vad else []),
                   capture_output=True, check=True, timeout=900)
    return json.loads(out.with_suffix(".json").read_text(errors="replace"))


def whisper_words(segments: list[dict]) -> list[tuple[float, float, str]]:
    """The words of whisper's segments (-ojf) with their times in seconds: [(from_s, to_s, word)]. Whisper's tokens
    are pieces of words; a piece that starts with a space starts a word."""
    words: list[list] = []
    for seg in segments:
        for tok in seg.get("tokens", []):
            text, off = tok.get("text", ""), tok.get("offsets") or {}
            if not text or text.startswith("[_") or "from" not in off:
                continue
            f, t = off["from"] / 1000, off["to"] / 1000
            if text.startswith(" ") or not words:
                words.append([f, t, text.strip()])
            else:
                words[-1][1], words[-1][2] = max(words[-1][1], t), words[-1][2] + text
    return [(f, t, w) for f, t, w in words if w]


def drop_echoes(mine: list, call: list) -> list:
    """The microphone's sentences without those that are the call coming out of the speakers: a sentence that
    overlaps one of the call's in time and mostly has its words. (macOS removes the echo only of what its own
    voice processing plays; a call app plays through its own.) mine, call: [(from, to, text)]."""
    def words(t):
        return re.findall(r"\w+", t.lower())

    kept = []
    for a, b, text in mine:
        echo = any(min(b, y) - max(a, x) > -0.5
                   and difflib.SequenceMatcher(None, words(text), words(t)).ratio() >= 0.5
                   for x, y, t in call)
        if echo:
            log("echo of the call dropped", text=text[:80])
        else:
            kept.append((a, b, text))
    return kept


def collapse_loops(res: list) -> list:
    """Whisper can get stuck repeating one sentence for minutes. Keep the first of three or more repeats in a
    row: res is [(start, end, text)], and a repeat may run across segment boundaries."""
    spans, full, pos = [], "", 0
    for _, _, text in res:
        spans.append((pos, pos + len(text)))
        full += text + " "
        pos = len(full)
    cut = [(m.start("rest"), m.end("rest"))
           for m in re.finditer(r"(?P<u>\w.{7,199}?)(?P<rest>(?:\s*(?P=u)){2,})", full)]
    if not cut:
        return res
    out = []
    for (a, b, text), (s, e) in zip(res, spans):
        kept = "".join(full[i] for i in range(s, e) if not any(x <= i < y for x, y in cut)).strip()
        if kept:
            out.append((a, b, kept))
    log("transcribe: repeats removed", segments=len(res), kept=len(out),
        chars=sum(y - x for x, y in cut))
    return out


# -- transcription in the cloud with OpenAI (`visual-mode speech openai`): better with German and with jargon,
# -- costs money and sends the sound to OpenAI. The key is kept in the macOS Keychain. ---------------------------
OPENAI_MODEL = os.environ.get("VISUAL_MODE_OPENAI_MODEL", "gpt-transcribe")
OPENAI_URL = "https://api.openai.com/v1/audio/transcriptions"
KEYCHAIN_SERVICE = "visual-mode-openai"
OPENAI_PIECE = 30.0  # seconds at most per request: the model returns text without timestamps, so each piece's
#                      text is placed within the piece's time (cut at pauses in speaking)
last_speech_service = ""  # how the last batch was transcribed, for its timeline


def whisper_label() -> str:
    """The whisper model in use, by its name: "Whisper Large v3 turbo"."""
    file = Path(whisper_model()).name
    return "Whisper " + next((m[1] for m in WHISPER_MODELS if m[0] == file), file)


# -- transcription with the Mac's own speech recognition (`visual-mode speech apple`): SpeechAnalyzer, macOS 26 or
# -- later, on this Mac, through the vmspeech helper (built on first use, a few seconds). Fast; whisper is better
# -- with jargon. --------------------------------------------------------------------------------------------------
SPEECH_SOURCE = Path(os.path.realpath(__file__)).parent / "vmspeech.swift"
SPEECH_BINARY = HOME / "bin" / "vmspeech"
_vmspeech_failed = ""  # why the helper could not be built, if it could not


def apple_speech_available() -> bool:
    """The Mac's speech recognition can be offered: macOS 26 or later, and the helper's source is there."""
    if sys.platform != "darwin" or not SPEECH_SOURCE.exists():
        return False
    import platform
    try:
        return int(platform.mac_ver()[0].split(".")[0]) >= 26
    except ValueError:
        return False


def ensure_vmspeech() -> Path:
    """Build the vmspeech helper when it is missing or older than its source."""
    global _vmspeech_failed
    if not SPEECH_BINARY.exists() or SPEECH_BINARY.stat().st_mtime < SPEECH_SOURCE.stat().st_mtime:
        SPEECH_BINARY.parent.mkdir(parents=True, exist_ok=True)
        log("vmspeech build", source=str(SPEECH_SOURCE))
        r = subprocess.run(["xcrun", "swiftc", "-O", "-swift-version", "5", str(SPEECH_SOURCE), "-o",
                            str(SPEECH_BINARY)], capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            _vmspeech_failed = (r.stderr or r.stdout)[-300:]
            raise RuntimeError(f"swiftc failed: {_vmspeech_failed}")
    return SPEECH_BINARY


_mac_models = {"key": None, "running": False, "languages": {}}  # what prepare_mac_speech found, per language


def prepare_mac_speech() -> None:
    """Have macOS download the models of the spoken languages before the first batch needs them (vmspeech
    --prepare, in the background): a batch waits at most 15 seconds for a missing model and is then transcribed
    with whisper. For the Mac's recognition, and for OpenAI, which takes its times from it. Called by the widget
    every few seconds; does something only when the pick or the languages changed."""
    if picked_speech() not in ("mac", "openai") or not apple_speech_available():
        return
    key = ",".join(languages()) or "auto"
    if _mac_models["running"] or _mac_models["key"] == key:
        return
    _mac_models.update(key=key, running=True)

    def run():
        try:
            log("mac speech models: preparing", languages=key)
            r = subprocess.run([str(ensure_vmspeech()), "--prepare", key], capture_output=True, text=True,
                               timeout=3600)
            found = {}
            for line in r.stdout.splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                found[d.get("language", "?")] = d.get("status", "?") + (f" ({d['error']})" if d.get("error") else "")
            _mac_models["languages"] = found
            log("mac speech models", exit=r.returncode, error=r.stderr.strip()[-200:] or "-",
                **{f"lang_{k}": v for k, v in found.items()})
        except Exception as e:  # noqa: BLE001
            log_exc("mac speech models: preparing failed", e)
        finally:
            _mac_models["running"] = False

    threading.Thread(target=run, daemon=True, name="mac-models").start()


def apple_transcribe(wav: Path) -> tuple[list, str | None]:
    """Transcribe with the Mac's speech recognition: ([(from_s, to_s, sentence)], language)."""
    allowed = languages()
    r = subprocess.run([str(ensure_vmspeech()), str(wav), ",".join(allowed) or "auto", transcription_words()],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or f"vmspeech exited with {r.returncode}")
    data = json.loads(r.stdout)
    res = [(float(x["from"]), float(x["to"]), str(x["text"])) for x in data.get("segments", [])]
    _heard[:] = [(float(w["from"]), float(w["to"]), str(w["text"])) for w in data.get("words", [])]
    log("transcribe: mac", sentences=len(res), lang=data.get("language"),
        confidence=round(float(data.get("confidence") or 0), 3), left_out=r.stderr.strip()[-200:] or "-")
    return res, data.get("language")


_openai_key_cache: tuple[float, str] | None = None  # (when read, key): the options window asks many times a second


def openai_key() -> str:
    """The OpenAI API key: from the Keychain (macOS) or the key file, else OPENAI_API_KEY."""
    global _openai_key_cache
    if _openai_key_cache and time.time() - _openai_key_cache[0] < 10:
        return _openai_key_cache[1]
    if sys.platform == "darwin":
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", "openai", "-w"],
                           capture_output=True, text=True)
        key = r.stdout.strip() if r.returncode == 0 else ""
    else:
        path = HOME / "openai-key"
        key = path.read_text().strip() if path.exists() else ""
    key = key or os.environ.get("OPENAI_API_KEY", "").strip()
    _openai_key_cache = (time.time(), key)
    return key


def set_openai_key(key: str) -> None:
    """Keep the key (empty: remove it). On macOS in the Keychain, given on stdin so that it does not show up in
    the process list."""
    global _openai_key_cache
    key = key.strip()
    _openai_key_cache = None
    if sys.platform == "darwin":
        if key:
            if any(c in key for c in "\"\\\n"):
                raise ValueError("an API key has no quotes, backslashes or line breaks")
            subprocess.run(["security", "-i"], input=f'add-generic-password -U -s {KEYCHAIN_SERVICE} -a openai '
                           f'-l "visual-mode: OpenAI API key" -w "{key}"\n', text=True, capture_output=True,
                           check=True)
        else:
            subprocess.run(["security", "delete-generic-password", "-s", KEYCHAIN_SERVICE, "-a", "openai"],
                           capture_output=True)
    else:
        path = HOME / "openai-key"
        if key:
            path.write_text(key)
            path.chmod(0o600)
        else:
            path.unlink(missing_ok=True)
    log("openai key " + ("saved" if key else "removed"))
    unblock_openai("key changed")


# OpenAI is not tried while it gave an answer that trying again would not change (no credits, a key that is not
# valid): every batch would wait for the same refusal first. Kept in a file, so the widget and the batch process
# both see it. Ends when the key changes or its test succeeds; the widget shows a banner meanwhile.
OPENAI_BLOCK = HOME / "openai-blocked.json"


class OpenAIRefused(RuntimeError):
    """OpenAI refused for a reason that stays until the person acts: reason is "no credits left" or "the key
    is not valid"."""

    def __init__(self, message: str, reason: str):
        super().__init__(message)
        self.reason = reason


def key_print(key: str) -> str:
    """A short fingerprint of the key, to notice that it changed (the key itself is never written down)."""
    return hashlib.sha256(key.encode()).hexdigest()[:12] if key else ""


def openai_blocked() -> str:
    """Why OpenAI is not tried at the moment ("no credits left", "the key is not valid"), or ""."""
    try:
        block = json.loads(OPENAI_BLOCK.read_text())
    except (OSError, ValueError):
        return ""
    if block.get("key") != key_print(openai_key()):  # another key: try it
        OPENAI_BLOCK.unlink(missing_ok=True)
        return ""
    return str(block.get("reason") or "")


def block_openai(reason: str) -> None:
    if openai_blocked() != reason:
        log("openai blocked: using whisper until the key changes or its test succeeds", reason=reason)
    OPENAI_BLOCK.write_text(json.dumps({"reason": reason, "key": key_print(openai_key()), "at": now()}))


def unblock_openai(why: str) -> None:
    if OPENAI_BLOCK.exists():
        OPENAI_BLOCK.unlink(missing_ok=True)
        log("openai unblocked", why=why)


SPEECH_SERVICES = ("mac", "whisper", "openai")


def picked_speech() -> str:
    """What is picked in the options window or with `visual-mode speech`: mac, whisper (default) or openai."""
    picked = str(config_value("speech_service") or "whisper")
    return picked if picked in SPEECH_SERVICES else "whisper"


def speech_service() -> str:
    """How speech is transcribed: the pick, while it can be used (openai needs a key, mac needs macOS 26 or
    later), else whisper."""
    picked = picked_speech()
    if picked == "openai" and openai_key() and not openai_blocked():
        return "openai"
    if picked == "mac" and apple_speech_available():
        return "mac"
    return "whisper"


def speech_pieces(wav: Path, total: float) -> list[tuple[float, float]]:
    """Cut the recording into pieces of at most OPENAI_PIECE seconds, each at the longest pause in speaking
    after its first 10 seconds (most often the end of a sentence)."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(wav), "-af",
                        "silencedetect=noise=-35dB:d=0.15", "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", r.stderr)]
    pauses = [((s + e) / 2, e - s) for s, e in zip(starts, ends)]  # (middle, length)
    pieces, start = [], 0.0
    while total - start > OPENAI_PIECE:
        inside = [p for p in pauses if start + 10 < p[0] <= start + OPENAI_PIECE]
        cut = max(inside, key=lambda p: p[1])[0] if inside else start + OPENAI_PIECE
        pieces.append((start, cut))
        start = cut
    if total - start > 0.3:
        pieces.append((start, total))
    return pieces


def openai_request(piece: Path, allowed: list[str], words: str) -> tuple[str, str | None]:
    """One piece to OpenAI: (text, language)."""
    boundary = "vm" + os.urandom(12).hex()
    fields = [("model", OPENAI_MODEL), ("response_format", "json")]
    fields += [("languages[]", x) for x in allowed]
    fields += [("keywords[]", w) for w in (re.sub(r"[<>]", "", w).strip() for w in re.split(r"[,\n]", words))
               if w]
    body = b"".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields)
    body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="speech.wav"\r\n'
             f"Content-Type: audio/wav\r\n\r\n").encode() + piece.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(OPENAI_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {openai_key()}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode(errors="replace"))
    except urllib.error.HTTPError as e:
        detail, code = e.read().decode(errors="replace"), ""
        try:
            error = json.loads(detail)["error"]
            detail, code = error.get("message") or detail, str(error.get("code") or "")
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        message = f"OpenAI answered {e.code}: {' '.join(str(detail).split())[:300]}"
        if e.code == 401:
            raise OpenAIRefused(message, "the key is not valid") from None
        if e.code == 429 and (code == "insufficient_quota" or re.search(r"credit|quota", str(detail), re.I)):
            raise OpenAIRefused(message, "no credits left") from None
        raise RuntimeError(message) from None
    langs = data.get("languages") or data.get("language") or []
    first = langs[0] if isinstance(langs, list) and langs else langs
    lang = first.get("language") or first.get("code") if isinstance(first, dict) else first
    return str(data.get("text") or "").strip(), (str(lang).lower()[:2] if lang else None)


def openai_test() -> tuple[bool, str]:
    """Try the key: transcribe one second of silence (costs next to nothing). A real request also shows what
    only a transcription shows, such as an account without credits."""
    if not openai_key():
        return False, "No API key saved"
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "test.wav"
        subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", "1", "-i",
                        "anullsrc=r=16000:cl=mono", str(wav)], check=True)
        try:
            openai_request(wav, [], "")
        except OpenAIRefused as e:
            log("openai key test failed", error=str(e)[:200])
            block_openai(e.reason)
            short = "No credits left on the OpenAI account" if "credits" in e.reason else "The key is not valid"
            return False, f"{short} ({e})"
        except Exception as e:  # noqa: BLE001
            log("openai key test failed", error=str(e)[:200])
            text = str(e)
            short = "OpenAI is busy or limits this key: try again later" if " 429" in text else ""
            return False, f"{short} ({text})" if short else text
    log("openai key test ok", model=OPENAI_MODEL)
    unblock_openai("key test succeeded")
    return True, f"The key works: {OPENAI_MODEL} answered"


def mac_word_times(wav: Path) -> list[tuple[float, float, str]]:
    """Each word the Mac's speech recognition hears, with its time: [(from_s, to_s, word)]. For OpenAI's
    transcript, which has no times. Empty when the Mac cannot (before macOS 26) or fails."""
    if not apple_speech_available():
        return []
    try:
        r = subprocess.run([str(ensure_vmspeech()), str(wav), ",".join(languages()) or "auto",
                            transcription_words()], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or f"vmspeech exited with {r.returncode}")
        return [(float(w["from"]), float(w["to"]), str(w["text"])) for w in json.loads(r.stdout).get("words", [])]
    except Exception as e:  # noqa: BLE001
        log_exc("word times from the Mac failed: OpenAI's sentences get estimated times", e)
        return []


def plain_word(word: str) -> str:
    return re.sub(r"\W", "", word.lower())


def place_sentences(pieces: list[tuple[float, float, str]],
                    words: list[tuple[float, float, str]]) -> tuple[list[tuple[float, float, str]], bool]:
    """The sentences of transcribed pieces [(from_s, to_s, text)] with their times: ([(from_s, to_s, sentence)],
    timed). Each sentence takes the time of its words that the other transcript `words` [(from_s, to_s, word)]
    heard too (matched in order, so a word heard differently only loses its own time). Without words, or when
    too few match, the sentences of a piece share its time in proportion to their length (timed: False)."""
    sentences = []  # first the estimate
    for a, b, text in pieces:
        parts = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", text) if x.strip()]
        size, at = sum(len(x) for x in parts) or 1, a
        for x in parts:
            to = at + (b - a) * len(x) / size
            sentences.append((at, to, x))
            at = to
    tokens = [(k, w) for k, (_, _, x) in enumerate(sentences) for w in map(plain_word, x.split()) if w]
    heard = [(f, t, plain_word(w)) for f, t, w in words if plain_word(w)]
    if not tokens or not heard:
        return sentences, False
    matcher = difflib.SequenceMatcher(None, [w for _, w in tokens], [w for _, _, w in heard], autojunk=False)
    times: dict[int, tuple[float, float]] = {}
    matched = 0
    for block in matcher.get_matching_blocks():
        for j in range(block.size):
            k, (f, t, _) = tokens[block.a + j][0], heard[block.b + j]
            first, last = times.get(k, (f, t))
            times[k] = (min(first, f), max(last, t))
            matched += 1
    if matched < 0.3 * len(tokens):
        log("sentence times: too few words match, estimated", matched=matched, words=len(tokens))
        return sentences, False
    placed: list[tuple[float, float, str]] = []
    for k, (a, b, x) in enumerate(sentences):
        if k in times:
            a, b = times[k]
        else:  # not heard by the other: between its neighbours that were
            lo = placed[-1][1] if placed else 0.0
            hi = next((times[n][0] for n in range(k + 1, len(sentences)) if n in times), math.inf)
            a = min(max(a, lo), hi)
            b = min(max(b, a), hi)
        placed.append((a, b, x))
    return placed, True


last_timing = ""  # how the last OpenAI transcript was timed, for the batch's "Transcribed with" line
last_voice: dict = {}  # how loud the voice was in the last transcribed sound: {"db", "seconds", "mic", "gain"}
_heard: list[tuple[float, float, str]] = []  # the words the last transcription heard, with times in its sound file
last_words: list[tuple[float, float, str]] = []  # the same at wall-clock times: for spoken cues (see spoken_cues)


def openai_transcribe(wav: Path, workdir: Path, i: int, gain: float = 0.0) -> tuple[list, str | None]:
    """Transcribe with OpenAI, piece by piece (four at a time): ([(from_s, to_s, sentence)], language). OpenAI
    gives no times: meanwhile the Mac's speech recognition hears the words with theirs, and each sentence takes
    the time of its words (see place_sentences)."""
    global last_timing
    from concurrent.futures import ThreadPoolExecutor
    total = float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                  str(wav)], capture_output=True, text=True, check=True).stdout.strip() or 0)
    allowed, words = languages(), transcription_words()
    jobs = []
    for k, (a, b) in enumerate(speech_pieces(wav, total)):
        piece = workdir / f"audio-{i}-{k}.wav"
        subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-t",
                        f"{b - a:.3f}", "-i", str(wav), str(piece)], check=True)
        if max_volume(piece) - gain >= -42:  # silent pieces are not sent (whisper invents text on them, too)
            jobs.append((a, b, piece))
    with ThreadPoolExecutor(max_workers=5) as pool:
        heard = pool.submit(mac_word_times, wav) if jobs else None
        answers = list(pool.map(lambda j: openai_request(j[2], allowed, words), jobs))
        word_times = heard.result() if heard else []
    _heard[:] = word_times
    lang = next((l for _, l in answers if l), None)
    res, timed = place_sentences([(a, b, text) for (a, b, _), (text, _) in zip(jobs, answers)], word_times)
    last_timing = "times from the Mac's speech recognition" if timed else "times estimated"
    log("transcribe: openai", model=OPENAI_MODEL, pieces=len(jobs), seconds=round(total, 1), lang=lang,
        timing=last_timing)
    return res, lang


def transcribe(seg: Clip, a: float, b: float, workdir: Path, i: int | str, service: str = "",
               call: bool = False) -> tuple[list, str | None]:
    """The sentences of a clip's microphone, or with call, of its call track (the sound the Mac played: the other
    people in a call): ([(from, to, text)] at wall-clock times, language). last_words and last_voice are the
    microphone's only."""
    global _last_language, last_speech_service
    last_words.clear()
    _heard.clear()
    last_voice.clear()
    if not (seg.call if call else seg.audio != "none"):
        return [], None
    track = (1 if seg.audio != "none" else 0) if call else 0
    i = f"{i}-call" if call else i
    wav = workdir / f"audio-{i}.wav"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}",
                    "-t", f"{b - a:.3f}", "-i", str(seg.path), "-map", f"0:a:{track}", "-ar", "16000", "-ac", "1",
                    str(wav)], check=True)
    vol = max_volume(wav)
    log("transcribe", seg=seg.path.name, start=a, end=b, max_volume_db=vol, track="call" if call else "microphone")
    level = voice_level(wav)
    if not call:
        last_voice.update(db=level, seconds=b - a, mic=seg.audio, gain=0.0)
    if vol < -42:
        log("transcribe skipped: too quiet", seg=seg.path.name, voice_db=level)
        return [], None
    gain = raise_voice(wav, level)
    if not call:
        last_voice["gain"] = gain
    log("voice level", seg=seg.path.name, voice_db=level, raised_db=gain)
    words = transcription_words()
    base = seg.actual_start + a
    asked, service = service, service or speech_service()
    if service in ("openai", "mac"):
        name = (f"OpenAI {OPENAI_MODEL}, in the cloud" if service == "openai" else
                "the Mac's speech recognition (SpeechAnalyzer), on this Mac")
        try:
            found, lang = openai_transcribe(wav, workdir, i, gain) if service == "openai" else apple_transcribe(wav)
            last_speech_service = f"{name}; {last_timing}" if service == "openai" else name
            _last_language = lang or _last_language
            last_words[:] = [(base + x, base + y, w) for x, y, w in _heard]
            return collapse_loops([(base + x, base + y, t) for x, y, t in found if t.strip()]), lang
        except Exception as e:  # noqa: BLE001
            if isinstance(e, OpenAIRefused):
                block_openai(e.reason)
                log("transcribe: openai refused, using whisper on this Mac", reason=e.reason)
            else:
                log_exc(f"transcribe: {service} failed, using whisper on this Mac", e)
            last_speech_service = f"{whisper_label()}, on this Mac ({name.split(',')[0]} failed: {str(e)[:120]})"
    elif not asked and picked_speech() == "openai" and openai_blocked():
        last_speech_service = f"{whisper_label()}, on this Mac (OpenAI skipped: {openai_blocked()})"
    else:
        last_speech_service = f"{whisper_label()}, on this Mac"
    out = workdir / f"speech-{i}"
    allowed = languages()
    data = run_whisper(wav, out, allowed[0] if len(allowed) == 1 else "auto")
    detected = data.get("result", {}).get("language")
    if len(allowed) > 1 and detected not in allowed:
        # whisper heard another language: on near-silence it invents Russian or Japanese subtitle credits
        fallback = _last_language if _last_language in allowed else allowed[0]
        log("transcribe: language not allowed, again", detected=detected, allowed=",".join(allowed), using=fallback)
        data = run_whisper(wav, out, fallback)
        data.setdefault("result", {})["language"] = fallback
    _last_language = data.get("result", {}).get("language") or _last_language
    last_words[:] = [(base + x, base + y, w) for x, y, w in whisper_words(
        [s for s in data.get("transcription", []) if not is_junk(s.get("text", ""))])]
    res = []
    for s in data.get("transcription", []):
        text = s.get("text", "").strip()
        if is_junk(text) or (words and text.lower().strip(" .") == words.lower().strip(" .")):
            continue  # whisper can repeat its prompt on near-silence
        res.append((base + s["offsets"]["from"] / 1000, base + s["offsets"]["to"] / 1000, text))
    return collapse_loops(res), data.get("result", {}).get("language")


def dwell_points(win: list) -> list:
    """Longest periods where the cursor rested (that is where you were pointing)."""
    runs, i = [], 0
    while i < len(win):
        j = i
        while j + 1 < len(win) and math.dist(win[j + 1][1:3], win[i][1:3]) < 8:
            j += 1
        runs.append((win[j][0] - win[i][0], win[i], win[j]))
        i = j + 1
    runs.sort(key=lambda r: -r[0])
    chosen = []
    for dur, a, b in runs:
        if dur < 0.3:
            break
        if all(math.dist(a[1:3], c[1:3]) > 120 for _, c, _ in chosen):
            chosen.append((dur, a, b))
        if len(chosen) == 2:
            break
    return [((a[0] + b[0]) / 2, a[1], a[2], dur) for dur, a, b in sorted(chosen, key=lambda r: r[1][0])]


def cursor_at(samples: list, t: float):
    best = None
    for s in samples:
        if s[0] <= t:
            best = s
        else:
            break
    return best or (samples[0] if samples else None)


def app_at(apps: list, t: float) -> str:
    name = ""
    for at, a in apps:
        if at <= t:
            name = a
    return name or (apps[0][1] if apps else "")


def seg_for(segs: list, t: float) -> Clip:
    for s in segs:
        if s.clip_from - 0.05 <= t <= (s.clip_to or 0) + 0.05:
            return s
    return min(segs, key=lambda s: min(abs(t - s.clip_from), abs(t - (s.clip_to or s.clip_from))))


# -- what the screen did by itself: the result of a click, a page loading, a dialog, something shown briefly --
CHANGE_SIZE = (320, 180)  # frames are compared at this size, in grey levels
CHANGE_MIN = 0.004  # a screen change gets a frame of its own when this share of the screen changed (0.4 %)
AFTER_CLICK_MIN = 0.0005  # the smallest visible result of a click (0.05 %; the mouse cursor is masked out)
AFTER_CLICK_WINDOW = 1.5  # a click's result starts within this many seconds
FRAME_WORKERS = max(1, min(4, (os.cpu_count() or 2) // 2))  # frames rendered at once (the recorder keeps running)
QUIET = 1.0  # a change is over when nothing moved for this long
MAX_CHANGE = 3.0  # a change that goes on longer (an animation, a video) is cut into pieces this long


def grey_frames(seg: Clip, size: tuple[int, int]):
    """The clip's frames from clip_from to clip_to at FPS, scaled to size, in grey levels: (video time, image).
    Video time is wall clock as the chunk timing has it, before the lag is taken off."""
    from PIL import Image

    a = max(0.0, seg.clip_from - seg.actual_start)
    b = min(seg.duration, (seg.clip_to or seg.clip_from) - seg.actual_start)
    if b - a < 0.5:
        return
    W, H = size
    proc = subprocess.Popen([FFMPEG, "-hide_banner", "-loglevel", "error", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}",
                             "-i", str(seg.path), "-an", "-vf", f"fps={FPS},scale={W}:{H},format=gray",
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    try:
        i = 0
        while True:
            raw = proc.stdout.read(W * H)
            if len(raw) < W * H:
                return
            yield seg.actual_start + a + i / FPS, Image.frombytes("L", (W, H), raw)
            i += 1
    finally:
        proc.stdout.close()
        proc.wait()


LAG_STEPS = [k / FPS for k in range(0, int(2 * FPS) + 1)]  # lags tried: 0 to 2 s, one frame apart


def video_lag(seg: Clip, samples: list) -> float:
    """How far the picture runs behind the wall clock. A chunk's start is estimated from when its file was
    written, so encoder and muxer latency make the video look later than it was (about 0.8 s with
    ScreenCaptureKit). Measured from the mouse cursor the capture draws: masked where the cursor samples say it
    was, shifted by the right lag, the frame-to-frame change left over is smallest. 0 when that is not clear
    (too little movement)."""
    from PIL import ImageChops, ImageDraw

    if seg.capture == "avfoundation" or seg.actual_start is None or len(samples) < 10:
        return 0.0
    W, H = 480, 270
    fx, fy, fw, fh = seg.screen["frame"]
    cw, ch = 26 * W / fw + 2, 32 * H / fh + 2  # the arrow cursor
    times = [s[0] for s in samples]

    def at(t):
        i = bisect.bisect_right(times, t) - 1
        return samples[max(i, 0)]

    left = [0] * len(LAG_STEPS)
    moving = 0
    prev = None
    for t, img in grey_frames(seg, (W, H)):
        if prev is not None:
            diff = ImageChops.difference(img, prev).point(lambda v: 255 if v > 24 else 0)
            total = diff.histogram()[255]
            if 0 < total < W * H * 0.002:  # only frames where little more than the cursor moved
                moving += 1
                for k, lag in enumerate(LAG_STEPS):
                    d = diff.copy()
                    draw = ImageDraw.Draw(d)
                    for q in (at(t - lag), at(t - 1 / FPS - lag)):
                        px, py = (q[1] - fx) * W / fw, ((fy + fh) - q[2]) * H / fh
                        draw.rectangle([px - 2, py - 2, px + cw, py + ch], fill=0)
                    left[k] += d.histogram()[255]
        prev = img
    best = min(range(len(LAG_STEPS)), key=lambda k: left[k])
    clear = moving >= 10 and left[0] > 0 and left[best] < left[0] * 0.85
    log("video lag", clip=seg.path.name, lag=LAG_STEPS[best] if clear else 0.0, frames=moving,
        left=" ".join(str(v) for v in left))
    return LAG_STEPS[best] if clear else 0.0


def screen_changes(seg: Clip, samples: list) -> list[dict]:
    """The bursts of change in a clip (a page loading, a dialog opening, a scroll), each with the state it settled
    in and the moment it differed most from before (to catch what was shown only briefly). The mouse cursor is
    masked out, so moving it does not count. Times are wall clock; boxes are fractions of the frame."""
    from PIL import ImageChops, ImageDraw

    if seg.capture == "avfoundation" or seg.actual_start is None:
        return []  # that capture has the widget, its ticking timer and the badges in the picture
    W, H = CHANGE_SIZE
    fx, fy, fw, fh = seg.screen["frame"]
    cw, ch = 40 * W / fw + 3, 48 * H / fh + 3  # the cursor image, generously
    cursor = [s for s in samples if seg.clip_from - 1 <= s[0] <= (seg.clip_to or seg.clip_from) + 1]

    def changed(img, other, *times) -> tuple[float, tuple | None]:
        diff = ImageChops.difference(img, other).point(lambda v: 255 if v > 24 else 0)
        draw = ImageDraw.Draw(diff)
        for t in times:  # where the cursor was drawn around these frames
            for s in cursor:
                if t - 0.3 <= s[0] <= t + 0.1:
                    px, py = (s[1] - fx) * W / fw, ((fy + fh) - s[2]) * H / fh
                    draw.rectangle([px - 3, py - 3, px + cw, py + ch], fill=0)
        box = diff.getbbox()
        return diff.histogram()[255] / (W * H), box and (box[0] / W, box[1] / H, box[2] / W, box[3] / H)

    bursts: list[dict] = []
    prev = ref = None
    ref_t = t = 0.0
    burst: dict | None = None

    def close(img, at):
        net, box = changed(img, ref, at, ref_t)
        burst.update(net=net, box=box, t=min(burst["last"] + 0.2, at))
        if max(net, burst["peak"]) >= AFTER_CLICK_MIN:
            bursts.append(burst)

    for vt, img in grey_frames(seg, (W, H)):
        t = vt - seg.lag  # when it was on screen
        if prev is None:
            prev, ref, ref_t = img, img, t
            continue
        step, _ = changed(img, prev, t, t - 1 / FPS)
        if step >= 0.0003:
            burst = burst or dict(start=t, last=t, peak=0.0, peak_t=t, peak_box=None)
            burst["last"] = t
        if burst is not None:
            vs_before, box = changed(img, ref, t, ref_t)
            if vs_before > burst["peak"]:
                burst.update(peak=vs_before, peak_t=t, peak_box=box)
            if t - burst["last"] >= QUIET or t - burst["start"] >= MAX_CHANGE:
                close(img, t)
                ref, ref_t, burst = img, t, None
        prev = img
    if burst is not None:
        close(prev, t)
    return bursts


def shown_briefly(b: dict) -> bool:
    """The burst showed something that was gone again when it settled (a toast, a flash, an error)."""
    return b["peak"] >= CHANGE_MIN and b["net"] < b["peak"] / 3


def render_frame(seg: Clip, t: float, x: float | None, y: float | None, base: Path,
                 region: tuple | None = None) -> dict:
    """The frame at wall-clock time t: `full` (scaled down) and `zoom`, a crop around the cursor at (x, y), or
    around region (fractions of the frame: what changed) when given. A red ring marks the cursor."""
    from PIL import Image, ImageDraw

    off = min(max(t + seg.lag - seg.actual_start, 0), max(seg.duration - 0.15, 0))
    png = base.with_suffix(".png")
    # The very end of a clip can lack a decodable frame (after a pause its reported length may reach past
    # the last video frame): step back until one comes out, so that a moment there cannot fail the batch.
    for back in (0.0, 0.5, 1.0, 2.0, off):
        png.unlink(missing_ok=True)
        subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{max(off - back, 0.0):.3f}",
                        "-i", str(seg.path), "-frames:v", "1", str(png)], check=False)
        if png.exists() and png.stat().st_size > 0:
            break
    else:
        raise RuntimeError(f"no frame at {off:.1f}s in {seg.path.name}")
    img = Image.open(png).convert("RGB")
    png.unlink(missing_ok=True)
    W, H = img.size
    fx, fy, fw, fh = seg.screen["frame"]
    out: dict = {"pt": None, "on_screen": False}
    crop = None
    if x is not None and y is not None:
        lx, ly = x - fx, (fy + fh) - y  # Cocoa (bottom-left origin) -> screen top-left points
        out = {"pt": (round(lx), round(ly)), "on_screen": 0 <= lx <= fw and 0 <= ly <= fh}
        if out["on_screen"]:
            px, py = lx * W / fw, ly * H / fh
            d = ImageDraw.Draw(img)
            r, w = W / 70, max(3, int(W / 640))
            d.ellipse([px - r - w, py - r - w, px + r + w, py + r + w], outline=(255, 255, 255), width=w)
            d.ellipse([px - r, py - r, px + r, py + r], outline=(255, 30, 30), width=w)
            crop = (px, py, W * 0.32, H * 0.32)
    if region:
        x0, y0, x1, y1 = region[0] * W, region[1] * H, region[2] * W, region[3] * H
        cw, ch = min(W, max((x1 - x0) * 1.3, W * 0.32)), min(H, max((y1 - y0) * 1.3, H * 0.32))
        crop = ((x0 + x1) / 2, (y0 + y1) / 2, cw, ch) if cw < W * 0.8 or ch < H * 0.8 else None
    if crop:
        cx, cy, cw, ch = crop
        left = int(min(max(cx - cw / 2, 0), W - cw))
        top = int(min(max(cy - ch / 2, 0), H - ch))
        zoom = base.parent / (base.name + "_zoom.jpg")
        img.crop((left, top, left + int(cw), top + int(ch))).save(zoom, quality=85)
        out["zoom"] = str(zoom)
    full = base.parent / (base.name + "_full.jpg")
    img.resize((1600, int(1600 * H / W))).save(full, quality=80)
    out["full"] = str(full)
    return out


def make_sheet(tiles: list[tuple[str, str]], out: Path, cols: int | None = None, tile: tuple = (640, 400)) -> Path:
    """One image of several (a contact sheet): each fitted into a tile, labelled, in a grid."""
    from PIL import Image, ImageDraw, ImageFont

    cols = cols or max(1, math.ceil(math.sqrt(len(tiles))))
    rows = math.ceil(len(tiles) / cols)
    tw, th = tile
    label_h, pad = 34, 8
    sheet = Image.new("RGB", (pad + cols * (tw + pad), pad + rows * (label_h + th + pad)), (28, 28, 30))
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:  # Pillow before 10.1
        font = ImageFont.load_default()
    draw = ImageDraw.Draw(sheet)
    for k, (path, label) in enumerate(tiles):
        r, c = divmod(k, cols)
        x, y = pad + c * (tw + pad), pad + r * (label_h + th + pad)
        draw.text((x + 4, y + 5), label, fill=(255, 255, 255), font=font)
        im = Image.open(path).convert("RGB")
        im.thumbnail((tw, th))
        sheet.paste(im, (x + (tw - im.width) // 2, y + label_h + (th - im.height) // 2))
    if out.suffix == ".png":
        sheet.save(out)
    else:
        sheet.save(out, quality=85)
    return out


def spread(items: list, n: int) -> list:
    """At most n of items, evenly spread over the list (all of them when they fit)."""
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


# Words that point at the screen. The strong ones are deliberate ("look here"); the weak ones are just as often
# filler ("that's odd", "da ist"), so they count only when the screen changed within a second of them.
CUES_STRONG = {"here", "look", "now", "watch", "hier", "schau", "schaut", "guck", "guckt"}
CUES_WEAK = {"this", "that", "there", "these", "those", "see", "dies", "diese", "dieser", "dieses", "diesen", "dort",
             "da", "jetzt"}


def spoken_cues(words: list[tuple[float, float, str]], speech: list, bursts: list[dict]) -> list[tuple[float, str, int]]:
    """The moments a word names: [(time, word, index of its sentence)]. words: [(from, to, word)] and speech:
    [(from, to, sentence)], both at wall-clock times; bursts: the screen's changes (screen_changes)."""
    out = []
    for f, _, w in words:
        word = plain_word(w)
        if word not in CUES_STRONG and not (word in CUES_WEAK and any(abs(b["start"] - f) <= 1.0 for b in bursts)):
            continue
        # its sentence: the nearest that has the word (word and sentence times can differ by a moment)
        near = [(max(a - f, f - b, 0.0), k) for k, (a, b, text) in enumerate(speech)
                if a - 1.0 <= f <= b + 1.0 and word in map(plain_word, text.split())]
        if near:
            out.append((f, word, min(near)[1]))
    return out


def select_moments(moments: list[dict], limit: int) -> list[dict]:
    """The moments a batch shows, at most limit, in time order. What was said comes first: one moment for every
    sentence, then the further moments of sentences (a second click, another resting point), then what the screen
    did by itself (at most a third of the limit), and only then clicks without speech, which are navigation
    context. Each group is spread evenly when it does not fit."""
    by_time = sorted(moments, key=lambda m: m["t"])
    first, more, seen = [], [], set()
    for m in by_time:
        if m["speech"] is None:
            continue
        (more if m["speech"] in seen else first).append(m)
        seen.add(m["speech"])
    changes = [m for m in by_time if m["speech"] is None and m["kind"] in ("change", "flash")]
    silent = [m for m in by_time if m["speech"] is None and m["kind"] not in ("change", "flash")]
    chosen = spread(first, limit)
    chosen += spread(more, limit - len(chosen))
    chosen += spread(changes, min(limit - len(chosen), max(limit // 3, 1)))
    chosen += spread(silent, limit - len(chosen))
    return sorted(chosen, key=lambda m: m["t"])


def process_batch(job: dict, d: Path) -> dict:
    no, t0, t1 = job["no"], job["t0"], job["t1"]
    samples, apps = job["samples"], job["apps"]
    frames = d / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    work = d / "work"
    work.mkdir(exist_ok=True)

    # 0. the recorded video: one clip per recorder, joined from its chunks; and what is missing. Transcribed again
    # (`visual-mode retranscribe`): the clips the batch kept, with sound
    again = bool(job.get("from_video"))
    if again:
        video = json.loads((d / "video.json").read_text())
        segs = []
        for c in video["clips"]:
            clip = Clip(d / c["file"], c["screen"], c.get("audio") or "kept", c["actual_start"], c["duration"], c["clip_from"],
                        c["clip_to"], c.get("capture"), call=bool(c.get("call")))
            clip.lag = c.get("lag", 0.0)
            segs.append(clip)
        for old in frames.glob("*"):  # made anew below
            old.unlink(missing_ok=True)
        if (d / "timeline.md").exists() and not (d / "timeline-before.md").exists():
            shutil.copy2(d / "timeline.md", d / "timeline-before.md")  # the first timeline, kept once
    else:
        segs = [c for i, part in enumerate(job["parts"]) if (c := join_chunks(part, t0, t1, work, i))]
    gaps = sorted(g for part in job["parts"] for g in gaps_of(part))
    if gaps:
        log("recording gaps", batch=no, gaps=" ".join(f"{a - t0:.1f}-{b - t0:.1f}s" for a, b in gaps))
    if not segs:
        if not job["manual"] and not again:
            shutil.rmtree(d, ignore_errors=True)
            emit({"batch": no, "skipped": "nothing recorded", "t": now()})
            return {"batch": no, "skipped": True, "moments": 0}
        raise RuntimeError("no recorded video for this batch (recorder produced no chunks)")

    # 1. transcript (wall-clock timestamps), and each word heard with its time
    speech, lang, heard, voices = [], None, [], []
    from_call: set = set()  # sentences of the call track (the sound the Mac played)
    for i, s in enumerate(segs):
        if s.duration < 0.3 or s.actual_start is None:
            continue
        a = max(0.0, s.clip_from - s.actual_start)
        b = min(s.duration, (s.clip_to or t1) - s.actual_start)
        if b - a < 0.3:
            continue
        mine, l = transcribe(s, a, b, work, i, job.get("service") or "")
        heard += last_words
        voices += [dict(last_voice)] if last_voice else []
        lang = lang or l
        if s.call:  # the other people in a call: their own sentences, marked CALL
            res, l = transcribe(s, a, b, work, i, job.get("service") or "", call=True)
            speech += res
            from_call.update(res)
            lang = lang or l
            mine = drop_echoes(mine, res)  # the call from the speakers, heard by the microphone too
        speech += mine
    speech.sort()
    calls = [k for k, x in enumerate(speech) if x in from_call]  # which sentences others in a call said
    # how loud the voice was: the loudest part's (a quiet batch is told in the timeline and the widget)
    voice = max(voices, key=lambda v: v["db"]) if voices else None
    log("transcript", batch=no, sentences=len(speech), lang=lang,
        segs=" ".join(f"{s.path.name}:{s.duration:.1f}s" for s in segs))

    if not speech and not job["manual"] and not again:
        shutil.rmtree(d, ignore_errors=True)
        emit({"batch": no, "skipped": "no speech", "t": now()})
        return {"batch": no, "skipped": True, "moments": 0, "voice": voice}

    # 2. pointing moments
    def in_range(s):
        return t0 <= s[0] <= t1

    clicks = []
    for i, s in enumerate(samples):
        if not (s[3] and (i == 0 or not samples[i - 1][3]) and not s[4] and in_range(s)):
            continue
        # A double or triple click is one action: one moment, not three copies of the same picture.
        if clicks and s[0] - clicks[-1][0] < 1.0 and math.dist((s[1], s[2]), (clicks[-1][1], clicks[-1][2])) < 30:
            continue
        clicks.append(s)
    moments = []  # dict(t, x, y, kind, speech, dwell)
    used_clicks = set()
    for si, (ts, te, _) in enumerate(speech):
        cs = [c for c in clicks if ts - 0.5 <= c[0] <= te + 0.5]
        if cs:
            for c in cs[:2]:
                used_clicks.add(c[0])
                moments.append(dict(t=c[0], x=c[1], y=c[2], kind="click", speech=si, dwell=0))
            continue
        win = [s for s in samples if ts <= s[0] <= te and not s[4]]
        dw = dwell_points(win)
        if not dw:
            c = cursor_at(samples, (ts + te) / 2)
            if c:
                dw = [((ts + te) / 2, c[1], c[2], 0)]
        for t, x, y, dur in dw:
            moments.append(dict(t=t, x=x, y=y, kind="point", speech=si, dwell=dur))
    for c in clicks:
        if c[0] not in used_clicks:
            moments.append(dict(t=c[0], x=c[1], y=c[2], kind="click", speech=None, dwell=0))
    end = cursor_at(samples, t1 - END_MARGIN)
    end_t = max(t0, t1 - END_MARGIN)

    # 2b. what the screen did by itself: the result of each click, other changes, what was shown only briefly
    for s in segs:
        s.lag = video_lag(s, samples)
    bursts = [b for s in segs for b in screen_changes(s, samples)]
    watched = [s for s in segs if s.capture != "avfoundation" and s.actual_start is not None]
    # words that point ("here", "look"): the cursor at that moment, unless a moment of the sentence shows that spot
    cues = spoken_cues(heard, speech, bursts)
    for t, word, si in cues:
        c = cursor_at(samples, t)
        if not c or c[4]:  # no cursor, or it was on the widget
            continue
        near = next((m for m in moments if m["speech"] == si and m.get("x") is not None and abs(m["t"] - t) < 2.0
                     and math.dist((m["x"], m["y"]), (c[1], c[2])) < 40), None)
        if near:
            near.setdefault("cue", word)
        else:
            moments.append(dict(t=t, x=c[1], y=c[2], kind="point", speech=si, dwell=0, cue=word))
    if cues:
        log("spoken cues", batch=no, cues=" ".join(f"{w}@{t - t0:.1f}" for t, w, _ in cues))
    taken: set[int] = set()
    for m in moments:
        if m["kind"] != "click":
            continue
        hit = next((k for k, b in enumerate(bursts) if m["t"] - 0.2 <= b["start"] <= m["t"] + AFTER_CLICK_WINDOW), None)
        if hit is not None:
            taken.add(hit)
            m["after"] = bursts[hit]
        elif any(s.clip_from <= m["t"] and m["t"] + AFTER_CLICK_WINDOW <= (s.clip_to or t1) for s in watched):
            m["no_change"] = True
    for k, b in enumerate(bursts):
        if k in taken:
            continue
        for kind, t, box, share in (("change", b["t"], b["box"], b["net"]),
                                    ("flash", b["peak_t"], b["peak_box"], b["peak"])):
            if kind == "change" and (share < CHANGE_MIN or t > end_t - 1.0):
                continue  # too small, or the END STATE frame shows it
            if kind == "flash" and not shown_briefly(b):
                continue
            c = cursor_at(samples, t)
            moments.append(dict(t=t, x=c and c[1], y=c and c[2], kind=kind, speech=None, dwell=0, region=box,
                                area=area_pt(box, seg_for(segs, t)), lasted=round(b["last"] - b["start"], 1)))
    if bursts:
        log("screen changes", batch=no, bursts=len(bursts), after_clicks=len(taken),
            changes=sum(m["kind"] == "change" for m in moments), flashes=sum(m["kind"] == "flash" for m in moments))

    found = len(moments)
    moments = select_moments(moments, MAX_MOMENTS)
    if found > len(moments):
        log("moments capped", batch=no, found=found, kept=len(moments))
    if end:
        moments.append(dict(t=end_t, x=end[1], y=end[2], kind="end", speech=None, dwell=0))

    # 3. frames (reuse a frame when two moments are basically the same picture): first which frames are needed,
    # then all of them at once, FRAME_WORKERS at a time (each is an ffmpeg run and a large image to draw on)
    rendered: list[dict] = []
    afters: dict[int, dict] = {}  # a click listed under two sentences has one after frame
    wanted: dict[str, tuple] = {}  # frame name -> what render_frame gets
    for k, m in enumerate(moments, 1):
        twin = next((r for r in rendered if abs(r["t"] - m["t"]) < 0.8 and r["kind"] not in ("change", "flash")
                     and m["kind"] not in ("change", "flash", "end")
                     and math.dist((r["x"], r["y"]), (m["x"], m["y"])) < 30), None)
        if twin:
            m["img"] = twin["img"]
        else:
            m["img"] = f"m{k:02d}"
            wanted[m["img"]] = (seg_for(segs, m["t"]), m["t"], m["x"], m["y"], m.get("region"))
        m["app"] = app_at(apps, m["t"])
        if m.get("after"):
            b = m["after"]
            if id(b) not in afters:
                brief = b["net"] < b["peak"] / 3  # most of it was gone again when the screen settled
                at = b["peak_t"] if brief else b["t"]
                c = cursor_at(samples, at)
                box = b["peak_box"] if brief else b["box"]
                afters[id(b)] = dict(t=at, brief=brief, area=area_pt(box, seg_for(segs, at)), img=f"m{k:02d}a")
                wanted[f"m{k:02d}a"] = (seg_for(segs, at), at, c and c[1], c and c[2], box)
            m["after"] = afters[id(b)]
        rendered.append(m)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=FRAME_WORKERS) as pool:
        images = dict(zip(wanted, pool.map(lambda name: render_frame(*wanted[name][:4], frames / name,
                                                                     region=wanted[name][4]), wanted)))
    for m in rendered:
        if isinstance(m["img"], str):  # the name of its frame (a twin names the frame of the moment it repeats)
            m["img"] = images[m["img"]]
    for a in afters.values():
        a["img"] = images[a["img"]]

    # 4. the video with its sound, kept for a closer look (`visual-mode frames`) and to listen again; for good
    # with VISUAL_MODE_KEEP_VIDEO=1
    video_until = None
    hours = video_hours()
    if again:
        video_until = video.get("until")  # the video stays as it is, for the time it was kept for
    elif KEEP_VIDEO or hours > 0:
        clips = []
        for i, c in enumerate(segs):
            dst = d / f"video-{i}.mkv"
            if KEEP_VIDEO:
                shutil.move(str(c.path), str(dst))
            else:
                subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(c.path),
                                "-map", "0", "-c", "copy", str(dst)], check=False)
            if dst.exists() and dst.stat().st_size > 0:
                clips.append(dict(file=dst.name, screen=c.screen, actual_start=c.actual_start, duration=c.duration,
                                  clip_from=c.clip_from, clip_to=c.clip_to, capture=c.capture, lag=c.lag, audio=c.audio,
                                  call=c.call))
        if clips:
            video_until = None if KEEP_VIDEO else now() + hours * 3600
            (d / "video.json").write_text(json.dumps({"until": video_until, "kept": True, "clips": clips}))

    # 5. timeline.md, and batch.json with what it is made of (for `visual-mode copy`)
    rec_s = sum((g.clip_to or t1) - g.clip_from for g in segs)
    info = [
        f"- Recorded {time.strftime('%H:%M:%S', time.localtime(t0))} to "
        f"{time.strftime('%H:%M:%S', time.localtime(t1))} ({int(rec_s)} s recorded"
        + (", paused in between; timestamps are wall-clock since start)"
           if t1 - t0 > rec_s + sum(b - a for a, b in gaps) + 3 else ")"),
        f"- Screen: {', '.join(dict.fromkeys(s.screen['label'] for s in segs))}, "
        f"spoken language: {lang or 'n/a'}",
    ]
    if speech and last_speech_service:
        info.append(f"- Transcribed with {last_speech_service}"
                    + (f", again at {time.strftime('%H:%M on %b %d')} (the first timeline: timeline-before.md)"
                       if again else ""))
    if any(s.call for s in segs):
        info.append("- Call: the sound the Mac played was recorded too (the other people in a call, a video). "
                    "Their sentences are `CALL` lines, the user's own `SAID` lines; both are feedback, and the "
                    "frames show where the user pointed meanwhile")
    if voice and voice["db"] < VOICE_QUIET:
        mic = f" from {voice['mic']}" if voice["mic"] != "kept" else ""  # kept: a video from before 1.8
        info.append(f"- Sound: the voice was very quiet ({voice['db']:.0f} dB{mic}; a microphone close "
                    f"by gives about {VOICE_TARGET:.0f} dB), raised for transcription: the transcript may miss or "
                    "mishear words")
    if gaps:
        info.append("- Recording gaps (the recorder failed and was restarted; anything said then is missing): "
                    + ", ".join(f"{fmt_dur(a - t0)}–{fmt_dur(b - t0)}" for a, b in gaps))
    if job.get("recovered"):
        info.append("- Recovered: recorded in an earlier visual-mode run that ended before this was sent "
                    "(crash or quit). Cursor data was not kept, so there are no pointing frames.")
    deliver = job.get("deliver") or deliver_mode()
    batch = {"no": no, "t0": t0, "t1": t1, "info": info, "deliver": deliver, "video_until": video_until,
             "video_forever": (KEEP_VIDEO or bool(again)) and video_until is None and (d / "video.json").exists(),
             "speech": speech, "moments": rendered, "transcribed_with": last_speech_service if speech else "",
             "calls": calls}
    timeline = d / "timeline.md"
    timeline.write_text(timeline_md(batch))
    (d / "batch.json").write_text(json.dumps(batch, ensure_ascii=False))
    shutil.rmtree(work, ignore_errors=True)
    if not KEEP_VIDEO and not again:
        shutil.rmtree(d / "raw", ignore_errors=True)  # kept after an earlier failure; processed now

    preview = " ".join(s[2] for s in speech)
    event = {"batch": no, "dir": str(d), "timeline": str(timeline), "seconds": int(rec_s),
             "moments": len(rendered), "speech": preview[:200], "gaps": len(gaps), "t": now()}
    if deliver["mode"] != "none":
        event["deliver"] = deliver
    if job.get("clipboard"):
        event["clipboard"] = True  # sent with `send --clipboard`: for pasting into a chat, not for the watching agent
    if again:
        event.update(retranscribed=True, send=bool(job.get("send")))  # for the agent only with --send
    emit(event)
    return dict(event, voice=voice)


def area_pt(box: tuple | None, seg: Clip) -> list | None:
    """A box in fractions of the frame as screen points from the top-left: [x0, y0, x1, y1]."""
    if not box:
        return None
    fw, fh = seg.screen["frame"][2:]
    return [round(box[0] * fw), round(box[1] * fh), round(box[2] * fw), round(box[3] * fh)]


def area_text(area: list | None) -> str:
    if not area:
        return "somewhere on the screen"
    return f"in the area ({area[0]}, {area[1]})–({area[2]}, {area[3]}) pt"


def timeline_md(b: dict, refs=None, paste: bool = False) -> str:
    """The timeline of a batch (batch.json) as Markdown. refs(img) gives the lines that point to a frame's images:
    by default their paths; for pasting into a chat, the number of the frame in the contact sheet."""
    no, t0 = b["no"], b["t0"]
    rel = lambda t: fmt_dur(t - t0)  # noqa: E731
    refs = refs or (lambda img: ([f"zoom: {img['zoom']}"] if img.get("zoom") else []) + [f"full: {img['full']}"])

    def img_lines(m):
        im = m["img"]
        where = (f"cursor at ({im['pt'][0]}, {im['pt'][1]}) pt" if im["on_screen"]
                 else "cursor on another screen" if im["pt"] else "cursor not recorded")
        lines = [f"  - {m['kind']} @ {rel(m['t'])} · {where}"
                 + (f" · rested {m['dwell']:.1f}s" if m["dwell"] else "")
                 + (f" · said \"{m['cue']}\"" if m.get("cue") else "")
                 + (f" · app: {m['app']}" if m["app"] else "")
                 + (f" · no visible change on screen within {AFTER_CLICK_WINDOW:g} s" if m.get("no_change") else "")]
        lines += [f"    {r}" for r in refs(im)]
        if m.get("after"):
            a = m["after"]
            what = "shown briefly, gone again soon after" if a["brief"] else "the state it settled in"
            lines.append(f"    after @ {rel(a['t'])}, what the click changed {area_text(a['area'])} ({what}):")
            lines += [f"      {r}" for r in refs(a["img"])]
        return lines

    out = [f"# visual-mode batch {no}", ""] + b["info"]
    if paste:
        out.append("- Images: one attached image with numbered frames. The red ring marks the mouse cursor at that "
                   "moment (where I was pointing): \"this\" and \"here\" mean what is under the ring. Frames of a screen "
                   "change show what changed. Coordinates are points from the top-left of the screen.")
    else:
        out.append("- Images: `full` = whole screen, `zoom` = crop around the cursor (for a screen change: around what "
                   "changed). The red ring marks the mouse cursor at that moment (where the user was pointing). "
                   "`after` = the screen once a click's result showed. Coordinates are points from the top-left of "
                   "the screen. A red frame or REC badge at the screen edges, if visible, is the recording "
                   "indicator; ignore it.")
        if b.get("video_until") or b.get("video_forever"):
            until = ("" if b.get("video_forever") else
                     f", kept until {time.strftime('%H:%M on %b %d', time.localtime(b['video_until']))}")
            out.append(f"- Closer look: `visual-mode frames {no} --at 0:12` (or `--at \"words that were said\"`) "
                       f"renders more frames around a moment from the video{until}; the video files in this "
                       f"folder (`video-*.mkv`) have the sound too, to listen again or transcribe it anew")
        if b["deliver"]["mode"] != "none":  # "none": the batch carries no word about branches, commits or PRs
            out.append(f"- Deliver: {deliver_label(b['deliver'])} (the mode when this batch was sent; "
                       "`deliver` in the event)")
    out += ["", "## Timeline", ""]
    speech, moments = b["speech"], b["moments"]
    by_speech: dict[int, list] = {}
    for m in moments:
        if m["speech"] is not None:
            by_speech.setdefault(m["speech"], []).append(m)
    calls = set(b.get("calls", []))  # sentences of the call's sound: others in a call
    entries = [(ts, "say", si) for si, (ts, _, _) in enumerate(speech)]
    entries += [(m["t"], "other", m) for m in moments if m["speech"] is None]
    labels = {"end": "END STATE (what the screen looks like now)", "click": "CLICK"}
    for t, kind, ref in sorted(entries, key=lambda e: e[0]):
        if kind == "say":
            out.append(f"- [{rel(t)}] {'CALL' if ref in calls else 'SAID'}: \"{speech[ref][2]}\"")
            for m in by_speech.get(ref, []):
                out += img_lines(m)
        else:
            if ref["kind"] == "change":
                label = f"SCREEN CHANGED {area_text(ref['area'])}"
            elif ref["kind"] == "flash":
                label = (f"SHOWN BRIEFLY {area_text(ref['area'])}, gone again within about "
                         f"{max(ref['lasted'], 0.2):.1f} s (a message? an error?)")
            else:
                label = labels.get(ref["kind"], ref["kind"].upper())
            out.append(f"- [{rel(t)}] {label}")
            out += img_lines(ref)
    if not speech:
        out += ["", "_No speech in this batch (sent manually)._"]
    out += ["", "## Full transcript", "", " ".join(s[2] for s in speech) or "_(none)_", ""]
    return "\n".join(out)


EXPIRE_EVERY = 600  # seconds between looks for batch videos whose time is up (and before each batch)


def expire_videos() -> None:
    """Delete the batch videos whose time is up (VISUAL_MODE_VIDEO_HOURS); frames and timelines stay."""
    for vj in BATCHES.glob("*/video.json"):
        try:
            v = json.loads(vj.read_text())
            if v.get("kept") and v.get("until") and now() > v["until"]:
                for c in v["clips"]:
                    (vj.parent / c["file"]).unlink(missing_ok=True)
                    (vj.parent / c["file"]).with_suffix(".mp4").unlink(missing_ok=True)  # made to play it
                v["kept"] = False
                vj.write_text(json.dumps(v))
                log("batch video deleted (time is up)", batch=vj.parent.name)
        except Exception as e:  # noqa: BLE001
            log_exc("deleting a batch video failed", e, file=str(vj))


# --------------------------------------------------------------------------------------------
# Widget (AppKit) + local HTTP control API
# --------------------------------------------------------------------------------------------


class WindowsPlatform:
    """Experimental: what the front end needs from Windows, through ctypes. Written without a Windows
    machine at hand; treat every call here as untested."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ct, self.wt, self.user32 = ctypes, wintypes, ctypes.windll.user32
        try:  # physical pixels everywhere: cursor, monitors and gdigrab then agree
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:  # noqa: BLE001
            try:
                self.user32.SetProcessDPIAware()
            except Exception:  # noqa: BLE001
                pass

    def screens(self) -> list[dict]:
        ct, wt = self.ct, self.wt

        class MonitorInfo(ct.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD),
                        ("szDevice", wt.WCHAR * 32)]

        found: list[dict] = []

        def each(monitor, dc, rect, data):
            info = MonitorInfo()
            info.cbSize = ct.sizeof(info)
            self.user32.GetMonitorInfoW(ct.c_void_p(monitor), ct.byref(info))
            r = info.rcMonitor
            w, h, n = r.right - r.left, r.bottom - r.top, len(found) + 1
            found.append({
                "id": n, "index": n - 1, "pixels": (r.left, r.top, w, h),
                # as on macOS: y grows upwards, so the cursor's y is stored negated (see run_app_tk)
                "frame": (r.left, -r.bottom, w, h), "scale": 1.0, "name": str(info.szDevice),
                "label": f"Display {n}" + (" (main)" if info.dwFlags & 1 else ""), "size": f"{w}×{h}"})
            return 1

        proc = ct.WINFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_void_p, ct.POINTER(wt.RECT), ct.c_void_p)(each)
        self.user32.EnumDisplayMonitors(None, None, proc, 0)
        return found

    def cursor(self) -> tuple[int, int, int]:
        """x, y from the top-left of the main display, and the pressed buttons (1 = left, 2 = right)."""
        p = self.wt.POINT()
        self.user32.GetCursorPos(self.ct.byref(p))
        buttons = (1 if self.user32.GetAsyncKeyState(0x01) & 0x8000 else 0) | (
            2 if self.user32.GetAsyncKeyState(0x02) & 0x8000 else 0)
        return p.x, p.y, buttons

    def foreground_app(self) -> str:
        buf = self.ct.create_unicode_buffer(256)
        self.user32.GetWindowTextW(self.user32.GetForegroundWindow(), buf, 256)
        return buf.value.rsplit(" - ", 1)[-1].strip()

    def keep_out_of_captures(self, root) -> None:
        """Ask Windows to leave the window out of screen captures (Windows 10 2004 and later)."""
        try:
            hwnd = self.user32.GetParent(root.winfo_id()) or root.winfo_id()
            self.user32.SetWindowDisplayAffinity(hwnd, 0x11)
        except Exception as e:  # noqa: BLE001
            log("window stays in captures", error=repr(e))

    def open(self, url: str) -> None:
        os.startfile(url)  # noqa: S606


def run_app_tk(plat) -> None:
    """Experimental front end for Windows, in tkinter: the same recorder, batches and local API as on macOS
    behind a plain window. It has the timer, record/pause, send, discard and the four pickers; it has no
    frame around the screen, no cursor ring, no menu-bar icon, no shortcuts and no compact mode.
    plat: the platform's screens(), cursor(), foreground_app(), keep_out_of_captures() and open()."""
    import tkinter as tk
    from tkinter import ttk

    HOME.mkdir(parents=True, exist_ok=True)
    threading.excepthook = _log_uncaught
    log("app starting", pid=os.getpid(), front_end="tkinter (experimental)")
    ctl = Controller()
    root = tk.Tk()
    root.title(f"{TOOL_LABEL} (experimental)")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    bg, fg, dim = "#262423", "#f4f1ea", "#9a948b"
    root.configure(bg=bg, padx=12, pady=10)

    def text(parent, size=10, color=fg, **kw):
        return tk.Label(parent, bg=bg, fg=color, font=("Segoe UI", size), anchor="w", **kw)

    def act(fn, *a, **k):  # recorder calls can take a moment: never on the window's own thread
        threading.Thread(target=fn, args=a, kwargs=k, daemon=True).start()

    head = tk.Frame(root, bg=bg)
    head.pack(fill="x")
    timer = text(head, 22, dim, text="0:00")
    timer.pack(side="left")
    state = text(head, 10, dim, text="")
    state.pack(side="left", padx=10)
    text(head, 10, fg, text=TOOL_LABEL).pack(side="right")

    row = tk.Frame(root, bg=bg)
    row.pack(fill="x", pady=(6, 8))
    rec = tk.Button(row, text="Record", width=11, command=lambda: act(ctl.toggle))
    send = tk.Button(row, text="Implement", width=11, command=lambda: act(ctl.send, manual=True))
    drop = tk.Button(row, text="Discard", width=11, command=lambda: act(ctl.discard))
    for b in (rec, send, drop):
        b.pack(side="left", padx=(0, 6))

    def picker(label):
        line = tk.Frame(root, bg=bg)
        line.pack(fill="x", pady=1)
        text(line, 9, dim, text=label, width=11).pack(side="left")
        box = ttk.Combobox(line, state="readonly", width=34)
        box.pack(side="left", fill="x", expand=True)
        return box

    screen_box, auto_box, deliver_box, mic_box = picker("Display"), picker("Auto-send"), picker("Deliver"), picker("Microphone")
    auto_titles = {0: "Off", 30: "Every 30 s", 60: "Every minute", 120: "Every 2 min", 300: "Every 5 min"}
    auto_box["values"] = [auto_titles[k] for k in AUTO_STEPS]
    deliver_modes = [("pr", "New PR per batch (from main)"), ("main", "Commit to main"), ("none", "No branch instructions")]
    lists = {"screens": None, "mics": None}

    def on_screen(_):
        i = screen_box.current()
        if i >= 0:
            act(ctl.select_screen, str(i + 1))

    def on_auto(_):
        act(ctl.set_auto, AUTO_STEPS[max(auto_box.current(), 0)])

    def on_deliver(_):
        i = deliver_box.current()
        if 0 <= i < len(deliver_modes):
            set_config("deliver", deliver_modes[i][0])

    def on_mic(_):
        i, names = mic_box.current(), lists["mics"] or []
        set_config("audio", "" if i <= 0 else "none" if i > len(names) else names[i - 1])

    for box, fn in ((screen_box, on_screen), (auto_box, on_auto), (deliver_box, on_deliver), (mic_box, on_mic)):
        box.bind("<<ComboboxSelected>>", fn)

    status = text(root, 9, dim, text="")
    status.pack(fill="x", pady=(8, 0))
    message = text(root, 9, fg, text="", wraplength=330, justify="left")
    message.pack(fill="x")
    text(root, 8, dim, text="LOG").pack(fill="x", pady=(8, 0))
    history = [text(root, 9, dim, text="") for _ in range(4)]
    for h in history:
        h.pack(fill="x")
        h.pr = ""  # the row's pull request: a click opens it
        h.bind("<Button-1>", lambda _e, h=h: h.pr and plat.open(h.pr))
    foot = tk.Frame(root, bg=bg)
    foot.pack(fill="x", pady=(8, 0))
    build = text(foot, 8, dim, text=BUILD + " · experimental on Windows", cursor="hand2")
    build.pack(side="left")
    build.bind("<Button-1>", lambda _: plat.open(BUILD_URL))

    def shutdown():
        ctl.shutdown()
        root.destroy()

    tk.Button(foot, text="Quit", command=shutdown).pack(side="right")
    root.protocol("WM_DELETE_WINDOW", shutdown)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), api_handler(ctl, lambda: root.after(0, shutdown)))
    except OSError:
        print(f"visual-mode already running on port {PORT}", file=sys.stderr)
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    ctl.update_screens(plat.screens())  # selects the first
    try:  # the last picked screen, if it is still there
        saved = json.loads((HOME / "state.json").read_text()).get("screen_id")
        ctl.screen = next((x for x in ctl.screens if x["id"] == saved), ctl.screen)
    except (OSError, ValueError, AttributeError):
        pass
    root.update_idletasks()
    plat.keep_out_of_captures(root)
    ticks = {"n": 0, "error_at": 0.0}

    def refresh():
        recording, paused = bool(ctl.recording), bool(ctl.paused_with_unsent())
        timer.config(text=fmt_dur(ctl.unsent_seconds()), fg="#ff453a" if recording else "#ff9f0a" if paused else dim)
        state.config(text="Sending…" if ctl.sending else "Recording" if recording else
                     "Paused · not sent yet" if paused else "Ready to record" if ctl.screen else "Pick a display")
        rec.config(text="Pause" if recording else "Resume" if paused else "Record",
                   state="normal" if (recording or ctl.screen) else "disabled")
        can_send = ctl.has_unsent() and not ctl.sending
        send.config(state="normal" if can_send else "disabled")
        drop.config(state="normal" if can_send else "disabled")
        if ticks["n"] % 30 == 0:
            ctl.update_screens(plat.screens())
        labels = [x["label"] for x in ctl.screens]
        if labels != lists["screens"]:
            lists["screens"] = labels
            screen_box["values"] = [f"{x['label']} ({x['size']})" for x in ctl.screens]
        chosen = next((i for i, x in enumerate(ctl.screens) if ctl.screen and x["id"] == ctl.screen["id"]), -1)
        if chosen >= 0 and screen_box.current() != chosen:
            screen_box.current(chosen)
        want = AUTO_STEPS.index(ctl.auto) if ctl.auto in AUTO_STEPS else 0
        if auto_box.current() != want:
            auto_box.current(want)
        mode = deliver_mode()
        titles = [t for _, t in deliver_modes] + ([f"Branch / PR: {mode.get('target')}"] if mode["mode"] == "branch" else [])
        if list(deliver_box["values"]) != titles:
            deliver_box["values"] = titles
        want = next((i for i, (k, _) in enumerate(deliver_modes) if k == mode["mode"]), len(titles) - 1)
        if deliver_box.current() != want:
            deliver_box.current(want)
        if ticks["n"] % 90 == 0 or lists["mics"] is None:
            names = audio_devices()
            if names != lists["mics"]:
                lists["mics"] = names
                mic_box["values"] = [f"System input ({system_audio_device()})"] + names + ["No microphone"]
        picked, names = str(config_value("audio") or ""), lists["mics"] or []
        want = len(names) + 1 if picked == "none" else names.index(picked) + 1 if picked in names else 0
        if mic_box.current() != want:
            mic_box.current(want)
        quiet = ctl.status in ("Ready",) or ctl.status.startswith(("Will record", "Recording "))
        status.config(text="" if quiet else ctl.status)
        message.config(text=f"{fmt_ago(ctl.claude_msg_at)} · {ctl.claude_msg}" if ctl.claude_msg
                       else "Waiting for your first batch", fg=fg if ctl.claude_msg else dim)
        shown = list(ctl.history)[:4]
        for i, line in enumerate(history):
            if i >= len(shown):
                line.pr = ""
                line.config(text="Nothing sent yet" if i == 0 else "", cursor="")
                continue
            h, st = shown[i], shown[i]["state"]
            what = (outcome_label(h["outcome"]) if h.get("outcome") and st.startswith("→") else
                    st[2:].replace("Claude · ", "").replace("agent · ", "") if st.startswith("→") else
                    "processing…" if st.startswith("processing") else
                    "skipped, nothing said" if st.startswith("skipped") else "failed")
            line.pr = (h.get("outcome") or {}).get("pr", "")
            line.config(text=f"{fmt_ago(h['sent_at'])}   #{h['batch']}   {fmt_dur(h['seconds'])}   {what}"
                        + ("  ↗" if line.pr else ""), cursor="hand2" if line.pr else "")

    def tick():
        t = now()
        ctl.ui_tick_at = t
        try:
            x, y, buttons = plat.cursor()
            wx, wy, ww, wh = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
            ctl.widget_frame = (wx, -(wy + wh), ww, wh)
            inside = wx <= x <= wx + ww and wy <= y <= wy + wh
            ctl.sample(t, x, -y, buttons, inside, plat.foreground_app())
            ctl.tick()
            if ticks["n"] % 6 == 0:
                refresh()
            ticks["n"] += 1
        except Exception as e:  # noqa: BLE001
            if t - ticks["error_at"] > 10:
                ticks["error_at"] = t
                log_exc("ui refresh failed (window keeps running)", e)
        root.after(33, tick)

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: root.after(0, shutdown))
    print(f"visual-mode running · http://127.0.0.1:{PORT} · data in {HOME} · log {LOG}", flush=True)
    log("app started", pid=os.getpid(), version=VERSION, build=BUILD_DETAIL, screen=ctl.screen and ctl.screen["label"],
        audio=default_audio_device())
    refresh_latest()  # is a newer visual-mode out? (in the background)
    tick()
    root.mainloop()


def api_handler(ctl, quit_soon):
    """The local HTTP API the command line talks to, for whichever front end runs the app.
    quit_soon: ends the app from its own main thread."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def refused(self) -> bool:
            """Only the command line may use the API: a web page in a browser could otherwise start a recording
            of the screen and microphone, send a batch or put words in the widget (a fetch to 127.0.0.1 needs no
            permission). Browsers mark their requests (Origin, Sec-Fetch-Site); a page that reaches the port
            through DNS rebinding names another Host. The command line sends none of these."""
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site") or host not in (
                    "", "127.0.0.1", "localhost"):
                log("api refused: from a browser", path=self.path, origin=self.headers.get("Origin") or "-",
                    host=host or "-")
                self.reply({"ok": False, "error": "the visual-mode API is only for its command line"}, 403)
                return True
            return False

        def do_GET(self):
            if self.refused():
                return
            path = urllib.parse.urlparse(self.path).path
            if path == "/status":
                return self.reply(ctl.state())
            if path == "/screens":
                sel = ctl.screen and ctl.screen["id"]
                return self.reply({"ok": True, "screens": [
                    {"n": i, "label": x["label"], "size": x["size"], "id": x["id"], "selected": x["id"] == sel}
                    for i, x in enumerate(ctl.screens, 1)]})
            self.reply({"ok": False, "error": "not found"}, 404)

        def do_POST(self):
            if self.refused():
                return
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
            log("api", path=self.path, body=body[:200])
            try:
                if u.path == "/screen":
                    return self.reply(ctl.select_screen(q.get("which", [""])[0]))
                if u.path == "/start":
                    return self.reply(ctl.start())
                if u.path == "/discard":
                    return self.reply(ctl.discard())
                if u.path == "/stop":
                    return self.reply(ctl.stop())
                if u.path == "/toggle":
                    return self.reply(ctl.toggle())
                if u.path == "/send":
                    return self.reply(ctl.send(manual=True, clipboard=q.get("clipboard", ["0"])[0] == "1"))
                if u.path == "/retry":
                    return self.reply(ctl.retry(int(q.get("batch", ["0"])[0])))
                if u.path == "/retranscribe":
                    return self.reply(ctl.retranscribe(int(q.get("batch", ["0"])[0]), q.get("service", [""])[0],
                                                       q.get("send", ["0"])[0] == "1"))
                if u.path == "/mic":
                    return self.reply(ctl.select_mic(q.get("name", [""])[0]))
                if u.path == "/voice":
                    return self.reply(ctl.set_voice(q.get("on", ["0"])[0] == "1"))
                if u.path == "/call":
                    return self.reply(ctl.set_call(q.get("on", ["0"])[0] == "1"))
                if u.path == "/auto":
                    return self.reply(ctl.set_auto(int(q.get("seconds", ["0"])[0])))
                if u.path == "/outcome":
                    return self.reply(ctl.set_outcome(int(q.get("batch", ["0"])[0]), q.get("state", [""])[0],
                                                       body, q.get("pr", [""])[0]))
                if u.path == "/say":
                    ctl.claude_msg = body.strip()
                    ctl.claude_msg_at = now()
                    return self.reply({"ok": True})
                if u.path == "/options":
                    ctl.want_options = True
                    return self.reply({"ok": True})
                if u.path == "/show":
                    d = batch_dir(int(q["batch"][0]) if q.get("batch", [""])[0].isdigit() else None)
                    if not d:
                        return self.reply({"ok": False, "error": "no such batch"})
                    ctl.want_batch = int(d.name.split("-")[0])
                    return self.reply({"ok": True, "batch": ctl.want_batch})
                if u.path == "/quit":
                    self.reply({"ok": True})
                    quit_soon()
                    return
            except Exception as e:  # noqa: BLE001
                log_exc("api request failed", e, path=self.path)
                return self.reply({"ok": False, "error": str(e)}, 500)
            self.reply({"ok": False, "error": "not found"}, 404)

    return Handler


def run_app() -> None:
    if WINDOWS:
        return run_app_tk(WindowsPlatform())
    import AppKit as K
    import objc
    import Quartz
    from PyObjCTools import AppHelper

    # The widget's main thread gets the interpreter back sooner from a busy batch worker (default 5 ms): every
    # AppKit call releases it, so a refresh waited up to 5 ms per call while a batch was processed.
    sys.setswitchinterval(0.001)
    HOME.mkdir(parents=True, exist_ok=True)
    threading.excepthook = _log_uncaught
    leftovers = sorted(p.name for p in RAW.glob("*")) if RAW.exists() else []
    log("app starting", pid=os.getpid(), leftover_raw=",".join(leftovers) or "none")
    threading.Thread(target=ensure_sck, daemon=True, name="vmcapture-build").start()
    threading.Thread(target=ensure_voice, daemon=True, name="vmvoice-build").start()
    ctl = Controller()  # recovers what an earlier run left in RAW; never wipe it here

    def screen_info(s) -> dict:
        did = int(s.deviceDescription()["NSScreenNumber"])
        _, ids, n = Quartz.CGGetActiveDisplayList(16, None, None)
        ids = list(ids[:n])
        f = s.frame()
        name = str(s.localizedName())
        return {"id": did, "index": ids.index(did) if did in ids else 0,
                "frame": (f.origin.x, f.origin.y, f.size.width, f.size.height),
                "scale": float(s.backingScaleFactor()),
                "name": name, "label": name, "size": f"{int(f.size.width)}×{int(f.size.height)}"}

    def all_screens() -> list[dict]:
        infos = [screen_info(s) for s in K.NSScreen.screens()]
        for i in infos:  # identical monitors: make labels unique
            same = [j for j in infos if j["label"] == i["label"]]
            if len(same) > 1:
                i["label"] += f" #{same.index(i) + 1}"
        return infos

    # -- recording indicator: red pulsing frame + REC badge on the recorded display, -------
    # -- "Not recorded" badge on every other display. Click-through, kept out of the capture.
    overlays: dict = {"key": None, "wins": []}

    def make_overlay(s, mode: str):
        """mode: "rec" (being recorded, red pulsing), "ready" / "flash" (grey: recorded when you
        press Rec; "flash" = thicker, right after picking it), "paused" (orange, like the widget's timer:
        recorded content waits to be sent or discarded), "off" (other screen)."""
        recorded = mode != "off"
        f, vf = s.frame(), s.visibleFrame()
        w = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            f, K.NSWindowStyleMaskBorderless, K.NSBackingStoreBuffered, False)
        w.setFrame_display_(f, False)
        w.setReleasedWhenClosed_(False)
        w.setOpaque_(False)
        w.setBackgroundColor_(K.NSColor.clearColor())
        w.setHasShadow_(False)
        w.setIgnoresMouseEvents_(True)
        w.setLevel_(K.NSStatusWindowLevel)
        if os.environ.get("VISUAL_MODE_SHOW_IN_CAPTURES") != "1":  # 1: other recorders see the frames (to film a demo)
            w.setSharingType_(K.NSWindowSharingNone)
        w.setCollectionBehavior_(K.NSWindowCollectionBehaviorCanJoinAllSpaces
                                 | K.NSWindowCollectionBehaviorStationary
                                 | K.NSWindowCollectionBehaviorFullScreenAuxiliary
                                 | K.NSWindowCollectionBehaviorIgnoresCycle)
        fw, fh = f.size.width, f.size.height
        root = K.NSView.alloc().initWithFrame_(K.NSMakeRect(0, 0, fw, fh))
        red = K.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 0.13, 0.13, 1.0)
        if recorded:
            border = K.NSView.alloc().initWithFrame_(K.NSMakeRect(0, 0, fw, fh))
            border.setWantsLayer_(True)
            layer = border.layer()
            grey = K.NSColor.colorWithSRGBRed_green_blue_alpha_(0.55, 0.55, 0.57, 1.0)  # not recording
            dark_grey = K.NSColor.colorWithSRGBRed_green_blue_alpha_(0.27, 0.27, 0.29, 0.95)
            layer.setBorderWidth_({"rec": 10, "flash": 10}.get(mode, 6))
            layer.setBorderColor_((red if mode == "rec" else K.NSColor.systemOrangeColor() if mode == "paused"
                                   else grey).CGColor())
            pulse = Quartz.CABasicAnimation.animationWithKeyPath_("opacity")
            pulse.setFromValue_(1.0)
            pulse.setToValue_(0.35)
            pulse.setDuration_(0.8)
            pulse.setAutoreverses_(True)
            pulse.setRepeatCount_(1e9)
            if mode == "rec":
                layer.addAnimation_forKey_(pulse, "pulse")
                text, bg, size = ("●  REC    This screen is being recorded  ·  screen + microphone + cursor",
                                  red, 15)
            elif mode == "paused":
                text, bg, size = "⏸  Paused  ·  Resume records this screen", K.NSColor.systemOrangeColor(), 12
            else:
                text, bg, size = ("Ready  ·  press Rec to record this screen", dark_grey,
                                  15 if mode == "flash" else 12)
            root.addSubview_(border)
        else:
            text, bg, size = "Not recorded", K.NSColor.colorWithWhite_alpha_(0.25, 0.85), 12
        if not overlay_note_shown():  # the frame alone; "off" screens get no window at all
            w.setContentView_(root)
            w.orderFrontRegardless()
            return w
        lbl = K.NSTextField.labelWithString_(text)
        lbl.setFont_(K.NSFont.boldSystemFontOfSize_(size))
        lbl.setTextColor_(K.NSColor.whiteColor())
        lbl.sizeToFit()
        lw, lh = lbl.frame().size.width, lbl.frame().size.height
        cw, ch = lw + 32, lh + 14
        top = vf.origin.y + vf.size.height - f.origin.y  # below the menu bar, window coordinates
        badge = K.NSView.alloc().initWithFrame_(K.NSMakeRect((fw - cw) / 2, top - ch - 14, cw, ch))
        badge.setWantsLayer_(True)
        badge.layer().setBackgroundColor_(bg.CGColor())
        badge.layer().setCornerRadius_(ch / 2)
        lbl.setFrameOrigin_(K.NSMakePoint(16, (ch - lh) / 2))
        badge.addSubview_(lbl)
        root.addSubview_(badge)
        w.setContentView_(root)
        w.orderFrontRegardless()
        return w

    RING_BOX = 56.0

    def make_cursor_ring():
        """A small click-through window with the red ring; the widget moves it along with the mouse cursor.
        Unlike the frames and badges it is not hidden from other apps, so a shared screen shows where you point.
        visual-mode's own recording leaves the app's windows out and draws its ring into the frames itself."""
        w = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            K.NSMakeRect(0, 0, RING_BOX, RING_BOX), K.NSWindowStyleMaskBorderless, K.NSBackingStoreBuffered, False)
        w.setReleasedWhenClosed_(False)
        w.setOpaque_(False)
        w.setBackgroundColor_(K.NSColor.clearColor())
        w.setHasShadow_(False)
        w.setIgnoresMouseEvents_(True)
        w.setAnimationBehavior_(K.NSWindowAnimationBehaviorNone)
        w.setLevel_(K.NSScreenSaverWindowLevel)
        w.setCollectionBehavior_(K.NSWindowCollectionBehaviorCanJoinAllSpaces
                                 | K.NSWindowCollectionBehaviorStationary
                                 | K.NSWindowCollectionBehaviorFullScreenAuxiliary
                                 | K.NSWindowCollectionBehaviorIgnoresCycle)

        view = K.NSImageView.alloc().initWithFrame_(K.NSMakeRect(0, 0, RING_BOX, RING_BOX))
        view.setImage_(cursor_ring_image("idle"))
        w.setContentView_(view)
        return w

    ring_images: dict = {}

    def ring_state() -> str:
        """"rec" while recording, "paused" while paused with content not sent yet, else "idle"."""
        return "rec" if ctl.recording else "paused" if ctl.paused_with_unsent() else "idle"

    def cursor_ring_image(state: str):
        """The ring around the cursor: red while recording, orange while paused (like the widget's timer),
        grey otherwise."""
        if state not in ring_images:
            ring = (K.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 0.118, 0.118, 1.0) if state == "rec"
                    else K.NSColor.systemOrangeColor() if state == "paused"
                    else K.NSColor.colorWithSRGBRed_green_blue_alpha_(0.52, 0.52, 0.54, 1.0))

            def draw(rect):
                c, r = RING_BOX / 2, 21.0
                circle = K.NSBezierPath.bezierPathWithOvalInRect_(K.NSMakeRect(c - r, c - r, 2 * r, 2 * r))
                for color, width in ((K.NSColor.whiteColor(), 6.5), (ring, 3.5)):
                    color.set()
                    circle.setLineWidth_(width)
                    circle.stroke()
                return True

            ring_images[state] = K.NSImage.imageWithSize_flipped_drawingHandler_(
                K.NSMakeSize(RING_BOX, RING_BOX), False, draw)
        return ring_images[state]

    def sync_overlays(widget_panel):
        flashing = now() < ctl.flash_until
        if ctl.recording and ctl.rec:
            target, mode = ctl.rec.screen, "rec"
        elif ctl.screen:  # always show where Rec will record while the app runs
            target = ctl.screen
            mode = "flash" if flashing else ("paused" if ctl.paused_with_unsent() else "ready")
        else:
            target, mode = None, None
        screens = list(K.NSScreen.screens())

        def fr(s):
            f = s.frame()
            return (f.origin.x, f.origin.y, f.size.width, f.size.height)

        note = overlay_note_shown()
        key = (tuple(fr(s) for s in screens), tuple(target["frame"]), mode, note) if target else None
        if key == overlays["key"]:
            return
        for w in overlays["wins"]:
            w.orderOut_(None)
        overlays["wins"], overlays["key"] = [], key
        if key:
            others = note and mode in ("rec", "flash")  # "Not recorded" badges only when it matters
            overlays["wins"] = [make_overlay(s, mode) if fr(s) == tuple(target["frame"])
                                else make_overlay(s, "off") for s in screens
                                if others or fr(s) == tuple(target["frame"])]
            widget_panel.orderFrontRegardless()

    class VisualModePanel(K.NSPanel):
        def canBecomeKeyWindow(self):
            return True

    class VisualModeDragView(K.NSVisualEffectView):
        def mouseDown_(self, ev):
            self.window().performWindowDragWithEvent_(ev)

    class VisualModeButton(K.NSButton):
        def acceptsFirstMouse_(self, ev):
            return True

    def symbol(name: str, size: float = 15, weight: float = 0.0, color=None):
        img = K.NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, None)
        if img is None:
            return None
        cfg = K.NSImageSymbolConfiguration.configurationWithPointSize_weight_(size, weight)
        if color is not None:  # fixed colour, independent of the button's tint
            cfg = cfg.configurationByApplyingConfiguration_(
                K.NSImageSymbolConfiguration.configurationWithPaletteColors_([color]))
        return img.imageWithSymbolConfiguration_(cfg)

    def logo_image(size: float, tile: bool = False, ring_rgb: tuple = (1.0, 0.118, 0.118), with_ring: bool = True):
        """visual-mode's mark: the red ring it draws around the cursor, with the cursor in its centre.
        tile=True puts it on a dark rounded square (the application icon). Same shapes as
        media/icons/favicon.svg and icon.svg, in a 64-unit square."""
        cx, cy, r, ring, halo, k, edge = (32, 31, 17, 5.6, 1.8, 1.0, 1.9) if tile else (32, 30, 21, 6.4, 2.0, 1.22, 2.6)

        def draw(rect):
            t = K.NSAffineTransform.transform()
            t.scaleBy_(size / 64.0)
            t.concat()
            if tile:
                K.NSColor.colorWithSRGBRed_green_blue_alpha_(0.082, 0.078, 0.075, 1.0).set()
                K.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                    K.NSMakeRect(0, 0, 64, 64), 14.5, 14.5).fill()
            circle = K.NSBezierPath.bezierPathWithOvalInRect_(K.NSMakeRect(cx - r, cy - r, 2 * r, 2 * r))
            for color, width in ((K.NSColor.whiteColor(), ring + 2 * halo),
                                 (K.NSColor.colorWithSRGBRed_green_blue_alpha_(ring_rgb[0], ring_rgb[1], ring_rgb[2], 1.0), ring)):
                if not with_ring:
                    break
                color.set()
                circle.setLineWidth_(width)
                circle.stroke()
            arrow = K.NSBezierPath.bezierPath()  # the pointer, its tip in the centre of the ring
            arrow.moveToPoint_((cx, cy))
            for x, y in ((0, 19.6), (4.7, 15.4), (7.7, 22.8), (10.8, 21.5), (7.8, 14.3), (14.2, 14.3)):
                arrow.lineToPoint_((cx + x * k, cy + y * k))
            arrow.closePath()
            arrow.setLineJoinStyle_(K.NSLineJoinStyleRound)
            arrow.setLineWidth_(edge)
            K.NSColor.colorWithWhite_alpha_(0.07, 1.0).set()
            arrow.fill()
            K.NSColor.whiteColor().set()
            arrow.stroke()
            return True

        return K.NSImage.imageWithSize_flipped_drawingHandler_(K.NSMakeSize(size, size), True, draw)

    def style_button(b, title, sym, bg, fg, enabled):
        """Colour a self-drawn button; only touches it when its state changes."""
        key = (title, sym, enabled)
        if getattr(b, "vm_key", None) == key:
            return
        b.vm_key = key
        b.vm_enabled = enabled  # not setEnabled_: AppKit would fade the icon a second time
        b.layer().setBackgroundColor_(bg.CGColor())
        para = K.NSMutableParagraphStyle.alloc().init()
        para.setAlignment_(K.NSTextAlignmentCenter)
        b.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_(
            "  " + title, {K.NSForegroundColorAttributeName: fg,
                           K.NSFontAttributeName: K.NSFont.systemFontOfSize_weight_(13, 0.23),
                           K.NSParagraphStyleAttributeName: para}))
        b.setImage_(symbol(sym, 11, color=fg))

    AUTO_TITLES = {0: "Auto-send off", 30: "Every 30 s", 60: "Every minute", 120: "Every 2 min",
                   300: "Every 5 min"}

    COMPACT_HEIGHT = 88
    ACT_SLOW = 0.3  # seconds a clicked action may take before its button shows an hourglass
    WIDGET_MAX_HEIGHT = 322  # everything shown: banner, the agent's status and the history

    class VisualModeUI(K.NSObject):
        def build(self):
            W, H = 340, WIDGET_MAX_HEIGHT  # the layout; the window shows its top part (see syncCompact)
            self.W, self.H = W, H
            vf = K.NSScreen.mainScreen().visibleFrame()
            rect = K.NSMakeRect(vf.origin.x + vf.size.width - W - 24, vf.origin.y + 24, W, H)
            try:  # back to where it was left (its top-left corner), if that spot is still on a screen
                saved = json.loads((HOME / "widget.json").read_text())
                sx, top = (saved["x"], saved["top"]) if isinstance(saved, dict) else (saved[0], saved[1] + H)
                if any(K.NSPointInRect((sx + W / 2, top - 40), scr.frame()) for scr in K.NSScreen.screens()):
                    rect = K.NSMakeRect(sx, top - H, W, H)
            except (OSError, ValueError, TypeError, KeyError, IndexError):
                pass
            self.saved_pos = None
            p = VisualModePanel.alloc().initWithContentRect_styleMask_backing_defer_(
                rect, K.NSWindowStyleMaskBorderless | K.NSWindowStyleMaskNonactivatingPanel,
                K.NSBackingStoreBuffered, False)
            p.setLevel_(K.NSStatusWindowLevel)
            p.setCollectionBehavior_(K.NSWindowCollectionBehaviorCanJoinAllSpaces
                                     | K.NSWindowCollectionBehaviorStationary
                                     | K.NSWindowCollectionBehaviorFullScreenAuxiliary)
            p.setHidesOnDeactivate_(False)
            p.setBecomesKeyOnlyIfNeeded_(True)
            p.setOpaque_(False)
            p.setBackgroundColor_(K.NSColor.clearColor())
            p.setHasShadow_(True)
            p.setAppearance_(K.NSAppearance.appearanceNamed_(K.NSAppearanceNameDarkAqua))
            v = VisualModeDragView.alloc().initWithFrame_(K.NSMakeRect(0, 0, W, H))
            v.setMaterial_(K.NSVisualEffectMaterialHUDWindow)
            v.setBlendingMode_(K.NSVisualEffectBlendingModeBehindWindow)
            v.setState_(K.NSVisualEffectStateActive)
            # rounded shape via maskImage: clips the blur AND gives the window a rounded shadow
            radius = 16.0

            def draw_mask(rect):
                K.NSColor.blackColor().set()
                K.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, radius, radius).fill()
                return True

            mask = K.NSImage.imageWithSize_flipped_drawingHandler_(
                K.NSMakeSize(radius * 2 + 1, radius * 2 + 1), False, draw_mask)
            mask.setCapInsets_(K.NSEdgeInsetsMake(radius, radius, radius, radius))
            mask.setResizingMode_(K.NSImageResizingModeStretch)
            v.setMaskImage_(mask)
            p.setContentView_(v)
            # thin edge like native HUD windows; turns red while recording
            edge = K.NSView.alloc().initWithFrame_(K.NSMakeRect(0, 0, W, H))
            edge.setWantsLayer_(True)
            edge.layer().setCornerRadius_(radius)
            edge.layer().setBorderWidth_(0.5)
            edge.layer().setBorderColor_(K.NSColor.colorWithWhite_alpha_(1.0, 0.18).CGColor())
            v.addSubview_(edge)
            self.edge = edge
            self.panel, self.view = p, v

            def R(x, top, w, h):  # layout from the top-left, like a design tool
                return K.NSMakeRect(x, H - top - h, w, h)

            def label(rect, size, color, weight=0.0, mono=False):
                t = K.NSTextField.labelWithString_("")
                t.setFrame_(rect)
                t.setFont_(K.NSFont.monospacedDigitSystemFontOfSize_weight_(size, weight) if mono
                           else K.NSFont.systemFontOfSize_weight_(size, weight))
                t.setTextColor_(color)
                t.setLineBreakMode_(K.NSLineBreakByTruncatingTail)
                v.addSubview_(t)
                return t

            def icon_button(rect, sym, size, tint, action, tip):
                b = VisualModeButton.alloc().initWithFrame_(rect)
                b.setBordered_(False)
                b.setImage_(symbol(sym, size))
                b.setImagePosition_(K.NSImageOnly)
                b.setContentTintColor_(tint)
                b.setTarget_(self)
                b.setAction_(action)
                b.setToolTip_(tip)
                v.addSubview_(b)
                return b

            def icon(rect, sym, size, tint):
                iv = K.NSImageView.alloc().initWithFrame_(rect)
                iv.setImage_(symbol(sym, size))
                iv.setContentTintColor_(tint)
                v.addSubview_(iv)
                return iv

            def separator(top):
                b = K.NSBox.alloc().initWithFrame_(R(12, top, W - 24, 1))
                b.setBoxType_(K.NSBoxSeparator)
                v.addSubview_(b)

            secondary = K.NSColor.secondaryLabelColor()
            tertiary = K.NSColor.tertiaryLabelColor()

            # header: timer + state, then Record / Implement / discard as real buttons
            self.timer = label(R(12, 10, 86, 32), 26, tertiary, weight=-0.2, mono=True)
            self.sub = label(R(100, 26, W - 112 - 22, 16), 12, secondary)
            # compact: only the timer and the three buttons
            self.compactbtn = icon_button(R(W - 12 - 18, 27, 18, 14), "chevron.up", 10, secondary, "onCompact:",
                                          "Show only the buttons")
            self.compact = None
            # the tool's mark and name, top right: what one types in a coding agent to start it
            name = label(R(0, 9, 10, 16), 12, K.NSColor.labelColor(), weight=0.3)
            name.setStringValue_(TOOL_LABEL)
            name.sizeToFit()
            nw = name.frame().size.width
            name.setFrame_(R(W - 12 - nw, 9, nw, 16))
            mark = K.NSImageView.alloc().initWithFrame_(R(W - 12 - nw - 5 - 18, 8, 18, 18))
            mark.setImage_(logo_image(18))
            v.addSubview_(mark)
            def capsule(rect, action, tip):
                # self-drawn button: keeps its colours although the panel is never the key window
                b = VisualModeButton.alloc().initWithFrame_(rect)
                b.setBordered_(False)
                b.setWantsLayer_(True)
                b.layer().setCornerRadius_(8)
                b.setImagePosition_(K.NSImageLeading)
                b.setImageHugsTitle_(True)
                b.setTarget_(self)
                b.setAction_(action)
                b.setToolTip_(tip)
                v.addSubview_(b)
                return b

            self.rec = capsule(R(10, 48, 104, 30), "onRec:", "Start recording")
            self.send = capsule(R(120, 48, 100, 30), "onSend:",
                                "Hand what was recorded to your coding agent, which implements it")
            self.drop = capsule(R(226, 48, W - 10 - 226, 30), "onDiscard:",
                                "Throw away what was recorded but not sent yet (it never reaches the agent)")

            # where Claude puts the changes of a batch: first, right under the buttons
            icon(R(12, 92, 18, 18), "arrow.triangle.branch", 13, secondary)
            self.deliverpick = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(30, 88, W - 42 - 58, 26), False)
            self.deliverpick.setBordered_(False)
            self.deliverpick.setFont_(K.NSFont.systemFontOfSize_(12))
            self.deliverpick.setTarget_(self)
            self.deliverpick.setAction_("onDeliver:")
            self.deliverpick.setToolTip_("Where the agent puts the changes of each batch"
                                         " (No branch instructions: the batch says nothing about it)")
            v.addSubview_(self.deliverpick)
            self.deliver_items = []
            # the recorded display: a button left of the gear, whose menu lists the displays
            self.screenbtn = icon_button(R(W - 12 - 24 - 28, 91, 24, 20), "display", 13, secondary,
                                         "onScreenButton:", "Which display is recorded")
            self.screen_key = None
            # everything else: microphone, auto-send, transcription, shortcuts, … in the options window
            self.gearbtn = icon_button(R(W - 12 - 24, 91, 24, 20), "gearshape", 13, secondary, "onOptions:",
                                       "Options: microphone, auto-send, transcription, shortcuts, …")
            self.ring_shown, self.ringwin, self.ringtimer, self.ringmons, self.ring_rec = None, None, None, [], None
            self.note_shown = None
            self.mic_items, self.mic_key, self.mic_checked = [], None, 0.0
            self.hotkeys = None  # created on first use

            separator(122)
            self.stat = label(R(12, 158, W - 24, 15), 11, secondary)
            self.stat.setAlignment_(K.NSTextAlignmentRight)
            self.claude_icon = icon(R(11, 176, 16, 15), "sparkles", 11, K.NSColor.systemOrangeColor())
            self.msg = label(R(30, 176, W - 42, 15), 11, K.NSColor.labelColor())

            # banner under the pickers while a permission is missing or the skill is outdated (placed by syncCompact)
            self.banner = K.NSView.alloc().initWithFrame_(R(10, 154, W - 20, 40))
            self.banner.setWantsLayer_(True)
            self.banner.layer().setCornerRadius_(8)
            self.banner.layer().setBackgroundColor_(K.NSColor.colorWithRed_green_blue_alpha_(0.45, 0.33, 0.05, 0.95).CGColor())
            self.banner.setHidden_(True)
            bw = W - 20
            warn = K.NSImageView.alloc().initWithFrame_(K.NSMakeRect(8, 12, 16, 16))
            warn.setImage_(symbol("exclamationmark.triangle.fill", 12))
            warn.setContentTintColor_(K.NSColor.systemYellowColor())
            self.banner.addSubview_(warn)
            self.banner_text = K.NSTextField.labelWithString_("")
            self.banner_text.setFrame_(K.NSMakeRect(30, 4, bw - 30 - 84, 32))
            self.banner_text.setFont_(K.NSFont.systemFontOfSize_weight_(11, 0.2))
            self.banner_text.setTextColor_(K.NSColor.whiteColor())
            self.banner_text.setMaximumNumberOfLines_(2)
            self.banner_text.setLineBreakMode_(K.NSLineBreakByWordWrapping)
            self.banner.addSubview_(self.banner_text)
            self.banner_btn = K.NSButton.alloc().initWithFrame_(K.NSMakeRect(bw - 80, 8, 72, 24))
            self.banner_btn.setTitle_("Settings")
            self.banner_btn.setBezelStyle_(K.NSBezelStyleRounded)
            self.banner_btn.setControlSize_(K.NSControlSizeSmall)
            self.banner_btn.setTarget_(self)
            self.banner_btn.setAction_("onPermissions:")
            self.banner.addSubview_(self.banner_btn)
            v.addSubview_(self.banner)
            self.permissions_checked = 0.0
            self.updating = None  # the `visual-mode update` the banner started

            # what was sent to the agent: folded away unless opened with this header
            self.histbtn = VisualModeButton.alloc().initWithFrame_(R(8, 156, 240, 17))
            self.histbtn.setBordered_(False)
            self.histbtn.setImagePosition_(K.NSImageLeading)
            self.histbtn.setImageHugsTitle_(True)
            self.histbtn.setAlignment_(K.NSTextAlignmentLeft)
            self.histbtn.setContentTintColor_(tertiary)
            self.histbtn.setTarget_(self)
            self.histbtn.setAction_("onHistory:")
            v.addSubview_(self.histbtn)
            self.hist_icons, self.hist, self.hist_hits = [], [], []
            for i in range(4):
                top = 225 + 17 * i
                self.hist_icons.append(icon(R(11, top, 15, 15), "circle", 11, tertiary))
                self.hist.append(label(R(30, top, W - 42, 15), 11, secondary, mono=True))
                hit = VisualModeButton.alloc().initWithFrame_(R(8, top, W - 16, 17))  # click: the batch window
                hit.setBordered_(False)
                hit.setTransparent_(True)
                hit.setTag_(i)
                hit.setTarget_(self)
                hit.setAction_("onHistRow:")
                hit.setToolTip_("Show this batch: what was said")
                v.addSubview_(hit)
                self.hist_hits.append(hit)
            self.hist_prs = []  # on a row whose batch became a pull request: opens it
            for i in range(4):
                b = icon_button(R(W - 30, 225 + 17 * i, 20, 15), "arrow.up.right.square", 11,
                                K.NSColor.linkColor(), "onHistPR:", "Open the pull request")
                b.setTag_(i)
                b.setHidden_(True)
                self.hist_prs.append(b)

            # footer: build + quit
            self.build_lbl = VisualModeButton.alloc().initWithFrame_(R(12, H - 23, W - 60 - 104, 14))
            self.build_lbl.setBordered_(False)
            self.build_lbl.setAlignment_(K.NSTextAlignmentLeft)
            self.build_lbl.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_(BUILD, {
                K.NSFontAttributeName: K.NSFont.monospacedDigitSystemFontOfSize_weight_(9.5, 0.0),
                K.NSForegroundColorAttributeName: tertiary}))
            self.build_lbl.setTarget_(self)
            self.build_lbl.setAction_("onBuild:")
            v.addSubview_(self.build_lbl)
            site = VisualModeButton.alloc().initWithFrame_(R(W - 12 - 20 - 8 - 100, H - 24, 100, 16))
            self.site = site
            site.setBordered_(False)
            site.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_("visual-mode.com", {
                K.NSFontAttributeName: K.NSFont.systemFontOfSize_(10), K.NSForegroundColorAttributeName: secondary,
                K.NSUnderlineStyleAttributeName: K.NSUnderlineStyleSingle}))
            site.setAlignment_(K.NSTextAlignmentRight)
            site.setTarget_(self)
            site.setAction_("onWebsite:")
            site.setToolTip_("Open visual-mode.com")
            v.addSubview_(site)
            self.build_lbl.setToolTip_(f"visual-mode {VERSION + ' · ' if VERSION else ''}{BUILD_DETAIL}"
                                       " (file time · git commit, + = uncommitted changes)."
                                       " Click to open it on GitHub.")
            self.quit = icon_button(R(W - 12 - 20, H - 25, 20, 18), "power", 12, tertiary, "onQuit:",
                                    "Quit visual-mode")
            self.quit_armed = 0.0
            self.R = R
            self.layout_key = None

            # menu-bar icon: the mark, grey and red while recording; its menu shows or hides the widget
            self.statusitem = K.NSStatusBar.systemStatusBar().statusItemWithLength_(K.NSVariableStatusItemLength)
            self.statusitem.button().setToolTip_(f"{TOOL_LABEL} · visual-mode")
            menu = K.NSMenu.alloc().init()
            menu.setAutoenablesItems_(False)

            def menu_item(title, action):
                it = menu.addItemWithTitle_action_keyEquivalent_(title, action, "")
                it.setTarget_(self)
                return it

            self.mi_widget = menu_item("Hide widget", "onToggleWidget:")
            self.mi_compact = menu_item("Compact widget", "onCompact:")
            menu_item("Options…", "onOptions:")
            menu.addItem_(K.NSMenuItem.separatorItem())
            self.mi_rec = menu_item("Record", "onMenuRec:")
            self.mi_send = menu_item("Implement", "onMenuSend:")
            menu.addItem_(K.NSMenuItem.separatorItem())
            menu_item("visual-mode.com", "onWebsite:")
            menu_item("Quit visual-mode", "onMenuQuit:")
            self.statusitem.setMenu_(menu)
            self.status_key = None
            self.n = 0
            self.acting = None  # (button, title) while a clicked action runs: shown at once
            self.hist_cache: dict = {}  # what each history row shows, to redraw only on change
            self.ui_cache: dict = {}  # what the labels show, likewise
            self.tick_error_logged = 0.0
            self.fast_until = 0.0  # refresh at full rate until then (right after a click)
            self.slow_logged = 0.0
            self.buildOptions()
            p.orderFrontRegardless()
            p.invalidateShadow()
            return self

        @objc.python_method
        def buildOptions(self):
            """The options window: everything but the screen and the deliver mode, which stay in the widget.
            Built once, hidden; the gear button, the menu-bar menu and `visual-mode options` show it."""
            W, H = 480, 548
            w = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                K.NSMakeRect(0, 0, W, H), K.NSWindowStyleMaskTitled | K.NSWindowStyleMaskClosable,
                K.NSBackingStoreBuffered, False)
            w.setTitle_(f"{TOOL_LABEL} options")
            w.setReleasedWhenClosed_(False)
            w.setLevel_(K.NSStatusWindowLevel)  # not behind the widget
            w.setCollectionBehavior_(K.NSWindowCollectionBehaviorCanJoinAllSpaces
                                     | K.NSWindowCollectionBehaviorFullScreenAuxiliary)
            v = w.contentView()
            self.options = w

            def R(x, top, wd, ht):
                return K.NSMakeRect(x, H - top - ht, wd, ht)

            def text(rect, value, size=13, color=None, weight=0.0):
                t = K.NSTextField.labelWithString_(value)
                t.setFrame_(rect)
                t.setFont_(K.NSFont.systemFontOfSize_weight_(size, weight))
                if color is not None:
                    t.setTextColor_(color)
                t.setLineBreakMode_(K.NSLineBreakByWordWrapping)
                v.addSubview_(t)
                return t

            def section(top, title):
                text(R(20, top, W - 40, 17), title, 13, weight=0.4)
                b = K.NSBox.alloc().initWithFrame_(R(20, top + 20, W - 40, 1))
                b.setBoxType_(K.NSBoxSeparator)
                v.addSubview_(b)

            def row_label(top, title):
                t = text(R(20, top + 4, 150, 17), title)
                t.setAlignment_(K.NSTextAlignmentRight)

            def popup(top, action, tip):
                pb = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(178, top, W - 178 - 20, 26), False)
                pb.setTarget_(self)
                pb.setAction_(action)
                pb.setToolTip_(tip)
                v.addSubview_(pb)
                return pb

            def field(rect, action, placeholder, tip):
                f = K.NSTextField.alloc().initWithFrame_(rect)
                f.setPlaceholderString_(placeholder)
                f.setTarget_(self)
                f.setAction_(action)
                f.cell().setSendsActionOnEndEditing_(True)
                f.cell().setScrollable_(True)
                f.setToolTip_(tip)
                v.addSubview_(f)
                return f

            def checkbox(rect, title, action):
                c = K.NSButton.checkboxWithTitle_target_action_(title, self, action)
                c.setFrame_(rect)
                v.addSubview_(c)
                return c

            hint = K.NSColor.secondaryLabelColor()
            section(16, "Recording")
            row_label(46, "Microphone")
            self.micpick = popup(46, "onMic:", "Which microphone records; a close one transcribes much better "
                                               "(a change applies at once, also while recording)")
            self.voicebox = checkbox(R(180, 76, W - 200, 20), "Voice processing, like calls", "onVoiceBox:")
            self.voicebox.setToolTip_("Record the microphone as calls do: automatic gain, less noise, no echo of what "
                                      "your speakers play. Works with the system's input only")
            self.callbox = checkbox(R(180, 100, W - 200, 20), "Record the call too (the Mac's sound)", "onCallBox:")
            self.callbox.setToolTip_("Also record what the Mac plays, such as the other people in a Zoom, Teams or "
                                     "Meet call: their sentences become CALL lines. Tell them they are recorded")
            row_label(126, "Send automatically")
            self.autopick = popup(126, "onAuto:", "Send automatically (batches without speech are skipped)")
            self.auto_steps = []
            row_label(158, "On screen")
            self.ringbox = checkbox(R(180, 158, W - 200, 20), "Ring around the mouse cursor", "onRing:")
            self.ringbox.setToolTip_("A ring follows the mouse cursor (grey, red while recording), so that people "
                                     "watching your screen see where you point")
            self.notebox = checkbox(R(180, 182, W - 200, 20), "Note on the recorded screen", "onNote:")
            self.notebox.setToolTip_("The “Ready …” / “● REC …” note on the recorded display; the frame stays")

            section(218, "Transcription")
            row_label(248, "Spoken languages")
            self.langpick = popup(248, "onLanguages:", "The languages whisper may hear; anything else it detects "
                                                       "is transcribed again in an allowed one")
            self.lang_items = []
            row_label(280, "Speech")
            self.modelpick = popup(280, "onModel:", "Who transcribes: the Mac's own speech recognition, a whisper "
                                                     "model on this Mac, or OpenAI in the cloud (sends the sound to "
                                                     "OpenAI, costs per minute)")
            self.model_items = []
            self.model_info = text(R(180, 308, W - 200, 16), "", 11, hint)
            # with OpenAI picked, the API key goes where the model info is (kept in the Keychain, never shown)
            self.keyfield = K.NSSecureTextField.alloc().initWithFrame_(R(180, 305, W - 200 - 68, 22))
            self.keyfield.setTarget_(self)
            self.keyfield.setAction_("onOpenAIKey:")
            self.keyfield.cell().setSendsActionOnEndEditing_(True)
            self.keyfield.setToolTip_("Your OpenAI API key (platform.openai.com → API keys). Kept in the macOS "
                                      "Keychain. Empty field: the saved key stays")
            self.keyfield.setHidden_(True)
            v.addSubview_(self.keyfield)
            self.keytest = K.NSButton.buttonWithTitle_target_action_("Test", self, "onOpenAITest:")
            self.keytest.setFrame_(R(W - 20 - 62, 303, 62, 26))
            self.keytest.setToolTip_("Send one second of silence to OpenAI with the saved key: shows whether the "
                                     "key works and the account can transcribe (costs next to nothing)")
            self.keytest.setHidden_(True)
            v.addSubview_(self.keytest)
            self.key_result = None  # (ok, text) of the last test, shown in the key field until the key changes
            row_label(332, "Words to expect")
            self.words = field(R(180, 330, W - 200, 22), "onWords:", "e.g. Entropy Data, ODCS, Orchard",
                               "Names and terms whisper should spell right: product names, colleagues, jargon")
            text(R(180, 356, W - 200, 16), "Written the way they should be spelled.", 11, hint)

            section(384, "Shortcuts")
            self.sc_fields = {}
            for k, (action, title) in enumerate((("record", "Record / pause"), ("send", "Implement"),
                                                  ("copy", "Send to clipboard"))):
                left = 20 + k * 150
                text(R(left, 414, 140, 16), title, 11, hint)
                f = field(R(left, 432, 140, 22), "onShortcut:", "none", "e.g. ctrl+alt+r · empty: no shortcut")
                f.setTag_(k)
                self.sc_fields[action] = f
            self.sc_info = text(R(20, 458, W - 40, 16), "ctrl, alt, cmd or shift with a key, e.g. ctrl+alt+r; "
                                "empty = no shortcut", 11, hint)

            section(482, "Video")
            row_label(508, "Keep a batch's video")
            self.videopick = popup(508, "onVideo:", "How long a batch keeps its video with sound, so that the "
                                                    "agent can take a closer look (`visual-mode frames`) and "
                                                    "you can listen again")
            self.video_items = []
            self.options_key = None

        def onOptions_(self, sender):
            log("ui options")
            self.showOptions()

        @objc.python_method
        def showOptions(self):
            self.options_key = None
            self.syncMic()
            self.syncOptions()
            if not self.options.isVisible():
                f = self.panel.frame()  # next to the widget, on its screen
                of = self.options.frame()
                x = f.origin.x - of.size.width - 16
                scr = self.panel.screen() or K.NSScreen.mainScreen()
                if x < scr.visibleFrame().origin.x:
                    x = f.origin.x + f.size.width + 16
                top = f.origin.y + f.size.height
                self.options.setFrameTopLeftPoint_(K.NSMakePoint(x, top))
            K.NSApp.activateIgnoringOtherApps_(True)  # so that its text fields take typing
            self.options.makeKeyAndOrderFront_(None)
            self.options.makeFirstResponder_(None)  # no field focused until clicked

        def onLanguages_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if 0 <= i < len(self.lang_items):
                set_config("languages", self.lang_items[i])
                log("ui languages", value=self.lang_items[i])
                self.options_key = None

        def onModel_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if not (0 <= i < len(self.model_items)):
                return
            file = self.model_items[i]
            set_config("speech_service", file if file in ("openai", "mac") else "whisper")
            self.options_key = None
            if file == "mac":
                log("ui speech model", model="mac")
            elif file == "openai":
                log("ui speech model", model="openai", key=bool(openai_key()))
                self.syncOptions()
                if not openai_key():
                    self.options.makeFirstResponder_(self.keyfield)
            elif file in installed_models() or "/" in file:
                set_config("whisper_model", file)
                log("ui speech model", model=file)
            else:
                download_model(file)  # picked once it is there
                log("ui speech model download", model=file)
            self.options_key = None

        def onWords_(self, sender):
            value = str(sender.stringValue()).strip()
            if value != transcription_words():
                set_config("words", value)
                log("ui words to expect", words=value)

        def onOpenAITest_(self, sender):
            log("ui click: openai key test")
            self.key_testing = True
            self.options_key = None

            def run():  # AppKit is only touched from the main thread: the refresh redraws the window
                self.key_result = openai_test()
                self.key_testing = False
                self.options_key = None
                self.permissions_checked = 0.0  # the OpenAI banner goes or comes at once

            threading.Thread(target=run, daemon=True, name="ui:openai test").start()

        def onOpenAIKey_(self, sender):
            value = str(sender.stringValue()).strip()
            sender.setStringValue_("")
            self.key_result = None
            if value:
                try:
                    set_openai_key(value)
                except (ValueError, subprocess.CalledProcessError) as e:
                    log_exc("ui openai key not saved", e)
                self.options_key = None
                self.syncOptions()

        def onShortcut_(self, sender):
            action = SHORTCUT_ACTIONS[int(sender.tag())]
            raw = str(sender.stringValue()).strip().lower()
            try:
                parsed = parse_shortcut(raw) if raw and raw != "none" else None
            except ValueError as e:
                self.sc_info.setStringValue_(str(e))
                self.sc_info.setTextColor_(K.NSColor.systemRedColor())
                sender.setStringValue_(shortcut_setting(action))
                return
            value = parsed[2] if parsed else ""
            if value != shortcut_setting(action):
                set_config(f"shortcut_{action}", value)
                log("ui shortcut", action=action, keys=value or "off")
            sender.setStringValue_(value)
            self.sc_info.setStringValue_("ctrl, alt, cmd or shift with a key, e.g. ctrl+alt+r; empty = no shortcut")
            self.sc_info.setTextColor_(K.NSColor.secondaryLabelColor())
            self.mic_checked = 0.0  # registers the shortcut at the next refresh

        def onVideo_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if 0 <= i < len(self.video_items):
                set_config("video_hours", self.video_items[i])
                log("ui video hours", hours=self.video_items[i])
                self.options_key = None

        @objc.python_method
        def syncOptions(self):
            """The options window's controls from the settings (they can change from the CLI too). Text fields are
            left alone while being edited."""
            langs = ",".join(languages()) or "auto"
            model = Path(whisper_model()).name
            installed = installed_models()
            downloads = {f: (d["done"], d["total"], d["error"], d["running"]) for f, d in MODEL_DOWNLOADS.items()}
            hours = video_hours()
            picked_service = picked_speech()
            cloud = picked_service == "openai"
            has_key = bool(openai_key()) if cloud else False
            key = (langs, model, tuple(installed), tuple(sorted(downloads.items())), hours, picked_service, has_key,
                   getattr(self, "key_testing", False), getattr(self, "key_result", None))
            if key != self.options_key:
                self.options_key = key
                langs_offered = [("en,de", "English and German"), ("en", "English"), ("de", "German"),
                                 ("fr", "French"), ("es", "Spanish"), ("auto", "Any language (detected)")]
                if langs not in [k for k, _ in langs_offered]:
                    langs_offered.insert(0, (langs, f"Set to: {langs}"))
                self.lang_items = [k for k, _ in langs_offered]
                self.langpick.removeAllItems()
                self.langpick.addItemsWithTitles_([t for _, t in langs_offered])
                self.langpick.selectItemAtIndex_(self.lang_items.index(langs))
                items = []
                for file, name, size, good in WHISPER_MODELS:
                    items.append((file, f"Whisper {name} · {good}" if file in installed
                                  else f"Whisper {name} · download {size}"))
                items += [(f, f) for f in installed if f not in {m[0] for m in WHISPER_MODELS}]
                if model not in [f for f, _ in items]:
                    items.insert(0, (whisper_model(), model))
                if apple_speech_available():
                    items.insert(0, ("mac", "Mac speech recognition · fast, weaker with jargon"))
                items.append(("openai", f"OpenAI {OPENAI_MODEL} · cloud, best for German"))
                self.model_items = [f for f, _ in items]
                self.modelpick.removeAllItems()
                self.modelpick.addItemsWithTitles_([t for _, t in items])
                picked = picked_service if picked_service in ("openai", "mac") else model
                self.modelpick.selectItemAtIndex_(self.model_items.index(picked) if picked in self.model_items
                                                  else 0)
                self.keyfield.setHidden_(not cloud)
                self.keytest.setHidden_(not cloud)
                testing = getattr(self, "key_testing", False)
                self.keytest.setEnabled_(has_key and not testing)
                self.keytest.setTitle_("…" if testing else "Test")
                self.model_info.setHidden_(cloud)
                result = getattr(self, "key_result", None)
                self.keyfield.setPlaceholderString_(
                    ("✓ " if result[0] else "✗ ") + result[1] if result and has_key
                    else "Key saved in the Keychain · paste a new one to replace it" if has_key
                    else "Paste your OpenAI API key (sk-…)")
                self.keyfield.setToolTip_(result[1] if result and has_key else
                                          "Your OpenAI API key (platform.openai.com → API keys). Kept in the macOS "
                                          "Keychain. Empty field: the saved key stays")
                info = ("Runs on this Mac with macOS's own recognizer; it downloads a language on first use."
                        if picked_service == "mac" else "Runs on this Mac with whisper.cpp.")
                for file, (done, total, error, running) in downloads.items():
                    name = next((m[1] for m in WHISPER_MODELS if m[0] == file), file)
                    if running:
                        info = (f"Downloading {name}: {done / 1e6:.0f} of {total / 1e6:.0f} MB…" if total
                                else f"Downloading {name}…")
                    elif error:
                        info = f"Downloading {name} failed: {error}"[:90]
                self.model_info.setStringValue_(info)
                offered = [(0, "Not kept"), (1, "1 hour"), (24, "24 hours"), (168, "7 days")]
                if hours not in [h for h, _ in offered]:
                    offered.insert(0, (hours, f"{hours:g} hours"))
                self.video_items = [h for h, _ in offered]
                self.videopick.removeAllItems()
                self.videopick.addItemsWithTitles_([t for _, t in offered])
                self.videopick.selectItemAtIndex_(self.video_items.index(hours))
            if self.words.currentEditor() is None and str(self.words.stringValue()) != transcription_words():
                self.words.setStringValue_(transcription_words())
            for action, f in self.sc_fields.items():
                if f.currentEditor() is None and str(f.stringValue()) != shortcut_setting(action):
                    f.setStringValue_(shortcut_setting(action))

        # -- actions ---------------------------------------------------------------------------
        def onRec_(self, sender):
            log("ui click: record/pause", enabled=getattr(sender, "vm_enabled", True))
            if not getattr(sender, "vm_enabled", True):
                return
            self.act(self.rec, "Pausing…" if ctl.recording else "Starting…", ctl.toggle)

        def onSend_(self, sender):
            log("ui click: send", enabled=getattr(sender, "vm_enabled", True))
            if not getattr(sender, "vm_enabled", True):
                return
            self.act(self.send, "Sending…", lambda: ctl.send(manual=True))

        def onAuto_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if 0 <= i < len(self.auto_steps):
                ctl.set_auto(self.auto_steps[i])

        def onScreenButton_(self, sender):
            """The display button's menu: every display; the recorded one has a check mark."""
            menu = K.NSMenu.alloc().init()
            menu.setAutoenablesItems_(False)
            current = ctl.screen["label"] if ctl.screen else None
            for pos, title in [(i, s["label"]) for i, s in enumerate(ctl.screens, 1)]:
                it = menu.addItemWithTitle_action_keyEquivalent_(title, "onScreen:", "")
                it.setTarget_(self)
                it.setTag_(pos)
                it.setState_(K.NSControlStateValueOn if title == current else K.NSControlStateValueOff)
            log("ui click: screen button", screens=len(ctl.screens))
            menu.popUpMenuPositioningItem_atLocation_inView_(None, K.NSMakePoint(0, -4), sender)

        def onScreen_(self, sender):
            pos = int(sender.tag())
            log("ui screen", pick=pos)
            threading.Thread(target=ctl.select_screen, args=(pos,), daemon=True).start()

        def onQuit_(self, sender):
            log("ui click: quit", unsent=ctl.has_unsent())
            # with unsent content, ask for a second click within 3 s
            if ctl.has_unsent() and now() > self.quit_armed:
                self.quit_armed = now() + 3
                self.quit.setContentTintColor_(K.NSColor.systemRedColor())
                ctl.status = "Click ⏻ again to quit · unsent recording is sent on next start"
                return
            AppHelper.callAfter(shutdown)

        def onDeliver_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if not (0 <= i < len(self.deliver_items)):
                return
            choice = self.deliver_items[i]
            if choice == "ask":
                target = self.askBranch()
                if not target:
                    self.deliver_key = None  # back to the current mode in the picker
                    return
                choice = f"branch:{target}"
            set_config("deliver", choice)
            log("ui deliver", mode=choice)
            self.deliver_key = None

        def onCompact_(self, sender):
            compact = not bool(config_value("compact", False))
            set_config("compact", compact)
            log("ui compact", compact=compact)

        def onHistory_(self, sender):
            shown = not bool(config_value("history", False))
            set_config("history", shown)
            log("ui history", shown=shown)

        @objc.python_method
        def syncCompact(self):
            """Lay out the lower part of the widget and size the window to it. Compact shows the top only:
            timer, name and the three buttons. Otherwise, under the pickers: the banner while there is one,
            then "Log", which unfolds the agent's latest message and the last
            batches. The window grows and shrinks at the bottom, so the buttons stay where they are."""
            compact = bool(config_value("compact", False))
            shown = bool(config_value("history", False))
            banner = not self.banner.isHidden()
            if (compact, shown, banner) == self.layout_key:
                return
            self.layout_key = (compact, shown, banner)
            self.compact = compact
            R, W = self.R, self.W
            top = 128
            if banner:
                self.banner.setFrame_(R(10, top, W - 20, 40))
                top += 46
            self.histbtn.setFrame_(R(8, top, 60, 17))
            self.stat.setFrame_(R(76, top + 1, W - 12 - 76, 15))  # status and errors: shown folded too
            top += 21
            for view in [self.claude_icon, self.msg, *self.hist_icons, *self.hist, *self.hist_hits]:
                view.setHidden_(not shown)
            for b in self.hist_prs:  # shown again by the refresh, on rows with a pull request
                b.setHidden_(True)
            self.hist_cache = {k: v for k, v in self.hist_cache.items() if k[1] != "pr"}
            if shown:
                self.claude_icon.setFrame_(R(11, top, 16, 15))
                self.msg.setFrame_(R(30, top, W - 42, 15))
                top += 21
                for i, (ic, lab, hit, pr) in enumerate(zip(self.hist_icons, self.hist, self.hist_hits,
                                                           self.hist_prs)):
                    ic.setFrame_(R(11, top + 17 * i, 15, 15))
                    lab.setFrame_(R(30, top + 17 * i, W - 42, 15))
                    hit.setFrame_(R(8, top + 17 * i, W - 16, 17))
                    pr.setFrame_(R(W - 30, top + 17 * i, 20, 15))
                top += 4 * 17
            top += 4
            self.build_lbl.setFrame_(R(12, top, W - 60 - 104, 14))
            self.site.setFrame_(R(W - 12 - 20 - 8 - 100, top - 1, 100, 16))
            self.quit.setFrame_(R(W - 12 - 20, top - 2, 20, 18))
            self.histbtn.setImage_(symbol("chevron.down" if shown else "chevron.right", 9))
            self.histbtn.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_(
                " LOG", {K.NSFontAttributeName: K.NSFont.systemFontOfSize_weight_(10, 0.3),
                                         K.NSForegroundColorAttributeName: K.NSColor.tertiaryLabelColor()}))
            self.histbtn.setToolTip_("Hide the agent's status and what was sent to it" if shown
                                     else "Show the agent's status and the last batches sent to it")
            W, H = self.W, self.H
            hc = COMPACT_HEIGHT if compact else min(H, top + 23)
            f = self.panel.frame()
            top = f.origin.y + f.size.height
            self.panel.setFrame_display_(K.NSMakeRect(f.origin.x, top - hc, W, hc), True)
            self.view.setBoundsOrigin_(K.NSMakePoint(0, H - hc))  # the layout's top stays in view
            self.edge.setFrame_(K.NSMakeRect(0, H - hc, W, hc))
            self.compactbtn.setImage_(symbol("chevron.down" if compact else "chevron.up", 10))
            self.compactbtn.setToolTip_("Show the whole widget" if compact else "Show only the buttons")
            self.mi_compact.setTitle_("Whole widget" if compact else "Compact widget")

        @objc.python_method
        def syncShortcuts(self):
            """Global shortcuts for record/pause and send, as set with `visual-mode shortcut`."""
            wanted = {a: shortcut_setting(a) for a in SHORTCUT_ACTIONS}
            if self.hotkeys is None:
                if not any(wanted.values()):
                    return
                self.hotkeys = HotKeys()
            actions = {"record": lambda: self.onRec_(self.rec), "send": lambda: self.onSend_(self.send),
                       "copy": lambda: threading.Thread(target=ctl.send_to_clipboard, daemon=True,
                                                        name="send-to-clipboard").start()}
            for action, text in wanted.items():
                if self.hotkeys.texts.get(action, "") == text:
                    continue
                problem = self.hotkeys.set(action, text, actions[action])
                log("shortcut", action=action, keys=text or "off", problem=problem)
                if problem:
                    ctl.status = problem

        def onBuild_(self, sender):
            log("ui click: build", url=BUILD_URL)
            subprocess.Popen(["open", BUILD_URL])

        def onMic_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if 0 <= i < len(self.mic_items):
                log("ui microphone", device=self.mic_items[i] or "system default")
                self.pickMic(self.mic_items[i])

        @objc.python_method  # a plain Python helper, not an Objective-C selector
        def showMicMenu(self, sender):
            """The banner's Choose… button: the inputs connected now, the system's input, or none."""
            names, system = audio_devices(), system_audio_device()
            menu = K.NSMenu.alloc().initWithTitle_("Microphone")
            menu.setAutoenablesItems_(False)
            head = menu.addItemWithTitle_action_keyEquivalent_("Record sound from", None, "")
            head.setEnabled_(False)
            for title, value in ([(n, n) for n in names] + [(f"System input ({system})", ""),
                                                            ("No microphone", "none")]):
                if value == "" and system == "none":
                    continue
                item = menu.addItemWithTitle_action_keyEquivalent_(title, "onMicChoice:", "")
                item.setTarget_(self)
                item.setRepresentedObject_(value)
            log("ui click: choose microphone", connected=", ".join(names) or "none")
            menu.popUpMenuPositioningItem_atLocation_inView_(None, K.NSMakePoint(0, sender.frame().size.height + 4),
                                                             sender)

        def onMicChoice_(self, sender):
            value = str(sender.representedObject() or "")
            log("ui microphone", device=value or "system default", via="banner")
            self.pickMic(value)

        @objc.python_method
        def pickMic(self, value):
            self.mic_key = None
            self.permissions_checked = 0.0  # the banner goes at once
            threading.Thread(target=ctl.select_mic, args=(value,), daemon=True, name="ui:microphone").start()

        @objc.python_method
        def syncMic(self):
            names, picked, system = audio_devices(), str(config_value("audio") or ""), system_audio_device()
            key = (tuple(names), picked, system, voice_processing(), call_recording())
            if key == self.mic_key:
                return
            self.mic_key = key
            items = [("", f"System input ({system})")] + [(n, n) for n in names] + [("none", "No microphone")]
            if picked and picked != "none" and picked not in names:
                items.insert(1, (picked, f"{picked} (not connected)"))
            self.mic_items = [k for k, _ in items]
            self.micpick.removeAllItems()
            self.micpick.addItemsWithTitles_([title for _, title in items])
            self.voicebox.setState_(1 if voice_processing() else 0)
            self.callbox.setState_(1 if call_recording() else 0)
            self.voicebox.setEnabled_(not WINDOWS)
            self.callbox.setEnabled_(not WINDOWS)
            self.micpick.selectItemAtIndex_(self.mic_items.index(picked) if picked in self.mic_items else 0)

        def onVoiceBox_(self, sender):
            on = bool(sender.state())
            log("ui voice processing", on=on)
            self.mic_key = None
            threading.Thread(target=ctl.set_voice, args=(on,), daemon=True, name="ui:voice").start()

        def onCallBox_(self, sender):
            on = bool(sender.state())
            log("ui call recording", on=on)
            self.mic_key = None
            threading.Thread(target=ctl.set_call, args=(on,), daemon=True, name="ui:call").start()

        def onRing_(self, sender):
            shown = bool(sender.state()) if sender is self.ringbox else not cursor_ring_shown()
            set_config("cursor_ring", shown)
            log("ui cursor ring", shown=shown)

        def moveRing_(self, timer):
            try:  # an exception escaping a timer callback would stop the timer for good
                loc = K.NSEvent.mouseLocation()
                self.ringwin.setFrameOrigin_((loc.x - RING_BOX / 2, loc.y - RING_BOX / 2))
            except Exception:  # noqa: BLE001
                pass

        @objc.python_method
        def syncRing(self):
            shown = cursor_ring_shown()
            rec = ring_state()
            if shown and self.ringwin is not None and rec != self.ring_rec:
                self.ring_rec = rec
                self.ringwin.contentView().setImage_(cursor_ring_image(rec))
            if shown == self.ring_shown:
                return
            self.ring_shown = shown
            self.ringbox.setState_(1 if shown else 0)
            if shown:
                if self.ringwin is None:
                    self.ringwin = make_cursor_ring()
                self.ring_rec = rec
                self.ringwin.contentView().setImage_(cursor_ring_image(rec))
                self.moveRing_(None)
                self.ringwin.orderFrontRegardless()
                # Follow the cursor without delay: move the ring on every mouse event (they arrive at the
                # mouse's own rate, well above the display's), not on a polling tick. Events over other apps
                # come through the global monitor, events over visual-mode's own windows through the local
                # one. The timer is only the safety net for anything neither delivers.
                moves = (K.NSEventMaskMouseMoved | K.NSEventMaskLeftMouseDragged
                         | K.NSEventMaskRightMouseDragged | K.NSEventMaskOtherMouseDragged)

                def moved_elsewhere(ev):
                    self.moveRing_(None)

                def moved_here(ev):
                    self.moveRing_(None)
                    return ev

                self.ringmons = [m for m in (
                    K.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(moves, moved_elsewhere),
                    K.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(moves, moved_here)) if m is not None]
                self.ringtimer = K.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                    1 / 120, self, "moveRing:", None, True)
                K.NSRunLoop.currentRunLoop().addTimer_forMode_(self.ringtimer, K.NSRunLoopCommonModes)
            else:
                for m in self.ringmons:
                    K.NSEvent.removeMonitor_(m)
                self.ringmons = []
                if self.ringtimer is not None:
                    self.ringtimer.invalidate()
                    self.ringtimer = None
                if self.ringwin is not None:
                    self.ringwin.orderOut_(None)

        def onNote_(self, sender):
            shown = bool(sender.state()) if sender is self.notebox else not overlay_note_shown()
            set_config("overlay_note", shown)
            log("ui note", shown=shown)

        @objc.python_method
        def syncNote(self):
            shown = overlay_note_shown()
            if shown == self.note_shown:
                return
            self.note_shown = shown
            self.notebox.setState_(1 if shown else 0)

        def onHistRow_(self, sender):
            hist = list(ctl.history)[:4]
            i = int(sender.tag())
            if i < len(hist):
                log("ui click: batch", batch=hist[i]["batch"])
                self.showBatch(hist[i]["batch"])

        def onHistPR_(self, sender):
            hist = list(ctl.history)[:4]
            i = int(sender.tag())
            url = (hist[i].get("outcome") or {}).get("pr") if i < len(hist) else None
            if url:
                log("ui click: pull request", batch=hist[i]["batch"], url=url)
                subprocess.Popen(["open", url])

        @objc.python_method
        def showBatch(self, no):
            if getattr(self, "batchwin", None) is None:
                self.buildBatchWindow()
            self.batch_shown, self.batch_key, self.batch_error, self.batch_scrolled = no, None, "", None
            self.syncBatchWindow()
            if not self.batchwin.isVisible():
                f = self.panel.frame()  # next to the widget, like the options
                bf = self.batchwin.frame()
                x = f.origin.x - bf.size.width - 16
                scr = self.panel.screen() or K.NSScreen.mainScreen()
                if x < scr.visibleFrame().origin.x:
                    x = f.origin.x + f.size.width + 16
                self.batchwin.setFrameTopLeftPoint_(K.NSMakePoint(x, f.origin.y + f.size.height))
            K.NSApp.activateIgnoringOtherApps_(True)
            self.batchwin.makeKeyAndOrderFront_(None)

        @objc.python_method
        def buildBatchWindow(self):
            """A window with one batch: when, how it was transcribed, and what was said, sentence by sentence."""
            W, H = 700, 520
            w = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                K.NSMakeRect(0, 0, W, H),
                K.NSWindowStyleMaskTitled | K.NSWindowStyleMaskClosable | K.NSWindowStyleMaskResizable,
                K.NSBackingStoreBuffered, False)
            w.setReleasedWhenClosed_(False)
            w.setLevel_(K.NSStatusWindowLevel)  # not behind the widget
            w.setCollectionBehavior_(K.NSWindowCollectionBehaviorCanJoinAllSpaces
                                     | K.NSWindowCollectionBehaviorFullScreenAuxiliary)
            w.setMinSize_(K.NSMakeSize(690, 240))
            v = w.contentView()
            scroll = K.NSScrollView.alloc().initWithFrame_(K.NSMakeRect(12, 52, W - 24, H - 64))
            scroll.setHasVerticalScroller_(True)
            scroll.setBorderType_(K.NSBezelBorder)
            scroll.setAutoresizingMask_(K.NSViewWidthSizable | K.NSViewHeightSizable)
            tv = K.NSTextView.alloc().initWithFrame_(scroll.contentView().bounds())
            tv.setEditable_(False)
            tv.setSelectable_(True)
            tv.setTextContainerInset_(K.NSMakeSize(10, 10))
            tv.setAutoresizingMask_(K.NSViewWidthSizable)
            scroll.setDocumentView_(tv)
            v.addSubview_(scroll)
            self.batchtext = tv

            def button(title, action, x, wd, right=False):
                b = K.NSButton.buttonWithTitle_target_action_(title, self, action)
                b.setFrame_(K.NSMakeRect(x, 12, wd, 28))
                b.setAutoresizingMask_(K.NSViewMinXMargin if right else K.NSViewMaxXMargin)
                v.addSubview_(b)
                return b

            self.batch_finder = button("Show in Finder", "onBatchFinder:", 12, 130)
            self.batch_timeline = button("Open timeline", "onBatchTimeline:", 146, 120)
            self.batch_shots = K.NSButton.checkboxWithTitle_target_action_("Screenshots", self, "onBatchShots:")
            self.batch_shots.setFrame_(K.NSMakeRect(282, 16, 120, 20))
            self.batch_shots.setAutoresizingMask_(K.NSViewMaxXMargin)
            self.batch_shots.setToolTip_("Show the screenshots with what was said: where you pointed or clicked, "
                                         "and what the screen did. Click a picture's line to see the whole screen")
            self.batch_shots.setState_(1 if config_value("batch_screenshots", False) else 0)
            v.addSubview_(self.batch_shots)
            self.batch_video = button("Play video", "onBatchVideo:", W - 12 - 150 - 4 - 110, 110, right=True)
            self.batch_video.setToolTip_("Play the batch's video with its sound (kept for a while, then deleted)")
            self.batch_again = button("Transcribe again", "onBatchAgain:", W - 12 - 150, 150, right=True)
            self.batch_again.setToolTip_(f"Transcribe this batch again from its video, with the speech picked in "
                                         f"the options; its timeline is made anew")
            self.batchwin = w

        @objc.python_method
        def syncBatchWindow(self):
            """The batch window from the batch's files; redrawn when they or the batch's state change."""
            no = self.batch_shown
            entry = next((h for h in ctl.history if h["batch"] == no), None)  # the latest: history is newest first
            state = entry["state"] if entry else ""
            d = batch_dir(no)
            try:
                mtime = (d / "batch.json").stat().st_mtime if d else None
            except OSError:
                mtime = None
            shots = bool(config_value("batch_screenshots", False))
            try:
                outcome_at = (d / "outcome.json").stat().st_mtime if d else None
            except OSError:
                outcome_at = None
            key = (no, mtime, state, self.batch_error, shots, outcome_at)
            if key == self.batch_key:
                return
            self.batch_key = key
            info = batch_summary(no, state)
            self.batchwin.setTitle_(f"Batch #{no}")
            body = K.NSFont.systemFontOfSize_(13)
            small = K.NSFont.systemFontOfSize_(11)
            mono = K.NSFont.monospacedDigitSystemFontOfSize_weight_(11, 0.0)
            label = K.NSColor.labelColor()
            dim = K.NSColor.secondaryLabelColor()
            para = K.NSMutableParagraphStyle.alloc().init()
            para.setHeadIndent_(44)  # a sentence's further lines start under its text, not under its time
            para.setTabStops_([K.NSTextTab.alloc().initWithTextAlignment_location_options_(
                K.NSTextAlignmentLeft, 44, {})])
            para.setParagraphSpacing_(4)
            out = K.NSMutableAttributedString.alloc().init()

            def add(text, font, color, style=None):
                attrs = {K.NSFontAttributeName: font, K.NSForegroundColorAttributeName: color}
                if style is not None:
                    attrs[K.NSParagraphStyleAttributeName] = style
                out.appendAttributedString_(K.NSAttributedString.alloc().initWithString_attributes_(text, attrs))

            for note in (self.batch_error, info["note"]):
                if note:
                    add(note + "\n\n", K.NSFont.boldSystemFontOfSize_(13),
                        K.NSColor.systemRedColor() if note == self.batch_error else label)
            o = info["outcome"]
            if o:  # what the agent made of the batch, and its pull request
                head = {"working": "Being implemented", "done": "Implemented", "question": "A question in the terminal",
                        "failed": "Not implemented"}[o["state"]]
                add(head + (f": {o['text']}" if o.get("text") else "") + "\n", K.NSFont.boldSystemFontOfSize_(13),
                    K.NSColor.systemRedColor() if o["state"] == "failed" else label)
                link = K.NSURL.URLWithString_(o["pr"]) if o.get("pr") else None
                if link is not None:
                    pr = K.NSMutableAttributedString.alloc().initWithString_attributes_(
                        f"{pr_label(o['pr']).replace('PR', 'Pull request')} ↗", {K.NSFontAttributeName: body,
                                                                                K.NSLinkAttributeName: link})
                    out.appendAttributedString_(pr)
                    add("  " + o["pr"] + "\n", small, dim)
                add("\n", small, dim)
            if info["model"]:
                add(info["model"] + "\n", K.NSFont.boldSystemFontOfSize_(12), label)
            for line in info["head"]:
                add(line + "\n", small, dim)
            if info["head"]:
                add("\n", small, dim)
            shot_para = K.NSMutableParagraphStyle.alloc().init()
            shot_para.setFirstLineHeadIndent_(44)
            shot_para.setHeadIndent_(44)
            shot_para.setParagraphSpacing_(8)
            room = max(200.0, min(520.0, self.batchtext.frame().size.width - 2 * 10 - 44 - 16))
            for item in info["items"] if shots else [{"at": a, "text": t, "shots": []} for a, t in info["speech"]]:
                if item["text"]:
                    add(f"{item['at']}\t", mono, dim, para)
                    add(item["text"] + "\n", body, label, para)
                for shot in item["shots"]:
                    image = K.NSImage.alloc().initWithContentsOfFile_(shot["img"])
                    if image is None:
                        continue
                    size = image.size()
                    scale = min(1.0, room / max(1.0, size.width), 260 / max(1.0, size.height))
                    att = K.NSTextAttachment.alloc().init()
                    att.setImage_(image)
                    att.setBounds_(K.NSMakeRect(0, 0, size.width * scale, size.height * scale))
                    pic = K.NSMutableAttributedString.alloc().initWithAttributedString_(
                        K.NSAttributedString.attributedStringWithAttachment_(att))
                    pic.addAttribute_value_range_(K.NSParagraphStyleAttributeName, shot_para, (0, pic.length()))
                    if not item["text"]:  # a moment without speech: its time and what it is, above the picture
                        add(f"{item['at']}\t", mono, dim, para)
                        add(shot["label"] + "\n", small, dim, para)
                    out.appendAttributedString_(pic)
                    add("\n", small, dim, shot_para)
                    caption = K.NSMutableAttributedString.alloc().initWithString_attributes_(
                        f"{shot['label']} · whole screen ↗\n" if item["text"] else "whole screen ↗\n",
                        {K.NSFontAttributeName: small, K.NSForegroundColorAttributeName: dim,
                         K.NSParagraphStyleAttributeName: shot_para})
                    if shot["full"]:
                        caption.addAttribute_value_range_(K.NSLinkAttributeName,
                                                          K.NSURL.fileURLWithPath_(shot["full"]),
                                                          (0, caption.length() - 1))
                    out.appendAttributedString_(caption)
            if info["head"] and not info["speech"]:
                add("Nothing was said.\n", body, dim)
            self.batchtext.textStorage().setAttributedString_(out)
            if getattr(self, "batch_scrolled", None) != no:  # a batch opens at its start; a redraw keeps the place
                self.batch_scrolled = no
                self.batchtext.scrollRangeToVisible_((0, 0))
            self.batch_finder.setEnabled_(info["dir"] is not None)
            self.batch_timeline.setEnabled_(info["timeline"])
            self.batch_again.setEnabled_(info["again"] and not state.startswith(("processing", "transcribing")))
            self.batch_video.setEnabled_(info["again"])

        def onBatchShots_(self, sender):
            set_config("batch_screenshots", bool(sender.state()))
            log("ui batch screenshots", shown=bool(sender.state()))
            self.batch_key = None

        def onBatchFinder_(self, sender):
            d = batch_dir(self.batch_shown)
            if d:
                subprocess.Popen(["open", "-R", str(d / "timeline.md") if (d / "timeline.md").exists() else str(d)])

        def onBatchTimeline_(self, sender):
            d = batch_dir(self.batch_shown)
            if d and (d / "timeline.md").exists():
                subprocess.Popen(["open", str(d / "timeline.md")])

        def onBatchVideo_(self, sender):
            no = self.batch_shown
            log("ui click: play video", batch=no)

            def run():
                try:
                    play_batch_video(no)
                except Exception as e:  # noqa: BLE001
                    log_exc("play video failed", e, batch=no)
                    self.batch_error = str(e)
                    self.batch_key = None

            threading.Thread(target=run, daemon=True, name="ui:play video").start()

        def onBatchAgain_(self, sender):
            no = self.batch_shown
            log("ui click: transcribe again", batch=no)
            self.batch_again.setEnabled_(False)

            def run():
                r = ctl.retranscribe(no)
                self.batch_error = "" if r.get("ok") else r.get("error", "failed")
                self.batch_key = None

            threading.Thread(target=run, daemon=True, name="ui:transcribe again").start()

        @objc.python_method
        def askBranch(self) -> str | None:
            """A small dialog for the branch name or pull request number (#123), with the open pull
            requests and recent branches of the repository Claude runs in as suggestions."""
            refresh_suggestions()
            deadline = now() + 8
            while SUGGESTIONS["busy"] and now() < deadline:  # first fetch: wait briefly, it is a modal dialog anyway
                time.sleep(0.1)
            repo = config_value("workdir")
            items = SUGGESTIONS["items"] if SUGGESTIONS["repo"] == repo else []
            K.NSApp.activateIgnoringOtherApps_(True)
            alert = K.NSAlert.alloc().init()
            alert.setMessageText_("Deliver to a branch or pull request")
            alert.setInformativeText_(
                "Every batch goes onto this branch, in the repository of the app you show. "
                "A pull request number like #123 means its branch."
                + (f"\n\nSuggestions from {os.path.basename(repo)}: open pull requests, then recent branches."
                   if items else ""))
            field = K.NSComboBox.alloc().initWithFrame_(K.NSMakeRect(0, 0, 420, 26))
            field.setPlaceholderString_("feature/my-branch or #123")
            field.setCompletes_(True)
            field.setNumberOfVisibleItems_(12)
            labels = [label for _, label in items]
            if labels:
                field.addItemsWithObjectValues_(labels)
            current = deliver_mode()
            if current.get("target"):
                field.setStringValue_(next((l for v, l in items if v == current["target"]), current["target"]))
            alert.setAccessoryView_(field)
            alert.addButtonWithTitle_("Use")
            alert.addButtonWithTitle_("Cancel")
            alert.window().setInitialFirstResponder_(field)
            if alert.runModal() != K.NSAlertFirstButtonReturn:
                return None
            text = str(field.stringValue()).strip()
            value = next((v for v, l in items if l == text), None)  # a picked suggestion
            if value is None:
                m = re.match(r"#(\d+)\b", text)  # "#123 …" typed or edited by hand
                value = f"#{m.group(1)}" if m else text
            return value or None

        @objc.python_method
        def syncDeliver(self):
            d = deliver_mode()
            key = json.dumps(d, sort_keys=True)
            if getattr(self, "deliver_key", None) == key:
                return
            self.deliver_key = key
            items = [("pr", "New PR per batch (from main)"), ("main", "Commit to main")]
            if d["mode"] == "branch":
                items.append((f"branch:{d['target']}", f"Branch / PR: {d['target']}"))
            items.append(("ask", "Branch / PR…"))
            items.append(("none", "No branch instructions"))
            self.deliver_items = [k for k, _ in items]
            self.deliverpick.removeAllItems()
            self.deliverpick.addItemsWithTitles_([t for _, t in items])
            current = "branch:" + d["target"] if d["mode"] == "branch" else d["mode"]
            self.deliverpick.selectItemAtIndex_(self.deliver_items.index(current))

        def onToggleWidget_(self, sender):
            log("menu: show/hide widget", visible=bool(self.panel.isVisible()))
            if self.panel.isVisible():
                self.panel.orderOut_(None)
            else:
                self.panel.orderFrontRegardless()

        def onMenuRec_(self, sender):
            self.onRec_(self.rec)

        def onMenuSend_(self, sender):
            self.onSend_(self.send)

        def onMenuQuit_(self, sender):
            log("menu: quit", unsent=ctl.has_unsent())  # unsent content comes back as a recovered batch
            AppHelper.callAfter(shutdown)

        @objc.python_method
        def syncStatusItem(self):
            rec, paused, shown = bool(ctl.recording), bool(ctl.paused_with_unsent()), bool(self.panel.isVisible())
            can_send = bool(ctl.has_unsent() and not ctl.sending)
            key = (rec, paused, shown, can_send)
            if key == self.status_key:
                return
            self.status_key = key
            self.statusitem.button().setImage_(
                logo_image(18, ring_rgb=(1.0, 0.118, 0.118) if rec else (0.52, 0.52, 0.54)))
            self.mi_rec.setTitle_("Pause" if rec else "Resume" if paused else "Record")
            self.mi_widget.setTitle_("Hide widget" if shown else "Show widget")
            self.mi_send.setEnabled_(can_send)

        def onWebsite_(self, sender):
            log("ui click: website")
            subprocess.Popen(["open", "https://visual-mode.com"])

        def onPermissions_(self, sender):
            problems = ctl.permission_problems
            kind = problems[0]["kind"] if problems else "screen"
            log("ui click: permission settings", kind=kind)
            if kind == "update":  # a newer visual-mode: update it; that restarts the widget when nothing is recorded
                if self.updating is None or self.updating.poll() is not None:
                    with (HOME / "app.log").open("a") as out:
                        self.updating = subprocess.Popen(self_command("update"), stdout=out, stderr=out,
                                                         stdin=subprocess.DEVNULL, start_new_session=True)
                    self.banner_text.setStringValue_("Updating visual-mode…")
                    self.banner_btn.setEnabled_(False)
                return
            if kind == "mic":  # a menu of the inputs connected now, right at the button
                self.showMicMenu(sender)
                return
            if kind == "openai":  # the options window, where the key is changed and tested
                ctl.want_options = True
                return
            if kind == "skill":  # install or update the agent skill right here
                try:
                    log("skill install", done=" | ".join(skill_install()))
                except Exception as e:  # noqa: BLE001
                    log_exc("skill install failed", e)
                self.permissions_checked = 0.0
                return
            subprocess.Popen(["open", SETTINGS_PANES.get(kind, SETTINGS_PANES["screen"])])

        def onDiscard_(self, sender):
            log("ui click: discard", enabled=getattr(sender, "vm_enabled", True))
            if not getattr(sender, "vm_enabled", True):
                return
            self.act(self.drop, "Discarding…", ctl.discard)

        @objc.python_method  # a plain Python helper, not an Objective-C selector
        def act(self, button, title, fn):
            """Run a clicked action off the main thread. The widget refreshes at full rate meanwhile, so the
            button turns into its new state at once. Only an action that takes longer than ACT_SLOW shows
            `title` with an hourglass: shown for the few milliseconds most actions take, it was a flicker."""
            clicked = now()
            self.acting = (button, title, clicked)
            self.fast_until = clicked + 1.5
            button.vm_enabled = False  # a second click while it runs does nothing; the look stays

            def run():
                try:
                    fn()
                finally:
                    log("ui action done", action=title, took=now() - clicked)
                    self.acting = None
                    button.vm_key = None  # restyled (and enabled again) by the next refresh
                    self.fast_until = now() + 0.5

            threading.Thread(target=run, daemon=True, name=f"ui:{title}").start()

        # -- refresh ---------------------------------------------------------------------------

        def syncPicker(self):
            label = ctl.screen["label"] if ctl.screen else None
            if label != self.screen_key:  # the button tells which display is recorded
                self.screen_key = label
                self.screenbtn.setImage_(symbol("display" if label else "display.trianglebadge.exclamationmark", 13))
                self.screenbtn.setContentTintColor_(K.NSColor.secondaryLabelColor() if label
                                                    else K.NSColor.systemOrangeColor())
                self.screenbtn.setToolTip_(f"Recorded display: {label} (click to pick another)" if label
                                           else "No display is recorded: click to pick one")
            steps = AUTO_STEPS + ([ctl.auto] if ctl.auto not in AUTO_STEPS else [])
            if steps != self.auto_steps:
                self.autopick.removeAllItems()
                self.autopick.addItemsWithTitles_(
                    [AUTO_TITLES.get(s, f"Every {fmt_dur(s)}") for s in steps])
                self.auto_steps = steps
            j = steps.index(ctl.auto)
            if self.autopick.indexOfSelectedItem() != j:
                self.autopick.selectItemAtIndex_(j)

        def tick_(self, timer):
            """The widget's heartbeat (30 Hz). An exception escaping an NSTimer callback stops the timer for
            good, without a word: the widget would freeze while clicks still start and stop recording."""
            ctl.ui_tick_at = now()
            try:
                self.refresh()
            except Exception as e:  # noqa: BLE001
                if now() - self.tick_error_logged > 10:
                    self.tick_error_logged = now()
                    log_exc("ui refresh failed (widget keeps running)", e)

        @objc.python_method
        def refresh(self):
            t = now()
            laps = []  # (part, seconds): which part of a slow refresh took the time

            def lap(part, since=[t]):
                at = now()
                laps.append((part, at - since[0]))
                since[0] = at

            f = self.panel.frame()
            ctl.widget_frame = (f.origin.x, f.origin.y, f.size.width, f.size.height)
            if self.n % 30 == 0:
                ctl.update_screens(all_screens(), prefer=screen_info(self.panel.screen())["id"]
                                   if self.panel.screen() else None)
                lap("screens")
            loc = K.NSEvent.mouseLocation()
            inw = K.NSPointInRect(loc, f) and self.panel.isVisible()
            app = K.NSWorkspace.sharedWorkspace().frontmostApplication()
            ctl.sample(t, loc.x, loc.y, int(K.NSEvent.pressedMouseButtons()), bool(inw),
                       str(app.localizedName()) if app else "")
            ctl.tick()
            lap("sample")
            self.n += 1
            if self.n % 6 and t > self.fast_until:  # 5 Hz, but 30 Hz right after a click
                self.logSlow(t, laps)
                return
            pos = (round(f.origin.x), round(f.origin.y + f.size.height))
            if pos != self.saved_pos:  # remembered for the next start
                self.saved_pos = pos
                try:
                    (HOME / "widget.json").write_text(json.dumps({"x": pos[0], "top": pos[1]}))
                except OSError:
                    pass
            if t - self.mic_checked > 3:  # microphones come and go
                self.mic_checked = t
                self.syncMic()
                lap("mic")
                prepare_mac_speech()
                self.syncShortcuts()
                lap("shortcuts")
            if t - self.permissions_checked > 5 and (self.updating is None or self.updating.poll() is not None):
                # checked in the background (the first check takes seconds), shown at the next refresh
                self.permissions_checked = t
                if not getattr(self, "perm_checking", False):
                    self.perm_checking = True

                    def check():
                        try:
                            self.perm_found = permission_problems()
                        finally:
                            self.perm_checking = False

                    threading.Thread(target=check, daemon=True, name="permissions").start()
            if getattr(self, "perm_found", None) is not None:
                problems, self.perm_found = self.perm_found, None
                self.banner_btn.setEnabled_(True)
                if [p["text"] for p in problems] != [p["text"] for p in ctl.permission_problems]:
                    log("permissions", problems=" | ".join(p["text"] for p in problems) or "none")
                ctl.permission_problems = problems
                self.banner.setHidden_(not problems)
                if problems:
                    self.banner_text.setStringValue_(" · ".join(p["text"] for p in problems))
                    kind = problems[0]["kind"]
                    self.banner_btn.setTitle_("Update" if kind in ("skill", "update") else
                                              "Options" if kind == "openai" else
                                              "Choose…" if kind == "mic" else "Settings")
                lap("permissions")
            self.syncCompact()
            lap("compact")
            rec = ctl.recording
            paused = ctl.paused_with_unsent()
            sync_overlays(self.panel)
            lap("overlays")
            self.syncPicker()
            self.syncDeliver()
            lap("pickers")
            self.syncNote()
            self.syncRing()
            self.syncStatusItem()
            lap("note/ring/status item")
            if ctl.want_options:
                ctl.want_options = False
                self.showOptions()
            if ctl.want_batch is not None:
                no, ctl.want_batch = ctl.want_batch, None
                self.showBatch(no)
            if self.options.isVisible():
                self.syncOptions()
                lap("options")
            if getattr(self, "batchwin", None) is not None and self.batchwin.isVisible():
                self.syncBatchWindow()
                lap("batch window")
            if self.n % 900 == 0:  # every 30 s; fetches at most once a minute, in the background
                refresh_suggestions()
                refresh_latest()  # asks GitHub for the latest version at most every UPDATE_CHECK_HOURS
            if getattr(self, "edge_rec", None) != rec:
                self.edge_rec = rec
                self.edge.layer().setBorderWidth_(2 if rec else 0.5)
                self.edge.layer().setBorderColor_(
                    (K.NSColor.systemRedColor() if rec else K.NSColor.colorWithWhite_alpha_(1.0, 0.18)).CGColor())
            if self.quit_armed and t > self.quit_armed:
                self.quit_armed = 0.0
                self.quit.setContentTintColor_(K.NSColor.tertiaryLabelColor())

            # record / pause / resume, send, discard: colours carry the state
            red = K.NSColor.systemRedColor()
            blue = K.NSColor.systemBlueColor()
            white = K.NSColor.whiteColor()
            # solid backgrounds: contrast stays the same whatever is behind the translucent panel
            dim_bg = K.NSColor.colorWithWhite_alpha_(0.22, 0.92)
            dim_fg = K.NSColor.colorWithWhite_alpha_(0.70, 1.0)
            neutral_bg = K.NSColor.colorWithWhite_alpha_(0.36, 0.95)
            can_rec = bool(rec or ctl.screen)
            if rec:
                style_button(self.rec, "Pause", "pause.fill", neutral_bg, white, True)
                self.rec.setToolTip_("Pause (unsent recording is kept)")
            else:
                style_button(self.rec, "Resume" if paused else "Record", "circle.fill",
                                   red if can_rec else dim_bg, white if can_rec else dim_fg, can_rec)
                self.rec.setToolTip_("Resume recording" if paused else "Start recording")
            can_send = ctl.has_unsent() and not ctl.sending
            style_button(self.send, "Sending…" if ctl.sending else "Implement", "hammer.fill",
                               blue if can_send else dim_bg, white if can_send else dim_fg, can_send)
            style_button(self.drop, "Discard", "trash", neutral_bg if can_send else dim_bg,
                               white if can_send else dim_fg, can_send)
            acting = self.acting
            if acting and t - acting[2] > ACT_SLOW:  # a clicked action takes a while: show that it is under way
                style_button(acting[0], acting[1], "hourglass", neutral_bg, white, False)
            elif acting:
                acting[0].vm_enabled = False  # restyled above to its current look: still not clickable
            lap("buttons")

            # Only what changed goes to AppKit: each call has to win the interpreter lock back from the batch
            # worker, so unchanged ones made the widget sluggish while a batch was processed.
            cache = self.ui_cache

            def put(view, what, value, setter):
                if cache.get((id(view), what)) != value:
                    cache[(id(view), what)] = value
                    setter(value)

            # timer = recorded time not sent yet (frozen while paused)
            put(self.timer, "text", fmt_dur(ctl.unsent_seconds()), self.timer.setStringValue_)
            tc = "red" if rec else "orange" if paused else "dim"
            put(self.timer, "color", tc, lambda v: self.timer.setTextColor_(
                {"red": K.NSColor.systemRedColor, "orange": K.NSColor.systemOrangeColor,
                 "dim": K.NSColor.tertiaryLabelColor}[v]()))
            if ctl.sending:
                sub = "Sending…"
            elif rec:
                sub = "Recording" + (f" · sends in {fmt_dur(ctl.next_auto - t)}"
                                     if ctl.auto and ctl.next_auto else "")
            elif paused:
                sub = "Paused · not sent yet"
            elif not ctl.screen:
                sub = "Pick a screen to record"
            else:
                sub = "Ready to record"
            put(self.sub, "text", sub, self.sub.setStringValue_)

            busy = ctl.busy + ctl.jobs.qsize()
            quiet = ctl.status in ("Ready",) or ctl.status.startswith(("Will record", "Recording "))
            put(self.stat, "text", ("" if quiet else ctl.status) + (f" ({busy} processing)" if busy > 1 else ""),
                self.stat.setStringValue_)
            put(self.msg, "text", f"{fmt_ago(ctl.claude_msg_at)} · {ctl.claude_msg}"
                if ctl.claude_msg and ctl.claude_msg_at else ctl.claude_msg or "Waiting for your first batch",
                self.msg.setStringValue_)
            put(self.msg, "color", bool(ctl.claude_msg), lambda v: self.msg.setTextColor_(
                K.NSColor.labelColor() if v else K.NSColor.tertiaryLabelColor()))
            put(self.msg, "tip", ctl.claude_msg, self.msg.setToolTip_)

            hist = list(ctl.history)[:4]
            rows_shown = bool(config_value("history", False))
            for i, (ic, lab, prb) in enumerate(zip(self.hist_icons, self.hist, self.hist_prs)):
                pr = (hist[i].get("outcome") or {}).get("pr", "") if i < len(hist) else ""
                if self.hist_cache.get((i, "pr")) != (pr, rows_shown):  # room for the button on the row
                    self.hist_cache[(i, "pr")] = (pr, rows_shown)
                    prb.setHidden_(not (pr and rows_shown))
                    prb.setToolTip_(f"Open {pr_label(pr)}: {pr}" if pr else "")
                    lab.setFrameSize_(K.NSMakeSize(self.W - (64 if pr else 42), 15))
                if i >= len(hist):
                    ic.setHidden_(True)
                    self.hist_cache.pop((i, "text"), None)
                    lab.setStringValue_("Nothing sent yet" if i == 0 else "")
                    lab.setFrameOrigin_(K.NSMakePoint(12 if i == 0 else 30, lab.frame().origin.y))
                    continue
                h = hist[i]
                st = h["state"]
                o = h.get("outcome")
                if o and st.startswith("→"):  # what the agent made of it, once it said so
                    sym, tint = {"working": ("hammer", K.NSColor.secondaryLabelColor()),
                                 "done": ("arrow.triangle.pull" if o.get("pr") else "checkmark.seal.fill",
                                          K.NSColor.systemGreenColor()),
                                 "question": ("questionmark.bubble.fill", K.NSColor.systemOrangeColor()),
                                 "failed": ("xmark.octagon.fill", K.NSColor.systemRedColor())}[o["state"]]
                    what = outcome_label(o)
                    sym += f"|{o['state']}"  # the cache key: the same symbol can come in two colours
                elif st.startswith("→"):
                    sym, tint, what = "checkmark.circle.fill", K.NSColor.systemGreenColor(), st[2:].replace("Claude · ", "").replace("agent · ", "")
                elif st.startswith("processing"):
                    sym, tint, what = "clock", K.NSColor.secondaryLabelColor(), "processing…"
                elif st.startswith("transcribing"):
                    sym, tint, what = "clock", K.NSColor.secondaryLabelColor(), "transcribing again…"
                elif st.startswith("✓"):
                    sym, tint, what = "checkmark.circle", K.NSColor.systemGreenColor(), st[2:]
                elif st.startswith("skipped"):
                    sym, tint, what = "minus.circle", K.NSColor.tertiaryLabelColor(), "skipped, nothing said"
                else:
                    sym, tint, what = "exclamationmark.triangle.fill", K.NSColor.systemYellowColor(), "failed"
                ic.setHidden_(False)
                lab.setFrameOrigin_(K.NSMakePoint(30, lab.frame().origin.y))
                # caches live on self: AppKit's own views do not take Python attributes
                if self.hist_cache.get((i, "sym")) != sym:  # building symbol images on every refresh is slow
                    self.hist_cache[(i, "sym")] = sym
                    ic.setImage_(symbol(sym.split("|")[0], 11))
                    ic.setContentTintColor_(tint)
                # columns on tab stops: when (right-aligned), batch number, length, outcome
                if not hasattr(self, "hist_style"):
                    self.hist_style = K.NSMutableParagraphStyle.alloc().init()
                    self.hist_style.setTabStops_([
                        K.NSTextTab.alloc().initWithTextAlignment_location_options_(align, x, {})
                        for align, x in ((K.NSTextAlignmentRight, 60), (K.NSTextAlignmentRight, 90),
                                         (K.NSTextAlignmentRight, 124), (K.NSTextAlignmentLeft, 134))])
                    self.hist_style.setLineBreakMode_(K.NSLineBreakByTruncatingTail)
                text = (f"\t{fmt_ago(h['sent_at'])}\t#{h['batch']}\t{fmt_dur(h['seconds'])}\t{what}"
                        + (" · auto" if h["auto"] else ""))
                if self.hist_cache.get((i, "text")) != text:
                    self.hist_cache[(i, "text")] = text
                    lab.setAttributedStringValue_(K.NSAttributedString.alloc().initWithString_attributes_(text, {
                        K.NSFontAttributeName: lab.font(), K.NSForegroundColorAttributeName: lab.textColor(),
                        K.NSParagraphStyleAttributeName: self.hist_style}))
            lap("labels/history")
            self.logSlow(t, laps)

        @objc.python_method
        def logSlow(self, t, laps):
            took = now() - t
            if took > 0.05 and t - self.slow_logged > 10:  # a slow refresh delays the next click
                self.slow_logged = t
                top = sorted(laps, key=lambda p: -p[1])[:3]
                log("slow ui refresh", ms=round(took * 1000), parts=" ".join(f"{p}:{d * 1000:.0f}" for p, d in top),
                    threads=threading.active_count(), processing=ctl.busy + ctl.jobs.qsize())


    # -- HTTP API ---------------------------------------------------------------------------
    def shutdown():
        ctl.shutdown()
        K.NSApp.terminate_(None)

    Handler = api_handler(ctl, lambda: AppHelper.callAfter(shutdown))

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"visual-mode already running on port {PORT}", file=sys.stderr)
        log("app start aborted: port in use", port=PORT)
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    app = K.NSApplication.sharedApplication()
    app.setActivationPolicy_(K.NSApplicationActivationPolicyAccessory)
    app.setApplicationIconImage_(logo_image(256, tile=True))  # shown in the app's dialogs
    # An Edit menu, never shown (an accessory app has no menu bar), so that ⌘V, ⌘C, ⌘X, ⌘A and ⌘Z work in text
    # fields such as the OpenAI key: AppKit finds those shortcuts through the main menu
    main_menu, edit_item = K.NSMenu.alloc().init(), K.NSMenuItem.alloc().init()
    edit = K.NSMenu.alloc().initWithTitle_("Edit")
    for title, action, key in (("Undo", "undo:", "z"), ("Redo", "redo:", "Z"), ("Cut", "cut:", "x"),
                               ("Copy", "copy:", "c"), ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")):
        edit.addItemWithTitle_action_keyEquivalent_(title, action, key)
    edit_item.setSubmenu_(edit)
    main_menu.addItem_(edit_item)
    app.setMainMenu_(main_menu)
    ui = VisualModeUI.alloc().init().build()
    start_id = screen_info(ui.panel.screen() or K.NSScreen.mainScreen())["id"]
    ctl.update_screens(all_screens(), prefer=start_id)
    try:  # remember the last picked screen across restarts (if still connected)
        saved = json.loads((HOME / "state.json").read_text()).get("screen_id")
        if any(x["id"] == saved for x in ctl.screens):
            start_id = saved
    except (OSError, ValueError, AttributeError):
        pass
    ctl.screen = next((x for x in ctl.screens if x["id"] == start_id), ctl.screen)  # always one, if any
    timer = K.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(1 / 30, ui, "tick:", None, True)
    K.NSRunLoop.currentRunLoop().addTimer_forMode_(timer, K.NSRunLoopCommonModes)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: shutdown())
    print(f"visual-mode running · http://127.0.0.1:{PORT} · data in {HOME} · log {LOG}", flush=True)
    log("app started", pid=os.getpid(), version=VERSION, build=BUILD_DETAIL, screen=ctl.screen and ctl.screen["label"],
        audio=default_audio_device())
    refresh_latest()  # is a newer visual-mode out? (in the background)
    app.run()


# --------------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------------


def cmd_retranscribe(no: int, service: str, send: bool) -> None:
    """Queue the batch to be transcribed again and wait until it is done (up to 20 minutes)."""
    seen = len(READY.read_text().splitlines()) if READY.exists() else 0
    r = api("POST", f"/retranscribe?batch={no}&service={service}&send={int(send)}")
    if not r.get("ok"):
        sys.exit(r.get("error") or "failed")
    print(f"batch {no}: transcribing again{f' with {service}' if service else ''}…", flush=True)
    end = time.time() + 1200
    while time.time() < end:
        lines = READY.read_text().splitlines() if READY.exists() else []
        for line in lines[seen:]:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("batch") == no and e.get("retranscribed"):
                if e.get("error"):
                    sys.exit(f"batch {no}: {e['error']}")
                print(f"batch {no}: transcribed again ({e['moments']} moments"
                      f"{', handed to the agent' if send else ''}): {e['timeline']}\n\"{e['speech'][:300]}\"")
                return
        seen = len(lines)
        time.sleep(1)
    sys.exit(f"batch {no}: still not done after 20 minutes (see visual-mode log)")


def api(method: str, path: str, data: str | None = None, timeout: float = 20) -> dict:
    body = data.encode() if data is not None else (b"" if method == "POST" else None)
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=body, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


# -- global keyboard shortcuts ---------------------------------------------------------------------------
KEY_CODES = {  # virtual key codes by position on a US keyboard
    **dict(zip("asdfhgzxcv", range(0, 10))), "b": 11, **dict(zip("qwerty", range(12, 18))),
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "=": 24, "9": 25, "7": 26, "-": 27, "8": 28, "0": 29,
    "]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38, "'": 39, "k": 40, ";": 41,
    "\\": 42, ",": 43, "/": 44, "n": 45, "m": 46, ".": 47, "space": 49, "return": 36, "enter": 36,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100, "f9": 101,
    "f10": 109, "f11": 103, "f12": 111, "f13": 105, "f14": 107, "f15": 113, "f16": 106, "f17": 64,
    "f18": 79, "f19": 80,
}
KEY_MODIFIERS = {"cmd": 0x100, "command": 0x100, "shift": 0x200, "alt": 0x800, "opt": 0x800, "option": 0x800,
                 "ctrl": 0x1000, "control": 0x1000}
SHORTCUT_ACTIONS = ("record", "send", "copy")  # copy: send, then put the batch on the clipboard


def parse_shortcut(text: str) -> tuple[int, int, str] | None:
    """"ctrl+alt+r" -> (key code, modifier flags, normalized text); None for nothing or "off". Raises
    ValueError when it cannot be a global shortcut: unknown key, or a plain key without a modifier."""
    parts = [p.strip().lower() for p in str(text or "").replace(" ", "").split("+") if p.strip()]
    if not parts or parts == ["off"]:
        return None
    *mods, key = parts
    if key not in KEY_CODES or any(m not in KEY_MODIFIERS for m in mods):
        raise ValueError(f"cannot read the shortcut {text!r}: use for example ctrl+alt+r, cmd+shift+f5 or f13")
    if not mods and not key.startswith("f"):
        raise ValueError("a shortcut needs ctrl, alt, cmd or shift with the key (function keys work alone)")
    flags = 0
    for m in mods:
        flags |= KEY_MODIFIERS[m]
    order = [n for n in ("ctrl", "alt", "shift", "cmd") if flags & KEY_MODIFIERS[n]]
    return KEY_CODES[key], flags, "+".join(order + [key])


def shortcut_setting(action: str) -> str:
    return str(config_value(f"shortcut_{action}") or "")


class HotKeys:
    """System-wide shortcuts through the Carbon hot-key API, which needs no Accessibility permission.
    set(action, text, callback) registers or replaces one; the callback runs on the main thread."""

    def __init__(self) -> None:
        import ctypes

        self.ct = ctypes
        self.lib = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")

        class HotKeyID(ctypes.Structure):
            _fields_ = [("signature", ctypes.c_uint32), ("id", ctypes.c_uint32)]

        class EventType(ctypes.Structure):
            _fields_ = [("cls", ctypes.c_uint32), ("kind", ctypes.c_uint32)]

        self.HotKeyID = HotKeyID
        self.callbacks: dict[int, object] = {}
        self.refs: dict[str, object] = {}
        self.texts: dict[str, str] = {}
        code = lambda four: int.from_bytes(four.encode(), "big")  # noqa: E731
        lib = self.lib
        lib.GetApplicationEventTarget.restype = ctypes.c_void_p
        lib.GetEventParameter.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                          ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
        lib.RegisterEventHotKey.argtypes = [ctypes.c_uint32, ctypes.c_uint32, HotKeyID, ctypes.c_void_p,
                                            ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
        lib.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
        handler_type = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

        def pressed(call, event, user):
            try:
                hk = HotKeyID()
                lib.GetEventParameter(event, code("----"), code("hkid"), None, ctypes.sizeof(hk), None,
                                      ctypes.byref(hk))
                cb = self.callbacks.get(hk.id)
                if cb:
                    cb()
            except Exception as e:  # noqa: BLE001
                log_exc("shortcut failed", e)
            return 0

        self.handler = handler_type(pressed)  # kept: Carbon holds only the pointer
        lib.InstallEventHandler.argtypes = [ctypes.c_void_p, handler_type, ctypes.c_ulong, ctypes.POINTER(EventType),
                                            ctypes.c_void_p, ctypes.c_void_p]
        spec = EventType(code("keyb"), 5)  # a hot key was pressed
        self.installed = lib.InstallEventHandler(lib.GetApplicationEventTarget(), self.handler, 1,
                                                 ctypes.byref(spec), None, None)

    def set(self, action: str, text: str, callback) -> str | None:
        """Register `text` for the action (or remove it for ""). Returns what is wrong, or None."""
        if self.texts.get(action, "") == text:
            return None
        if action in self.refs:
            self.lib.UnregisterEventHotKey(self.refs.pop(action))
        self.texts[action] = text
        try:
            parsed = parse_shortcut(text)
        except ValueError as e:
            return str(e)
        if not parsed:
            return None
        key, flags, _ = parsed
        number = SHORTCUT_ACTIONS.index(action) + 1
        self.callbacks[number] = callback
        ref = self.ct.c_void_p()
        status = self.lib.RegisterEventHotKey(key, flags, self.HotKeyID(int.from_bytes(b"vmod", "big"), number),
                                              self.lib.GetApplicationEventTarget(), 0, self.ct.byref(ref))
        if status != 0:
            return f"the shortcut {text} is taken by another app or the system (status {status})"
        self.refs[action] = ref
        return None


# -- the agent skill: SKILL.md tells a coding agent how to work with visual-mode ---------------------
SKILL_SOURCE = Path(os.path.realpath(__file__)).parent / "plugins" / "visual-mode" / "skills" / "visual" / "SKILL.md"
SKILL_HOMES = {  # where coding agents read personal skills from
    "claude": (Path.home() / ".claude" / "skills", "Claude Code", (".claude",)),
    "agents": (Path.home() / ".agents" / "skills", "Codex, Gemini CLI, opencode and others (~/.agents/skills)",
               (".agents", ".codex", ".gemini", ".config/opencode", ".cursor")),
}
SKILL_NAME = "visual"  # what the skill is called in a coding agent: /visual
OLD_SKILL_NAMES = ("makethisbigger", "screenfeed")  # the skill's earlier names (until November 2026)
# Claude Code gets the skill from the visual-mode plugin (this repository is its marketplace), with a monitor that
# follows `visual-mode watch --follow`. A personal copy in ~/.claude/skills would take the bare /visual from it.
PLUGIN_ID = "visual-mode@visual-mode"
PLUGIN_MARKETPLACE = "simonharrer/visual-mode"


def claude_plugin() -> dict | None:
    """The visual-mode plugin as Claude Code installed it for the user (user scope, not disabled):
    {"path": its SKILL.md, "version": …}, or None. Read from Claude Code's files, without starting it."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    try:
        entries = json.loads((base / "plugins" / "installed_plugins.json").read_text()).get("plugins", {})
        entry = next((e for e in entries.get(PLUGIN_ID, []) if e.get("scope") == "user"), None)
        if not entry:
            return None
        settings = base / "settings.json"
        enabled = json.loads(settings.read_text()).get("enabledPlugins", {}) if settings.exists() else {}
        if enabled.get(PLUGIN_ID) is False:
            return None
        return {"path": Path(entry["installPath"]) / "skills" / SKILL_NAME / "SKILL.md",
                "version": entry.get("version")}
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return None


def claude_plugin_current(plugin: dict, want: bytes | None) -> bool:
    """Does Claude Code have this version of the plugin? Its skill must match, and its version must not be older:
    a change to the monitor or the scripts alone also needs `claude plugin update`."""
    if want is None or not plugin["path"].exists() or plugin["path"].read_bytes() != want:
        return False
    have = str(plugin.get("version") or "")
    semver = re.compile(r"\d+\.\d+\.\d+")
    return not (VERSION and semver.fullmatch(have) and semver.fullmatch(VERSION)
                and version_key(have) < version_key(VERSION))


def skill_status() -> list[dict]:
    """For every place a coding agent reads skills from: is the skill there, and is it this version?
    state: "current", "outdated" (differs from this version: older, or edited, or a skill of an earlier name
    is still next to it, or a personal copy is next to the Claude Code plugin), "old name" (only a skill of an
    earlier name is there) or "missing". plugin: Claude Code reads it from the visual-mode plugin.
    agent_found: one of the agents reading that place is set up."""
    want = SKILL_SOURCE.read_bytes() if SKILL_SOURCE.exists() else None
    plugin = claude_plugin()
    out = []
    for key, (home, agents, marks) in SKILL_HOMES.items():
        path = home / SKILL_NAME / "SKILL.md"
        olds = [home / n for n in OLD_SKILL_NAMES if (home / n / "SKILL.md").exists()]
        via_plugin = key == "claude" and plugin is not None
        if via_plugin:  # a personal copy next to the plugin would take /visual from it
            same = claude_plugin_current(plugin, want)
            state = "current" if same and not path.exists() and not olds else "outdated"
            path = plugin["path"]
        elif path.exists():
            state = "current" if want is not None and path.read_bytes() == want and not olds else "outdated"
        else:
            state = "old name" if olds else "missing"
        out.append({"target": key, "agents": agents + (" (plugin)" if via_plugin else ""), "path": str(path),
                    "state": state, "plugin": via_plugin, "old": str(olds[0]) if olds else None,
                    "agent_found": any((Path.home() / m).is_dir() for m in marks)})
    return out


def skill_problem() -> str | None:
    """What is wrong with the installed skill, as one short sentence; None when an agent can use it."""
    states = skill_status()
    if any(s["state"] in ("outdated", "old name") for s in states):
        return "The agent skill is outdated: update it, then let your agent read it again"
    if not any(s["state"] == "current" for s in states):
        return "The agent skill is not installed: your coding agent does not know visual-mode yet"
    return None


def run_claude(*args: str) -> str:
    """Run `claude <args>` (Claude Code's command line) and say in one line how it went."""
    line = "claude " + " ".join(args)
    claude = shutil.which("claude")
    if not claude:
        return f"not run, the claude command was not found: {line}"
    try:
        r = subprocess.run([claude, *args], capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{line}: failed ({e})"
    last = (r.stdout.strip() or r.stderr.strip()).splitlines()[-1:] or [""]
    return f"{line}: {'done' if r.returncode == 0 else 'failed'} {last[0]}".rstrip()


# opencode reads the skill from ~/.agents/skills; its plugin (opencode 1.x plugin API) adds a `visual_mode_watch` tool
# that follows `visual-mode watch --follow` and puts each batch into the session, like Claude Code's plugin monitor.
OPENCODE_PLUGIN_SOURCE = Path(os.path.realpath(__file__)).parent / "integrations" / "opencode" / "visual-mode.js"
OPENCODE_HOME = Path.home() / ".config" / "opencode"
OPENCODE_PLUGIN = OPENCODE_HOME / "plugin" / "visual-mode.js"


def opencode_version() -> str | None:
    exe = shutil.which("opencode")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"\d+\.\d+\.\d+", out)
    return m.group(0) if m else None


def opencode_plugin_state() -> str | None:
    """"current", "outdated" or "missing" for visual-mode's opencode plugin; None when opencode is not set up."""
    if not OPENCODE_HOME.is_dir():
        return None
    if not OPENCODE_PLUGIN.exists():
        return "missing"
    return "current" if OPENCODE_PLUGIN.read_bytes() == OPENCODE_PLUGIN_SOURCE.read_bytes() else "outdated"


def opencode_plugin_install() -> str:
    """Copy the opencode plugin into ~/.config/opencode/plugin (opencode 1.x)."""
    version = opencode_version()
    if not OPENCODE_HOME.is_dir() and not version:
        return "opencode not found: its plugin was not installed"
    if version and int(version.split(".")[0]) >= 2:
        return (f"opencode {version}: its plugin API changed with 2.0 and visual-mode's plugin is for 1.x, so the "
                "plugin was not installed; opencode follows the batches with the skill (visual-mode watch --once)")
    if opencode_plugin_state() == "current":
        return f"already current: the opencode plugin ({OPENCODE_PLUGIN})"
    OPENCODE_PLUGIN.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(OPENCODE_PLUGIN_SOURCE, OPENCODE_PLUGIN)
    return f"installed the opencode plugin: {OPENCODE_PLUGIN} (restart opencode to load it)"


def skill_install(target: str | None = None) -> list[str]:
    """Install or update the skill and return what was done. Without a target: wherever it (or a skill of an
    earlier name) is installed, and for every agent found on this machine. A target is "plugin" (Claude Code gets
    the skill from the visual-mode plugin: adds this repository as a marketplace and installs the plugin),
    "claude", "agents" or a skills folder. When Claude Code has the plugin, its skill is updated through Claude
    Code, and a personal copy in ~/.claude/skills is removed: it would take /visual from the plugin. A copy that
    differs is kept in the data folder before it is replaced or removed."""
    if not SKILL_SOURCE.exists():
        raise RuntimeError(f"{SKILL_SOURCE} is missing")
    if target == "opencode":
        return [opencode_plugin_install()]
    done: list[str] = []
    if target is None and opencode_plugin_state() is not None:
        done.append(opencode_plugin_install())
    if target == "plugin":
        if claude_plugin() is None:
            done.append(run_claude("plugin", "marketplace", "add", PLUGIN_MARKETPLACE))
            done.append(run_claude("plugin", "install", PLUGIN_ID))
        target = "claude"
    plugin = claude_plugin()
    if target in SKILL_HOMES:
        homes = [SKILL_HOMES[target][0]]
    elif target:
        homes = [Path(target).expanduser()]
    else:
        homes = [SKILL_HOMES[s["target"]][0] for s in skill_status() if s["state"] != "missing" or s["agent_found"]]
    keep = HOME / "skill-previous"
    want = SKILL_SOURCE.read_bytes()

    def set_aside(path: Path, name: str) -> None:
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, keep / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}.md")

    def remove(folder: Path, what: str) -> None:
        if [p.name for p in folder.iterdir() if p.name != ".DS_Store"] == ["SKILL.md"]:
            set_aside(folder / "SKILL.md", f"{folder.parent.parent.name.lstrip('.')}-{folder.name}")
            shutil.rmtree(folder)
            done.append(f"removed {what}: {folder} (kept in {keep})")
        else:
            done.append(f"left alone, it holds more than SKILL.md: {folder} (remove it yourself)")

    for home in homes:
        dest = home / SKILL_NAME / "SKILL.md"
        if plugin is not None and home == SKILL_HOMES["claude"][0]:
            # Claude Code reads the skill from the plugin: update it there, and keep no second copy next to it
            if claude_plugin_current(plugin, want):
                done.append(f"already current: the Claude Code plugin {plugin['version'] or ''} ({plugin['path']})")
            else:
                done.append(run_claude("plugin", "marketplace", "update", PLUGIN_ID.split("@")[1]))
                done.append(run_claude("plugin", "update", PLUGIN_ID))
                now_ = claude_plugin()
                if not (now_ and claude_plugin_current(now_, want)):
                    done.append(f"the plugin is as on GitHub ({(now_ or {}).get('version') or '?'}), which differs "
                                f"from {SKILL_SOURCE.parents[2]} (a newer, unpublished visual-mode?)")
                else:
                    done.append(f"Claude Code plugin updated to {now_['version']}: run /reload-plugins in open "
                                "sessions, or start a new one; an agent reads the new skill with "
                                "`visual-mode skill show`")
            if dest.exists():
                remove(dest.parent, "the personal copy next to the plugin")
        elif dest.exists() and dest.read_bytes() == want:
            done.append(f"already current: {dest}")
        else:
            if dest.exists():
                set_aside(dest, f"{home.parent.name.lstrip('.')}-{SKILL_NAME}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILL_SOURCE, dest)
            done.append(f"installed: {dest}")
        for old in (home / n for n in OLD_SKILL_NAMES):  # a skill of an earlier name would be a second, older copy
            if (old / "SKILL.md").exists():
                remove(old, "the old skill")
    return done


def cmd_skill(argv: list[str]) -> None:
    sub = argv[2] if len(argv) > 2 else "status"
    if sub == "show":
        print(SKILL_SOURCE.read_text())
        return
    if sub == "install":
        for line in skill_install(argv[3] if len(argv) > 3 else None) or ["no coding agent found: name a target, "
                                                                           "e.g. visual-mode skill install claude"]:
            print(line)
        return
    if sub != "status":
        sys.exit("usage: visual-mode skill [status | install [plugin | claude | agents | opencode | <skills folder>]"
                 " | show]")
    for s in skill_status():
        note = "" if s["state"] != "missing" or s["agent_found"] else " (no such agent found here)"
        print(f"{s['state']:9}  {s['agents']}: {s['path'].replace(str(Path.home()), '~', 1)}{note}")
    oc = opencode_plugin_state()
    if oc:
        print(f"{oc:9}  opencode plugin (batches as messages; optional): "
              f"{str(OPENCODE_PLUGIN).replace(str(Path.home()), '~', 1)}")
    problem = skill_problem()
    if problem:
        print(f"{problem}. Run: visual-mode skill install")
        sys.exit(1)
    print("The skill is active: an agent that reads one of the current copies can use visual-mode.")


# -- is this the latest visual-mode, and updating it ------------------------------------------------------------

# There are no releases: what is on GitHub's main branch is the latest, and its version is the one in the plugin
# manifest there (CLAUDE.md: raised with every change that reaches people). Asking for it sends nothing but this request; VISUAL_MODE_UPDATE_CHECK_HOURS=0 turns it off.
LATEST_URL = os.environ.get("VISUAL_MODE_LATEST_URL", "https://raw.githubusercontent.com/simonharrer/visual-mode/"
                            "main/plugins/visual-mode/.claude-plugin/plugin.json")
UPDATE_CHECK_HOURS = float(os.environ.get("VISUAL_MODE_UPDATE_CHECK_HOURS", "12"))
LATEST_FILE = HOME / "latest.json"  # {"version": "1.1.0", "checked": <time>}: the last answer, so few requests
INSTALLER = "curl -fsSL https://visual-mode.com/install.sh | sh"
LATEST = {"busy": False}


def version_key(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def latest_version(fetch: bool = False, force: bool = False) -> str | None:
    """The version on GitHub's main branch (there are no releases: main is what people get), or None when unknown. Without fetch only the remembered answer counts; with
    fetch, GitHub is asked when that answer is older than UPDATE_CHECK_HOURS (always with force)."""
    try:
        known = json.loads(LATEST_FILE.read_text())
    except (OSError, ValueError):
        known = {}
    stale = time.time() - float(known.get("checked") or 0) > UPDATE_CHECK_HOURS * 3600
    if force or (fetch and stale and UPDATE_CHECK_HOURS > 0):
        try:
            req = urllib.request.Request(LATEST_URL, headers={"User-Agent": "visual-mode"})
            with urllib.request.urlopen(req, timeout=5) as r:
                known["version"] = str(json.loads(r.read()).get("version") or "") or known.get("version")
        except (OSError, ValueError) as e:  # offline: keep the last answer, ask again after the same while
            log("update check failed", error=repr(e))
        known["checked"] = time.time()
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            LATEST_FILE.write_text(json.dumps(known))
        except OSError:
            pass
    return known.get("version") or None


def newer_version(fetch: bool = False, force: bool = False) -> str | None:
    """The version on main when it is newer than the running one, else None."""
    latest = latest_version(fetch, force)
    if latest and VERSION and version_key(latest) > version_key(VERSION):
        return latest
    return None


def update_problem() -> str | None:
    """For the widget's banner: a newer visual-mode, as one short sentence (from the remembered answer)."""
    newer = newer_version()
    return f"visual-mode {newer} is out (you have {VERSION})" if newer else None


def refresh_latest() -> None:
    """Ask GitHub in the background, when the last answer is old enough (for the widget)."""
    if LATEST["busy"] or UPDATE_CHECK_HOURS <= 0:
        return
    LATEST["busy"] = True

    def work():
        try:
            latest_version(fetch=True)
        finally:
            LATEST["busy"] = False

    threading.Thread(target=work, daemon=True).start()


def update_note() -> str | None:
    """One line for the agent when a newer visual-mode is out (launch and watch print it)."""
    newer = newer_version(fetch=True)
    if not newer:
        return None
    return (f"visual-mode {newer} is available (this is {VERSION}): tell the user, and with their go-ahead run "
            "`visual-mode update`")


def self_command(*args: str) -> list[str]:
    """Run this script's file anew (after an update: the new code, with its own dependencies through uv)."""
    script = os.path.realpath(__file__)
    return [sys.executable, script, *args] if WINDOWS else [script, *args]


def git_out(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          timeout=120).stdout.strip()


def cmd_version() -> None:
    print(f"visual-mode {VERSION or '(no version)'} ({BUILD_DETAIL})")
    latest = latest_version(force=True)
    if not latest:
        print("Could not ask GitHub for the latest version (offline?)")
        return
    if newer_version():
        print(f"visual-mode {latest} is available. Update with: visual-mode update")
        sys.exit(1)
    print("This is the latest version." if version_key(latest) == version_key(VERSION or "0")
          else f"Newer than the version on main ({latest}).")


def cmd_update(force: bool = False) -> None:
    """Bring visual-mode up to date: pull the checkout it runs from, update the skills and plugins with the new
    code, and restart the widget when nothing is being recorded."""
    repo = Path(os.path.realpath(__file__)).parent
    latest = latest_version(force=True)
    if latest and not newer_version() and not force:
        print(f"visual-mode {VERSION} is the latest version.")
        if skill_problem():  # e.g. Claude Code's plugin still on an older version: update it from its marketplace
            for line in skill_install(None):
                print(line)
        return
    if not (repo / ".git").exists():
        sys.exit(f"visual-mode in {repo} is not a git checkout: update it with the installer:\n  {INSTALLER}")
    branch = git_out(repo, "rev-parse", "--abbrev-ref", "HEAD")
    changed = git_out(repo, "status", "--porcelain", "--untracked-files=no")
    if branch != "main" or changed:
        sys.exit(f"{repo} is a checkout with {'local changes' if changed else 'branch ' + branch}: "
                 "update it with git yourself")
    before = git_out(repo, "rev-parse", "--short", "HEAD")
    r = subprocess.run(["git", "-C", str(repo), "pull", "--ff-only", "--quiet"], capture_output=True, text=True,
                       timeout=300)
    if r.returncode:
        sys.exit(f"git pull in {repo} failed: {(r.stderr or r.stdout).strip()}\nOr update with the installer:\n"
                 f"  {INSTALLER}")
    after = git_out(repo, "rev-parse", "--short", "HEAD")
    try:
        new = str(json.loads((repo / "plugins" / "visual-mode" / ".claude-plugin" / "plugin.json").read_text())
                  .get("version") or "")
    except (OSError, ValueError):
        new = ""
    log("update", before=before, after=after, version=VERSION, new=new)
    print(f"visual-mode: {VERSION or before} -> {new or after}" if before != after
          else f"visual-mode: already up to date ({VERSION or before})")
    # the skills and plugins, with the new code: it knows the new skill and how to install it
    subprocess.run(self_command("skill", "install"), stdin=subprocess.DEVNULL)
    if running():
        try:
            st = api("GET", "/status", timeout=3)
        except Exception:  # noqa: BLE001
            st = {}
        if before == after:
            pass
        elif st.get("recording") or st.get("unsent_seconds") or st.get("sending") or st.get("processing"):
            print("The widget keeps running the old version while something is recorded or processed: restart it "
                  "later with `visual-mode quit` and `visual-mode launch`")
        else:
            print("Restarting the widget")
            try:
                api("POST", "/quit", timeout=5)
            except Exception:  # noqa: BLE001
                pass
            for _ in range(50):
                if not running():
                    break
                time.sleep(0.2)
            subprocess.run(self_command("launch"), stdin=subprocess.DEVNULL)
    if before != after:
        print("Agent: run `visual-mode skill show` now and follow the skill it prints (the one loaded in this "
              "session is the old one). User: in Claude Code, run /reload-plugins (or start a new session) so that "
              "the plugin and its monitor run the new version too")


def running() -> bool:
    try:
        api("GET", "/status", timeout=1)
        return True
    except Exception:
        return False


def cmd_launch() -> None:
    if running():
        print("visual-mode already running")
        note = update_note()
        if note:
            print(f"Note: {note}")
        return
    HOME.mkdir(parents=True, exist_ok=True)
    log = (HOME / "app.log").open("a")
    detach = ({"creationflags": 0x00000008 | 0x00000200} if WINDOWS  # detached, own process group
              else {"start_new_session": True})
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "app"], stdout=log, stderr=log,
                     stdin=subprocess.DEVNULL, **detach)
    for _ in range(100):
        if running():
            break
        time.sleep(0.2)
    else:
        sys.exit(f"visual-mode did not come up, see {HOME / 'app.log'}")
    for _ in range(25):  # the widget refreshes 30 times a second once it is up
        age = ui_tick_age()
        if age is not None and age < 2:
            print(f"visual-mode running (log: {HOME / 'app.log'}, actions: {LOG})")
            note = update_note()
            if note:
                print(f"Note: {note}")
            return
        time.sleep(0.2)
    sys.exit(f"visual-mode is up but its widget does not refresh, see {LOG} and {HOME / 'app.log'}")


def ui_tick_age() -> float | None:
    """Seconds since the widget last refreshed, None if unknown."""
    try:
        return api("GET", "/status", timeout=3).get("ui_tick_age")
    except Exception:  # noqa: BLE001
        return None


def watch_idle() -> bool:
    """True when no batch can come: no screen picked, not recording, nothing unsent, sending or processing."""
    try:
        st = api("GET", "/status", timeout=3)
    except Exception:  # noqa: BLE001
        return False
    return (not st.get("screen") and not st.get("recording") and not st.get("unsent_seconds")
            and not st.get("sending") and not st.get("processing"))


def cmd_watch(once: bool = False, follow: bool = False) -> None:
    """One stdout line per ready batch or error. Remembers what it already printed. once: end after the
    next batch or error line (for agents that can only wait for a command to finish). follow: never end on its
    own, not when the app stops and not when idle (for the Claude Code plugin's monitor, which runs once per
    session: the next /visual starts the app again, and the same watch goes on)."""
    cursor = HOME / "watch.cursor"
    HOME.mkdir(parents=True, exist_ok=True)
    READY.touch()
    seen = int(cursor.read_text() or 0) if cursor.exists() else len(READY.read_text().splitlines())
    alive, last_check, frozen, idle_since = running(), 0.0, False, None
    print(f"VISUAL-MODE watching (app {'running' if alive else 'NOT running'})", flush=True)
    if any(s["state"] in ("outdated", "old name") for s in skill_status()):
        print("VISUAL-MODE NOTE the installed skill is outdated: run `visual-mode skill install`, then read "
              "the skill again", flush=True)
    note = update_note()
    if note:
        print(f"VISUAL-MODE NOTE {note}", flush=True)
    while True:
        lines = READY.read_text().splitlines()
        printed = False
        for line in lines[seen:]:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("retranscribed") and not e.get("send"):
                continue  # transcribed again without --send: whoever asked reads it, not the watching agent
            if e.get("error"):
                printed = True
                print(f"VISUAL-MODE ERROR batch {e.get('batch', '-')}: {e['error']}", flush=True)
            elif e.get("timeline") and not e.get("clipboard"):  # a clipboard batch is pasted into a chat
                printed = True
                again = " (transcribed again)" if e.get("retranscribed") else ""
                print(f"VISUAL-MODE BATCH {e['batch']} ready{again} ({e['seconds']}s, {e['moments']} moments): "
                      f"{e['timeline']} :: \"{e['speech'][:160]}\"", flush=True)
        if len(lines) != seen:
            seen = len(lines)
            cursor.write_text(str(seen))
            if once and printed:  # skipped batches and clipboard batches are not for the agent
                return
        if time.time() - last_check > 5:
            # The Mac slept if this loop itself stood still: the widget did not refresh then either.
            slept = time.time() - last_check > 15 and last_check > 0
            last_check = time.time()
            ok = running()
            if alive and not ok:
                if not follow:
                    print("VISUAL-MODE app stopped running (watch exits)", flush=True)
                    return
                print("VISUAL-MODE app stopped running (the watch goes on: /visual starts it again)", flush=True)
            alive = ok
            # Nothing can arrive while no screen is picked and nothing is recorded, unsent or in the works: after a
            # while the watch ends instead of being re-armed for hours. Picking a screen is when to re-arm it.
            if ok and not follow and watch_idle():
                idle_since = idle_since or time.time()
                if time.time() - idle_since > WATCH_IDLE_EXIT:
                    print(f"VISUAL-MODE idle: no screen selected and nothing unsent for {WATCH_IDLE_EXIT // 60} min "
                          "(watch exits; re-arm when a screen is picked)", flush=True)
                    return
            else:
                idle_since = None
            age = ui_tick_age() if ok else None
            if slept:
                age = None
            if age is not None and age > 10 and not frozen:
                frozen = True  # the widget stopped refreshing: clicks may go unseen
                print(f"VISUAL-MODE ERROR widget not refreshing for {age:.0f}s (see {LOG})", flush=True)
            elif age is not None and age < 2:
                frozen = False
        time.sleep(0.5)


# -- a closer look at a batch, and a batch on the clipboard ----------------------------------------------------

def batch_dir(no: int | None = None) -> Path | None:
    """The folder of batch no, or of the latest processed batch."""
    if no is None:
        done = sorted(BATCHES.glob("*/batch.json"))
        return done[-1].parent if done else None
    return next(iter(sorted(BATCHES.glob(f"{int(no):04d}-*"))), None)


def batch_videos(d: Path) -> list[Path]:
    """The videos (with sound) batch folder d still keeps, in the order they were recorded (one per screen)."""
    try:
        video = json.loads((d / "video.json").read_text())
    except (OSError, ValueError):
        return []
    if not video.get("kept"):
        return []
    return [d / c["file"] for c in video.get("clips", []) if (d / c["file"]).exists()]


def play_batch_video(no: int | None = None) -> list[Path]:
    """Open the videos of batch no (default: the latest) in the Mac's player. They are kept as Matroska, which
    QuickTime does not open: each is copied into an .mp4 beside it once (in a moment: the picture and the sound are
    copied, not encoded again), deleted with the video. Returns what was opened; raises when there is none."""
    d = batch_dir(no)
    if not d:
        raise RuntimeError(f"there is no batch {no}" if no is not None else "there is no batch yet")
    videos = batch_videos(d)
    if not videos:
        raise RuntimeError(f"batch {d.name.split('-')[0].lstrip('0')} keeps no video (deleted after "
                           f"{video_hours():g} hours)")
    opened = []
    for v in videos:
        mp4 = v.with_suffix(".mp4")
        if not mp4.exists() or mp4.stat().st_mtime < v.stat().st_mtime:
            tmp = mp4.with_name(mp4.stem + ".part.mp4")
            tracks = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries",
                                     "stream=index", "-of", "csv=p=0", str(v)], capture_output=True, text=True)
            # with the call recorded, two sound tracks: one, mixed, so that the player plays both
            sound = (["-filter_complex", "[0:a:0][0:a:1]amix=inputs=2:normalize=0[a]", "-map", "0:v", "-map", "[a]",
                      "-c:v", "copy", "-c:a", "aac", "-b:a", "128k"]
                     if len(tracks.stdout.split()) > 1 else ["-map", "0", "-c", "copy"])
            r = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(v), *sound,
                                "-tag:v", "avc1", "-movflags", "+faststart", str(tmp)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                tmp.replace(mp4)
            else:  # another player (IINA, VLC) may still open the original
                tmp.unlink(missing_ok=True)
                log("batch video: mp4 failed", video=str(v), error=r.stderr[-300:])
                mp4 = v
        opened.append(mp4)
    log("batch video play", batch=d.name, files=" ".join(p.name for p in opened))
    open_files(opened)
    return opened


def open_files(paths: list[Path]) -> None:
    """Open files in their usual app (a video: the Mac's player)."""
    if WINDOWS:
        for p in paths:
            os.startfile(str(p))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open", *map(str, paths)])


OUTCOMES = ("working", "done", "question", "failed")


def make_outcome(state: str, text: str = "", pr: str = "") -> dict:
    """What the agent made of a batch (`visual-mode outcome`): {"state", "text", "pr", "at"}. A pull request's
    link in the text counts as --pr. Raises ValueError for an unknown state or a PR that is not a web link."""
    if state not in OUTCOMES:
        raise ValueError(f"the outcome is one of: {', '.join(OUTCOMES)}")
    text = " ".join(text.split())
    if not pr:
        m = re.search(r"https?://\S+/pull/\d+", text)
        if m:
            pr = m.group(0)
            text = " ".join(text.replace(pr, "").split()).strip(" ·:-—()")
    if pr and not re.fullmatch(r"https?://[^\s\"'<>]+", pr):
        raise ValueError("--pr takes the pull request's link (https://…)")
    return {"state": state, "text": text[:300], "pr": pr, "at": now()}


def pr_label(url: str) -> str:
    m = re.search(r"/pull/(\d+)", url or "")
    return f"PR #{m.group(1)}" if m else "PR"


def outcome_label(o: dict) -> str:
    """The outcome in a few words, for the widget's log row and message: "PR #123 · Header aligned"."""
    head = {"working": "implementing…", "done": "done", "question": "question in the terminal",
            "failed": "not done"}[o["state"]]
    if o.get("pr"):
        head = pr_label(o["pr"]) if o["state"] == "done" else f"{head} · {pr_label(o['pr'])}"
    return f"{head} · {o['text']}" if o.get("text") else head


def read_outcome(d: Path | None) -> dict | None:
    try:
        o = json.loads((d / "outcome.json").read_text()) if d else None
    except (OSError, ValueError):
        return None
    return o if isinstance(o, dict) and o.get("state") in OUTCOMES else None


def batch_summary(no: int, state: str = "") -> dict:
    """What the widget's batch window shows: {"head": [lines], "speech": [(m:ss, text)], "note": str,
    "dir": Path | None, "timeline": bool, "again": bool (can be transcribed again), "outcome": what the agent
    made of it (make_outcome) or None}."""
    d = batch_dir(no)
    out = {"head": [], "speech": [], "items": [], "note": "", "model": "", "dir": d, "timeline": False,
           "again": False, "outcome": read_outcome(d)}
    bj = d / "batch.json" if d else None
    if not bj or not bj.exists():
        out["note"] = ("Processing…" if state.startswith(("processing", "transcribing")) else
                       "Skipped: nothing was said" if state.startswith("skipped") else
                       "Failed: see the log (visual-mode retry <n> processes it again)" if state else
                       "This batch is gone (deleted)")
        return out
    b = json.loads(bj.read_text())
    t0 = b["t0"]
    out["head"] = [line.removeprefix("- ") for line in b.get("info", []) if not line.startswith("- Transcribed with")]
    said = next((line.removeprefix("- Transcribed with ") for line in b.get("info", [])
                 if line.startswith("- Transcribed with")), "")
    model = b.get("transcribed_with") or said.split(", again at")[0]
    for file, name, *_ in WHISPER_MODELS:  # older batches name the model's file
        model = model.replace(f"whisper on this Mac ({file})", f"Whisper {name}, on this Mac")
    model = re.sub(r"\s+", " ", model.replace("whisper on this Mac (", "Whisper, on this Mac ("))
    model = model if len(model) < 200 else model[:197] + "…)"
    out["model"] = ("Transcribed with " + model if model
                    else "Transcribed with: not recorded (a batch from before visual-mode 1.2)" if b.get("speech")
                    else "")
    if said and " again at " in said:  # transcribed again: when, and where the first timeline is
        out["head"].append("Transcribed again at" + said.split(" again at", 1)[1].rstrip(")") + ")")
    out["head"].append(f"{len(b.get('moments', []))} moments · {d.name}")
    sentences: list[list] = []  # whisper cuts its lines at 90 characters: shown as whole sentences again
    of_segment = {}  # speech line -> its sentence
    calls, speaker = set(b.get("calls", [])), None  # the lines others in a call said: marked "Call:"
    for k, (a, _, text) in enumerate(b.get("speech", [])):
        if (sentences and (k in calls) == speaker
                and not re.search(r"[.!?…]['\")]?$", sentences[-1][1].strip())):
            sentences[-1][1] += " " + text.strip()
        else:
            sentences.append([a, ("Call: " if k in calls else "") + text.strip()])
        speaker = k in calls
        of_segment[k] = len(sentences) - 1
    out["speech"] = [(fmt_dur(a - t0), text) for a, text in sentences]
    # what the window shows with its screenshots: each sentence with the moments said during it, and the moments
    # without speech (a click, what the screen did, the end) at their place in time
    items = [{"t": a, "at": fmt_dur(a - t0), "text": text, "shots": []} for a, text in sentences]
    names = {"point": "pointing", "click": "click", "change": "the screen changed", "flash": "shown briefly",
             "end": "at the end"}
    for m in b.get("moments", []):
        img = m.get("img") or {}
        label = names.get(m.get("kind"), m.get("kind") or "")
        shots = [{"img": img.get("zoom") or img.get("full"), "full": img.get("full"),
                  "label": f'{label} · "{m["cue"]}"' if m.get("cue") else label}]
        after = (m.get("after") or {}).get("img") or {}
        if after.get("full"):
            shots.append({"img": after.get("zoom") or after.get("full"), "full": after["full"],
                          "label": "after the click"})
        shots = [x for x in shots if x["img"]]
        if not shots:
            continue
        if m.get("speech") is not None and m["speech"] in of_segment:
            items[of_segment[m["speech"]]]["shots"] += shots
        else:
            items.append({"t": m["t"], "at": fmt_dur(m["t"] - t0), "text": "", "shots": shots})
    out["items"] = sorted(items, key=lambda x: x["t"])
    out["timeline"] = (d / "timeline.md").exists()
    try:
        video = json.loads((d / "video.json").read_text())
        out["again"] = bool(video.get("kept")) and any(
            (d / c["file"]).exists() for c in video.get("clips", []))
    except (OSError, ValueError):
        pass
    if state.startswith("transcribing"):
        out["note"] = "Transcribing again…"
    return out


def fmt_tenths(sec: float) -> str:
    sec = max(0.0, sec)
    return f"{int(sec // 60)}:{sec % 60:04.1f}"


def parse_time(text: str) -> float | None:
    """0:12, 1:02.5 or 12 (seconds since the start of the batch)."""
    m = re.fullmatch(r"(?:(\d+):)?(\d+(?:\.\d+)?)", text.strip())
    return int(m.group(1) or 0) * 60 + float(m.group(2)) if m else None


def find_said(speech: list, phrase: str) -> list:
    """The sentences that contain phrase (best matches first when none contains it word for word)."""
    words = lambda t: re.findall(r"\w+", t.lower())  # noqa: E731
    want = words(phrase)
    if not want:
        return []
    exact = [s for s in speech if " ".join(want) in " ".join(words(s[2]))]
    if exact:
        return exact
    scored = sorted(((sum(w in words(s[2]) for w in want) / len(want), s) for s in speech), key=lambda x: -x[0])
    return [s for score, s in scored if score >= 0.5]


def cmd_frames(argv: list[str]) -> None:
    """Frames in between, from the video a batch keeps: what the batch's moments do not show (a hover, an animation,
    what happened between two frames)."""
    usage = ("usage: visual-mode frames <batch> --at <0:12 | \"words that were said\"> | --from 0:10 --to 0:14 "
             "[--count 8] [--full]")
    args = argv[2:]
    if not args or not args[0].isdigit():
        sys.exit(usage)
    no, opts, i = int(args[0]), {}, 1
    while i < len(args):
        if args[i] == "--full":
            opts["full"] = True
            i += 1
        elif args[i] in ("--at", "--from", "--to", "--count") and i + 1 < len(args):
            opts[args[i][2:]] = args[i + 1]
            i += 2
        else:
            sys.exit(usage)
    expire_videos()
    d = batch_dir(no)
    if not d:
        sys.exit(f"there is no batch {no}")
    vj = d / "video.json"
    if not vj.exists():
        sys.exit(f"batch {no} kept no video (VISUAL_MODE_VIDEO_HOURS=0, or recorded before visual-mode kept videos)")
    v = json.loads(vj.read_text())
    if not v.get("kept"):
        sys.exit(f"the video of batch {no} was deleted when its time was up (VISUAL_MODE_VIDEO_HOURS, "
                 f"{video_hours():g} h); its frames and timeline.md are still there")
    job = json.loads((d / "job.json").read_text())
    b = json.loads((d / "batch.json").read_text()) if (d / "batch.json").exists() else {}
    t0, t1, samples, speech = job["t0"], job["t1"], job.get("samples") or [], b.get("speech") or []
    clips = []
    for c in v["clips"]:
        clips.append(Clip(d / c["file"], c["screen"], "none", c["actual_start"], c["duration"], c["clip_from"],
                          c["clip_to"], c.get("capture")))
        clips[-1].lag = c.get("lag", 0.0)
    note = ""
    if "from" in opts or "to" in opts:
        a, z = parse_time(opts.get("from", "0")), parse_time(opts.get("to", fmt_dur(t1 - t0)))
        if a is None or z is None or z < a:
            sys.exit(usage)
        a, z = t0 + a, t0 + z
    elif "at" in opts and parse_time(opts["at"]) is not None:
        at = t0 + parse_time(opts["at"])
        a, z = at - 2, at + 2
    elif "at" in opts:
        hits = find_said(speech, opts["at"])
        if not hits:
            sys.exit(f"nothing like {opts['at']!r} was said in batch {no}; give a time instead (--at 0:12)")
        ts, te, text = hits[0]
        a, z = ts - 0.5, te + 0.5
        note = f" (while saying \"{text}\")"
        if len(hits) > 1:
            note += "; said again at " + ", ".join(fmt_dur(h[0] - t0) for h in hits[1:4])
    else:
        sys.exit(usage)
    a, z = max(a, t0), min(z, t1)
    if z <= a:
        sys.exit(f"batch {no} runs from 0:00 to {fmt_dur(t1 - t0)}")
    count = min(max(int(opts.get("count", 8)), 1), 24)
    times = [a + (z - a) * k / (count - 1) for k in range(count)] if count > 1 else [(a + z) / 2]
    out = d / "closer"
    out.mkdir(exist_ok=True)
    stamp = f"{fmt_tenths(a - t0)}-{fmt_tenths(z - t0)}".replace(":", "m")
    print(f"batch {no}, {fmt_tenths(a - t0)} to {fmt_tenths(z - t0)}, {count} frames{note}")
    tiles = []
    for k, t in enumerate(times, 1):
        c = cursor_at(samples, t)
        img = render_frame(seg_for(clips, t), t, c and c[1], c and c[2], out / f"{stamp}-{k:02d}")
        where = (f"cursor at ({img['pt'][0]}, {img['pt'][1]}) pt" if img["on_screen"]
                 else "cursor on another screen" if img["pt"] else "cursor not recorded")
        print(f"- {fmt_tenths(t - t0)} · {where}")
        if img.get("zoom"):
            print(f"    zoom: {img['zoom']}")
        print(f"    full: {img['full']}")
        tiles.append((img["full"] if opts.get("full") or not img.get("zoom") else img["zoom"], fmt_tenths(t - t0)))
    sheet = make_sheet(tiles, out / f"{stamp}-sheet.jpg", cols=2 if len(tiles) > 1 else 1)
    print(f"sheet: {sheet} (all {count} in one image, in time order, labelled with their time; "
          f"{'full frames' if opts.get('full') else 'crops around the cursor'})")


PASTE_TILES = 12  # frames in the image that `visual-mode copy` puts on the clipboard (4 rows of 3 stay legible)


def copy_batch(no: int | None = None) -> str:
    """Put a batch on the clipboard, for pasting into a chat (claude.ai, ChatGPT, Cursor, …): one image, a contact
    sheet of its frames numbered #1, #2, …, and the timeline as text that refers to those numbers. One pasteboard
    item with both, because browsers take only the first image of several items and drop the text next to files."""
    if WINDOWS:
        raise RuntimeError("copying to the clipboard works on macOS only for now")
    d = batch_dir(no)
    if not d or not (d / "batch.json").exists():
        raise RuntimeError(f"batch {no} cannot be copied (processed before visual-mode could copy batches)"
                           if d else "no batch to copy yet" if no is None else f"there is no batch {no}")
    b = json.loads((d / "batch.json").read_text())
    # the frames: when not all fit, what was said comes first, then screen changes and the results of clicks
    cands = []
    for m in b["moments"]:
        spoken = m["speech"] is not None
        prio = 0 if spoken else 1 if m["kind"] in ("change", "flash") else 2 if m["kind"] == "end" else 3
        cands.append((prio, m["t"], m["img"]))
        if m.get("after"):
            cands.append((1 if spoken else 3, m["after"]["t"], m["after"]["img"]))
    chosen, seen = [], set()
    for prio, t, img in sorted(cands, key=lambda c: (c[0], c[1])):
        if img["full"] not in seen and len(chosen) < PASTE_TILES:
            seen.add(img["full"])
            chosen.append((t, img))
    chosen.sort(key=lambda c: c[0])
    number = {img["full"]: k for k, (_, img) in enumerate(chosen, 1)}
    tiles = [(img.get("zoom") or img["full"], f"#{k}  {fmt_dur(t - b['t0'])}") for k, (t, img) in enumerate(chosen, 1)]
    left_out = len({c[2]["full"] for c in cands}) - len(chosen)

    def refs(img):
        return [f"see #{number[img['full']]} in the image"] if img["full"] in number else ["(not in the image)"]

    text = ("Feedback on my screen, recorded with visual-mode: what I said, and where I pointed with the mouse while "
            "saying it. Apply it to the app shown, and ask me if something is unclear.\n\n"
            + timeline_md(b, refs=refs, paste=True))
    if left_out:
        text = text.replace("## Timeline", f"## Timeline\n\n({left_out} further frames are not in the image.)", 1)
    sheet = make_sheet(tiles, d / "paste-sheet.png", cols=min(3, len(tiles))) if tiles else None
    set_clipboard(text, sheet)
    (d / "paste.md").write_text(text)
    if not tiles:
        return "the timeline as text"
    return f"{len(tiles)} frame{'' if len(tiles) == 1 else 's'} in one image, and the timeline as text"


def set_clipboard(text: str, image: Path | None) -> None:
    from AppKit import NSPasteboard, NSPasteboardItem
    from Foundation import NSData

    item = NSPasteboardItem.alloc().init()
    if image:
        data = image.read_bytes()
        item.setData_forType_(NSData.dataWithBytes_length_(data, len(data)), "public.png")
    item.setString_forType_(text, "public.utf8-plain-text")
    pb = NSPasteboard.generalPasteboard()
    pb.clearContents()
    if not pb.writeObjects_([item]):
        raise RuntimeError("the clipboard did not take the batch")


def wait_for_batch(no: int, since: int, timeout: float = 900) -> dict | None:
    """The event of batch no (ready, skipped or failed) in ready.jsonl after line since, or None on timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        lines = READY.read_text().splitlines() if READY.exists() else []
        for line in lines[since:]:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("batch") == no and (e.get("timeline") or e.get("error") or e.get("skipped")):
                return e
        time.sleep(0.3)
    return None


def cmd_copy(no: int | None) -> None:
    try:
        what = copy_batch(no)
    except RuntimeError as e:
        sys.exit(str(e))
    d = batch_dir(no)
    print(f"Batch {int(d.name.split('-')[0])} is on the clipboard ({what}): paste it into your chat with ⌘V. "
          f"The same text is in {d / 'paste.md'}")


def cmd_send_clipboard() -> None:
    since = len(READY.read_text().splitlines()) if READY.exists() else 0
    r = api("POST", "/send?clipboard=1")
    if not r.get("ok"):
        sys.exit(f"nothing sent: {r.get('error')}")
    no = r["batch"]
    print(f"Batch {no}: processing…", flush=True)
    e = wait_for_batch(no, since)
    if e is None:
        sys.exit(f"batch {no} is not ready after 15 min; copy it later with: visual-mode copy {no}")
    if e.get("error"):
        sys.exit(f"batch {no} failed: {e['error']}")
    if e.get("skipped"):
        sys.exit(f"batch {no} was skipped: {e['skipped']}")
    cmd_copy(no)


def main(argv: list[str]) -> None:
    cmd = argv[1] if len(argv) > 1 else "help"
    try:
        if cmd == "app":
            return run_app()
        if cmd == "process-batch":  # internal: the widget makes each batch in a process of its own
            return cmd_process_batch(argv[2])
        if cmd in ("launch", "watch"):  # run by Claude from the repository it works in
            remember_workdir()
        if cmd == "launch":
            return cmd_launch()
        if cmd == "watch":
            return cmd_watch(once="--once" in argv, follow="--follow" in argv)
        if cmd == "skill":
            return cmd_skill(argv)
        if cmd in ("version", "--version", "-V"):
            return cmd_version()
        if cmd == "update":
            return cmd_update(force="--force" in argv)
        if cmd == "frames":
            return cmd_frames(argv)
        if cmd == "copy":
            if len(argv) > 2 and not argv[2].isdigit():
                sys.exit("usage: visual-mode copy [batch number]   (the latest batch without a number)")
            return cmd_copy(int(argv[2]) if len(argv) > 2 else None)
        if cmd == "send" and "--clipboard" in argv:
            return cmd_send_clipboard()
        cmd = {"pause": "stop", "resume": "start"}.get(cmd, cmd)
        if cmd in ("start", "stop", "toggle", "send", "discard"):
            r = api("POST", f"/{cmd}")
        elif cmd in ("languages", "language", "lang"):
            if len(argv) > 2:
                value = argv[2].strip().lower()
                if value not in ("auto", "any") and not re.fullmatch(r"[a-z]{2,3}(,[a-z]{2,3})*", value.replace(" ", "")):
                    sys.exit("usage: visual-mode languages <codes, e.g. en,de | auto>")
                set_config("languages", value.replace(" ", ""))
            print(",".join(languages()) or "auto (any language)")
            return
        elif cmd == "deliver":
            if len(argv) > 2:
                mode = argv[2]
                if mode == "branch" and len(argv) > 3 and argv[3].strip():
                    set_config("deliver", f"branch:{argv[3].strip()}")
                elif mode in ("pr", "main", "none"):
                    set_config("deliver", mode)
                else:
                    sys.exit("usage: visual-mode deliver pr | main | branch <branch or #PR> | none")
            print(deliver_label(deliver_mode()))
            return
        elif cmd == "note":
            arg = argv[2] if len(argv) > 2 else ""
            if arg in ("on", "off", "toggle"):
                set_config("overlay_note", (not overlay_note_shown()) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: visual-mode note [on | off | toggle]")
            print("note shown" if overlay_note_shown() else "note hidden (the frame stays)")
            return
        elif cmd == "compact":
            arg = argv[2] if len(argv) > 2 else ""
            now_compact = bool(config_value("compact", False))
            if arg in ("on", "off", "toggle"):
                set_config("compact", (not now_compact) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: visual-mode compact [on | off | toggle]")
            print("widget compact" if config_value("compact", False) else "widget whole")
            return
        elif cmd == "shortcut":
            if len(argv) > 2:
                if argv[2] not in SHORTCUT_ACTIONS or len(argv) < 4:
                    sys.exit("usage: visual-mode shortcut [record | send | copy <keys, e.g. ctrl+alt+r | off>]")
                try:
                    parsed = parse_shortcut("+".join(argv[3:]))
                except ValueError as e:
                    sys.exit(str(e))
                set_config(f"shortcut_{argv[2]}", parsed[2] if parsed else "")
            for a in SHORTCUT_ACTIONS:
                label = {"record": "record / pause", "send": "send", "copy": "send to clipboard"}[a]
                print(f"{label:18} {shortcut_setting(a) or 'no shortcut'}")
            return
        elif cmd == "audio":
            arg = " ".join(argv[2:]).strip()
            names = audio_devices()
            pick = None
            if arg in ("default", "system"):
                pick = ""
            elif arg == "none":
                pick = "none"
            elif arg:
                hits = [n for n in names if n.lower() == arg.lower()] or [n for n in names if arg.lower() in n.lower()]
                if len(hits) != 1:
                    sys.exit(f"{'no' if not hits else 'more than one'} audio input matches {arg!r}; there are: "
                             + (", ".join(names) or "none"))
                pick = hits[0]
            if pick is not None:
                try:  # the widget switches a running recording at once
                    api("POST", "/mic?" + urllib.parse.urlencode({"name": pick}), timeout=15)
                except Exception:  # noqa: BLE001 - not running: the next recording uses it
                    set_config("audio", pick)
            using = default_audio_device()
            print(f"audio input: {using}" + ("" if config_value("audio") else " (system default)"))
            for n in names:
                print(("* " if n == using else "  ") + n)
            problem = mic_problem(names)
            if problem:
                print(f"\n{problem}. Pick another: visual-mode audio <name> (part of a name is enough), "
                      "visual-mode audio default, or visual-mode audio none")
            return
        elif cmd == "voice":
            arg = argv[2] if len(argv) > 2 else ""
            if arg not in ("", "on", "off"):
                sys.exit("usage: visual-mode voice [on | off]")
            if arg:
                try:  # the widget switches a running recording at once
                    api("POST", f"/voice?on={int(arg == 'on')}", timeout=20)
                except Exception:  # noqa: BLE001 - not running: the next recording uses it
                    set_config("voice_processing", arg == "on")
            on = voice_processing()
            print(f"voice processing: {'on' if on else 'off'}" + (
                " (the microphone is recorded as calls do it: automatic gain, noise suppression, echo cancellation)"
                if on else ""))
            using = default_audio_device()
            if on and using not in ("none", system_audio_device()):
                print(f"\n{using} is not the system's input: it is recorded as it is. Voice processing needs the "
                      "system's input (System Settings → Sound → Input, or visual-mode audio default)")
            return
        elif cmd == "call":
            arg = argv[2] if len(argv) > 2 else ""
            if arg not in ("", "on", "off"):
                sys.exit("usage: visual-mode call [on | off]")
            if arg:
                try:  # the widget switches a running recording at once
                    api("POST", f"/call?on={int(arg == 'on')}", timeout=20)
                except Exception:  # noqa: BLE001 - not running: the next recording uses it
                    set_config("call_audio", arg == "on")
            on = call_recording()
            print(f"recording the call: {'on' if on else 'off'}" + (
                " (the sound the Mac plays, such as the other people in a call, is recorded and transcribed as CALL "
                "lines; tell them they are recorded)" if on else ""))
            return
        elif cmd == "ring":
            arg = argv[2] if len(argv) > 2 else ""
            if arg in ("on", "off", "toggle"):
                set_config("cursor_ring", (not cursor_ring_shown()) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: visual-mode ring [on | off | toggle]")
            print("cursor ring on" if cursor_ring_shown() else "cursor ring off")
            return
        elif cmd == "workdir":
            if len(argv) > 2:
                path = os.path.abspath(os.path.expanduser(argv[2]))
                if not os.path.isdir(path):
                    sys.exit(f"not a directory: {path}")
                set_config("workdir", path)
            print(config_value("workdir") or "not set (visual-mode launch / watch remember the git repository they run in)")
            return
        elif cmd == "retry":
            if len(argv) < 3 or not argv[2].isdigit():
                sys.exit("usage: visual-mode retry <batch number>")
            r = api("POST", f"/retry?batch={int(argv[2])}")
        elif cmd == "retranscribe":
            rest = [a for a in argv[2:] if a != "--send"]
            if not rest or not rest[0].isdigit() or len(rest) > 2 or (len(rest) == 2 and rest[1] not in SPEECH_SERVICES):
                sys.exit("usage: visual-mode retranscribe <batch number> [mac | whisper | openai] [--send]")
            return cmd_retranscribe(int(rest[0]), rest[1] if len(rest) == 2 else "", "--send" in argv)
        elif cmd == "auto":
            arg = argv[2] if len(argv) > 2 else "off"
            r = api("POST", f"/auto?seconds={0 if arg == 'off' else int(arg)}")
        elif cmd == "say":
            r = api("POST", "/say", " ".join(argv[2:]))
        elif cmd == "outcome":
            rest, pr = argv[2:], ""
            if "--pr" in rest:
                i = rest.index("--pr")
                pr = rest[i + 1] if i + 1 < len(rest) else ""
                rest = rest[:i] + rest[i + 2:]
            if len(rest) < 2 or not rest[0].isdigit() or rest[1] not in OUTCOMES:
                sys.exit("usage: visual-mode outcome <batch number> working|done|question|failed "
                         "[--pr <link>] [what changed]")
            r = api("POST", f"/outcome?batch={int(rest[0])}&state={rest[1]}&pr={urllib.parse.quote(pr, safe='')}",
                    " ".join(rest[2:]))
            if not r.get("ok"):
                sys.exit(f"visual-mode outcome: {r.get('error')}")
        elif cmd == "screens":
            r = api("GET", "/screens")
            print(f"{'*' if not any(x['selected'] for x in r['screens']) else ' '} 0: none (recording off)")
            for x in r["screens"]:
                print(f"{'*' if x['selected'] else ' '} {x['n']}: {x['label']} ({x.get('size', '')})")
            return
        elif cmd == "screen":
            which = " ".join(argv[2:])
            r = api("POST", "/screen?which=" + urllib.parse.quote(which))
        elif cmd == "video":
            arg = argv[2] if len(argv) > 2 else ""
            if arg and not arg.isdigit():
                sys.exit("usage: visual-mode video [batch number]   (the latest batch without a number)")
            try:
                for p in play_batch_video(int(arg) if arg else None):
                    print(p)
            except RuntimeError as e:
                sys.exit(str(e))
            return
        elif cmd == "show":
            arg = argv[2] if len(argv) > 2 else ""
            if arg and not arg.isdigit():
                sys.exit("usage: visual-mode show [batch number]   (the latest batch without a number)")
            r = api("POST", f"/show?batch={arg}")
        elif cmd == "options":
            r = api("POST", "/options")
        elif cmd == "model":
            arg = argv[2] if len(argv) > 2 else ""
            files = {m[0]: m for m in WHISPER_MODELS}
            hit = next((f for f in list(files) + installed_models() if arg and arg.lower() in f.lower()), None)
            if arg and not hit:
                sys.exit("usage: visual-mode model [<part of a model name>]; models: "
                         + ", ".join(f.removeprefix("ggml-").removesuffix(".bin") for f in files))
            if hit and hit not in installed_models():
                sys.exit(f"{hit} is not downloaded yet: pick it in the options window (visual-mode options), "
                         f"which downloads it ({files[hit][2]})")
            if hit:
                set_config("whisper_model", hit)
                set_config("speech_service", "whisper")
            using = Path(whisper_model()).name
            for f in dict.fromkeys(list(files) + installed_models()):
                m = files.get(f)
                print(("* " if f == using else "  ") + f + (f"  {m[1]}, {m[3]}" if m else "")
                      + ("" if f in installed_models() else f"  (not downloaded, {m[2]})"))
            return
        elif cmd == "speech":
            arg = argv[2] if len(argv) > 2 else ""
            if arg and arg not in SPEECH_SERVICES:
                sys.exit("usage: visual-mode speech [mac | whisper | openai]")
            if arg == "mac" and not apple_speech_available():
                sys.exit("the Mac's speech recognition needs macOS 26 or later")
            if arg:
                set_config("speech_service", arg)
            if arg == "openai" and not openai_key():
                print("no OpenAI API key yet: visual-mode openai-key (or in the options window)")
            print({"mac": "mac: the Mac's own speech recognition, on this Mac",
                   "whisper": f"whisper: on this Mac ({Path(whisper_model()).name})",
                   "openai": f"openai: {OPENAI_MODEL} in the cloud (sound is sent to OpenAI)"}[speech_service()])
            return
        elif cmd == "openai-key" and len(argv) > 2 and argv[2] == "test":
            ok, text = openai_test()
            print(("ok: " if ok else "failed: ") + text)
            if not ok:
                sys.exit(1)
            return
        elif cmd == "openai-key":
            arg = argv[2] if len(argv) > 2 else None
            if arg is None:
                if not sys.stdin.isatty():
                    arg = sys.stdin.read()
                else:
                    import getpass
                    print("OpenAI API key " + ("(one is saved; " if openai_key() else "(")
                          + "enter replaces it, empty leaves it):")
                    arg = getpass.getpass("") or None
            if arg is not None:
                set_openai_key("" if arg.strip() in ("off", "none") else arg)
            print("OpenAI API key: " + ("saved" if openai_key() else "none"))
            return
        elif cmd == "words":
            if len(argv) > 2:
                value = " ".join(argv[2:]).strip()
                set_config("words", "" if value in ("off", "none") else value)
            print(transcription_words() or "no words to expect (visual-mode words \"Entropy Data, ODCS\")")
            return
        elif cmd == "status":
            r = api("GET", "/status")
        elif cmd == "quit":
            r = api("POST", "/quit")
        else:
            print(__doc__)
            return
    except urllib.error.URLError:
        sys.exit("visual-mode is not running (start it with: visual-mode launch)")
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv)
