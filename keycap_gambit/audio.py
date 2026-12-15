"""Low-latency software mixers that stream raw PCM to the sound server.

Linux: talks to PulseAudio / PipeWire directly through libpulse-simple with a
~20 ms buffer, so key sounds come out the instant you type. Without it, pipes
raw PCM into pacat / pw-cat / aplay. macOS: an AudioQueue (CoreAudio) with a few
small buffers, or `afplay` as a last resort. Windows: WinMM waveOut with a few small
buffers. All through ctypes: no dependencies. No player found: silent, the game works.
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


class _WaveOut:
    """Windows: WinMM waveOut stream with a few small buffers; an event wakes us when one is free."""

    def __init__(self, rate: int, name: str, block: int, channels: int = 1):
        from ctypes import wintypes
        winmm = ctypes.WinDLL("winmm")
        k32 = ctypes.WinDLL("kernel32")

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                        ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                        ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                        ("cbSize", wintypes.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t),
                        ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

        self.winmm, self.k32, self.HDR = winmm, k32, WAVEHDR
        winmm.waveOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint,
                                      ctypes.POINTER(WAVEFORMATEX), ctypes.c_size_t, ctypes.c_size_t,
                                      wintypes.DWORD]
        winmm.waveOutPrepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        winmm.waveOutUnprepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        winmm.waveOutWrite.argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), ctypes.c_uint]
        winmm.waveOutReset.argtypes = [ctypes.c_void_p]
        winmm.waveOutClose.argtypes = [ctypes.c_void_p]
        k32.CreateEventW.restype = ctypes.c_void_p
        k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, ctypes.c_void_p]
        k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        k32.CloseHandle.argtypes = [ctypes.c_void_p]
        fmt = WAVEFORMATEX(1, channels, rate, rate * 2 * channels, 2 * channels, 16, 0)
        self.event = k32.CreateEventW(None, False, False, None)
        self.h = ctypes.c_void_p()
        err = winmm.waveOutOpen(ctypes.byref(self.h), 0xFFFFFFFF, ctypes.byref(fmt), self.event, 0,
                                0x00050000)                       # WAVE_MAPPER, CALLBACK_EVENT
        if err:
            k32.CloseHandle(self.event)
            raise OSError(f"waveOutOpen error {err}")
        self.size = block * 2 * channels
        self.n = max(4, round(0.04 * rate / block))                 # ~40 ms queued
        self.latency_s = self.n * block / rate
        self.bufs = [ctypes.create_string_buffer(self.size) for _ in range(self.n)]
        self.hdrs = []
        for b in self.bufs:
            hdr = WAVEHDR(ctypes.cast(b, ctypes.c_void_p), self.size, 0, 0, 0, 0, None, 0)
            winmm.waveOutPrepareHeader(self.h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            hdr.dwFlags |= 1                                        # WHDR_DONE: free to fill
            self.hdrs.append(hdr)
        self.i = 0

    def write(self, data: bytes) -> None:
        hdr = self.hdrs[self.i]
        waited = 0
        while not hdr.dwFlags & 1:                                  # still playing
            self.k32.WaitForSingleObject(self.event, 50)
            waited += 1
            if waited > 40:
                raise OSError("audio device stopped")
        n = min(len(data), self.size)
        ctypes.memmove(self.bufs[self.i], data, n)
        hdr.dwBufferLength = n
        hdr.dwFlags &= ~1
        if self.winmm.waveOutWrite(self.h, ctypes.byref(hdr), ctypes.sizeof(hdr)):
            raise OSError("waveOutWrite failed")
        self.i = (self.i + 1) % self.n

    def latency(self) -> float:
        return self.latency_s

    def close(self) -> None:
        if self.h:
            self.winmm.waveOutReset(self.h)
            for hdr in self.hdrs:
                self.winmm.waveOutUnprepareHeader(self.h, ctypes.byref(hdr), ctypes.sizeof(hdr))
            self.winmm.waveOutClose(self.h)
            self.k32.CloseHandle(self.event)
            self.h = None


class _AudioQueue:
    """macOS: a CoreAudio AudioQueue fed with a few small buffers (low latency, no afplay)."""

    def __init__(self, rate: int, name: str, block: int, channels: int = 1):
        path = ctypes.util.find_library("AudioToolbox") or \
            "/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox"
        lib = ctypes.CDLL(path)

        class ASBD(ctypes.Structure):
            _fields_ = [("mSampleRate", ctypes.c_double), ("mFormatID", ctypes.c_uint32),
                        ("mFormatFlags", ctypes.c_uint32), ("mBytesPerPacket", ctypes.c_uint32),
                        ("mFramesPerPacket", ctypes.c_uint32), ("mBytesPerFrame", ctypes.c_uint32),
                        ("mChannelsPerFrame", ctypes.c_uint32), ("mBitsPerChannel", ctypes.c_uint32),
                        ("mReserved", ctypes.c_uint32)]

        class AQBuffer(ctypes.Structure):
            _fields_ = [("mAudioDataBytesCapacity", ctypes.c_uint32), ("mAudioData", ctypes.c_void_p),
                        ("mAudioDataByteSize", ctypes.c_uint32), ("mUserData", ctypes.c_void_p),
                        ("mPacketDescriptionCapacity", ctypes.c_uint32),
                        ("mPacketDescriptions", ctypes.c_void_p), ("mPacketDescriptionCount", ctypes.c_uint32)]

        CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(AQBuffer))
        lib.AudioQueueNewOutput.argtypes = [ctypes.POINTER(ASBD), CB, ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)]
        lib.AudioQueueAllocateBuffer.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                                 ctypes.POINTER(ctypes.POINTER(AQBuffer))]
        lib.AudioQueueEnqueueBuffer.argtypes = [ctypes.c_void_p, ctypes.POINTER(AQBuffer), ctypes.c_uint32,
                                                ctypes.c_void_p]
        lib.AudioQueueStart.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.AudioQueueStop.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        lib.AudioQueueDispose.argtypes = [ctypes.c_void_p, ctypes.c_bool]
        for f in ("AudioQueueNewOutput", "AudioQueueAllocateBuffer", "AudioQueueEnqueueBuffer",
                  "AudioQueueStart", "AudioQueueStop", "AudioQueueDispose"):
            getattr(lib, f).restype = ctypes.c_int32
        self.lib = lib
        self.cond = threading.Condition()
        self.free: list = []
        self._cb = CB(self._done)                                   # keep it alive
        fmt = ASBD(float(rate), 0x6C70636D, 4 | 8, 2 * channels, 1, 2 * channels, channels, 16, 0)
        self.q = ctypes.c_void_p()
        st = lib.AudioQueueNewOutput(ctypes.byref(fmt), self._cb, None, None, None, 0, ctypes.byref(self.q))
        if st:
            raise OSError(f"AudioQueueNewOutput error {st}")
        self.size = block * 2 * channels
        n = max(3, round(0.03 * rate / block))                      # ~30 ms queued
        self.latency_s = n * block / rate + 0.01
        for _ in range(n):
            buf = ctypes.POINTER(AQBuffer)()
            if lib.AudioQueueAllocateBuffer(self.q, self.size, ctypes.byref(buf)):
                raise OSError("AudioQueueAllocateBuffer failed")
            self.free.append(buf)
        self.started = False
        self.queued = 0

    def _done(self, _user, _q, buf) -> None:
        with self.cond:
            self.free.append(buf)
            self.cond.notify()

    def write(self, data: bytes) -> None:
        with self.cond:
            if not self.free and not self.cond.wait_for(lambda: self.free, timeout=2.0):
                raise OSError("audio device stopped")
            buf = self.free.pop(0)
        n = min(len(data), self.size)
        ctypes.memmove(buf.contents.mAudioData, data, n)
        buf.contents.mAudioDataByteSize = n
        if self.lib.AudioQueueEnqueueBuffer(self.q, buf, 0, None):
            raise OSError("AudioQueueEnqueueBuffer failed")
        self.queued += 1
        if not self.started and self.queued >= 2:
            if self.lib.AudioQueueStart(self.q, None):
                raise OSError("AudioQueueStart failed")
            self.started = True

    def latency(self) -> float:
        return self.latency_s

    def close(self) -> None:
        if self.q:
            self.lib.AudioQueueStop(self.q, True)
            self.lib.AudioQueueDispose(self.q, True)
            self.q = None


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
        self._dev = None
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
                    self._dev = _Pulse(self.rate, self.name, self.block, self.channels)
                    self.backend = "pulse"
                    self._start_thread()
                    return
                except (OSError, AttributeError):
                    self._dev = None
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
        native = {"win32": ("winmm", _WaveOut), "darwin": ("coreaudio", _AudioQueue)}.get(sys.platform)
        if native and not os.environ.get("KG_NO_NATIVE_AUDIO"):
            try:
                self._dev = native[1](self.rate, self.name, self.block, self.channels)
                self.backend = native[0]
                self._start_thread()
                return
            except (OSError, AttributeError, ValueError):
                self._dev = None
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
        if self._dev is not None:
            while self._running:
                try:
                    self._dev.write(self._mix(n))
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
        return self._dev.latency() if self._dev is not None else None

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
        if self._dev is not None:
            self._dev.close()
            self._dev = None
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
