"""Clean the background noise out of keyboard recordings (needs numpy; build time only).

Real keyboard recordings carry room hiss, hum and mic noise. Under a single keystroke it is
barely there, but it sits in every clip's tail, so each key ends in a little "shhh", and when
you type fast those tails pile up into a constant rustle. For every pack:

1. Noise profile: the spectrum of the quietest moments of all its clips (between keystrokes'
   decay and their end), i.e. what is left when no key is sounding.
2. Spectral gate: every short-time spectrum keeps what rises above that profile and lowers
   what doesn't (down to -30 dB, with a mask smoothed in time and frequency so it doesn't
   "chirp"). The keystroke itself, far louder than the noise, is untouched.
3. Tail expander: once the keystroke has decayed into the remaining noise, the clip fades to
   true silence, so tails no longer add up.
4. A gentle high-pass (25 Hz) for rumble and DC.

    python tools/denoise.py keycap_gambit/sounds/*.kgs      # cleans packs in place (once)
"""

from __future__ import annotations

import array
import json
import os
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from keycap_gambit import keysound as K  # noqa: E402

RATE = K.RATE
N_FFT = 512
HOP = 128
WIN = np.hanning(N_FFT + 1)[:-1].astype(np.float64)
FLOOR = 10 ** (-30 / 20)          # the most a noisy bin is lowered


def _stft(x: np.ndarray) -> np.ndarray:
    pad = np.concatenate([np.zeros(N_FFT), x, np.zeros(N_FFT)])
    n = 1 + (len(pad) - N_FFT) // HOP
    frames = np.stack([pad[i * HOP:i * HOP + N_FFT] * WIN for i in range(n)])
    return np.fft.rfft(frames, axis=1)


def _istft(spec: np.ndarray, length: int) -> np.ndarray:
    frames = np.fft.irfft(spec, n=N_FFT, axis=1) * WIN
    out = np.zeros(HOP * (len(frames) - 1) + N_FFT)
    norm = np.zeros_like(out)
    for i, f in enumerate(frames):
        out[i * HOP:i * HOP + N_FFT] += f
        norm[i * HOP:i * HOP + N_FFT] += WIN ** 2
    out /= np.maximum(norm, 1e-8)
    return out[N_FFT:N_FFT + length]


def noise_profile(clips: list) -> tuple:
    """Mean power spectrum of the quietest frames, and their RMS level."""
    quiet, levels = [], []
    for c in clips:
        x = np.asarray(c, dtype=np.float64)
        if len(x) < RATE * 0.06:
            continue
        # skip the attack (first 30 ms) and the faded end (last 25 ms)
        body = x[int(RATE * 0.03):len(x) - int(RATE * 0.025)]
        for i in range(0, len(body) - N_FFT, HOP):
            seg = body[i:i + N_FFT]
            e = float(np.mean(seg ** 2))
            if e > 0:
                levels.append(e)
                quiet.append((e, seg))
    if len(quiet) < 8:
        return None, 0.0
    quiet.sort(key=lambda q: q[0])
    pick = quiet[:max(8, len(quiet) // 6)]                     # the quietest sixth
    power = np.mean([np.abs(np.fft.rfft(seg * WIN)) ** 2 for _e, seg in pick], axis=0)
    rms = float(np.sqrt(np.mean([e for e, _s in pick])))
    return power, rms


def _smooth(mask: np.ndarray) -> np.ndarray:
    """Average the gain over 3 frames x 5 bins: no 'musical noise' blips."""
    k = np.ones(5) / 5
    m = np.apply_along_axis(lambda r: np.convolve(r, k, mode="same"), 1, mask)
    m2 = m.copy()
    m2[1:-1] = (m[:-2] + m[1:-1] + m[2:]) / 3
    return m2


def clean(clip, profile: np.ndarray, noise_rms: float) -> array.array:
    x = np.asarray(clip, dtype=np.float64)
    if len(x) < N_FFT // 2:
        return clip
    spec = _stft(x)
    power = np.abs(spec) ** 2
    gain = np.clip(1.0 - 2.0 * profile[None, :] / np.maximum(power, 1e-9), 0.0, 1.0)
    gain = np.maximum(np.sqrt(gain), FLOOR)
    y = _istft(spec * _smooth(gain), len(x))
    hit = int(np.argmax(np.abs(x)))
    # the keystroke itself (its first 12 ms) stays exactly as recorded: it masks the noise
    # anyway, and gating it would dull the click. Crossfade into the cleaned signal after.
    keep = min(len(x), hit + int(RATE * 0.012))
    xf = min(len(x) - keep, int(RATE * 0.006))
    ramp = np.linspace(1.0, 0.0, xf) if xf > 0 else np.zeros(0)
    y[:keep] = x[:keep]
    y[keep:keep + xf] = x[keep:keep + xf] * ramp + y[keep:keep + xf] * (1 - ramp)
    # tail expander: after the hit, fade where the level falls near the (cleaned) noise
    env_win = int(RATE * 0.004)
    env = np.sqrt(np.convolve(y ** 2, np.ones(env_win) / env_win, mode="same"))
    thr = max(noise_rms * 0.5, 1.0)
    g = np.clip((env / (thr * 3)) ** 2, 0.0, 1.0)
    g[:keep + xf] = 1.0
    # gain may only fall after the decay starts, and changes smoothly (2 ms)
    for i in range(1, len(g)):
        g[i] = min(g[i], g[i - 1] + 1.0 / (RATE * 0.002))
    sm = int(RATE * 0.002)
    g = np.convolve(g, np.ones(sm) / sm, mode="same")
    g[:keep + xf] = 1.0
    y *= g
    # high-pass 25 Hz (one pole) for rumble and DC
    a = np.exp(-2 * np.pi * 25 / RATE)
    out = np.empty_like(y)
    prev_x = prev_y = 0.0
    for i, v in enumerate(y):
        prev_y = a * (prev_y + v - prev_x)
        prev_x = v
        out[i] = prev_y
    fade = min(len(out), int(RATE * 0.004))
    out[len(out) - fade:] *= np.linspace(1, 0, fade)
    return array.array("h", np.clip(np.round(out), -32767, 32767).astype(np.int16).tolist())


def clean_keys(keys: dict) -> dict:
    """{code: (press, release, at)} -> the same, denoised (identical clips stay shared)."""
    uniq = {}
    for p, r, _a in keys.values():
        for c in (p, r):
            if c:
                uniq[id(c)] = c
    profile, rms = noise_profile(list(uniq.values()))
    if profile is None:
        return keys
    done = {i: clean(c, profile, rms) for i, c in uniq.items()}
    return {k: (done[id(p)], done[id(r)] if r else None, at) for k, (p, r, at) in keys.items()}


def clean_file(path: str) -> bool:
    with zipfile.ZipFile(path) as z:
        meta = json.loads(z.read("meta.json"))
    if meta.get("denoised"):
        return False
    pack = K.load_builtin(path)
    # load_builtin slices one buffer: rebuild identity so shared clips stay shared
    by_off: dict = {}
    keys = {}
    for code, (po, pl, ro, rl, at) in meta["keys"].items():
        p = by_off.setdefault((po, pl), pack.keys[code][0])
        r = by_off.setdefault((ro, rl), pack.keys[code][1]) if rl else None
        keys[code] = (p, r, at)
    meta["keys"] = clean_keys(keys)
    meta["denoised"] = 1
    K.write_pack(meta, path)
    return True


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(("cleaned " if clean_file(f) else "already clean ") + os.path.basename(f))
