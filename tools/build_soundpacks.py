"""Build the real keyboard recordings shipped in keycap_gambit/sounds/.

The recordings are not ours. They come from two open projects:

* Mechvibes built-in packs, recorded by Hai Nguyen, CC BY 4.0
  https://github.com/hainguyents13/mechvibes/tree/main/soundpacks
* kbsim (Mechanical Keyboard Simulator) by Thomas Lai, MIT license
  https://github.com/tplai/kbsim/tree/master/src/assets/audio

Changes made here (also listed in keycap_gambit/sounds/CREDITS.md): decoded, mixed to mono 44.1 kHz, cut per key, the silence
before each keystroke removed (so it sounds the instant you type), a short
fade-out, and the volume of every pack evened out. Needs ffmpeg.

    python3 tools/build_soundpacks.py --mechvibes DIR --kbsim DIR

DIR for Mechvibes is its soundpacks/keyboard folder; for kbsim, src/assets/audio.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from keycap_gambit import keysound as K  # noqa: E402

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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mechvibes")
    ap.add_argument("--kbsim")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "keycap_gambit", "sounds"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.mechvibes:
        for folder, pid in MECHVIBES.items():
            src = os.path.join(args.mechvibes, folder)
            pack = K.convert_mechvibes(src)
            K.write_pack(pack, os.path.join(args.out, pid + ".kgs"))
            print(pid, len(pack["keys"]), "keys")
    if args.kbsim:
        for folder, pid in KBSIM.items():
            pack = K.convert_kbsim(os.path.join(args.kbsim, folder))
            K.write_pack(pack, os.path.join(args.out, pid + ".kgs"))
            print(pid, len(pack["keys"]), "keys")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
