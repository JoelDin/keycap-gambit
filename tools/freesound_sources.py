"""CC0 typing recordings from Freesound used for the sliced packs (fs-*.kgs).

Every one was checked to be released under Creative Commons 0 on its page;
``fetch`` checks it again before downloading the public preview.

    python3 tools/freesound_sources.py DIR      # download them into DIR
"""

from __future__ import annotations

import os
import re
import sys
import urllib.request

# pack id: (freesound user, sound id, name, kind, detail)
SOURCES = {
    "fs-hhkb": ("grcekh", 546165, "HHKB Professional", "topre", "Topre 45g"),
    "fs-whitefox": ("grcekh", 546167, "WhiteFox", "linear", ""),
    "fs-box-jade": ("el_boss", 643558, "Kailh Box Jade", "clicky", ""),
    "fs-gateron-blue": ("forfii", 755222, "Gateron Blue", "clicky", ""),
    "fs-baby-kangaroo": ("redpanda69", 686168, "Gateron Baby Kangaroo", "tactile", ""),
    "fs-leopold-black": ("ujonathan", 628325, "Leopold FC980M PD", "linear", "Cherry MX Black"),
    "fs-kinesis-brown": ("DarcyConroy", 249889, "Kinesis Advantage", "tactile", "Cherry MX Brown"),
    "fs-apple-alps": ("robni7", 680714, "Apple Standard Keyboard", "alps", "Alps SKCM Orange"),
    "fs-model-f": ("Fractal_", 500430, "IBM Model F", "buckling", ""),
    "fs-buckling": ("nakkivene66", 551404, "Buckling spring", "buckling", ""),
    "fs-thocky": ("aliyahb", 869165, "Thocky custom", "linear", ""),
    "fs-razer-yellow": ("loganzsound", 878280, "Razer Yellow", "linear", ""),
    "fs-omnikey": ("zrrion", 685984, "Omnikey 101 (modded)", "alps", ""),
    "fs-technics": ("zrrion", 665075, "Technics (vintage)", "", ""),
    "fs-custom": ("tofu_delivery", 588650, "Custom mechanical", "linear", ""),
    "fs-macbook": ("Sadiquecat", 731368, "MacBook Pro 2013", "scissor", ""),
    "fs-membrane": ("Robhog", 684760, "Cheap keyboard", "membrane", ""),
    "fs-typewriter": ("zrrion", 586853, "Electric typewriter", "typewriter", ""),
}

UA = {"User-Agent": "Mozilla/5.0 (keycap-gambit sound builder)"}


def page_url(user: str, sid: int) -> str:
    return f"https://freesound.org/people/{user}/sounds/{sid}/"


def fetch(out: str) -> None:
    os.makedirs(out, exist_ok=True)
    for pid, (user, sid, *_rest) in SOURCES.items():
        dest = os.path.join(out, pid + ".mp3")
        if os.path.exists(dest):
            continue
        html = urllib.request.urlopen(urllib.request.Request(page_url(user, sid), headers=UA),
                                      timeout=30).read().decode("utf-8", "replace")
        if "publicdomain/zero/1.0" not in html or "licenses/by" in html:
            raise SystemExit(f"{pid}: not CC0 any more, check {page_url(user, sid)}")
        m = re.search(r"https://cdn\.freesound\.org/previews/\d+/%d_\d+-hq\.mp3" % sid, html)
        if not m:
            raise SystemExit(f"{pid}: preview not found")
        data = urllib.request.urlopen(urllib.request.Request(m.group(0), headers=UA), timeout=60).read()
        with open(dest, "wb") as f:
            f.write(data)
        print(pid, len(data) // 1024, "KB")


if __name__ == "__main__":
    fetch(sys.argv[1])
