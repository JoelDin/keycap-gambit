"""Build the real keyboard recordings shipped in keycap_gambit/sounds/.

The recordings are not ours (credits and licenses: keycap_gambit/sounds/CREDITS.md):

* Mechvibes built-in packs, recorded by Hai Nguyen, CC BY 4.0
  https://github.com/hainguyents13/mechvibes  (soundpacks/keyboard)
* kbs.im, Mechanical Keyboard Simulator, by Thomas Lai, MIT
  https://github.com/tplai/kbsim  (src/assets/audio)
* Mechanify's CC0 profiles, cut from Freesound / OpenGameArt recordings
  https://github.com/abraraltaf92/mechanify  (Resources/Profiles)
* Switchtone's cuts of the Sony Keyboard Sound Dataset (MIT) and a CC0 recording
  https://github.com/gabrimatic/switchtone  (Resources/Sounds)
* CC0 typing recordings from Freesound (tools/freesound_sources.py), cut by tools/slicer.py

Changes made here: decoded, mixed to mono 44.1 kHz, cut into one press and one
release per key, the quiet part before each hit removed (so it sounds the
instant you type), short fades, and the volume of every pack evened out.
Needs ffmpeg.

    python3 tools/build_soundpacks.py --mechvibes DIR --kbsim DIR --mechanify DIR \\
        --switchtone DIR --freesound DIR
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import slicer  # noqa: E402
from freesound_sources import SOURCES as FREESOUND  # noqa: E402

from keycap_gambit import keysound as K  # noqa: E402
import denoise  # noqa: E402

MECHVIBES = {
    "cherrymx-black-abs": "mv-mx-black-abs",
    "cherrymx-black-pbt": "mv-mx-black-pbt",
    "cherrymx-red-abs": "mv-mx-red-abs",
    "cherrymx-brown-abs": "mv-mx-brown-abs",
    "cherrymx-brown-pbt": "mv-mx-brown-pbt",
    "cherrymx-blue-abs": "mv-mx-blue-abs",
    "cherrymx-blue-pbt": "mv-mx-blue-pbt",
    "topre-purple-hybrid-pbt": "mv-topre-purple",
    "eg-crystal-purple": "mv-eg-crystal-purple",
    "eg-oreo": "mv-eg-oreo",
}
KBSIM = {
    "cream": "kb-cream", "holypanda": "kb-holypanda", "alpaca": "kb-alpaca",
    "turquoise": "kb-turquoise", "blackink": "kb-blackink", "redink": "kb-redink",
    "mxblack": "kb-mxblack", "mxbrown": "kb-mxbrown", "mxblue": "kb-mxblue",
    "boxnavy": "kb-boxnavy", "buckling": "kb-buckling", "bluealps": "kb-bluealps",
    "topre": "kb-topre",
}
MECHANIFY = {
    "Cherry MX Red": "mf-mx-red", "Cherry MX Clear": "mf-mx-clear", "Cherry MX Blue": "mf-mx-blue",
    "Gateron Black": "mf-gateron-black", "Classic": "mf-classic",
}
SWITCHTONE = {"linear": "st-linear", "clicky": "st-clicky", "tactile": "st-tactile"}


def _read(path: str):
    with open(path, "rb") as f:
        return K.decode(f.read(), path)


def _clip(path: str):
    return K._trim(_read(path), 140)[0]


def _num(path: str) -> int:
    m = re.search(r"(\d+)\D*$", os.path.basename(path))
    return int(m.group(1)) if m else 0


def convert_mechanify(folder: str) -> dict:
    """Profile folder with down/*.wav and up/*.wav (no pitch-shifted copies: we vary pitch live)."""
    downs = [p for p in sorted(glob.glob(os.path.join(folder, "down", "*.wav"))) if "-p" not in os.path.basename(p)]
    ups = sorted(glob.glob(os.path.join(folder, "up", "*.wav")))
    presses = [(_clip(p), None, 0) for p in downs]
    releases = [_clip(p) for p in ups]
    return {"keys": K._normalize(slicer.assign(presses, releases))}


def convert_switchtone(folder: str) -> dict:
    """key-down-N / key-up-N pairs, plus space, enter, backspace and modifier strokes."""
    hold = int(K.RATE * 0.095)

    def pairs(kind):
        downs = sorted(glob.glob(os.path.join(folder, f"{kind}-down-*.wav")), key=_num)
        out = []
        for d in downs:
            u = d.replace("-down-", "-up-")
            out.append((_clip(d), _clip(u) if os.path.exists(u) else None, hold))
        return out

    keys = slicer.assign(pairs("key"), [], big=[])
    for code, kind in (("Space", "space"), ("Enter", "enter"), ("Backspace", "backspace"),
                       ("ShiftLeft", "modifier"), ("ShiftRight", "modifier"), ("Tab", "modifier"),
                       ("CapsLock", "modifier")):
        got = pairs(kind)
        if got:
            keys[code] = got[hash(code) % len(got)]
    return {"keys": K._normalize(keys)}


def convert_recording(path: str) -> dict:
    presses, releases = slicer.strokes(_read(path))
    if len(presses) < 4:
        raise SystemExit(f"{path}: only {len(presses)} clean strokes")
    return {"keys": K._normalize(slicer.assign(presses, releases))}


def main() -> int:
    ap = argparse.ArgumentParser()
    for name in ("mechvibes", "kbsim", "mechanify", "switchtone", "freesound"):
        ap.add_argument("--" + name)
    ap.add_argument("--only", help="build only these pack ids (comma separated)")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "keycap_gambit", "sounds"))
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    os.makedirs(args.out, exist_ok=True)
    jobs = []
    if args.mechvibes:
        jobs += [(pid, K.convert_mechvibes, os.path.join(args.mechvibes, f)) for f, pid in MECHVIBES.items()]
    if args.kbsim:
        jobs += [(pid, K.convert_kbsim, os.path.join(args.kbsim, f)) for f, pid in KBSIM.items()]
    if args.mechanify:
        jobs += [(pid, convert_mechanify, os.path.join(args.mechanify, f)) for f, pid in MECHANIFY.items()]
    if args.switchtone:
        jobs += [(pid, convert_switchtone, os.path.join(args.switchtone, f)) for f, pid in SWITCHTONE.items()]
    if args.freesound:
        jobs += [(pid, convert_recording, os.path.join(args.freesound, pid + ".mp3")) for pid in FREESOUND]
    for pid, fn, src in jobs:
        if only and pid not in only:
            continue
        pack = fn(src)
        out = os.path.join(args.out, pid + ".kgs")
        K.write_pack(pack, out)
        denoise.clean_file(out)                  # take the room / mic hiss out of every clip
        n = len({id(p) for p, _r, _a in pack["keys"].values()})
        print(f"{pid:22} {n:3d} different strokes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
