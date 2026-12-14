"""Persistent settings, stats and unlocks (a small JSON file)."""

from __future__ import annotations

import json
import os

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
}


def data_path() -> str:
    override = os.environ.get("KG_SAVE")
    if override:
        return override
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "keycap-gambit", "save.json")


class Save:
    def __init__(self, path: str | None = None):
        self.path = path or data_path()
        self.data = json.loads(json.dumps(DEFAULTS))
        try:
            with open(self.path, encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.items():
                if k == "stats" and isinstance(v, dict):
                    self.data["stats"].update(v)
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

    def record_run(self, run, won: bool, count: bool = True) -> list[str]:
        """Update stats after a run. Returns ids of newly unlocked keyboards.

        ``count=False`` only refreshes the records (used when an endless run that
        was already recorded as a win finally ends).
        """
        st = self.data["stats"]
        if count:
            st["runs"] += 1
            if won:
                st["wins"] += 1
            st["hands"] += run.stats["hands"]
            st["words"] += run.stats["words"]
        reached = run.stats["max_ante"]
        st["best_ante"] = max(st["best_ante"], reached)
        st["best_wpm"] = max(st["best_wpm"], run.stats["best_wpm"])
        st["best_hand"] = max(st["best_hand"], run.stats["best_hand"])
        new = []
        for kb in C.KEYBOARDS:
            if kb.id in self.data["unlocked"] or kb.unlock is None:
                continue
            if (kb.unlock[0] == "ante" and reached >= kb.unlock[1]) or \
               (kb.unlock[0] == "win" and (won or st["wins"] > 0)):
                self.data["unlocked"].append(kb.id)
                new.append(kb.id)
        self.write()
        return new
