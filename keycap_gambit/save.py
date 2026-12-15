"""Persistent settings, stats and unlocks (a small JSON file)."""

from __future__ import annotations

import json
import os
import sys

from . import content as C

DEFAULTS = {
    "ui_lang": None,          # None = ask on first launch
    "typing_lang": None,      # None = same as ui_lang
    "sound": True,
    "sfx_vol": 0.8,
    "music_vol": 0.5,
    "music_in_game": True,
    "error_sound": True,
    "stats": {"runs": 0, "wins": 0, "best_ante": 0, "best_wpm": 0.0, "best_hand": 0,
              "hands": 0, "words": 0},
    "unlocked": ["office", "redmech", "bluemech"],
    "practice": {"sound": None, "sound_mode": "full", "sound_tone": "normal", "sound_stereo": True,
                 "kb_model": "custom", "kb_size": "75", "kb_theme": "gambit", "kb_game": True, "game_sound": "game", "layout": None, "show_kb": True,
                 "test_mode": "time", "test_time": 30, "test_words": 25, "test_punct": False,
                 "text_caps": True, "text_punct": True, "text_accents": True},
    "lessons": {},     # lesson id -> {"stars", "wpm", "acc"}
    "pbs": {},         # test config -> personal best
    "history": [],     # last typing tests
}


def app_dir(kind: str = "data") -> str:
    """Where the game keeps its files: XDG folders on Linux / macOS, AppData on Windows."""
    xdg = os.environ.get("XDG_CACHE_HOME" if kind == "cache" else "XDG_DATA_HOME")
    if xdg:
        return os.path.join(xdg, "keycap-gambit")
    home = os.path.expanduser("~")
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA" if kind == "cache" else "APPDATA") or home
        return os.path.join(base, "keycap-gambit", "cache") if kind == "cache" else os.path.join(base, "keycap-gambit")
    if kind == "cache":
        return os.path.join(home, ".cache", "keycap-gambit")
    return os.path.join(home, ".local", "share", "keycap-gambit")


def data_path() -> str:
    override = os.environ.get("KG_SAVE")
    if override:
        return override
    return os.path.join(app_dir(), "save.json")


class Save:
    def __init__(self, path: str | None = None):
        self.path = path or data_path()
        self.data = json.loads(json.dumps(DEFAULTS))
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.items():
                if isinstance(v, dict) and isinstance(self.data.get(k), dict):
                    self.data[k].update(v)
                else:
                    self.data[k] = v
        except (OSError, ValueError):
            pass

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def write(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def is_unlocked(self, kb_id: str) -> bool:
        return kb_id in self.data["unlocked"]

    # ------------------------------------------------------------------ stats
    def record_hand(self, wpm: float, total: int, words: int) -> None:
        """Called after every hand, so records survive closing the game mid-run."""
        st = self.data["stats"]
        st["hands"] += 1
        st["words"] += words
        st["best_wpm"] = max(st["best_wpm"], wpm)
        st["best_hand"] = max(st["best_hand"], total)

    def record_progress(self, run) -> list[str]:
        """Update the highest ante and unlock keyboards. Returns new unlock ids."""
        st = self.data["stats"]
        reached = run.stats["max_ante"]
        st["best_ante"] = max(st["best_ante"], reached)
        new = []
        for kb in C.KEYBOARDS:
            if kb.id in self.data["unlocked"] or kb.unlock is None:
                continue
            if (kb.unlock[0] == "ante" and reached >= kb.unlock[1]) or \
               (kb.unlock[0] == "win" and (run.won or st["wins"] > 0)):
                self.data["unlocked"].append(kb.id)
                new.append(kb.id)
        return new

    def record_run(self, run, won: bool, count: bool = True) -> list[str]:
        """A run ended (or was won). ``count=False``: it was already counted."""
        st = self.data["stats"]
        if count:
            st["runs"] += 1
            if won:
                st["wins"] += 1
        new = self.record_progress(run)
        self.write()
        return new

    # ------------------------------------------------------------- saved run
    def store_run(self, snapshot: dict | None) -> None:
        if snapshot is None:
            self.data.pop("run", None)
        else:
            self.data["run"] = snapshot
        self.write()

    def saved_run(self) -> dict | None:
        snap = self.data.get("run")
        return snap if isinstance(snap, dict) and "run" in snap else None
