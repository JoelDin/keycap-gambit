"""Low-latency software mixer that streams raw PCM into a system player.

Linux: pacat / pw-cat / aplay read raw 16-bit mono PCM from stdin; a mixer
thread keeps only ~40 ms of audio queued so key clicks feel instant.
macOS: falls back to `afplay` with small WAV files (higher latency).
Anything else, or no player found: silent, the game still works.
"""

from __future__ import annotations

import array
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from . import synth

SR = synth.SR
BLOCK = 256
LEAD = 0.035


def _stream_commands() -> list[tuple[str, list[str]]]:
    rate = str(SR)
    return [
        ("pacat", ["pacat", "--playback", "--raw", "--format=s16le", f"--rate={rate}",
                   "--channels=1", "--latency-msec=30", "--client-name=keycap-gambit",
                   "--stream-name=keycap-gambit"]),
        ("pw-cat", ["pw-cat", "--playback", "--raw", "--format", "s16", "--rate", rate,
                    "--channels", "1", "--latency", "30ms", "-"]),
        ("aplay", ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-r", rate, "-c", "1",
                   "--buffer-time=60000"]),
    ]


class _Voice:
    __slots__ = ("data", "pos", "gain")

    def __init__(self, data, gain, pos=0):
        self.data = data
        self.pos = pos          # negative = starts that many samples in the future
        self.gain = gain


class AudioEngine:
    def __init__(self, enabled: bool = True, sfx_vol: float = 0.8, music_vol: float = 0.5,
                 dump_path: str | None = None):
        self.enabled = enabled
        self.sfx_vol = sfx_vol
        self.music_vol = music_vol
        self.music_scale = 1.0
        self.backend = None
        self.bank: dict[str, list[array.array]] = {}
        self.tracks: dict[str, array.array] = {}
        self._lock = threading.Lock()
        self._voices: list[_Voice] = []
        self._music = None
        self._music_name = None
        self._music_pos = 0
        self._fade = 1.0
        self._fade_target = 1.0
        self._next_music = None
        self._proc = None
        self._out = None
        self._running = False
        self._thread = None
        self._dump_path = dump_path or os.environ.get("KG_AUDIO_DUMP")
        self._file_mode = False
        self._tmpdir = None
        self._last_play: dict[str, float] = {}
        self.ready_music = threading.Event()
        bank = synth.build_bank()
        self.bank = {k: [synth.to_pcm(v) for v in vs] for k, vs in bank.items()}
        if enabled:
            self._start_backend()
        threading.Thread(target=self._load_music, daemon=True).start()

    # ---------------------------------------------------------------- backend
    def _start_backend(self) -> None:
        if self._dump_path:
            import wave
            w = wave.open(self._dump_path, "wb")
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            self._out = w
            self.backend = "dump"
            self._start_thread()
            return
        if sys.platform.startswith("linux") or "bsd" in sys.platform:
            for name, cmd in _stream_commands():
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

    # ------------------------------------------------------------------ mixer
    def _mix(self, n: int) -> bytes:
        if not self.enabled:
            with self._lock:
                self._voices = []
            return bytes(2 * n)
        out = [0.0] * n
        with self._lock:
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
            elif self._next_music and self._next_music in self.tracks:
                self._switch_music(self._next_music)
            alive = []
            sv = self.sfx_vol
            for v in self._voices:
                d = v.data
                start = v.pos
                o = -start if start < 0 else 0          # where in this block it begins
                db = start if start > 0 else 0          # where in the sound we are
                count = min(n - o, len(d) - db)
                g = v.gain * sv
                for i in range(count):
                    out[o + i] += d[db + i] * g
                v.pos = start + n
                if v.pos < len(d):
                    alive.append(v)
            self._voices = alive
        pcm = array.array("h", [32767 if s > 32767 else -32767 if s < -32767 else int(s) for s in out])
        return pcm.tobytes()

    def _switch_music(self, name: str) -> None:
        self._music = self.tracks.get(name)
        self._music_name = name
        self._music_pos = 0
        self._fade = 0.0
        self._fade_target = 1.0
        self._next_music = None

    def _loop(self) -> None:
        t0 = time.monotonic()
        written = 0
        while self._running:
            ahead = written / SR - (time.monotonic() - t0)
            if ahead > LEAD:
                time.sleep(min(0.01, ahead - LEAD + 0.001))
                continue
            if ahead < -0.1:
                t0 = time.monotonic() - written / SR
            data = self._mix(BLOCK)
            try:
                if self.backend == "dump":
                    self._out.writeframes(data)
                else:
                    self._proc.stdin.write(data)
            except (BrokenPipeError, OSError, ValueError):
                self._running = False
                self.backend = None
                break
            written += BLOCK

    # -------------------------------------------------------------------- API
    @property
    def active(self) -> bool:
        return self.enabled and self.backend is not None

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

    def play_pcm(self, data: array.array, gain: float = 1.0, delay: float = 0.0) -> None:
        """Play a ready-made sound, optionally ``delay`` seconds from now."""
        if not self.active:
            return
        if self._file_mode:
            if delay <= 0:
                self._play_file("pcm", data, gain)
            return
        with self._lock:
            if len(self._voices) > 32:
                self._voices.pop(0)
            self._voices.append(_Voice(data, gain, -int(delay * SR)))

    def _play_file(self, name, data, gain) -> None:
        path = os.path.join(self._tmpdir, f"{name}-{id(data)}.wav")
        if not os.path.exists(path):
            synth.write_wav(path, data)
        vol = max(0.0, min(1.0, gain * self.sfx_vol))
        try:
            subprocess.Popen(["afplay", "-v", f"{vol:.2f}", path], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass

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

    def set_enabled(self, on: bool) -> None:
        self.enabled = on
        if on and self.backend is None:
            self._start_backend()

    def close(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=0.5)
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
