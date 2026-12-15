"""Cut single keystrokes out of a recording of someone typing.

1. Find every hit: the short-time energy of the high-passed signal jumps well
   above the background.
2. Pair each hit with the quieter one that follows it 25-300 ms later: that is
   the key coming back up (the release). Hits too close to other keys are dropped,
   they would carry pieces of the neighbours.
3. Keep the strokes that sound alike (loudness, brightness, decay): the median
   of the recording, without the odd bumps, desk knocks or mouse clicks.
4. The deepest strokes become the space bar, Enter and Backspace; the rest are
   spread over the letter keys, so each key keeps its own recording.
"""

from __future__ import annotations

import array
import random
import statistics

RATE = 44100
FRAME = 44                     # 1 ms


def _highpass(pcm) -> list:
    out = [0.0] * len(pcm)
    prev_x = 0.0
    prev_y = 0.0
    for i, x in enumerate(pcm):
        y = 0.95 * (prev_y + x - prev_x)
        out[i] = y
        prev_x, prev_y = x, y
    return out


def _envelope(hp) -> list:
    env = []
    for i in range(0, len(hp) - FRAME, FRAME):
        seg = hp[i:i + FRAME]
        env.append((sum(v * v for v in seg) / FRAME) ** 0.5)
    return env


def onsets(pcm) -> list[tuple[int, float]]:
    """(sample index, peak envelope) of every hit."""
    hp = _highpass(pcm)
    env = _envelope(hp)
    if not env:
        return []
    srt = sorted(env)
    floor = srt[len(srt) // 5] + 1.0
    loud = srt[int(len(srt) * 0.998)]
    thr = max(floor * 6, loud * 0.05)
    hits = []
    last = -10_000
    for i in range(6, len(env) - 20):
        if env[i] < thr or i - last < 22:
            continue
        before = sum(env[i - 6:i - 1]) / 5
        if env[i] < 3.0 * before + floor:
            continue
        # back up to where the hit really starts
        j = i
        while j > i - 4 and env[j - 1] > max(before * 1.5, floor * 2):
            j -= 1
        peak = max(env[i:i + 12])
        start = j * FRAME
        seg = hp[start:start + FRAME * 3]
        pk = max(abs(v) for v in seg) or 1.0
        start += next((k for k, v in enumerate(seg) if abs(v) > pk * 0.25), 0)
        hits.append((max(0, start - int(RATE * 0.0015)), peak))
        last = i
    return hits


def _zcr(clip) -> float:
    n = min(len(clip), int(RATE * 0.03))
    if n < 2:
        return 0.0
    return sum(1 for a, b in zip(clip[:n - 1], clip[1:n]) if (a < 0) != (b < 0)) / n


def _fade(clip, ms_in=0.5, ms_out=8.0):
    out = array.array("h", clip)
    fi = min(len(out), int(RATE * ms_in / 1000))
    for i in range(fi):
        out[i] = int(out[i] * i / fi)
    fo = min(len(out), int(RATE * ms_out / 1000))
    for i in range(fo):
        k = len(out) - fo + i
        out[k] = int(out[k] * (fo - i) / fo)
    return out


def _from_hit(clip):
    """Start 1.5 ms before the sample where the hit really gets loud."""
    if not clip:
        return clip
    peak = max(abs(v) for v in clip) or 1
    hit = next((i for i, v in enumerate(clip) if abs(v) > peak * 0.2), 0)
    return clip[max(0, hit - int(RATE * 0.0015)):]


def _tail(pcm, start, stop, max_ms):
    """End of a clip: at most max_ms, cut early once it has died away."""
    stop = min(stop, start + int(RATE * max_ms / 1000), len(pcm))
    seg = pcm[start:stop]
    if not seg:
        return stop
    peak = max(abs(v) for v in seg) or 1
    end = len(seg)
    while end > int(RATE * 0.02) and abs(seg[end - 1]) < peak * 0.01:
        end -= 1
    return start + end


def _rank(clips: list, max_keep: int) -> list:
    """The clips that sound most like the typical one of the recording."""
    if len(clips) <= 2:
        return clips
    feats = []
    for c in clips:
        n = min(len(c), int(RATE * 0.04))
        peak = max(abs(v) for v in c[:n]) or 1
        energy = sum(v * v for v in c[:n]) ** 0.5
        late = sum(v * v for v in c[n // 2:n]) ** 0.5
        feats.append((peak, _zcr(c), late / (energy or 1)))
    meds = [statistics.median(f[i] for f in feats) for i in range(3)]
    spread = [statistics.pstdev([f[i] for f in feats]) or 1 for i in range(3)]

    def dist(f):
        return sum(abs(f[i] - meds[i]) / spread[i] for i in range(3))

    ranked = sorted(range(len(clips)), key=lambda i: dist(feats[i]))
    keep = [i for i in ranked if dist(feats[i]) < 3.0][:max_keep]
    return [clips[i] for i in (keep if len(keep) >= min(6, len(clips)) else ranked[:max(6, len(keep))])]


def strokes(pcm, max_keep: int = 40):
    """(presses, releases): presses are (press, release or None, release_at), most typical first.

    Every hit is cut up to the next one. A quieter hit 30-250 ms after a louder
    one is the release of that key; the rest are presses. A press keeps its own
    release when both are clean; spare releases go to the presses without one.
    """
    hits = onsets(pcm)
    presses, releases, pair = [], [], {}
    for n, (t, peak) in enumerate(hits):
        prev = hits[n - 1] if n else None
        nxt_t = hits[n + 1][0] if n + 1 < len(hits) else len(pcm)
        end = nxt_t - int(RATE * 0.002)
        if prev and RATE * 0.03 <= t - prev[0] <= RATE * 0.25 and peak < prev[1] * 0.7:
            if end - t >= RATE * 0.025:
                clip = _fade(_from_hit(pcm[t:_tail(pcm, t, end, 120)]))
                releases.append(clip)
                pair[n - 1] = (clip, t - prev[0])
            continue
        if end - t < RATE * 0.035 or (prev and t - prev[0] < RATE * 0.04):
            continue
        presses.append((n, _fade(_from_hit(pcm[t:_tail(pcm, t, end, 140)]), ms_out=6.0)))
    kept = _rank([c for _n, c in presses], max_keep)
    ids = {id(c): n for n, c in presses}
    out = []
    for c in kept:
        rel, at = pair.get(ids[id(c)], (None, 0))
        out.append((c, rel, at))
    return out, _rank(releases, 16)


LETTERS = ("KeyA KeyS KeyD KeyF KeyG KeyH KeyJ KeyK KeyL KeyQ KeyW KeyE KeyR KeyT KeyY KeyU KeyI "
           "KeyO KeyP KeyZ KeyX KeyC KeyV KeyB KeyN KeyM Semicolon Quote Comma Period Slash "
           "BracketLeft BracketRight Backslash IntlBackslash Backquote Minus Equal Digit1 Digit2 "
           "Digit3 Digit4 Digit5 Digit6 Digit7 Digit8 Digit9 Digit0").split()
BIG = ("Space", "Enter", "Backspace", "ShiftLeft", "ShiftRight", "Tab", "CapsLock")


def assign(presses: list, releases: list, big: list | None = None, hold: float = 0.095) -> dict:
    """Spread strokes over the keys: {code: (press, release, at)}.

    presses: [(press, release or None, at)]. releases: spare releases for
    presses that have none. big: strokes for the large keys (else the deepest).
    """
    rng = random.Random(7)
    pool = list(presses)
    if big is None:
        by_depth = sorted(pool, key=lambda s: _zcr(s[0]))
        big = by_depth[:3] if len(pool) >= 8 else []
        pool = [s for s in pool if all(s is not b for b in big)] or pool
    spare = [r for r in releases if r] or [s[1] for s in presses if s[1]]
    default_at = int(RATE * hold)

    def full(s):
        press, rel, at = s
        if rel is None and spare:
            rel, at = rng.choice(spare), default_at
        return press, rel, at if rel is not None else 0

    keys = {}
    order = LETTERS[:]
    rng.shuffle(order)
    for n, code in enumerate(order):
        keys[code] = full(pool[n % len(pool)])
    for n, code in enumerate(BIG):
        src = big[n % len(big)] if big else pool[(n * 7) % len(pool)]
        keys[code] = full(src)
    return keys
