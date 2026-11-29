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
"""makethisbigger: record screen + voice + mouse cursor, cut it into batches, hand them to your coding agent.
https://makethisbigger.com

A floating widget (Rec / Send / Auto) sits on the screen being recorded. Every batch becomes a
folder with timeline.md: what you said (whisper), where the cursor pointed while you said it
(full frame with a red ring + zoomed crop), clicks, and the end state.

Commands:
  makethisbigger app              run widget + recorder in the foreground
  makethisbigger launch           start the app in the background (no-op if running)
  makethisbigger start|stop|toggle  recording on/off (stop = pause; unsent content is kept)
  makethisbigger pause|resume     aliases for stop|start
  makethisbigger discard          throw away everything recorded but not sent
  makethisbigger screens          list displays (* = selected)
  makethisbigger screen <n|name>  record that display (switches immediately when recording)
  makethisbigger screen none      no screen: recording disabled (pauses a running recording)
  makethisbigger send             cut the current batch and send it
  makethisbigger retry <n>        process a failed batch again from the raw video it kept
  makethisbigger deliver [pr | main | branch <name or #PR> | none]   where Claude puts each batch's changes: a
                              new pull request per batch from main (default), commits on main, one branch/PR,
                              or none: the batch says nothing about branches, commits or pull requests
  makethisbigger workdir [path]   show or set the repository whose pull requests and branches the Deliver picker
                              suggests (launch and watch remember the git repository they run in)
  makethisbigger note [on|off|toggle]  show or hide the note on the recorded screen (the frame stays)
  makethisbigger compact [on|off|toggle]  make the widget small: only the timer and the three buttons
  makethisbigger shortcut [record|send <keys|off>]  system-wide shortcuts for record/pause and send, e.g.
                              makethisbigger shortcut record ctrl+alt+r (applies within a few seconds)
  makethisbigger ring [on|off|toggle]  show a red ring around the mouse cursor on screen, like the one in the
                              frames, so that people watching your screen see where you point
  makethisbigger audio [<name> | default | none]   show or pick the microphone (part of a name is enough);
                              default = the system's input, none = record without sound
  makethisbigger languages [x,y|auto]  show or set the spoken languages (default en,de); others are re-read
                              in the last allowed one (whisper invents foreign text on silence)
  makethisbigger auto <sec|off>   send automatically every <sec> seconds
  makethisbigger say <text>       show a message from the agent in the widget
  makethisbigger status           JSON status
  makethisbigger watch [--once]   print one line per ready batch, for the agent to follow; --once ends after
                              the next batch or error (for agents that cannot follow a running command)
  makethisbigger skill            is the agent skill installed, and is it this version? (exit status 0 = yes)
  makethisbigger skill install [claude | agents | <skills folder>]   install or update it: for Claude Code
                              (~/.claude/skills), for Codex, Gemini CLI, opencode and others (~/.agents/skills);
                              without a target, wherever it is installed and for every agent found
  makethisbigger skill show       print the skill (for an agent without skill support: read and follow it)
  makethisbigger quit             stop the app (unsent content is sent as a recovered batch on next start)

No batch is lost: one recorder runs per recording session and writes 2-second chunks; Send only cuts
by time. Chunks stay in ~/.makethisbigger/raw until their batch is processed; a failed batch keeps its
raw video for `retry`; content left by a crash or quit becomes a recovered batch on the next start.
A watchdog restarts a recorder that dies or stalls and the gap is noted in the batch.
Every action is logged to ~/.makethisbigger/makethisbigger.log.
"""
from __future__ import annotations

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

HOME = Path(os.environ.get("MAKETHISBIGGER_HOME", Path.home() / ".makethisbigger"))
# The tool was called screenfeed until November 2026: take over its data folder once. The link left behind
# keeps the image paths in earlier batches valid.
OLD_HOME = Path.home() / ".screenfeed"
if "MAKETHISBIGGER_HOME" not in os.environ and not HOME.exists() and OLD_HOME.is_dir() and not OLD_HOME.is_symlink():
    try:
        OLD_HOME.rename(HOME)
        OLD_HOME.symlink_to(HOME)
    except OSError:
        pass
PORT = int(os.environ.get("MAKETHISBIGGER_PORT", "47811"))
TOOL_LABEL = "/visual"  # the name the widget shows: what one types in a coding agent to start the tool
MODEL = os.environ.get(
    "MAKETHISBIGGER_WHISPER_MODEL",
    str(Path.home() / ".local/share/whisper-models/ggml-large-v3-turbo.bin"),
)
LANG = os.environ.get("MAKETHISBIGGER_LANG", "auto")  # one fixed language; overrides the default list below
DEFAULT_LANGUAGES = os.environ.get("MAKETHISBIGGER_LANGUAGES", "en,de")
AUDIO = os.environ.get("MAKETHISBIGGER_AUDIO", "")  # device name, "none", or "" = system default input
FPS = int(os.environ.get("MAKETHISBIGGER_FPS", "5"))
KEEP_VIDEO = os.environ.get("MAKETHISBIGGER_KEEP_VIDEO") == "1"
MAX_MOMENTS = int(os.environ.get("MAKETHISBIGGER_MAX_MOMENTS", "24"))
# The watch ends after this many seconds with no screen picked and nothing unsent (see cmd_watch).
WATCH_IDLE_EXIT = int(os.environ.get("MAKETHISBIGGER_WATCH_IDLE_EXIT", "600"))
WINDOWS = sys.platform == "win32"  # experimental: see run_app_tk and WindowsPlatform
FFMPEG = shutil.which("ffmpeg") or ("ffmpeg" if WINDOWS else "/opt/homebrew/bin/ffmpeg")


def build_info() -> str:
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
    fallback = "https://github.com/simonharrer/makethisbigger"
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
# Screen capture: "sck" (ScreenCaptureKit through the mtbcapture helper, which leaves makethisbigger's own widget,
# frame and badges out of the picture) or "avfoundation" (ffmpeg alone; records whatever is on screen).
CAPTURE = "gdigrab" if WINDOWS else os.environ.get("MAKETHISBIGGER_CAPTURE", "sck")
SCK_SOURCE = Path(os.path.realpath(__file__)).parent / "mtbcapture.swift"
SCK_BINARY = HOME / "bin" / "mtbcapture"
SCK = {"ready": False, "failed": None}  # failed: why the helper cannot be used (then: avfoundation)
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
# Debug log: one line per action in ~/.makethisbigger/makethisbigger.log (rotated to .log.1 at 5 MB)
# --------------------------------------------------------------------------------------------

LOG = HOME / "makethisbigger.log"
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
    """The microphone a recording uses: the one picked in the widget or with `makethisbigger audio` (if it is
    connected), else MAKETHISBIGGER_AUDIO, else the system's default input. Read at every recording start,
    so a change needs no restart."""
    picked = str(config_value("audio") or "")
    if picked == "none" or (picked and picked in audio_devices()):
        return picked
    if AUDIO:
        return AUDIO
    return system_audio_device()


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


def ensure_sck() -> None:
    """Build the mtbcapture helper when it is missing or older than its source (about 25 s, once)."""
    if CAPTURE != "sck" or WINDOWS:
        return
    try:
        if not SCK_SOURCE.exists():
            raise RuntimeError(f"{SCK_SOURCE} missing")
        if not SCK_BINARY.exists() or SCK_BINARY.stat().st_mtime < SCK_SOURCE.stat().st_mtime:
            SCK_BINARY.parent.mkdir(parents=True, exist_ok=True)
            log("mtbcapture build", source=str(SCK_SOURCE))
            r = subprocess.run(["xcrun", "swiftc", "-O", "-swift-version", "5", str(SCK_SOURCE), "-o", str(SCK_BINARY)],
                               capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                raise RuntimeError(f"swiftc failed: {(r.stderr or r.stdout)[-300:]}")
        SCK["ready"] = True
        log("mtbcapture ready", binary=str(SCK_BINARY))
    except Exception as e:  # noqa: BLE001
        SCK["failed"] = str(e)
        log_exc("mtbcapture unavailable, recording with avfoundation (makethisbigger itself shows in the video)", e)


SETTINGS_PANES = {
    "screen": "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture",
    "microphone": "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone",
}


def permission_problems() -> list[dict]:
    """What keeps makethisbigger from recording properly, for the widget's banner: missing Screen Recording or
    Microphone permission (granted to the app makethisbigger was started from, e.g. the terminal), or a
    ScreenCaptureKit helper that cannot capture."""
    problems = []
    if WINDOWS:  # no permission system to ask; only the skill check applies
        try:
            skill = skill_problem()
        except OSError:
            skill = None
        return [{"kind": "skill", "text": skill}] if skill else []
    try:
        import Quartz

        if not Quartz.CGPreflightScreenCaptureAccess():
            problems.append({"kind": "screen", "text": "Allow Screen Recording for the app makethisbigger runs in"})
    except Exception as e:  # noqa: BLE001
        log("permission check failed", what="screen", error=repr(e))
    if default_audio_device() != "none":
        try:
            import AVFoundation as AV

            # 3 = authorized; 0 = not asked yet (the first recording asks), 1/2 = restricted/denied
            if AV.AVCaptureDevice.authorizationStatusForMediaType_(AV.AVMediaTypeAudio) in (1, 2):
                problems.append({"kind": "microphone", "text": "Allow the Microphone for the app makethisbigger runs in"})
        except Exception as e:  # noqa: BLE001
            log("permission check failed", what="microphone", error=repr(e))
    if SCK["failed"] and not problems:
        problems.append({"kind": "screen", "text": "Screen capture falls back: makethisbigger shows in the video"})
    if not problems:
        try:
            skill = skill_problem()
        except OSError:
            skill = None
        if skill:
            problems.append({"kind": "skill", "text": skill})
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
        self.helper: subprocess.Popen | None = None  # mtbcapture, when capturing with ScreenCaptureKit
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
        r.started_at = (folder / "meta.json").stat().st_mtime  # written when the recorder started
        ch = r.chunks(partial=True)
        r.started_at = ch[0]["start"] if ch else folder.stat().st_mtime
        r.stopped_at = ch[-1]["end"] if ch else r.started_at
        return r

    def start_windows(self) -> None:
        """Experimental (Windows): ffmpeg's gdigrab for the display and DirectShow for the microphone.
        makethisbigger's own window is asked to stay out of captures (see WindowsPlatform)."""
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
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "warning", "-nostats", "-y",
            # On some macOS versions AVFoundation hands out screen frames with pts 0 (and ignores
            # -framerate); without wall-clock timestamps the video time barely advances and no chunk is
            # ever finished. fps= then brings the frame rate down to FPS.
            "-use_wallclock_as_timestamps", "1",
            "-f", "avfoundation", "-capture_cursor", "1", "-capture_mouse_clicks", "1",
            "-framerate", str(FPS),
            "-i", f"Capture screen {self.screen['index']}:{self.audio}",
            "-vf", f"fps={FPS},scale='min(3840,iw)':-2",
            "-c:v", "h264_videotoolbox", "-b:v", "5M", "-g", str(FPS * CHUNK_SECONDS),
        ]
        if self.audio != "none":
            cmd += ["-c:a", "aac", "-b:a", "96k", "-ac", "1"]
        cmd += [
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
            stderr=(self.dir / "ffmpeg.log").open("w"),
        )
        log("recorder start", rec=self.name, pid=self.proc.pid,
            screen=f"{self.screen['index']}:{self.screen.get('label', '')}", audio=self.audio)

    def start_sck(self) -> None:
        """ScreenCaptureKit: mtbcapture writes raw frames into a FIFO that ffmpeg reads, without makethisbigger's
        own windows; ffmpeg adds the microphone and cuts the chunks as before."""
        self.capture = "sck"
        width, height = capture_size(self.screen)
        fifo = self.dir / "screen.fifo"
        if not fifo.exists():
            os.mkfifo(fifo)
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "warning", "-nostats", "-y",
            "-use_wallclock_as_timestamps", "1",
            "-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{width}x{height}", "-framerate", str(FPS),
            "-i", str(fifo),
        ]
        if self.audio != "none":
            cmd += ["-use_wallclock_as_timestamps", "1", "-f", "avfoundation", "-i", f":{self.audio}",
                    "-map", "0:v", "-map", "1:a"]
        cmd += ["-vf", f"fps={FPS}", "-c:v", "h264_videotoolbox", "-b:v", "5M", "-g", str(FPS * CHUNK_SECONDS)]
        if self.audio != "none":
            cmd += ["-c:a", "aac", "-b:a", "96k", "-ac", "1"]
        cmd += [
            "-f", "segment", "-segment_time", str(CHUNK_SECONDS), "-segment_format", "matroska",
            "-reset_timestamps", "1", "-segment_list", str(self.dir / "chunks.csv"),
            "-segment_list_type", "csv", "-segment_list_flags", "+live",
            str(self.dir / "chunk-%05d.mkv"),
            "-progress", str(self.dir / "progress.txt"), "-stats_period", "1",
        ]
        self.started_at = self.grew_at = now()
        # ffmpeg first: opening the FIFO for writing waits until a reader has it open.
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=(self.dir / "ffmpeg.log").open("w"))
        self.helper = subprocess.Popen(
            [str(SCK_BINARY), "--display", str(self.screen["id"]), "--width", str(width), "--height", str(height),
             "--fps", str(FPS), "--exclude-pid", str(os.getpid()), "--out", str(fifo)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=(self.dir / "mtbcapture.log").open("w"))
        log("recorder start", rec=self.name, pid=self.proc.pid, helper=self.helper.pid, capture="sck",
            size=f"{width}x{height}", screen=f"{self.screen['id']}:{self.screen.get('label', '')}", audio=self.audio)

    def alive(self) -> bool:
        if self.helper is not None and self.helper.poll() is not None:
            if self.helper.returncode != 0 and not SCK["failed"] and self.stopped_at is None:
                # cannot capture (e.g. no permission): every later recorder falls back to avfoundation.
                # A helper that was stopped on purpose (pause, screen switch) may end with a signal: no failure.
                SCK["failed"] = self.helper_tail() or f"mtbcapture exited with {self.helper.returncode}"
                log("mtbcapture failed, falling back to avfoundation", rec=self.name, error=SCK["failed"])
            return False
        return bool(self.proc and self.proc.poll() is None)

    def helper_tail(self) -> str:
        try:
            return " | ".join((self.dir / "mtbcapture.log").read_text(errors="replace").strip().splitlines()[-2:])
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
        p = self.proc
        if not p or p.poll() is not None:
            log("recorder stop: already ended", rec=self.name, exit=p.returncode if p else None)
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
                 clip_from: float, clip_to: float):
        self.path, self.screen, self.audio = path, screen, audio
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
        self.batch_no = self._next_batch_no()
        self.jobs: queue.Queue = queue.Queue()
        self._recover()
        threading.Thread(target=self._worker, daemon=True, name="worker").start()

    def _next_batch_no(self) -> int:
        BATCHES.mkdir(parents=True, exist_ok=True)
        nums = [int(m.group(1)) for p in BATCHES.iterdir() if (m := re.match(r"(\d+)-", p.name))]
        return max(nums, default=0) + 1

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
        while self.restarting:
            time.sleep(0.05)
        with self.lock:
            if self.recording:
                return self.state()
            if not self.screen:
                self.status = "No screen selected · pick one to record"
                return {"ok": False, "error": "no screen selected"}
            fresh = not self.has_unsent()
            rec = Recorder(self.screen, default_audio_device())
            rec.start()
            self.rec = rec
            self.recorders.append(rec)
            self.recording = True
            self.restarts = 0
            if fresh or self.rec_since is None:
                self.rec_since = rec.started_at
            if self.auto:
                self.next_auto = now() + self.auto
            self.status = f"Recording {self.screen['label']} · mic: {rec.audio}"
        return self.state()

    def stop(self) -> dict:
        log("action stop (pause)", recording=self.recording)
        while self.restarting:
            time.sleep(0.05)
        with self.lock:
            if not self.recording:
                return self.state()
            rec, self.rec, self.recording, self.next_auto = self.rec, None, False, None
        rec.stop()
        with self.lock:
            self.status = "Paused"
        return self.state()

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

    def update_screens(self, screens: list[dict]) -> None:
        """Called by the UI with the current display list; keeps the selection valid."""
        with self.lock:
            self.screens = screens
            if self.screen:  # selected display unplugged -> no screen (never silently record another)
                self.screen = next((s for s in screens if s["id"] == self.screen["id"]), None)

    def select_screen(self, which: str | int) -> dict:
        """Select by list position (1-based), display id, or (part of) the name; "none" = no screen."""
        w = str(which).strip()
        log("action select screen", which=w, recording=self.recording)
        if w.lower() in ("none", "0", "off", "no", "-"):
            if self.recording:
                self.stop()
            with self.lock:
                self.screen = None
                self.status = "No screen selected · recording disabled"
            try:
                (HOME / "state.json").write_text(json.dumps({"screen_id": None}))
            except OSError:
                pass
            return self.state()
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

    def _replace_recorder(self, reason: str) -> None:
        """Stop the running recorder, then start a new one on the selected screen (screen switch, or the
        watchdog found it dead or stalled). What the old one recorded stays and is sent with the batch."""
        with self.lock:
            old = self.rec
            if not (self.recording and old) or self.restarting:
                return
            self.restarting = True
        log("recorder replace", reason=reason, old=old.name)
        try:
            old.stop()
            with self.lock:
                if not self.recording or self.rec is not old:
                    return
                if not self.screen:
                    self.recording, self.rec, self.next_auto = False, None, None
                    self.status = "Screen gone · recording paused"
                    return
                new = Recorder(self.screen, default_audio_device())
                new.start()
                # recording was meant to go on while the old one was being stopped: count that as its
                # span, so a recorder that had to be killed shows up as a gap, not as a pause
                old.stopped_at = new.started_at
                self.rec = new
                self.recorders.append(new)
        except Exception as e:  # noqa: BLE001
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
               recovered: bool = False, deliver: dict | None = None) -> int:
        """Queue the batch t0..t1 for the worker (caller holds the lock). Recorders are not touched."""
        no = self.batch_no
        self.batch_no += 1
        entry = {"batch": no, "sent_at": now(), "auto": not manual, "state": "processing",
                 "seconds": round(self._recorded(t0, t1), 1)}
        self.history.appendleft(entry)
        recs = [r for r in self.recorders if r.started_at < t1 and (r.stopped_at or now()) > t0]
        self.jobs.put(dict(no=no, t0=t0, t1=t1, recs=recs, samples=samples, apps=apps, manual=manual,
                           recovered=recovered, entry=entry, deliver=deliver or deliver_mode()))
        log("batch queued", batch=no, t0=t0, t1=t1, recorders=",".join(r.name for r in recs) or "none",
            seconds=entry["seconds"], samples=len(samples), recovered=recovered)
        return no

    def send(self, manual: bool = True) -> dict:
        """Cut a batch at now. Only bookkeeping: the recorder keeps running, the worker collects the
        chunks, so nothing here can lose recorded content."""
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
            no = self._queue(t0, t1, manual, samples=samples, apps=list(self.apps), deliver=deliver_mode())
            if self.auto and self.recording:
                self.next_auto = now() + self.auto
            self.status = f"Batch {no}: processing…"
        return {"ok": True, "batch": no}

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

    # -- sampling (called from the UI thread at ~30 Hz) ------------------------------------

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
                          "expected": expect})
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
            log("batch processing", batch=job["no"])
            d = Path(job["dir"]) if job.get("dir") else (
                BATCHES / f"{job['no']:04d}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(job['t0']))}")
            try:
                d.mkdir(parents=True, exist_ok=True)
                if "parts" not in job:
                    job["parts"] = self._parts(job)
                save_job(job, d)
                result = process_batch(job, d)
                log("batch done", batch=job["no"], skipped=bool(result.get("skipped")),
                    moments=result.get("moments"))
                with self.lock:
                    self.last_batch = result
                    if result.get("skipped"):
                        job["entry"]["state"] = "skipped (nothing said)"
                        self.status = f"Batch {job['no']}: nothing said, skipped"
                    else:
                        shots = f"{result['moments']} screenshot{'' if result['moments'] == 1 else 's'}"
                        job["entry"]["state"] = f"→ agent · {shots}"
                        self.status = f"Batch {job['no']} → agent ({shots})"
                if not job.get("retry"):
                    self._consume(job["t1"])
            except Exception as e:  # noqa: BLE001
                log_exc("batch processing failed", e, batch=job["no"])
                kept = keep_raw(job, d)
                hint = f"; raw video kept, retry with: makethisbigger retry {job['no']}" if kept else ""
                emit({"batch": job["no"], "error": f"{type(e).__name__}: {e}{hint}", "t": now()})
                job["entry"]["state"] = "failed"
                self.status = f"Batch {job['no']} failed: {e}"[:140]
                if kept and not job.get("retry"):
                    self._consume(job["t1"])
            finally:
                self.busy -= 1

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
            "next_batch": self.batch_no,
            "screen": self.screen and self.screen["label"],
            "recording_screen": self.rec.screen["label"] if (self.recording and self.rec) else None,
            "recorder": self.rec.name if self.rec else None,
            "screens": [f"{i}: {s['label']}" for i, s in enumerate(self.screens, 1)],
            "status": self.status,
            "claude_msg": self.claude_msg,
            "claude_msg_ago": fmt_ago(self.claude_msg_at) if self.claude_msg_at else None,
            "last_batch": self.last_batch,
            "build": BUILD,
            "log": str(LOG),
            "ui_tick_age": round(now() - self.ui_tick_at, 1) if self.ui_tick_at else None,
            "widget_frame": [round(v) for v in self.widget_frame],  # x, y (bottom-left), width, height in points
            "languages": languages() or "auto",
            "deliver": deliver_mode(),
            "deliver_label": deliver_label(deliver_mode()),
            "workdir": config_value("workdir"),
            "overlay_note": overlay_note_shown(),
            "audio": default_audio_device(),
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


def save_job(job: dict, d: Path) -> None:
    """What a batch is made of, so that it can be processed again (makethisbigger retry)."""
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
                    "-i", str(lst), "-c", "copy", str(out)], check=True)
    start = chunks[0]["start"]
    duration = probe_duration(out)
    log("chunks joined", rec=part["rec"], chunks=len(chunks), duration=duration)
    # the span recorded is what the chunks cover in wall-clock time; an unfinished chunk can have broken
    # packet times, so the file may be shorter (frames and audio offsets are clamped to it)
    return Clip(out, part["screen"], part["audio"], start, duration,
                max(t0, start), min(t1, max(start + duration, chunks[-1]["end"])))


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


def is_junk(text: str) -> bool:
    t = text.strip()
    if not t:
        return True
    if re.fullmatch(r"[\[\(\*♪].*[\]\)\*♪]", t):
        return True
    low = re.sub(r"[^\w\s]", "", t.lower()).strip()
    if low in HALLUCINATIONS:
        return True
    # "ご視聴ありがとうございました" = "thanks for watching": whisper's favourite invention on near-silence
    return any(k in low for k in ("untertitel", "amaraorg", "zdf", "subtitles by", "ご視聴ありがとうございました",
                                     "субтитр", "dimatorzok"))  # Russian subtitle credits, likewise invented


def max_volume(wav: Path) -> float:
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(wav), "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr)
    return float(m.group(1)) if m else -91.0


CONFIG = HOME / "config.json"
_last_language: str | None = None  # the language of the last transcript, the fallback for the next one


def languages() -> list[str]:
    """The languages whisper may pick from; empty means any. `makethisbigger languages` sets them (config.json,
    read on every batch), else MAKETHISBIGGER_LANG or MAKETHISBIGGER_LANGUAGES."""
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
    Set with `makethisbigger deliver` or the widget's Deliver picker; stored as "pr", "main", "none" or
    "branch:<target>"."""
    try:
        value = str(json.loads(CONFIG.read_text()).get("deliver") or "")
    except (OSError, ValueError):
        value = ""
    value = value or os.environ.get("MAKETHISBIGGER_DELIVER", "pr")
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
    `makethisbigger ring on|off`."""
    return bool(config_value("cursor_ring", False))


def overlay_note_shown() -> bool:
    """Whether the recorded display shows its note ("Ready …", "● REC …", "Not recorded" on the others).
    The coloured frame stays either way. Toggled with the eye in the widget or `makethisbigger note on|off`."""
    return bool(config_value("overlay_note", True))


def remember_workdir() -> None:
    """Remember the git repository Claude runs makethisbigger from, for the Deliver picker's suggestions."""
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


def run_whisper(wav: Path, out: Path, lang: str) -> dict:
    subprocess.run([WHISPER, "-m", MODEL, "-l", lang, "-oj", "-of", str(out), "-np", "-ml", "90",
                    "-sow", "-sns", "-f", str(wav)], capture_output=True, check=True, timeout=900)
    return json.loads(out.with_suffix(".json").read_text(errors="replace"))


def transcribe(seg: Clip, a: float, b: float, workdir: Path, i: int) -> tuple[list, str | None]:
    if seg.audio == "none":
        return [], None
    wav = workdir / f"audio-{i}.wav"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{a:.3f}",
                    "-t", f"{b - a:.3f}", "-i", str(seg.path), "-vn", "-ar", "16000", "-ac", "1",
                    str(wav)], check=True)
    vol = max_volume(wav)
    log("transcribe", seg=seg.path.name, start=a, end=b, max_volume_db=vol)
    if vol < -42:
        log("transcribe skipped: too quiet", seg=seg.path.name)
        return [], None
    global _last_language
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
    base = seg.actual_start + a
    res = []
    for s in data.get("transcription", []):
        text = s.get("text", "").strip()
        if is_junk(text):
            continue
        res.append((base + s["offsets"]["from"] / 1000, base + s["offsets"]["to"] / 1000, text))
    return res, data.get("result", {}).get("language")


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


def render_frame(seg: Clip, t: float, x: float, y: float, base: Path) -> dict:
    from PIL import Image, ImageDraw

    off = min(max(t - seg.actual_start, 0), max(seg.duration - 0.15, 0))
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
    lx, ly = x - fx, (fy + fh) - y  # Cocoa (bottom-left origin) -> screen top-left points
    on_screen = 0 <= lx <= fw and 0 <= ly <= fh
    out = {"pt": (round(lx), round(ly)), "on_screen": on_screen}
    if on_screen:
        px, py = lx * W / fw, ly * H / fh
        d = ImageDraw.Draw(img)
        r, w = W / 70, max(3, int(W / 640))
        d.ellipse([px - r - w, py - r - w, px + r + w, py + r + w], outline=(255, 255, 255), width=w)
        d.ellipse([px - r, py - r, px + r, py + r], outline=(255, 30, 30), width=w)
        cw, ch = int(W * 0.32), int(H * 0.32)
        left = int(min(max(px - cw / 2, 0), W - cw))
        top = int(min(max(py - ch / 2, 0), H - ch))
        zoom = base.parent / (base.name + "_zoom.jpg")
        img.crop((left, top, left + cw, top + ch)).save(zoom, quality=85)
        out["zoom"] = str(zoom)
    full = base.parent / (base.name + "_full.jpg")
    img.resize((1600, int(1600 * H / W))).save(full, quality=80)
    out["full"] = str(full)
    return out


def spread(items: list, n: int) -> list:
    """At most n of items, evenly spread over the list (all of them when they fit)."""
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def select_moments(moments: list[dict], limit: int) -> list[dict]:
    """The moments a batch shows, at most limit, in time order. What was said comes first: one moment for every
    sentence, then the further moments of sentences (a second click, another resting point), and only then clicks
    without speech, which are navigation context. Each group is spread evenly when it does not fit."""
    by_time = sorted(moments, key=lambda m: m["t"])
    first, more, seen = [], [], set()
    for m in by_time:
        if m["speech"] is None:
            continue
        (more if m["speech"] in seen else first).append(m)
        seen.add(m["speech"])
    silent = [m for m in by_time if m["speech"] is None]
    chosen = spread(first, limit)
    chosen += spread(more, limit - len(chosen))
    chosen += spread(silent, limit - len(chosen))
    return sorted(chosen, key=lambda m: m["t"])


def process_batch(job: dict, d: Path) -> dict:
    no, t0, t1 = job["no"], job["t0"], job["t1"]
    samples, apps = job["samples"], job["apps"]
    frames = d / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    work = d / "work"
    work.mkdir(exist_ok=True)

    # 0. the recorded video: one clip per recorder, joined from its chunks; and what is missing
    segs = [c for i, part in enumerate(job["parts"]) if (c := join_chunks(part, t0, t1, work, i))]
    gaps = sorted(g for part in job["parts"] for g in gaps_of(part))
    if gaps:
        log("recording gaps", batch=no, gaps=" ".join(f"{a - t0:.1f}-{b - t0:.1f}s" for a, b in gaps))
    if not segs:
        if not job["manual"]:
            shutil.rmtree(d, ignore_errors=True)
            emit({"batch": no, "skipped": "nothing recorded", "t": now()})
            return {"batch": no, "skipped": True, "moments": 0}
        raise RuntimeError("no recorded video for this batch (recorder produced no chunks)")

    # 1. transcript (wall-clock timestamps)
    speech, lang = [], None
    for i, s in enumerate(segs):
        if s.duration < 0.3 or s.actual_start is None:
            continue
        a = max(0.0, s.clip_from - s.actual_start)
        b = min(s.duration, (s.clip_to or t1) - s.actual_start)
        if b - a < 0.3:
            continue
        res, l = transcribe(s, a, b, work, i)
        speech += res
        lang = lang or l
    speech.sort()
    log("transcript", batch=no, sentences=len(speech), lang=lang,
        segs=" ".join(f"{s.path.name}:{s.duration:.1f}s" for s in segs))

    if not speech and not job["manual"]:
        shutil.rmtree(d, ignore_errors=True)
        emit({"batch": no, "skipped": "no speech", "t": now()})
        return {"batch": no, "skipped": True, "moments": 0}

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

    found = len(moments)
    moments = select_moments(moments, MAX_MOMENTS)
    if found > len(moments):
        log("moments capped", batch=no, found=found, kept=len(moments))
    if end:
        moments.append(dict(t=end_t, x=end[1], y=end[2], kind="end", speech=None, dwell=0))

    # 3. frames (reuse a frame when two moments are basically the same picture)
    rendered: list[dict] = []
    for k, m in enumerate(moments, 1):
        twin = next((r for r in rendered if abs(r["t"] - m["t"]) < 0.8
                     and math.dist((r["x"], r["y"]), (m["x"], m["y"])) < 30), None)
        if twin and m["kind"] != "end":
            m["img"] = twin["img"]
        else:
            m["img"] = render_frame(seg_for(segs, m["t"]), m["t"], m["x"], m["y"], frames / f"m{k:02d}")
        m["app"] = app_at(apps, m["t"])
        rendered.append(m)

    # 4. timeline.md
    rec_s = sum((g.clip_to or t1) - g.clip_from for g in segs)
    rel = lambda t: fmt_dur(t - t0)  # noqa: E731

    def img_lines(m):
        im = m["img"]
        where = (f"cursor at ({im['pt'][0]}, {im['pt'][1]}) pt" if im["on_screen"]
                 else "cursor on another screen")
        lines = [f"  - {m['kind']} @ {rel(m['t'])} · {where}"
                 + (f" · rested {m['dwell']:.1f}s" if m["dwell"] else "")
                 + (f" · app: {m['app']}" if m["app"] else "")]
        if im.get("zoom"):
            lines.append(f"    zoom: {im['zoom']}")
        lines.append(f"    full: {im['full']}")
        return lines

    out = [
        f"# makethisbigger batch {no}",
        "",
        f"- Recorded {time.strftime('%H:%M:%S', time.localtime(t0))} to "
        f"{time.strftime('%H:%M:%S', time.localtime(t1))} ({int(rec_s)} s recorded"
        + (", paused in between; timestamps are wall-clock since start)"
           if t1 - t0 > rec_s + sum(b - a for a, b in gaps) + 3 else ")"),
        f"- Screen: {', '.join(dict.fromkeys(s.screen['label'] for s in segs))}, "
        f"spoken language: {lang or 'n/a'}",
        "- Images: `full` = whole screen, `zoom` = crop around the cursor. The red ring marks the "
        "mouse cursor at the moment the sentence was spoken (where the user was pointing). "
        "Coordinates are points from the top-left of the screen. A red frame or REC badge at the "
        "screen edges, if visible, is the recording indicator; ignore it.",
    ]
    if gaps:
        out.append("- Recording gaps (the recorder failed and was restarted; anything said then is missing): "
                   + ", ".join(f"{fmt_dur(a - t0)}–{fmt_dur(b - t0)}" for a, b in gaps))
    deliver = job.get("deliver") or deliver_mode()
    if deliver["mode"] != "none":  # "none": the batch carries no word about branches, commits or pull requests
        out.append(f"- Deliver: {deliver_label(deliver)} (the mode when this batch was sent; `deliver` in the event)")
    if job.get("recovered"):
        out.append("- Recovered: recorded in an earlier makethisbigger run that ended before this was sent "
                   "(crash or quit). Cursor data was not kept, so there are no pointing frames.")
    out += ["", "## Timeline", ""]
    by_speech: dict[int, list] = {}
    for m in rendered:
        if m["speech"] is not None:
            by_speech.setdefault(m["speech"], []).append(m)
    entries = [(ts, "say", si) for si, (ts, _, _) in enumerate(speech)]
    entries += [(m["t"], "other", m) for m in rendered if m["speech"] is None]
    for t, kind, ref in sorted(entries, key=lambda e: e[0]):
        if kind == "say":
            out.append(f"- [{rel(t)}] SAID: \"{speech[ref][2]}\"")
            for m in by_speech.get(ref, []):
                out += img_lines(m)
        else:
            label = "END STATE (what the screen looks like now)" if ref["kind"] == "end" else "CLICK"
            out.append(f"- [{rel(t)}] {label}")
            out += img_lines(ref)
    if not speech:
        out += ["", "_No speech in this batch (sent manually)._"]
    out += ["", "## Full transcript", "", " ".join(s[2] for s in speech) or "_(none)_", ""]
    timeline = d / "timeline.md"
    timeline.write_text("\n".join(out))
    if KEEP_VIDEO:
        for c in segs:
            shutil.move(str(c.path), str(d / c.path.name))
    shutil.rmtree(work, ignore_errors=True)
    if not KEEP_VIDEO:
        shutil.rmtree(d / "raw", ignore_errors=True)  # kept after an earlier failure; processed now

    preview = " ".join(s[2] for s in speech)
    event = {"batch": no, "dir": str(d), "timeline": str(timeline), "seconds": int(rec_s),
             "moments": len(rendered), "speech": preview[:200], "gaps": len(gaps), "t": now()}
    if deliver["mode"] != "none":
        event["deliver"] = deliver
    emit(event)
    return event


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
    send = tk.Button(row, text="Send", width=11, command=lambda: act(ctl.send, manual=True))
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
        act(ctl.select_screen, "none" if i <= 0 else str(i))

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
    text(root, 8, dim, text="SENT TO YOUR AGENT").pack(fill="x", pady=(8, 0))
    history = [text(root, 9, dim, text="") for _ in range(4)]
    for h in history:
        h.pack(fill="x")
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
        print(f"makethisbigger already running on port {PORT}", file=sys.stderr)
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    ctl.update_screens(plat.screens())
    start_id = ctl.screens[0]["id"] if ctl.screens else None
    try:  # the last picked screen, if it is still there
        saved = json.loads((HOME / "state.json").read_text())
        if "screen_id" in saved and (saved["screen_id"] is None or any(x["id"] == saved["screen_id"] for x in ctl.screens)):
            start_id = saved["screen_id"]
    except (OSError, ValueError):
        pass
    ctl.screen = next((x for x in ctl.screens if x["id"] == start_id), None)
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
            screen_box["values"] = ["No display"] + [f"{x['label']} ({x['size']})" for x in ctl.screens]
        chosen = next((i for i, x in enumerate(ctl.screens, 1) if ctl.screen and x["id"] == ctl.screen["id"]), 0)
        if screen_box.current() != chosen:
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
                line.config(text="Nothing sent yet" if i == 0 else "")
                continue
            h, st = shown[i], shown[i]["state"]
            what = (st[2:].replace("Claude · ", "").replace("agent · ", "") if st.startswith("→") else
                    "processing…" if st.startswith("processing") else
                    "skipped, nothing said" if st.startswith("skipped") else "failed")
            line.config(text=f"{fmt_ago(h['sent_at'])}   #{h['batch']}   {fmt_dur(h['seconds'])}   {what}")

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
    print(f"makethisbigger running · http://127.0.0.1:{PORT} · data in {HOME} · log {LOG}", flush=True)
    log("app started", pid=os.getpid(), build=BUILD, screen=ctl.screen and ctl.screen["label"],
        audio=default_audio_device())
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

        def do_GET(self):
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
                    return self.reply(ctl.send(manual=True))
                if u.path == "/retry":
                    return self.reply(ctl.retry(int(q.get("batch", ["0"])[0])))
                if u.path == "/auto":
                    return self.reply(ctl.set_auto(int(q.get("seconds", ["0"])[0])))
                if u.path == "/say":
                    ctl.claude_msg = body.strip()
                    ctl.claude_msg_at = now()
                    return self.reply({"ok": True})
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

    HOME.mkdir(parents=True, exist_ok=True)
    threading.excepthook = _log_uncaught
    leftovers = sorted(p.name for p in RAW.glob("*")) if RAW.exists() else []
    log("app starting", pid=os.getpid(), leftover_raw=",".join(leftovers) or "none")
    threading.Thread(target=ensure_sck, daemon=True, name="mtbcapture-build").start()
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
        press Rec; "flash" = thicker, right after picking it), "paused" (grey), "off" (other screen)."""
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
        if os.environ.get("MAKETHISBIGGER_SHOW_IN_CAPTURES") != "1":  # 1: other recorders see the frames (to film a demo)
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
            layer.setBorderColor_((red if mode == "rec" else grey).CGColor())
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
                text, bg, size = "⏸  Paused  ·  Resume records this screen", dark_grey, 12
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
        makethisbigger's own recording leaves the app's windows out and draws its ring into the frames itself."""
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
        view.setImage_(cursor_ring_image(False))
        w.setContentView_(view)
        return w

    ring_images: dict = {}

    def cursor_ring_image(recording: bool):
        """The ring around the cursor: red while recording, grey while not."""
        if recording not in ring_images:
            rgb = (1.0, 0.118, 0.118) if recording else (0.52, 0.52, 0.54)

            def draw(rect):
                c, r = RING_BOX / 2, 21.0
                circle = K.NSBezierPath.bezierPathWithOvalInRect_(K.NSMakeRect(c - r, c - r, 2 * r, 2 * r))
                for color, width in ((K.NSColor.whiteColor(), 6.5),
                                     (K.NSColor.colorWithSRGBRed_green_blue_alpha_(rgb[0], rgb[1], rgb[2], 1.0), 3.5)):
                    color.set()
                    circle.setLineWidth_(width)
                    circle.stroke()
                return True

            ring_images[recording] = K.NSImage.imageWithSize_flipped_drawingHandler_(
                K.NSMakeSize(RING_BOX, RING_BOX), False, draw)
        return ring_images[recording]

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

    class MakeThisBiggerPanel(K.NSPanel):
        def canBecomeKeyWindow(self):
            return True

    class MakeThisBiggerDragView(K.NSVisualEffectView):
        def mouseDown_(self, ev):
            self.window().performWindowDragWithEvent_(ev)

    class MakeThisBiggerButton(K.NSButton):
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
        """makethisbigger's mark: the red ring it draws around the cursor, with the cursor in its centre.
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
        if getattr(b, "mtb_key", None) == key:
            return
        b.mtb_key = key
        b.mtb_enabled = enabled  # not setEnabled_: AppKit would fade the icon a second time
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

    class MakeThisBiggerUI(K.NSObject):
        def build(self):
            W, H = 340, 342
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
            p = MakeThisBiggerPanel.alloc().initWithContentRect_styleMask_backing_defer_(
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
            v = MakeThisBiggerDragView.alloc().initWithFrame_(K.NSMakeRect(0, 0, W, H))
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
                b = MakeThisBiggerButton.alloc().initWithFrame_(rect)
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

            # header: timer + state, then Record / Send / discard as real buttons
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
                b = MakeThisBiggerButton.alloc().initWithFrame_(rect)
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
            self.send = capsule(R(120, 48, 100, 30), "onSend:", "Send what was recorded to your coding agent")
            self.drop = capsule(R(226, 48, W - 10 - 226, 30), "onDiscard:",
                                "Throw away what was recorded but not sent yet (it never reaches the agent)")

            # screen + auto-send pickers
            icon(R(12, 92, 18, 18), "display", 13, secondary)
            self.pick = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(30, 88, 172, 26), False)
            self.pick.setBordered_(False)
            self.pick.setFont_(K.NSFont.systemFontOfSize_(12))
            self.pick.setTarget_(self)
            self.pick.setAction_("onScreen:")
            self.pick.setToolTip_("Which display is recorded")
            v.addSubview_(self.pick)
            self.pick_labels = []
            icon(R(208, 92, 18, 18), "timer", 13, secondary)
            self.autopick = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(226, 88, W - 12 - 226, 26), False)
            self.autopick.setBordered_(False)
            self.autopick.setFont_(K.NSFont.systemFontOfSize_(12))
            self.autopick.setTarget_(self)
            self.autopick.setAction_("onAuto:")
            self.autopick.setToolTip_("Send automatically (batches without speech are skipped)")
            v.addSubview_(self.autopick)
            self.auto_steps = []

            # where Claude puts the changes of a batch
            icon(R(12, 120, 18, 18), "arrow.triangle.branch", 13, secondary)
            self.deliverpick = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(30, 116, W - 70 - 26, 26), False)
            self.deliverpick.setBordered_(False)
            self.deliverpick.setFont_(K.NSFont.systemFontOfSize_(12))
            self.deliverpick.setTarget_(self)
            self.deliverpick.setAction_("onDeliver:")
            self.deliverpick.setToolTip_("Where the agent puts the changes of each batch"
                                         " (No branch instructions: the batch says nothing about it)")
            v.addSubview_(self.deliverpick)
            self.deliver_items = []
            # show / hide the note on the recorded screen ("Ready …", "● REC …"); the frame stays
            self.notebtn = icon_button(R(W - 12 - 24, 119, 24, 20), "eye", 13, secondary, "onNote:",
                                       "Show or hide the note on the recorded screen (the frame stays)")
            self.note_shown = None
            # a red ring around the mouse cursor on screen, like the one in the frames
            self.ringbtn = icon_button(R(W - 12 - 24 - 26, 118, 24, 22), "circle", 13, secondary, "onRing:",
                                       "Show a ring around the mouse cursor")
            self.ringbtn.setImage_(logo_image(20, with_ring=False))  # the cursor alone: no ring shown
            self.ring_shown, self.ringwin, self.ringtimer, self.ringmons, self.ring_rec = None, None, None, [], None

            # which microphone records
            icon(R(12, 148, 18, 18), "mic", 13, secondary)
            self.micpick = K.NSPopUpButton.alloc().initWithFrame_pullsDown_(R(30, 144, W - 42, 26), False)
            self.micpick.setBordered_(False)
            self.micpick.setFont_(K.NSFont.systemFontOfSize_(12))
            self.micpick.setTarget_(self)
            self.micpick.setAction_("onMic:")
            self.micpick.setToolTip_("Which microphone records (a change applies from the next Record or Resume)")
            v.addSubview_(self.micpick)
            self.mic_items, self.mic_key, self.mic_checked = [], None, 0.0
            self.hotkeys = None  # created on first use

            separator(178)
            self.stat = label(R(12, 186, W - 24, 15), 11, secondary)
            self.claude_icon = icon(R(11, 204, 16, 15), "sparkles", 11, K.NSColor.systemOrangeColor())
            self.msg = label(R(30, 204, W - 42, 15), 11, K.NSColor.labelColor())

            # permission banner: over the status and Claude lines while something is missing
            self.banner = K.NSView.alloc().initWithFrame_(R(10, 182, W - 20, 40))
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

            separator(228)
            hdr = label(R(12, 236, 200, 13), 10, tertiary, weight=0.3)
            hdr.setStringValue_("SENT TO YOUR AGENT")
            self.hist_icons, self.hist = [], []
            for i in range(4):
                top = 253 + 17 * i
                self.hist_icons.append(icon(R(11, top, 15, 15), "circle", 11, tertiary))
                self.hist.append(label(R(30, top, W - 42, 15), 11, secondary, mono=True))

            # footer: build + quit
            self.build_lbl = MakeThisBiggerButton.alloc().initWithFrame_(R(12, H - 23, W - 60 - 104, 14))
            self.build_lbl.setBordered_(False)
            self.build_lbl.setAlignment_(K.NSTextAlignmentLeft)
            self.build_lbl.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_(BUILD, {
                K.NSFontAttributeName: K.NSFont.monospacedDigitSystemFontOfSize_weight_(9.5, 0.0),
                K.NSForegroundColorAttributeName: tertiary}))
            self.build_lbl.setTarget_(self)
            self.build_lbl.setAction_("onBuild:")
            v.addSubview_(self.build_lbl)
            site = MakeThisBiggerButton.alloc().initWithFrame_(R(W - 12 - 20 - 8 - 100, H - 24, 100, 16))
            site.setBordered_(False)
            site.setAttributedTitle_(K.NSAttributedString.alloc().initWithString_attributes_("makethisbigger.com", {
                K.NSFontAttributeName: K.NSFont.systemFontOfSize_(10), K.NSForegroundColorAttributeName: secondary,
                K.NSUnderlineStyleAttributeName: K.NSUnderlineStyleSingle}))
            site.setAlignment_(K.NSTextAlignmentRight)
            site.setTarget_(self)
            site.setAction_("onWebsite:")
            site.setToolTip_("Open makethisbigger.com")
            v.addSubview_(site)
            self.build_lbl.setToolTip_("When the running version was built (file time · git commit,"
                                       " + = uncommitted changes). Click to open it on GitHub.")
            self.quit = icon_button(R(W - 12 - 20, H - 25, 20, 18), "power", 12, tertiary, "onQuit:",
                                    "Quit makethisbigger")
            self.quit_armed = 0.0

            # menu-bar icon: the mark, grey and red while recording; its menu shows or hides the widget
            self.statusitem = K.NSStatusBar.systemStatusBar().statusItemWithLength_(K.NSVariableStatusItemLength)
            self.statusitem.button().setToolTip_(f"{TOOL_LABEL} · makethisbigger")
            menu = K.NSMenu.alloc().init()
            menu.setAutoenablesItems_(False)

            def menu_item(title, action):
                it = menu.addItemWithTitle_action_keyEquivalent_(title, action, "")
                it.setTarget_(self)
                return it

            self.mi_widget = menu_item("Hide widget", "onToggleWidget:")
            self.mi_compact = menu_item("Compact widget", "onCompact:")
            menu.addItem_(K.NSMenuItem.separatorItem())
            self.mi_rec = menu_item("Record", "onMenuRec:")
            self.mi_send = menu_item("Send", "onMenuSend:")
            menu.addItem_(K.NSMenuItem.separatorItem())
            menu_item("makethisbigger.com", "onWebsite:")
            menu_item("Quit makethisbigger", "onMenuQuit:")
            self.statusitem.setMenu_(menu)
            self.status_key = None
            self.n = 0
            self.acting = None  # (button, title) while a clicked action runs: shown at once
            self.hist_cache: dict = {}  # what each history row shows, to redraw only on change
            self.tick_error_logged = 0.0
            self.fast_until = 0.0  # refresh at full rate until then (right after a click)
            self.slow_logged = 0.0
            p.orderFrontRegardless()
            p.invalidateShadow()
            return self

        # -- actions ---------------------------------------------------------------------------
        def onRec_(self, sender):
            log("ui click: record/pause", enabled=getattr(sender, "mtb_enabled", True))
            if not getattr(sender, "mtb_enabled", True):
                return
            self.act(self.rec, "Pausing…" if ctl.recording else "Starting…", ctl.toggle)

        def onSend_(self, sender):
            log("ui click: send", enabled=getattr(sender, "mtb_enabled", True))
            if not getattr(sender, "mtb_enabled", True):
                return
            self.act(self.send, "Sending…", lambda: ctl.send(manual=True))

        def onAuto_(self, sender):
            i = int(sender.indexOfSelectedItem())
            if 0 <= i < len(self.auto_steps):
                ctl.set_auto(self.auto_steps[i])

        def onScreen_(self, sender):
            pos = int(sender.indexOfSelectedItem())  # 0 = "No screen"
            threading.Thread(target=ctl.select_screen, args=(pos or "none",), daemon=True).start()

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

        @objc.python_method
        def syncCompact(self):
            """Compact shows the top of the widget only: timer, name and the three buttons. The window shrinks
            from the bottom, so the buttons stay where they are on screen."""
            compact = bool(config_value("compact", False))
            if compact == self.compact:
                return
            self.compact = compact
            W, H, hc = self.W, self.H, (COMPACT_HEIGHT if compact else self.H)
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
            """Global shortcuts for record/pause and send, as set with `makethisbigger shortcut`."""
            wanted = {a: shortcut_setting(a) for a in SHORTCUT_ACTIONS}
            if self.hotkeys is None:
                if not any(wanted.values()):
                    return
                self.hotkeys = HotKeys()
            actions = {"record": lambda: self.onRec_(self.rec), "send": lambda: self.onSend_(self.send)}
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
                set_config("audio", self.mic_items[i])
                log("ui microphone", device=self.mic_items[i] or "system default")
                self.mic_key = None

        @objc.python_method
        def syncMic(self):
            names, picked, system = audio_devices(), str(config_value("audio") or ""), system_audio_device()
            key = (tuple(names), picked, system)
            if key == self.mic_key:
                return
            self.mic_key = key
            items = [("", f"System input ({system})")] + [(n, n) for n in names] + [("none", "No microphone")]
            if picked and picked != "none" and picked not in names:
                items.insert(1, (picked, f"{picked} (not connected)"))
            self.mic_items = [k for k, _ in items]
            self.micpick.removeAllItems()
            self.micpick.addItemsWithTitles_([title for _, title in items])
            self.micpick.selectItemAtIndex_(self.mic_items.index(picked) if picked in self.mic_items else 0)

        def onRing_(self, sender):
            shown = not cursor_ring_shown()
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
            rec = bool(ctl.recording)
            if shown and self.ringwin is not None and rec != self.ring_rec:
                self.ring_rec = rec
                self.ringwin.contentView().setImage_(cursor_ring_image(rec))
            if shown == self.ring_shown:
                return
            self.ring_shown = shown
            self.ringbtn.setImage_(logo_image(20, with_ring=shown))  # the cursor with or without its ring
            self.ringbtn.setToolTip_("Hide the ring around the mouse cursor" if shown
                                     else "Show a ring around the mouse cursor (grey, red while recording)")
            if shown:
                if self.ringwin is None:
                    self.ringwin = make_cursor_ring()
                self.ring_rec = rec
                self.ringwin.contentView().setImage_(cursor_ring_image(rec))
                self.moveRing_(None)
                self.ringwin.orderFrontRegardless()
                # Follow the cursor without delay: move the ring on every mouse event (they arrive at the
                # mouse's own rate, well above the display's), not on a polling tick. Events over other apps
                # come through the global monitor, events over makethisbigger's own windows through the local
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
            shown = not overlay_note_shown()
            set_config("overlay_note", shown)
            log("ui note", shown=shown)

        @objc.python_method
        def syncNote(self):
            shown = overlay_note_shown()
            if shown == self.note_shown:
                return
            self.note_shown = shown
            self.notebtn.setImage_(symbol("eye" if shown else "eye.slash", 13))
            self.notebtn.setToolTip_("Hide the note on the recorded screen (the frame stays)" if shown
                                     else "Show the note on the recorded screen")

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
            subprocess.Popen(["open", "https://makethisbigger.com"])

        def onPermissions_(self, sender):
            problems = ctl.permission_problems
            kind = problems[0]["kind"] if problems else "screen"
            log("ui click: permission settings", kind=kind)
            if kind == "skill":  # install or update the agent skill right here
                try:
                    log("skill install", done=" | ".join(skill_install()))
                except Exception as e:  # noqa: BLE001
                    log_exc("skill install failed", e)
                self.permissions_checked = 0.0
                return
            subprocess.Popen(["open", SETTINGS_PANES.get(kind, SETTINGS_PANES["screen"])])

        def onDiscard_(self, sender):
            log("ui click: discard", enabled=getattr(sender, "mtb_enabled", True))
            if not getattr(sender, "mtb_enabled", True):
                return
            self.act(self.drop, "Discarding…", ctl.discard)

        @objc.python_method  # a plain Python helper, not an Objective-C selector
        def act(self, button, title, fn):
            """Run a clicked action off the main thread, but answer the click at once: the button shows
            `title` until the action is done, and the widget refreshes at full rate meanwhile."""
            self.acting = (button, title)
            self.fast_until = now() + 1.5
            style_button(button, title, "hourglass", K.NSColor.colorWithWhite_alpha_(0.36, 0.95),
                         K.NSColor.whiteColor(), False)
            clicked = now()

            def run():
                try:
                    fn()
                finally:
                    log("ui action done", action=title, took=now() - clicked)
                    self.acting = None
                    self.fast_until = now() + 0.5

            threading.Thread(target=run, daemon=True, name=f"ui:{title}").start()

        # -- refresh ---------------------------------------------------------------------------

        def syncPicker(self):
            labels = ["No screen"] + [s["label"] for s in ctl.screens]
            if labels != self.pick_labels:
                self.pick.removeAllItems()
                self.pick.addItemsWithTitles_(labels)
                self.pick_labels = labels
            i = labels.index(ctl.screen["label"]) if ctl.screen and ctl.screen["label"] in labels else 0
            if self.pick.indexOfSelectedItem() != i:
                self.pick.selectItemAtIndex_(i)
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
            f = self.panel.frame()
            ctl.widget_frame = (f.origin.x, f.origin.y, f.size.width, f.size.height)
            if self.n % 30 == 0:
                ctl.update_screens(all_screens())
            loc = K.NSEvent.mouseLocation()
            inw = K.NSPointInRect(loc, f) and self.panel.isVisible()
            app = K.NSWorkspace.sharedWorkspace().frontmostApplication()
            ctl.sample(t, loc.x, loc.y, int(K.NSEvent.pressedMouseButtons()), bool(inw),
                       str(app.localizedName()) if app else "")
            ctl.tick()
            self.n += 1
            if self.n % 6 and t > self.fast_until:  # 5 Hz, but 30 Hz right after a click
                return
            pos = (round(f.origin.x), round(f.origin.y + f.size.height))
            if pos != self.saved_pos:  # remembered for the next start
                self.saved_pos = pos
                try:
                    (HOME / "widget.json").write_text(json.dumps({"x": pos[0], "top": pos[1]}))
                except OSError:
                    pass
            self.syncCompact()
            if t - self.mic_checked > 3:  # microphones come and go
                self.mic_checked = t
                self.syncMic()
                self.syncShortcuts()
            if t - self.permissions_checked > 5:
                self.permissions_checked = t
                problems = permission_problems()
                if [p["text"] for p in problems] != [p["text"] for p in ctl.permission_problems]:
                    log("permissions", problems=" | ".join(p["text"] for p in problems) or "none")
                ctl.permission_problems = problems
                self.banner.setHidden_(not problems)
                if problems:
                    self.banner_text.setStringValue_(" · ".join(p["text"] for p in problems))
                    self.banner_btn.setTitle_("Update" if problems[0]["kind"] == "skill" else "Settings")
            rec = ctl.recording
            paused = ctl.paused_with_unsent()
            sync_overlays(self.panel)
            self.syncPicker()
            self.syncDeliver()
            self.syncNote()
            self.syncRing()
            self.syncStatusItem()
            if self.n % 900 == 0:  # every 30 s; fetches at most once a minute, in the background
                refresh_suggestions()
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
            style_button(self.send, "Sending…" if ctl.sending else "Send", "paperplane.fill",
                               blue if can_send else dim_bg, white if can_send else dim_fg, can_send)
            style_button(self.drop, "Discard", "trash", neutral_bg if can_send else dim_bg,
                               white if can_send else dim_fg, can_send)
            acting = self.acting
            if acting:  # a clicked action still runs: keep showing that it is under way
                style_button(acting[0], acting[1], "hourglass", neutral_bg, white, False)

            # timer = recorded time not sent yet (frozen while paused)
            self.timer.setStringValue_(fmt_dur(ctl.unsent_seconds()))
            self.timer.setTextColor_(K.NSColor.systemRedColor() if rec else
                                     K.NSColor.systemOrangeColor() if paused else
                                     K.NSColor.tertiaryLabelColor())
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
            self.sub.setStringValue_(sub)

            busy = ctl.busy + ctl.jobs.qsize()
            quiet = ctl.status in ("Ready",) or ctl.status.startswith(("Will record", "Recording "))
            self.stat.setStringValue_(("" if quiet else ctl.status)
                                      + (f" ({busy} processing)" if busy > 1 else ""))
            self.msg.setStringValue_(f"{fmt_ago(ctl.claude_msg_at)} · {ctl.claude_msg}"
                                     if ctl.claude_msg and ctl.claude_msg_at else
                                     ctl.claude_msg or "Waiting for your first batch")
            self.msg.setTextColor_(K.NSColor.labelColor() if ctl.claude_msg else K.NSColor.tertiaryLabelColor())
            self.msg.setToolTip_(ctl.claude_msg)

            hist = list(ctl.history)[:4]
            for i, (ic, lab) in enumerate(zip(self.hist_icons, self.hist)):
                if i >= len(hist):
                    ic.setHidden_(True)
                    self.hist_cache.pop((i, "text"), None)
                    lab.setStringValue_("Nothing sent yet" if i == 0 else "")
                    lab.setFrameOrigin_(K.NSMakePoint(12 if i == 0 else 30, lab.frame().origin.y))
                    continue
                h = hist[i]
                st = h["state"]
                if st.startswith("→"):
                    sym, tint, what = "checkmark.circle.fill", K.NSColor.systemGreenColor(), st[2:].replace("Claude · ", "").replace("agent · ", "")
                elif st.startswith("processing"):
                    sym, tint, what = "clock", K.NSColor.secondaryLabelColor(), "processing…"
                elif st.startswith("skipped"):
                    sym, tint, what = "minus.circle", K.NSColor.tertiaryLabelColor(), "skipped, nothing said"
                else:
                    sym, tint, what = "exclamationmark.triangle.fill", K.NSColor.systemYellowColor(), "failed"
                ic.setHidden_(False)
                lab.setFrameOrigin_(K.NSMakePoint(30, lab.frame().origin.y))
                # caches live on self: AppKit's own views do not take Python attributes
                if self.hist_cache.get((i, "sym")) != sym:  # building symbol images on every refresh is slow
                    self.hist_cache[(i, "sym")] = sym
                    ic.setImage_(symbol(sym, 11))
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
            took = now() - t
            if took > 0.05 and t - self.slow_logged > 10:  # a slow refresh delays the next click
                self.slow_logged = t
                log("slow ui refresh", ms=round(took * 1000))


    # -- HTTP API ---------------------------------------------------------------------------
    def shutdown():
        ctl.shutdown()
        K.NSApp.terminate_(None)

    Handler = api_handler(ctl, lambda: AppHelper.callAfter(shutdown))

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"makethisbigger already running on port {PORT}", file=sys.stderr)
        log("app start aborted: port in use", port=PORT)
        sys.exit(1)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    app = K.NSApplication.sharedApplication()
    app.setActivationPolicy_(K.NSApplicationActivationPolicyAccessory)
    app.setApplicationIconImage_(logo_image(256, tile=True))  # shown in the app's dialogs
    ui = MakeThisBiggerUI.alloc().init().build()
    ctl.update_screens(all_screens())
    start_id = screen_info(ui.panel.screen() or K.NSScreen.mainScreen())["id"]
    try:  # remember the last picked screen across restarts (if still connected)
        st = json.loads((HOME / "state.json").read_text())
        saved = st.get("screen_id")
        if "screen_id" in st and saved is None:
            start_id = None
        elif any(x["id"] == saved for x in ctl.screens):
            start_id = saved
    except (OSError, ValueError):
        pass
    ctl.screen = next((x for x in ctl.screens if x["id"] == start_id), None)
    timer = K.NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(1 / 30, ui, "tick:", None, True)
    K.NSRunLoop.currentRunLoop().addTimer_forMode_(timer, K.NSRunLoopCommonModes)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: shutdown())
    print(f"makethisbigger running · http://127.0.0.1:{PORT} · data in {HOME} · log {LOG}", flush=True)
    log("app started", pid=os.getpid(), build=BUILD, screen=ctl.screen and ctl.screen["label"],
        audio=default_audio_device())
    app.run()


# --------------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------------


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
SHORTCUT_ACTIONS = ("record", "send")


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
        status = self.lib.RegisterEventHotKey(key, flags, self.HotKeyID(int.from_bytes(b"mtbg", "big"), number),
                                              self.lib.GetApplicationEventTarget(), 0, self.ct.byref(ref))
        if status != 0:
            return f"the shortcut {text} is taken by another app or the system (status {status})"
        self.refs[action] = ref
        return None


# -- the agent skill: SKILL.md tells a coding agent how to work with makethisbigger ---------------------
SKILL_SOURCE = Path(os.path.realpath(__file__)).parent / "skill" / "SKILL.md"
SKILL_HOMES = {  # where coding agents read personal skills from
    "claude": (Path.home() / ".claude" / "skills", "Claude Code", (".claude",)),
    "agents": (Path.home() / ".agents" / "skills", "Codex, Gemini CLI, opencode and others (~/.agents/skills)",
               (".agents", ".codex", ".gemini", ".config/opencode", ".cursor")),
}
SKILL_NAME = "visual"  # what the skill is called in a coding agent: /visual
OLD_SKILL_NAMES = ("makethisbigger", "screenfeed")  # the skill's earlier names (until November 2026)


def skill_status() -> list[dict]:
    """For every place a coding agent reads skills from: is the skill there, and is it this version?
    state: "current", "outdated" (differs from this version: older, or edited, or a skill of an earlier name
    is still next to it), "old name" (only a skill of an earlier name is there) or "missing".
    agent_found: one of the agents reading that place is set up."""
    want = SKILL_SOURCE.read_bytes() if SKILL_SOURCE.exists() else None
    out = []
    for key, (home, agents, marks) in SKILL_HOMES.items():
        path = home / SKILL_NAME / "SKILL.md"
        olds = [home / n for n in OLD_SKILL_NAMES if (home / n / "SKILL.md").exists()]
        if path.exists():
            state = "current" if want is not None and path.read_bytes() == want and not olds else "outdated"
        else:
            state = "old name" if olds else "missing"
        out.append({"target": key, "agents": agents, "path": str(path), "state": state,
                    "old": str(olds[0]) if olds else None,
                    "agent_found": any((Path.home() / m).is_dir() for m in marks)})
    return out


def skill_problem() -> str | None:
    """What is wrong with the installed skill, as one short sentence; None when an agent can use it."""
    states = skill_status()
    if any(s["state"] in ("outdated", "old name") for s in states):
        return "The agent skill is outdated: update it, then let your agent read it again"
    if not any(s["state"] == "current" for s in states):
        return "The agent skill is not installed: your coding agent does not know makethisbigger yet"
    return None


def skill_install(target: str | None = None) -> list[str]:
    """Install or update the skill and return what was done. Without a target: wherever it (or a skill of an
    earlier name) is installed, and for every agent found on this machine. A target is "claude", "agents"
    or a skills folder. A copy that differs is kept in the data folder before it is replaced."""
    if not SKILL_SOURCE.exists():
        raise RuntimeError(f"{SKILL_SOURCE} is missing")
    if target in SKILL_HOMES:
        homes = [SKILL_HOMES[target][0]]
    elif target:
        homes = [Path(target).expanduser()]
    else:
        homes = [SKILL_HOMES[s["target"]][0] for s in skill_status() if s["state"] != "missing" or s["agent_found"]]
    keep, done = HOME / "skill-previous", []

    def set_aside(path: Path, name: str) -> None:
        keep.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, keep / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}.md")

    for home in homes:
        dest = home / SKILL_NAME / "SKILL.md"
        if dest.exists() and dest.read_bytes() == SKILL_SOURCE.read_bytes():
            done.append(f"already current: {dest}")
        else:
            if dest.exists():
                set_aside(dest, f"{home.parent.name.lstrip('.')}-{SKILL_NAME}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SKILL_SOURCE, dest)
            done.append(f"installed: {dest}")
        for old in (home / n for n in OLD_SKILL_NAMES):  # a skill of an earlier name would be a second, older copy
            if not (old / "SKILL.md").exists():
                continue
            if [p.name for p in old.iterdir() if p.name != ".DS_Store"] == ["SKILL.md"]:
                set_aside(old / "SKILL.md", f"{home.parent.name.lstrip('.')}-{old.name}")
                shutil.rmtree(old)
                done.append(f"removed the old skill: {old} (kept in {keep})")
            else:
                done.append(f"left alone, it holds more than SKILL.md: {old} (remove it yourself)")
    return done


def cmd_skill(argv: list[str]) -> None:
    sub = argv[2] if len(argv) > 2 else "status"
    if sub == "show":
        print(SKILL_SOURCE.read_text())
        return
    if sub == "install":
        for line in skill_install(argv[3] if len(argv) > 3 else None) or ["no coding agent found: name a target, "
                                                                           "e.g. makethisbigger skill install claude"]:
            print(line)
        return
    if sub != "status":
        sys.exit("usage: makethisbigger skill [status | install [claude | agents | <skills folder>] | show]")
    for s in skill_status():
        note = "" if s["state"] != "missing" or s["agent_found"] else " (no such agent found here)"
        print(f"{s['state']:9}  {s['agents']}: {s['path'].replace(str(Path.home()), '~', 1)}{note}")
    problem = skill_problem()
    if problem:
        print(f"{problem}. Run: makethisbigger skill install")
        sys.exit(1)
    print("The skill is active: an agent that reads one of the current copies can use makethisbigger.")


def running() -> bool:
    try:
        api("GET", "/status", timeout=1)
        return True
    except Exception:
        return False


def cmd_launch() -> None:
    if running():
        print("makethisbigger already running")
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
        sys.exit(f"makethisbigger did not come up, see {HOME / 'app.log'}")
    for _ in range(25):  # the widget refreshes 30 times a second once it is up
        age = ui_tick_age()
        if age is not None and age < 2:
            print(f"makethisbigger running (log: {HOME / 'app.log'}, actions: {LOG})")
            return
        time.sleep(0.2)
    sys.exit(f"makethisbigger is up but its widget does not refresh, see {LOG} and {HOME / 'app.log'}")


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


def cmd_watch(once: bool = False) -> None:
    """One stdout line per ready batch or error. Remembers what it already printed. once: end after the
    next batch or error line (for agents that can only wait for a command to finish)."""
    cursor = HOME / "watch.cursor"
    HOME.mkdir(parents=True, exist_ok=True)
    READY.touch()
    seen = int(cursor.read_text() or 0) if cursor.exists() else len(READY.read_text().splitlines())
    alive, last_check, frozen, idle_since = running(), 0.0, False, None
    print(f"MAKETHISBIGGER watching (app {'running' if alive else 'NOT running'})", flush=True)
    if any(s["state"] in ("outdated", "old name") for s in skill_status()):
        print("MAKETHISBIGGER NOTE the installed skill is outdated: run `makethisbigger skill install`, then read "
              "the skill again", flush=True)
    while True:
        lines = READY.read_text().splitlines()
        for line in lines[seen:]:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("error"):
                print(f"MAKETHISBIGGER ERROR batch {e.get('batch', '-')}: {e['error']}", flush=True)
            elif e.get("timeline"):
                print(f"MAKETHISBIGGER BATCH {e['batch']} ready ({e['seconds']}s, {e['moments']} moments): "
                      f"{e['timeline']} :: \"{e['speech'][:160]}\"", flush=True)
        if len(lines) != seen:
            seen = len(lines)
            cursor.write_text(str(seen))
            if once:
                return
        if time.time() - last_check > 5:
            # The Mac slept if this loop itself stood still: the widget did not refresh then either.
            slept = time.time() - last_check > 15 and last_check > 0
            last_check = time.time()
            ok = running()
            if alive and not ok:
                print("MAKETHISBIGGER app stopped running (watch exits)", flush=True)
                return
            alive = ok
            # Nothing can arrive while no screen is picked and nothing is recorded, unsent or in the works: after a
            # while the watch ends instead of being re-armed for hours. Picking a screen is when to re-arm it.
            if ok and watch_idle():
                idle_since = idle_since or time.time()
                if time.time() - idle_since > WATCH_IDLE_EXIT:
                    print(f"MAKETHISBIGGER idle: no screen selected and nothing unsent for {WATCH_IDLE_EXIT // 60} min "
                          "(watch exits; re-arm when a screen is picked)", flush=True)
                    return
            else:
                idle_since = None
            age = ui_tick_age() if ok else None
            if slept:
                age = None
            if age is not None and age > 10 and not frozen:
                frozen = True  # the widget stopped refreshing: clicks may go unseen
                print(f"MAKETHISBIGGER ERROR widget not refreshing for {age:.0f}s (see {LOG})", flush=True)
            elif age is not None and age < 2:
                frozen = False
        time.sleep(0.5)


def main(argv: list[str]) -> None:
    cmd = argv[1] if len(argv) > 1 else "help"
    try:
        if cmd == "app":
            return run_app()
        if cmd in ("launch", "watch"):  # run by Claude from the repository it works in
            remember_workdir()
        if cmd == "launch":
            return cmd_launch()
        if cmd == "watch":
            return cmd_watch(once="--once" in argv)
        if cmd == "skill":
            return cmd_skill(argv)
        cmd = {"pause": "stop", "resume": "start"}.get(cmd, cmd)
        if cmd in ("start", "stop", "toggle", "send", "discard"):
            r = api("POST", f"/{cmd}")
        elif cmd in ("languages", "language", "lang"):
            if len(argv) > 2:
                value = argv[2].strip().lower()
                if value not in ("auto", "any") and not re.fullmatch(r"[a-z]{2,3}(,[a-z]{2,3})*", value.replace(" ", "")):
                    sys.exit("usage: makethisbigger languages <codes, e.g. en,de | auto>")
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
                    sys.exit("usage: makethisbigger deliver pr | main | branch <branch or #PR> | none")
            print(deliver_label(deliver_mode()))
            return
        elif cmd == "note":
            arg = argv[2] if len(argv) > 2 else ""
            if arg in ("on", "off", "toggle"):
                set_config("overlay_note", (not overlay_note_shown()) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: makethisbigger note [on | off | toggle]")
            print("note shown" if overlay_note_shown() else "note hidden (the frame stays)")
            return
        elif cmd == "compact":
            arg = argv[2] if len(argv) > 2 else ""
            now_compact = bool(config_value("compact", False))
            if arg in ("on", "off", "toggle"):
                set_config("compact", (not now_compact) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: makethisbigger compact [on | off | toggle]")
            print("widget compact" if config_value("compact", False) else "widget whole")
            return
        elif cmd == "shortcut":
            if len(argv) > 2:
                if argv[2] not in SHORTCUT_ACTIONS or len(argv) < 4:
                    sys.exit("usage: makethisbigger shortcut [record | send <keys, e.g. ctrl+alt+r | off>]")
                try:
                    parsed = parse_shortcut("+".join(argv[3:]))
                except ValueError as e:
                    sys.exit(str(e))
                set_config(f"shortcut_{argv[2]}", parsed[2] if parsed else "")
            for a in SHORTCUT_ACTIONS:
                print(f"{'record / pause' if a == 'record' else 'send':15} {shortcut_setting(a) or 'no shortcut'}")
            return
        elif cmd == "audio":
            arg = " ".join(argv[2:]).strip()
            names = audio_devices()
            if arg in ("default", "system"):
                set_config("audio", "")
            elif arg == "none":
                set_config("audio", "none")
            elif arg:
                hits = [n for n in names if n.lower() == arg.lower()] or [n for n in names if arg.lower() in n.lower()]
                if len(hits) != 1:
                    sys.exit(f"{'no' if not hits else 'more than one'} audio input matches {arg!r}; there are: "
                             + ", ".join(names))
                set_config("audio", hits[0])
            using = default_audio_device()
            print(f"audio input: {using}" + ("" if config_value("audio") else " (system default)"))
            for n in names:
                print(("* " if n == using else "  ") + n)
            return
        elif cmd == "ring":
            arg = argv[2] if len(argv) > 2 else ""
            if arg in ("on", "off", "toggle"):
                set_config("cursor_ring", (not cursor_ring_shown()) if arg == "toggle" else arg == "on")
            elif arg:
                sys.exit("usage: makethisbigger ring [on | off | toggle]")
            print("cursor ring on" if cursor_ring_shown() else "cursor ring off")
            return
        elif cmd == "workdir":
            if len(argv) > 2:
                path = os.path.abspath(os.path.expanduser(argv[2]))
                if not os.path.isdir(path):
                    sys.exit(f"not a directory: {path}")
                set_config("workdir", path)
            print(config_value("workdir") or "not set (makethisbigger launch / watch remember the git repository they run in)")
            return
        elif cmd == "retry":
            if len(argv) < 3 or not argv[2].isdigit():
                sys.exit("usage: makethisbigger retry <batch number>")
            r = api("POST", f"/retry?batch={int(argv[2])}")
        elif cmd == "auto":
            arg = argv[2] if len(argv) > 2 else "off"
            r = api("POST", f"/auto?seconds={0 if arg == 'off' else int(arg)}")
        elif cmd == "say":
            r = api("POST", "/say", " ".join(argv[2:]))
        elif cmd == "screens":
            r = api("GET", "/screens")
            print(f"{'*' if not any(x['selected'] for x in r['screens']) else ' '} 0: none (recording off)")
            for x in r["screens"]:
                print(f"{'*' if x['selected'] else ' '} {x['n']}: {x['label']} ({x.get('size', '')})")
            return
        elif cmd == "screen":
            which = " ".join(argv[2:])
            r = api("POST", "/screen?which=" + urllib.parse.quote(which))
        elif cmd == "status":
            r = api("GET", "/status")
        elif cmd == "quit":
            r = api("POST", "/quit")
        else:
            print(__doc__)
            return
    except urllib.error.URLError:
        sys.exit("makethisbigger is not running (start it with: makethisbigger launch)")
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv)
