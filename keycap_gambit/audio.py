"""Low-latency software mixers that stream raw PCM to the sound server.

Linux: talks to PulseAudio / PipeWire directly through libpulse-simple with a
~20 ms buffer, so key sounds come out the instant you type. Without it, pipes
raw PCM into pacat / pw-cat / aplay. macOS: `afplay` with small WAV files
(higher latency). Anything else, or no player found: silent, the game works.
"""

from __future__ import annotations

import array
import ctypes
import math
import ctypes.util
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

from . import synth

SR = synth.SR
LEAD = 0.02          # pipe backends: how far ahead of the clock we write
BUFFER = 0.02        # pulse backend: server-side buffer


def _stream_commands(rate: int, name: str, ch: int = 1) -> list[tuple[str, list[str]]]:
    r = str(rate)
    return [
        ("pacat", ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={r}",
                   f"--channels={ch}", "--latency-msec=20", "--client-name=keycap-gambit",
                   f"--stream-name={name}"]),
        ("pw-cat", ["pw-cat", "--playback", "--raw", "--format", "s16", "--rate", r,
                    "--channels", str(ch), "--latency", "20ms", "-"]),
        ("aplay", ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", r, "-c", str(ch),
                   "--buffer-time=40000"]),
    ]


class _SampleSpec(ctypes.Structure):
    _fields_ = [("format", ctypes.c_int), ("rate", ctypes.c_uint32), ("channels", ctypes.c_uint8)]


class _BufferAttr(ctypes.Structure):
    _fields_ = [("maxlength", ctypes.c_uint32), ("tlength", ctypes.c_uint32),
                ("prebuf", ctypes.c_uint32), ("minreq", ctypes.c_uint32),
                ("fragsize", ctypes.c_uint32)]


class _Pulse:
    """Blocking playback stream through libpulse-simple: the server paces us."""

    def __init__(self, rate: int, name: str, block: int, channels: int = 1):
        path = ctypes.util.find_library("pulse-simple") or "libpulse-simple.so.0"
        lib = ctypes.CDLL(path)
        lib.pa_simple_new.restype = ctypes.c_void_p
        lib.pa_simple_new.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
                                      ctypes.c_char_p, ctypes.POINTER(_SampleSpec), ctypes.c_void_p,
                                      ctypes.POINTER(_BufferAttr), ctypes.POINTER(ctypes.c_int)]
        lib.pa_simple_write.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t,
                                        ctypes.POINTER(ctypes.c_int)]
        lib.pa_simple_get_latency.restype = ctypes.c_uint64
        lib.pa_simple_get_latency.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
        lib.pa_simple_free.argtypes = [ctypes.c_void_p]
        spec = _SampleSpec(3, rate, channels)              # PA_SAMPLE_S16LE
        tl = int(rate * BUFFER) * 2 * channels
        attr = _BufferAttr(0xFFFFFFFF, tl, 0xFFFFFFFF, block * 2 * channels, 0xFFFFFFFF)
        err = ctypes.c_int(0)
        s = lib.pa_simple_new(None, b"keycap-gambit", 1, None, name.encode(), ctypes.byref(spec),
                              None, ctypes.byref(attr), ctypes.byref(err))
        if not s:
            raise OSError(f"pulse error {err.value}")
        self.lib, self.s = lib, s

    def write(self, data: bytes) -> None:
        err = ctypes.c_int(0)
        if self.lib.pa_simple_write(self.s, data, len(data), ctypes.byref(err)) < 0:
            raise OSError(f"pulse error {err.value}")

    def latency(self) -> float:
        err = ctypes.c_int(0)
        return self.lib.pa_simple_get_latency(self.s, ctypes.byref(err)) / 1e6

    def close(self) -> None:
        if self.s:
            self.lib.pa_simple_free(self.s)
            self.s = None


def write_wav(path: str, pcm: array.array, rate: int, channels: int = 1) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


class _Voice:
    __slots__ = ("data", "pos", "gain", "left", "right", "fade", "fade_len", "tag")

    def __init__(self, data, gain, pos=0, pan=0.0, tag=None):
        self.data = data
        self.pos = pos          # negative = starts that many samples in the future
        self.gain = gain
        # constant-power pan: -1 left .. 1 right
        a = (max(-1.0, min(1.0, pan)) + 1) * 0.25 * math.pi
        self.left = math.cos(a) * 1.4142135623730951
        self.right = math.sin(a) * 1.4142135623730951
        self.fade = 0           # samples left of a fade-out (0 = none)
        self.fade_len = 0
        self.tag = tag


class Mixer:
    """Plays overlapping sounds (``play_pcm``) on one output stream."""

    def __init__(self, rate: int = SR, enabled: bool = True, dump_path: str | None = None,
                 name: str = "keycap-gambit", start: bool = True, channels: int = 1):
        self.rate = rate
        self.channels = channels
        self._limit = 1.0       # limiter gain, recovers slowly
        self.name = name
        self.enabled = enabled
        self.sfx_vol = 1.0
        self.block = 128 if rate <= 24000 else 256
        self.backend = None
        self._lock = threading.Lock()
        self._voices: list[_Voice] = []
        self._proc = None
        self._pulse = None
        self._out = None
        self._running = False
        self._thread = None
        self._dump_path = dump_path
        self._file_mode = False
        self._tmpdir = None
        if enabled and start:
            self._start_backend()

    # ---------------------------------------------------------------- backend
    def _start_backend(self) -> None:
        if self._dump_path:
            w = wave.open(self._dump_path, "wb")
            w.setnchannels(self.channels)
            w.setsampwidth(2)
            w.setframerate(self.rate)
            self._out = w
            self.backend = "dump"
            self._start_thread()
            return
        if sys.platform.startswith("linux") or "bsd" in sys.platform:
            if not os.environ.get("KG_NO_PULSE"):
                try:
                    self._pulse = _Pulse(self.rate, self.name, self.block, self.channels)
                    self.backend = "pulse"
                    self._start_thread()
                    return
                except (OSError, AttributeError):
                    self._pulse = None
            for name, cmd in _stream_commands(self.rate, self.name, self.channels):
                if shutil.which(cmd[0]) is None:
                    continue
                try:
                    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL, bufsize=0)
                except OSError:
                    continue
                time.sleep(0.05)
                if proc.poll() is not None:
                    continue
                try:
                    import fcntl
                    fcntl.fcntl(proc.stdin.fileno(), 1031, 4096)  # F_SETPIPE_SZ
                except Exception:
                    pass
                self._proc = proc
                self.backend = name
                self._start_thread()
                return
        if sys.platform == "darwin" and shutil.which("afplay"):
            self._file_mode = True
            self.backend = "afplay"
            self._tmpdir = tempfile.mkdtemp(prefix="keycap-gambit-")
            return
        self.backend = None

    def _start_thread(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ mixer
    def _mix_extra(self, out: list, n: int) -> bool:
        """Hook for subclasses (music). Returns True if it wrote something."""
        return False

    def _mix(self, n: int) -> bytes:
        ch = self.channels
        if not self.enabled:
            with self._lock:
                self._voices = []
            return bytes(2 * n * ch)
        with self._lock:
            if not self._voices and not self._has_extra():
                self._limit = 1.0
                return bytes(2 * n * ch)
            out = [0.0] * (n * ch)
            if ch == 1:
                self._mix_extra(out, n)
            alive = []
            sv = self.sfx_vol
            for v in self._voices:
                d = v.data
                start = v.pos
                o = -start if start < 0 else 0          # where in this block it begins
                db = start if start > 0 else 0          # where in the sound we are
                count = min(n - o, len(d) - db)
                if count > 0:
                    g = v.gain * sv
                    if v.fade:                           # being stopped: ramp down
                        count = min(count, v.fade)
                        step = g / v.fade_len
                        g0 = g * v.fade / v.fade_len
                        if ch == 1:
                            for i in range(count):
                                out[o + i] += d[db + i] * (g0 - step * i)
                        else:
                            gl, gr = v.left, v.right
                            for i in range(count):
                                s_ = d[db + i] * (g0 - step * i)
                                k = 2 * (o + i)
                                out[k] += s_ * gl
                                out[k + 1] += s_ * gr
                        v.fade -= count
                        if v.fade <= 0:
                            continue
                    elif ch == 1:
                        for i in range(count):
                            out[o + i] += d[db + i] * g
                    else:
                        gl, gr = g * v.left, g * v.right
                        for i in range(count):
                            s_ = d[db + i]
                            k = 2 * (o + i)
                            out[k] += s_ * gl
                            out[k + 1] += s_ * gr
                v.pos = start + n
                if v.pos < len(d):
                    alive.append(v)
            self._voices = alive
        # soft limiter: never clip, duck the block instead and recover over ~60 ms
        peak = max(max(out), -min(out))
        lim = self._limit
        target = min(1.0, 29000.0 / peak) if peak > 0 else 1.0
        new = target if target < lim else min(1.0, lim + n / (self.rate * 0.06))
        if new < lim:                                    # attack: at once, for the whole block
            out = [x * new for x in out]
        elif lim != 1.0:                                 # release: glide back up
            step = (new - lim) / len(out)
            out = [x * (lim + step * i) for i, x in enumerate(out)]
        self._limit = new
        pcm = array.array("h", [32767 if s > 32767 else -32767 if s < -32767 else int(s) for s in out])
        return pcm.tobytes()

    def stop(self, tag, fade: float = 0.006) -> None:
        """Fade out (quickly, without a click) the voices playing with this tag."""
        with self._lock:
            for v in self._voices:
                if v.tag == tag and not v.fade:
                    if v.pos < 0:
                        v.pos = 1 << 40                  # not started yet: just drop it
                        continue
                    v.fade = v.fade_len = max(1, int(self.rate * fade))

    def _has_extra(self) -> bool:
        return False

    def _loop(self) -> None:
        n = self.block
        if self._pulse is not None:
            while self._running:
                try:
                    self._pulse.write(self._mix(n))
                except OSError:
                    self._running = False
                    self.backend = None
                    break
            return
        t0 = time.monotonic()
        written = 0
        while self._running:
            ahead = written / self.rate - (time.monotonic() - t0)
            if ahead > LEAD:
                time.sleep(min(0.005, ahead - LEAD + 0.001))
                continue
            if ahead < -0.1:
                t0 = time.monotonic() - written / self.rate
            data = self._mix(n)
            try:
                if self.backend == "dump":
                    self._out.writeframes(data)
                else:
                    self._proc.stdin.write(data)
            except (BrokenPipeError, OSError, ValueError):
                self._running = False
                self.backend = None
                break
            written += n

    # -------------------------------------------------------------------- API
    @property
    def active(self) -> bool:
        return self.enabled and self.backend is not None

    def latency(self) -> float | None:
        return self._pulse.latency() if self._pulse is not None else None

    def play_pcm(self, data: array.array, gain: float = 1.0, delay: float = 0.0, pan: float = 0.0,
                 tag=None) -> None:
        """Play a ready-made mono sound, optionally ``delay`` seconds from now, panned on stereo."""
        if not self.active:
            return
        if self._file_mode:
            if delay <= 0:
                self._play_file("pcm", data, gain)
            return
        with self._lock:
            if len(self._voices) >= 24:                  # too many: fade the oldest out
                for v in self._voices:
                    if not v.fade and v.pos >= 0:
                        v.fade = v.fade_len = int(self.rate * 0.004)
                        break
            if len(self._voices) > 40:
                self._voices.pop(0)
            self._voices.append(_Voice(data, gain, -int(delay * self.rate), pan, tag))

    def _play_file(self, name, data, gain) -> None:
        path = os.path.join(self._tmpdir, f"{name}-{id(data)}.wav")
        if not os.path.exists(path):
            write_wav(path, data, self.rate)
        vol = max(0.0, min(1.0, gain * self.sfx_vol))
        try:
            subprocess.Popen(["afplay", "-v", f"{vol:.2f}", path], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        if on and self.backend is None:
            self._start_backend()

    def close(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=0.5)
        if self._pulse is not None:
            self._pulse.close()
            self._pulse = None
        if self._proc:
            try:
                self._proc.stdin.close()
            except OSError:
                pass
            try:
                self._proc.terminate()
                self._proc.wait(timeout=1)
            except Exception:
                pass
        if self.backend == "dump" and self._out:
            self._out.close()
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)


class AudioEngine(Mixer):
    """Game sounds and looping music on top of the mixer."""

    def __init__(self, enabled: bool = True, sfx_vol: float = 0.8, music_vol: float = 0.5,
                 dump_path: str | None = None):
        super().__init__(SR, enabled, dump_path or os.environ.get("KG_AUDIO_DUMP"), "keycap-gambit",
                         start=False)
        self.sfx_vol = sfx_vol
        self.music_vol = music_vol
        self.music_scale = 1.0
        self.tracks: dict[str, array.array] = {}
        self._music = None
        self._music_name = None
        self._music_pos = 0
        self._fade = 1.0
        self._fade_target = 1.0
        self._next_music = None
        self._last_play: dict[str, float] = {}
        self.ready_music = threading.Event()
        bank = synth.build_bank()
        self.bank = {k: [synth.to_pcm(v) for v in vs] for k, vs in bank.items()}
        if enabled:
            self._start_backend()
        threading.Thread(target=self._load_music, daemon=True).start()

    def _load_music(self) -> None:
        directory = synth.cache_dir()
        try:
            os.makedirs(directory, exist_ok=True)
        except OSError:
            directory = None
        for name, fn in synth.TRACKS.items():
            data = None
            path = os.path.join(directory, name + ".raw") if directory else None
            if path and os.path.exists(path):
                data = array.array("h")
                with open(path, "rb") as f:
                    data.frombytes(f.read())
            if not data:
                data = fn().pcm()
                if path:
                    try:
                        tmp = path + f".tmp{os.getpid()}"
                        with open(tmp, "wb") as f:
                            f.write(data.tobytes())
                        os.replace(tmp, path)
                    except OSError:
                        pass
            self.tracks[name] = data
            if self._next_music == name and self._music is None:
                with self._lock:
                    self._switch_music(name)
        self.ready_music.set()

    # ------------------------------------------------------------------ music
    def _has_extra(self) -> bool:
        return self._music is not None or (self._next_music is not None and self._next_music in self.tracks)

    def _mix_extra(self, out: list, n: int) -> bool:
        music = self._music
        if music is not None:
            mv = self.music_vol * self.music_scale * 0.9
            pos = self._music_pos
            L = len(music)
            fade = self._fade
            target = self._fade_target
            step = 1.0 / (SR * 0.6)
            for i in range(n):
                if fade != target:
                    fade = min(target, fade + step) if fade < target else max(target, fade - step)
                out[i] = music[pos] * mv * fade
                pos += 1
                if pos >= L:
                    pos = 0
            self._music_pos = pos
            self._fade = fade
            if fade <= 0.0 and target == 0.0:
                self._music = None
                if self._next_music and self._next_music in self.tracks:
                    self._switch_music(self._next_music)
            return True
        if self._next_music and self._next_music in self.tracks:
            self._switch_music(self._next_music)
        return False

    def _switch_music(self, name: str) -> None:
        self._music = self.tracks.get(name)
        self._music_name = name
        self._music_pos = 0
        self._fade = 0.0
        self._fade_target = 1.0
        self._next_music = None

    # -------------------------------------------------------------------- API
    def play(self, name: str, gain: float = 1.0, min_gap: float = 0.0) -> None:
        if not self.active:
            return
        variants = self.bank.get(name)
        if not variants:
            return
        if min_gap:
            now = time.monotonic()
            if now - self._last_play.get(name, 0) < min_gap:
                return
            self._last_play[name] = now
        data = random.choice(variants)
        if self._file_mode:
            self._play_file(name, data, gain)
            return
        with self._lock:
            if len(self._voices) > 24:
                self._voices.pop(0)
            self._voices.append(_Voice(data, gain))

    def play_switch(self, profile: str, space: bool = False) -> None:
        self.play(("sp_" if space else "sw_") + profile)

    def music(self, name: str | None, scale: float = 1.0) -> None:
        """Crossfade to another looping track (None = fade out)."""
        if self._file_mode:
            return
        with self._lock:
            self.music_scale = scale
            if name == self._music_name and self._music is not None and self._fade_target > 0:
                return
            self._next_music = name
            if self._music is not None:
                self._fade_target = 0.0
            if name is None:
                self._music_name = None
                self._fade_target = 0.0
