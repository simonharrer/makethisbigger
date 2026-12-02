"""Tests for the parts of visual-mode.py that need no screen, microphone or widget.

    uv run --with pytest pytest tests

The data folder is a temporary one (VISUAL_MODE_HOME), so the tests never touch ~/.visual-mode.
"""

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
from pathlib import Path

import pytest

os.environ["VISUAL_MODE_HOME"] = tempfile.mkdtemp(prefix="visual-mode-test-")
os.environ.pop("OPENAI_API_KEY", None)
_spec = importlib.util.spec_from_file_location("visual_mode", Path(__file__).parent.parent / "visual-mode.py")
vm = importlib.util.module_from_spec(_spec)
sys.modules["visual_mode"] = vm
_spec.loader.exec_module(vm)


# -- what whisper makes up ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Untertitel im Auftrag des ZDF für funk, 2017",
    "Untertitel von Stephanie Geiges",
    "Untertitelung aufgrund der Amara.org-Community",
    "Subtitles by the Amara.org community",
    "Субтитры сделал DimaTorzok",
    "ご視聴ありがとうございました",
    "Vielen Dank.",
    "Thank you.",
    "[Musik]",
    "(applause)",
    "   ",
])
def test_made_up_text_is_junk(text):
    assert vm.is_junk(text)


@pytest.mark.parametrize("text", [
    "Die Untertitel hier sind zu klein.",
    "Mach die Untertitel größer",
    "Das ZDF-Logo fehlt",
    "Die Untertitel von diesem Video sind zu klein",
    "Vielen Dank, das sieht jetzt viel besser aus.",
    "Make this button bigger.",
])
def test_what_was_said_is_kept(text):
    assert not vm.is_junk(text)


def test_collapse_loops_keeps_the_first_of_three_repeats():
    res = [(0, 1, "Das ist ein Satz. Das ist ein Satz. Das ist ein Satz."), (1, 2, "Und weiter.")]
    assert vm.collapse_loops(res) == [(0, 1, "Das ist ein Satz."), (1, 2, "Und weiter.")]


def test_collapse_loops_across_segments():
    res = [(0, 1, "Hier ist ein Fehler."), (1, 2, "Hier ist ein Fehler."), (2, 3, "Hier ist ein Fehler."),
           (3, 4, "Und hier nicht.")]
    assert vm.collapse_loops(res) == [(0, 1, "Hier ist ein Fehler."), (3, 4, "Und hier nicht.")]


def test_collapse_loops_leaves_two_repeats():
    res = [(0, 1, "Das hier ist zu klein."), (1, 2, "Das hier ist zu klein.")]
    assert vm.collapse_loops(res) == res


# -- times for OpenAI's sentences -----------------------------------------------------------------------------------

def words_of(*timed):
    """("So", 0.0) pairs -> [(from, to, word)]: each word 0.3 s long, or until the next one starts."""
    return [(t, min(t + 0.3, timed[k + 1][1]) if k + 1 < len(timed) else t + 0.3, w)
            for k, (w, t) in enumerate(timed)]


def test_sentences_take_the_times_of_their_words():
    words = words_of(("So", 0.1), ("hier", 0.4), ("ist", 0.6), ("es.", 0.8),
                     ("Warum", 5.0), ("ist", 5.2), ("das", 5.4), ("so?", 5.6))
    placed, timed = vm.place_sentences([(0.0, 30.0, "So hier ist es. Warum ist das so?")], words)
    assert timed
    assert [(round(a, 1), round(b, 1), x) for a, b, x in placed] == [
        (0.1, 1.1, "So hier ist es."), (5.0, 5.9, "Warum ist das so?")]


def test_words_heard_differently_only_lose_their_own_time():
    words = words_of(("Dieses", 2.0), ("Team", 2.4), ("ist", 2.8), ("komisch", 3.0), ("eingerückt.", 3.4),
                     ("Bitte", 9.0), ("ändern.", 9.3))
    placed, timed = vm.place_sentences([(0.0, 20.0, "Dieses Thema ist seltsam eingerückt. Bitte ändern.")], words)
    assert timed
    assert (round(placed[0][0], 1), round(placed[1][0], 1)) == (2.0, 9.0)


def test_a_sentence_not_heard_stays_between_its_neighbours():
    words = words_of(("Erster", 1.0), ("Satz", 1.3), ("hier.", 1.6), ("Dritter", 8.0), ("Satz", 8.3), ("da.", 8.6))
    placed, timed = vm.place_sentences([(0.0, 10.0, "Erster Satz hier. Ganz anderes. Dritter Satz da.")], words)
    assert timed
    a, b, text = placed[1]
    assert text == "Ganz anderes."
    assert placed[0][1] <= a <= b <= placed[2][0]


def test_without_words_the_times_are_estimated():
    placed, timed = vm.place_sentences([(10.0, 20.0, "Eins zwei. Drei vier.")], [])
    assert not timed
    assert placed == [(10.0, 15.0, "Eins zwei."), (15.0, 20.0, "Drei vier.")]


def test_too_few_matching_words_estimate_too():
    words = words_of(("völlig", 1.0), ("andere", 2.0), ("Wörter", 3.0))
    placed, timed = vm.place_sentences([(0.0, 4.0, "Hier steht etwas ganz anderes.")], words)
    assert not timed
    assert placed == [(0.0, 4.0, "Hier steht etwas ganz anderes.")]


# -- cutting the sound for OpenAI -----------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_speech_pieces_cut_at_the_longest_pause(tmp_path, monkeypatch):
    monkeypatch.setattr(vm, "FFMPEG", shutil.which("ffmpeg"))
    # tone 0-14 s, a pause of 1.5 s, tone to 22.5 s, a pause of 0.5 s, tone to 40 s
    wav = tmp_path / "speech.wav"
    tone = "sine=frequency=300:sample_rate=16000"
    parts = [(tone, 14), ("anullsrc=r=16000:cl=mono", 1.5), (tone, 7), ("anullsrc=r=16000:cl=mono", 0.5),
             (tone, 17)]
    args = []
    for src, sec in parts:
        args += ["-f", "lavfi", "-t", str(sec), "-i", src]
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args, "-filter_complex",
                    f"concat=n={len(parts)}:v=0:a=1", "-ac", "1", str(wav)], check=True)
    pieces = vm.speech_pieces(wav, 40.0)
    assert len(pieces) == 2
    assert pieces[0][0] == 0.0 and 14.0 < pieces[0][1] < 15.5  # in the long pause, not the short one
    assert pieces[1] == (pieces[0][1], 40.0)


# -- shortcuts ----------------------------------------------------------------------------------------------------

def test_parse_shortcut():
    code, flags, text = vm.parse_shortcut("Alt + Ctrl + R")
    assert (code, text) == (vm.KEY_CODES["r"], "ctrl+alt+r")
    assert flags == vm.KEY_MODIFIERS["ctrl"] | vm.KEY_MODIFIERS["alt"]
    assert vm.parse_shortcut("f13")[2] == "f13"
    assert vm.parse_shortcut("off") is None
    assert vm.parse_shortcut("") is None


@pytest.mark.parametrize("text", ["r", "ctrl+ä", "hyper+r"])
def test_parse_shortcut_refuses(text):
    with pytest.raises(ValueError):
        vm.parse_shortcut(text)


# -- a batch: timeline and the widget's batch window ----------------------------------------------------------------

T0 = 1_800_000_000.0


def a_batch(folder: Path) -> dict:
    frames = folder / "frames"
    return {
        "no": 7, "t0": T0, "t1": T0 + 30, "deliver": {"mode": "pr"},
        "info": ["- Recorded: 0:30", "- Transcribed with Whisper Large v3 turbo, on this Mac"],
        "transcribed_with": "Whisper Large v3 turbo, on this Mac",
        # whisper cuts a long sentence into lines: the window shows it whole again
        "speech": [[T0 + 2, T0 + 4, "Dieser Knopf ist viel"], [T0 + 4, T0 + 6, "zu klein."],
                   [T0 + 9, T0 + 11, "Und hier fehlt ein Titel."]],
        "moments": [
            {"t": T0 + 3, "kind": "point", "speech": 0, "dwell": 1.2, "app": "Safari",
             "img": {"pt": [100, 200], "on_screen": True, "zoom": str(frames / "m01_zoom.jpg"),
                     "full": str(frames / "m01_full.jpg")}},
            {"t": T0 + 20, "kind": "click", "speech": None, "dwell": 0, "app": "Safari", "no_change": True,
             "img": {"pt": [5, 5], "on_screen": True, "full": str(frames / "m02_full.jpg")}},
            {"t": T0 + 29, "kind": "end", "speech": None, "dwell": 0, "app": "",
             "img": {"pt": None, "on_screen": False, "full": str(frames / "m03_full.jpg")}},
        ],
    }


def test_timeline_md():
    md = vm.timeline_md(a_batch(Path("/b/0007")))
    assert md.startswith("# visual-mode batch 7\n")
    assert '- [0:02] SAID: "Dieser Knopf ist viel"' in md
    assert "  - point @ 0:03 · cursor at (100, 200) pt · rested 1.2s · app: Safari" in md
    assert "    zoom: /b/0007/frames/m01_zoom.jpg" in md
    assert "- [0:20] CLICK" in md and "no visible change on screen" in md
    assert "- [0:29] END STATE" in md and "cursor not recorded" in md
    assert "- Deliver:" in md
    assert md.rstrip().endswith("Dieser Knopf ist viel zu klein. Und hier fehlt ein Titel.")


def test_timeline_md_for_a_chat_leaves_out_deliver():
    md = vm.timeline_md(a_batch(Path("/b/0007")), refs=lambda img: ["[frame]"], paste=True)
    assert "- Deliver:" not in md and "one attached image" in md and "    [frame]" in md


def test_batch_summary():
    d = vm.BATCHES / "0007-20270115-100000"
    d.mkdir(parents=True)
    (d / "batch.json").write_text(json.dumps(a_batch(d)))
    (d / "timeline.md").write_text("…")
    s = vm.batch_summary(7)
    assert s["model"] == "Transcribed with Whisper Large v3 turbo, on this Mac"
    assert s["speech"] == [("0:02", "Dieser Knopf ist viel zu klein."), ("0:09", "Und hier fehlt ein Titel.")]
    assert [(i["at"], i["text"], len(i["shots"])) for i in s["items"]] == [
        ("0:02", "Dieser Knopf ist viel zu klein.", 1), ("0:09", "Und hier fehlt ein Titel.", 0),
        ("0:20", "", 1), ("0:29", "", 1)]
    assert s["timeline"] and not s["again"]
    assert "Recorded: 0:30" in s["head"]


def test_an_outcome_with_its_pull_request():
    o = vm.make_outcome("done", "Header aligned https://github.com/acme/shop/pull/123")
    assert o["pr"] == "https://github.com/acme/shop/pull/123" and o["text"] == "Header aligned"
    assert vm.outcome_label(o) == "PR #123 · Header aligned"
    assert vm.outcome_label(vm.make_outcome("working", "reading")) == "implementing… · reading"
    assert vm.outcome_label(vm.make_outcome("failed")) == "not done"
    with pytest.raises(ValueError):
        vm.make_outcome("finished")
    with pytest.raises(ValueError):
        vm.make_outcome("done", pr="javascript:alert(1)")


def test_an_outcome_shows_on_the_row_and_in_the_batch_window():
    d = vm.BATCHES / "0008-20270115-110000"
    d.mkdir(parents=True)
    ctl = Widget()
    ctl.lock, ctl.history = vm.threading.RLock(), vm.deque([{"batch": 8, "state": "→ agent · 2 screenshots"}])
    r = vm.Controller.set_outcome(ctl, 8, "done", "Button bigger", "https://github.com/acme/shop/pull/9")
    assert r["ok"] and ctl.history[0]["outcome"]["pr"].endswith("/pull/9")
    assert ctl.claude_msg == "Batch 8: PR #9 · Button bigger"
    assert vm.batch_summary(8)["outcome"]["text"] == "Button bigger"
    assert not vm.Controller.set_outcome(ctl, 998, "done")["ok"]


SCREENS = [{"id": 1, "label": "Built-in"}, {"id": 2, "label": "LG"}, {"id": 3, "label": "Dell"}]


def a_screen_controller(selected, recording=False):
    ctl = Widget()
    ctl.lock, ctl.screens, ctl.screen, ctl.recording, ctl.status = vm.threading.RLock(), SCREENS, selected, recording, ""
    ctl.flash_until, ctl.paused = 0.0, []
    ctl._pause_for_gone_screen = lambda status: ctl.paused.append(status)
    return ctl


def test_a_screen_is_selected_from_the_start():
    ctl = a_screen_controller(None)
    vm.Controller.update_screens(ctl, SCREENS, prefer=2)
    assert ctl.screen["id"] == 2


def test_an_unplugged_screen_is_replaced_by_the_widgets():
    ctl = a_screen_controller(SCREENS[1])
    vm.Controller.update_screens(ctl, [SCREENS[0], SCREENS[2]], prefer=3)
    assert ctl.screen["id"] == 3 and ctl.flash_until > 0 and not ctl.paused
    vm.Controller.update_screens(ctl, [SCREENS[0]], prefer=None)
    assert ctl.screen["id"] == 1


def test_a_recording_of_an_unplugged_screen_pauses():
    ctl = a_screen_controller(SCREENS[1], recording=True)
    vm.Controller.update_screens(ctl, [SCREENS[0]])
    vm.time.sleep(0.1)
    assert ctl.screen["id"] == 1 and ctl.paused and "recording paused" in ctl.paused[0]


def test_no_screen_cannot_be_picked():
    ctl = a_screen_controller(SCREENS[0])
    assert not vm.Controller.select_screen(ctl, "none")["ok"] and ctl.screen["id"] == 1


def test_batch_summary_of_a_missing_batch():
    assert vm.batch_summary(999, "processing")["note"] == "Processing…"
    assert vm.batch_summary(999)["note"] == "This batch is gone (deleted)"


# -- OpenAI: refusals that stop it until the key changes -------------------------------------------------------------

def refuse(code, body):
    def urlopen(*a, **k):
        raise urllib.error.HTTPError(vm.OPENAI_URL, code, "refused", {}, io.BytesIO(json.dumps(body).encode()))
    return urlopen


@pytest.fixture
def a_key(monkeypatch, tmp_path):
    key = {"value": "sk-test-one"}
    monkeypatch.setattr(vm, "openai_key", lambda: key["value"])
    wav = tmp_path / "x.wav"
    wav.write_bytes(b"RIFF")
    yield key, wav
    vm.OPENAI_BLOCK.unlink(missing_ok=True)


def test_no_credits_is_a_refusal(monkeypatch, a_key):
    _, wav = a_key
    monkeypatch.setattr(vm.urllib.request, "urlopen", refuse(429, {"error": {
        "message": "You have no credits remaining.", "code": "insufficient_quota"}}))
    with pytest.raises(vm.OpenAIRefused) as e:
        vm.openai_request(wav, [], "")
    assert e.value.reason == "no credits left"
    assert "You have no credits remaining." in str(e.value)


def test_a_wrong_key_is_a_refusal(monkeypatch, a_key):
    _, wav = a_key
    monkeypatch.setattr(vm.urllib.request, "urlopen", refuse(401, {"error": {"message": "Incorrect API key"}}))
    with pytest.raises(vm.OpenAIRefused) as e:
        vm.openai_request(wav, [], "")
    assert e.value.reason == "the key is not valid"


def test_a_busy_openai_is_not_a_refusal(monkeypatch, a_key):
    _, wav = a_key
    monkeypatch.setattr(vm.urllib.request, "urlopen", refuse(429, {"error": {
        "message": "Rate limit reached", "code": "rate_limit_exceeded"}}))
    with pytest.raises(RuntimeError) as e:
        vm.openai_request(wav, [], "")
    assert not isinstance(e.value, vm.OpenAIRefused)


def test_blocked_until_the_key_changes(monkeypatch, a_key):
    key, _ = a_key
    monkeypatch.setattr(vm, "picked_speech", lambda: "openai")
    vm.block_openai("no credits left")
    assert vm.openai_blocked() == "no credits left"
    assert vm.speech_service() == "whisper"
    assert "sk-test" not in vm.OPENAI_BLOCK.read_text()  # only a fingerprint of the key is written down
    key["value"] = "sk-test-two"
    assert vm.openai_blocked() == ""
    assert vm.speech_service() == "openai"


def test_unblocked_by_a_test_that_works(monkeypatch, a_key):
    monkeypatch.setattr(vm, "openai_request", lambda *a: ("", None))
    vm.block_openai("no credits left")
    if shutil.which("ffmpeg"):
        monkeypatch.setattr(vm, "FFMPEG", shutil.which("ffmpeg"))
        assert vm.openai_test()[0]
        assert vm.openai_blocked() == ""


# -- words that point ---------------------------------------------------------------------------------------------

def test_whisper_words_joins_the_pieces_of_a_word():
    segments = [{"text": " hier ist es komisch", "tokens": [
        {"text": "[_BEG_]", "offsets": {"from": 0, "to": 0}},
        {"text": " hier", "offsets": {"from": 190, "to": 520}},
        {"text": " ist", "offsets": {"from": 520, "to": 780}},
        {"text": " kom", "offsets": {"from": 4650, "to": 4700}},
        {"text": "isch", "offsets": {"from": 4700, "to": 4920}},
        {"text": "[_TT_250]", "offsets": {"from": 5000, "to": 5000}}]}]
    assert vm.whisper_words(segments) == [(0.19, 0.52, "hier"), (0.52, 0.78, "ist"), (4.65, 4.92, "komisch")]


SPEECH = [(T0 + 0, T0 + 3, "Schau mal hier, das ist zu klein."), (T0 + 4, T0 + 6, "Und das da ist falsch."),
          (T0 + 7, T0 + 9, "Dann ist es gut.")]


def test_strong_cues_always_count():
    words = [(T0 + 0.1, T0 + 0.4, "Schau"), (T0 + 1.0, T0 + 1.3, "hier,"), (T0 + 1.5, T0 + 1.7, "das")]
    assert vm.spoken_cues(words, SPEECH, []) == [(T0 + 0.1, "schau", 0), (T0 + 1.0, "hier", 0)]


def test_weak_cues_count_only_with_a_screen_change():
    words = [(T0 + 4.8, T0 + 5.0, "da")]
    assert vm.spoken_cues(words, SPEECH, []) == []
    assert vm.spoken_cues(words, SPEECH, [{"start": T0 + 5.5}]) == [(T0 + 4.8, "da", 1)]
    assert vm.spoken_cues(words, SPEECH, [{"start": T0 + 7.0}]) == []


def test_a_cue_goes_to_the_nearest_sentence_that_has_the_word():
    speech = [(T0 + 0, T0 + 3, "Warum ist das so?"), (T0 + 3.2, T0 + 5, "Ich verstehe das ja hier.")]
    assert vm.spoken_cues([(T0 + 3.0, T0 + 3.1, "hier")], speech, []) == [(T0 + 3.0, "hier", 1)]


# -- the batch process --------------------------------------------------------------------------------------------

class Widget:
    """What Controller._process and _worker need of a Controller."""
    child = None
    quitting = False


def a_job(no):
    return {"no": no, "t0": T0, "t1": T0 + 10, "samples": [], "apps": [], "manual": False, "parts": [],
            "deliver": {"mode": "pr"}}


def test_a_batch_with_nothing_recorded_is_skipped_by_the_batch_process():
    d = vm.BATCHES / "0011-20270115-100000"
    d.mkdir(parents=True)
    result = vm.Controller._process(Widget(), a_job(11), d)
    assert result == {"batch": 11, "skipped": True, "moments": 0}
    assert not d.exists()  # the skipped batch's folder is gone, and nothing failed writing into it
    assert not list((vm.HOME / "processing").glob("*"))
    last = json.loads(vm.READY.read_text().splitlines()[-1])
    assert last["batch"] == 11 and last["skipped"] == "nothing recorded"


def test_a_batch_the_process_could_not_make_fails():
    d = vm.BATCHES / "0012-20270115-100000"
    d.mkdir(parents=True)
    job = dict(a_job(12), manual=True)  # sent by hand: nothing recorded is an error, not a skip
    with pytest.raises(vm.BatchFailed, match="no recorded video"):
        vm.Controller._process(Widget(), job, d)
    assert not list((vm.HOME / "processing").glob("*"))


def test_quitting_leaves_the_batch_for_the_next_start(monkeypatch):
    widget = Widget()
    widget.quitting, widget.busy, widget.jobs = True, 0, vm.queue.Queue()
    widget.lock, widget.status = vm.threading.Lock(), ""
    consumed, emitted = [], []
    widget._consume = consumed.append
    monkeypatch.setattr(vm, "emit", emitted.append)
    monkeypatch.setattr(vm, "keep_raw", lambda *a: pytest.fail("keep_raw while quitting"))

    tried = vm.threading.Event()

    def stopped(job, d):
        tried.set()
        raise vm.BatchFailed("the batch process ended with code -15 (see app.log)")

    widget._process = stopped
    widget._parts = lambda job: []
    job = dict(a_job(13), entry={"state": "processing"})
    widget.jobs.put(job)
    worker = vm.threading.Thread(target=vm.Controller._worker, args=(widget,), daemon=True)
    worker.start()
    assert tried.wait(5)
    for _ in range(50):
        if widget.busy == 0:
            break
        vm.time.sleep(0.05)
    assert consumed == [] and emitted == []  # no error for the agent, and the chunks stay for the next start
    assert not list(vm.BATCHES.glob("0013-*"))  # its half-made folder is gone


# -- the local API is for the command line only ---------------------------------------------------------------------

@pytest.fixture
def api_server():
    class Ctl:
        started = 0

        def start(self):
            self.started += 1
            return {"ok": True}

        def state(self):
            return {"ok": True, "recording": False}

    ctl = Ctl()
    server = vm.ThreadingHTTPServer(("127.0.0.1", 0), vm.api_handler(ctl, lambda: None))
    vm.threading.Thread(target=server.serve_forever, daemon=True).start()
    yield ctl, server.server_address[1]
    server.shutdown()


def ask(port, path, method="GET", headers=None):
    req = vm.urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=b"" if method == "POST" else None,
                                    method=method, headers=headers or {})
    try:
        with vm.urllib.request.urlopen(req, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_the_command_line_may_start_a_recording(api_server):
    ctl, port = api_server
    assert ask(port, "/start", "POST") == 200 and ctl.started == 1
    assert ask(port, "/status") == 200


@pytest.mark.parametrize("headers", [
    {"Origin": "https://evil.example"},                   # fetch() from a web page
    {"Origin": "null"},                                    # a sandboxed page or a file
    {"Sec-Fetch-Site": "cross-site"},                      # a browser's request without Origin
    {"Host": "evil.example:47811"},                        # DNS rebinding: the page's own name, our address
])
def test_a_web_page_may_not(api_server, headers):
    ctl, port = api_server
    assert ask(port, "/start", "POST", headers) == 403
    assert ask(port, "/status", headers=headers) == 403
    assert ctl.started == 0


# -- batch videos ----------------------------------------------------------------------------------------------------

def test_a_video_whose_time_is_up_is_deleted():
    old, new = vm.BATCHES / "0020-20270101-100000", vm.BATCHES / "0021-20270101-110000"
    for d, until in ((old, vm.now() - 60), (new, vm.now() + 3600)):
        d.mkdir(parents=True)
        (d / "video-0.mkv").write_bytes(b"video")
        (d / "video.json").write_text(json.dumps({"until": until, "kept": True, "clips": [{"file": "video-0.mkv"}]}))
    vm.expire_videos()
    assert not (old / "video-0.mkv").exists() and json.loads((old / "video.json").read_text())["kept"] is False
    assert (new / "video-0.mkv").exists()


# -- the microphone -------------------------------------------------------------------------------------------------

@pytest.fixture
def mics(monkeypatch):
    """Connected inputs and the system's input, as the test sets them; the pick is reset afterwards."""
    state = {"names": ["MacBook Pro Microphone"], "system": "MacBook Pro Microphone"}
    monkeypatch.setattr(vm, "audio_devices", lambda: list(state["names"]))
    monkeypatch.setattr(vm, "system_audio_device", lambda: state["system"])
    yield state
    vm.set_config("audio", "")


def test_a_connected_microphone_is_fine(mics):
    vm.set_config("audio", "MacBook Pro Microphone")
    assert vm.mic_problem() is None
    vm.set_config("audio", "none")  # no sound, on purpose
    assert vm.mic_problem() is None


def test_a_microphone_that_is_not_connected_is_named_with_what_records_instead(mics):
    vm.set_config("audio", "USB Advanced Audio Device")
    assert vm.mic_problem() == ("Microphone “USB Advanced Audio Device” is not connected: recording uses "
                                "MacBook Pro Microphone")
    assert vm.default_audio_device() == "MacBook Pro Microphone"
    mics["names"], mics["system"] = [], "none"
    assert vm.mic_problem().endswith("is not connected: nothing you say is recorded")


def test_no_microphone_at_all(mics):
    mics["names"], mics["system"] = [], "none"
    assert vm.mic_problem() == "No microphone is connected: nothing you say is recorded"


class Recording(Widget):
    def __init__(self, audio):
        self.lock, self.recording, self.screen = vm.threading.Lock(), True, {"label": "Studio Display"}
        self.rec = type("Rec", (), {"audio": audio})()
        self.replaced = []
        self.status = ""

    def _replace_recorder(self, reason):
        self.replaced.append(reason)

    def state(self):
        return {"ok": True, "status": self.status}


def test_picking_another_microphone_while_recording_switches_at_once(mics):
    mics["names"] = ["MacBook Pro Microphone", "AirPods"]
    widget = Recording("MacBook Pro Microphone")
    state = vm.Controller.select_mic(widget, "AirPods")
    assert widget.replaced == ["microphone switch"]
    assert state["status"] == "Recording Studio Display · mic: AirPods"
    assert vm.config_value("audio") == "AirPods"


def test_picking_the_microphone_in_use_does_not_restart_the_recorder(mics):
    widget = Recording("MacBook Pro Microphone")
    vm.Controller.select_mic(widget, "")  # the system's input, which is the one in use
    assert widget.replaced == []


# -- batch numbers ---------------------------------------------------------------------------------------------------

def test_batch_numbers_never_repeat():
    first = vm.take_batch_number()
    d = vm.BATCHES / f"{first:04d}-20270101-120000"
    d.mkdir(parents=True)
    vm.shutil.rmtree(d)  # skipped: its folder is gone
    assert vm.take_batch_number() == first + 1
    assert vm.last_batch_number() == first + 1


def test_a_batch_folder_beyond_the_counter_counts():
    last = vm.last_batch_number()
    (vm.BATCHES / f"{last + 5:04d}-20270101-130000").mkdir(parents=True)
    assert vm.take_batch_number() == last + 6


def test_without_the_counter_the_batch_events_count():
    last = vm.take_batch_number()
    with vm.READY.open("a") as f:  # a batch that was skipped long ago: only its event is left
        f.write(json.dumps({"batch": last + 40, "skipped": "no speech", "t": 0}) + "\n")
    vm.BATCH_COUNTER.unlink()
    assert vm.take_batch_number() == last + 41


# -- a quiet voice ---------------------------------------------------------------------------------------------------

def tone(path: Path, db: float, seconds: float = 1.0, silence: float = 4.0) -> Path:
    """A 16 kHz sound file: a tone whose level (RMS) is db, then silence."""
    amplitude = 10 ** ((db + 3.01) / 20)  # a sine's RMS is its amplitude / √2
    subprocess.run([vm.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc={amplitude:.6f}*sin(2*PI*440*t):s=16000:d={seconds}", "-af",
                    f"apad=pad_dur={silence}", "-ac", "1", str(path)], check=True)
    return path


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_the_voice_level_ignores_the_pauses(monkeypatch, tmp_path):
    monkeypatch.setattr(vm, "FFMPEG", shutil.which("ffmpeg"))
    assert vm.voice_level(tone(tmp_path / "a.wav", -22)) == pytest.approx(-22, abs=0.5)
    assert vm.voice_level(tone(tmp_path / "b.wav", -22, seconds=0.3, silence=10)) == pytest.approx(-22, abs=0.5)
    assert vm.voice_level(tone(tmp_path / "c.wav", -91, seconds=0.1)) < -80


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_quiet_voice_is_raised_for_transcription(monkeypatch, tmp_path):
    monkeypatch.setattr(vm, "FFMPEG", shutil.which("ffmpeg"))
    quiet = tone(tmp_path / "quiet.wav", -40)
    assert vm.raise_voice(quiet, vm.voice_level(quiet)) == pytest.approx(20, abs=0.5)
    assert vm.voice_level(quiet) == pytest.approx(vm.VOICE_TARGET, abs=0.5)
    loud = tone(tmp_path / "loud.wav", -19)
    assert vm.raise_voice(loud, vm.voice_level(loud)) == 0.0
    assert vm.voice_level(loud) == pytest.approx(-19, abs=0.5)


def test_a_quiet_batch_shows_in_the_banner_while_its_microphone_is_used(monkeypatch):
    monkeypatch.setattr(vm, "quiet_voice", None)
    mic = "MacBook Pro Microphone"
    vm.note_voice({"batch": 110, "voice": {"db": -38.2, "mic": mic, "seconds": 200, "gain": 18}})
    assert vm.voice_problem(mic) == ("Batch 110: your voice was very quiet (-38 dB) on MacBook Pro Microphone. "
                                     "Speak closer or raise its input volume")
    assert vm.voice_problem("USB Advanced Audio Device") is None  # another microphone now
    vm.note_voice({"batch": 111, "retranscribed": True, "voice": {"db": -20, "mic": mic}})
    assert vm.voice_problem(mic)  # transcribing an old batch again says nothing about the microphone now
    vm.note_voice({"batch": 112, "skipped": True, "moments": 0})  # nothing recorded: no level
    assert vm.voice_problem(mic)
    vm.note_voice({"batch": 113, "voice": {"db": -21, "mic": mic}})
    assert vm.voice_problem(mic) is None


# -- playing a batch's video -----------------------------------------------------------------------------------------

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_batch_video_plays_as_mp4_and_goes_with_the_video(monkeypatch):
    monkeypatch.setattr(vm, "FFMPEG", shutil.which("ffmpeg"))
    opened = []
    monkeypatch.setattr(vm, "open_files", opened.extend)
    no = vm.take_batch_number()
    d = vm.BATCHES / f"{no:04d}-20270101-140000"
    d.mkdir(parents=True)
    subprocess.run([vm.FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=320x200:d=1:r=5",
                    "-f", "lavfi", "-i", "sine=d=1", "-c:v", "libx264", "-c:a", "aac", "-shortest",
                    str(d / "video-0.mkv")], check=True)
    (d / "video.json").write_text(json.dumps({"until": vm.now() + 60, "kept": True, "clips": [{"file": "video-0.mkv"}]}))
    assert vm.play_batch_video(no) == [d / "video-0.mp4"]
    assert opened == [d / "video-0.mp4"] and (d / "video-0.mp4").stat().st_size > 0
    (d / "video.json").write_text(json.dumps({"until": vm.now() - 1, "kept": True, "clips": [{"file": "video-0.mkv"}]}))
    vm.expire_videos()
    assert not (d / "video-0.mkv").exists() and not (d / "video-0.mp4").exists()
    with pytest.raises(RuntimeError, match="keeps no video"):
        vm.play_batch_video(no)


# -- voice processing ------------------------------------------------------------------------------------------------

def test_voice_processing_only_for_the_systems_input(monkeypatch):
    monkeypatch.setattr(vm, "WINDOWS", False)
    monkeypatch.setitem(vm.VOICE, "ready", True)
    monkeypatch.setitem(vm.VOICE, "failed", None)
    vm.set_config("voice_processing", False)
    assert vm.voice_problem_for("USB Advanced Audio Device", "MacBook Pro Microphone") is None  # off: nothing to say
    vm.set_config("voice_processing", True)
    try:
        assert vm.voice_problem_for("MacBook Pro Microphone", "MacBook Pro Microphone") is None
        assert vm.voice_problem_for("none", "MacBook Pro Microphone") is None
        assert "needs the system's input (MacBook Pro Microphone)" in vm.voice_problem_for(
            "USB Advanced Audio Device", "MacBook Pro Microphone")
        monkeypatch.setitem(vm.VOICE, "failed", "vmvoice: voice processing is not available")
        assert vm.voice_problem_for("MacBook Pro Microphone", "MacBook Pro Microphone").startswith(
            "voice processing failed")
    finally:
        vm.set_config("voice_processing", False)


# -- recording the call ----------------------------------------------------------------------------------------------

def test_the_call_heard_by_the_microphone_is_dropped():
    call = [(2.0, 5.0, "Please make the orders table wider and sort it by date.")]
    mine = [(2.1, 5.2, "Please make the order wider and sorted by data."),  # the speakers, heard by the microphone
            (2.5, 4.0, "Yes, and the header in bold."),  # said at the same time: kept
            (30.0, 33.0, "Please make the orders table wider.")]  # said again later, by the user: kept
    assert vm.drop_echoes(mine, call) == mine[1:]


def test_call_lines_are_marked_in_the_timeline_and_the_window(tmp_path, monkeypatch):
    t0 = 1_800_000_000.0
    b = {"no": 7, "t0": t0, "t1": t0 + 20, "info": [], "deliver": {"mode": "none"}, "moments": [],
         "speech": [[t0 + 1, t0 + 3, "Make this wider."], [t0 + 4, t0 + 6, "And sort it by date,"],
                    [t0 + 6, t0 + 8, "please."], [t0 + 9, t0 + 10, "Will do."]],
         "calls": [1, 2]}
    md = vm.timeline_md(b)
    assert '- [0:01] SAID: "Make this wider."' in md
    assert '- [0:04] CALL: "And sort it by date,"' in md and '- [0:06] CALL: "please."' in md
    assert '- [0:09] SAID: "Will do."' in md
    d = vm.BATCHES / "0007-20270101-150000"
    d.mkdir(parents=True)
    (d / "batch.json").write_text(json.dumps(b))
    assert vm.batch_summary(7)["speech"] == [("0:01", "Make this wider."), ("0:04", "Call: And sort it by date, please."),
                                             ("0:09", "Will do.")]


# -- the changelog ---------------------------------------------------------------------------------------------------

def test_the_version_has_a_changelog_entry_and_the_page_builds(tmp_path):
    root = Path(__file__).parent.parent
    version = json.loads((root / "plugins/visual-mode/.claude-plugin/plugin.json").read_text())["version"]
    assert f"\n## {version} (" in (root / "CHANGELOG.md").read_text(), f"CHANGELOG.md has no entry for {version}"
    subprocess.run([sys.executable, str(root / "site/build-changelog.py"), str(tmp_path)], check=True,
                   capture_output=True)
    page = (tmp_path / "changelog/index.html").read_text()
    assert f'id="v{version.replace(".", "-")}"' in page and "<code>visual-mode call on</code>" in page


def test_voice_processing_and_the_call_are_on_by_default(monkeypatch):
    monkeypatch.setattr(vm, "WINDOWS", False)
    config = json.loads(vm.CONFIG.read_text()) if vm.CONFIG.exists() else {}
    for key in ("voice_processing", "call_audio"):
        config.pop(key, None)
    vm.CONFIG.write_text(json.dumps(config))
    assert vm.voice_processing() and vm.call_recording()
    vm.set_config("call_audio", False)  # turned off: stays off
    assert not vm.call_recording()
