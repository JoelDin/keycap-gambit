"""Real key down / repeat / up events through the kitty keyboard protocol.

A normal terminal only sends the text of a key, and when you hold it down it
sends the same text again and again (auto-repeat), with no way to know when
the key goes back up. Terminals that speak the kitty keyboard protocol (kitty,
foot, WezTerm, Ghostty, Alacritty...) can report every press, repeat and release
together with the physical key, which is what a keyboard sound needs: the press
sound when the key goes down, nothing while it is held, the release sound when
it really comes back up.

https://sw.kovidgoyal.net/kitty/keyboard-protocol/
"""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass

FLAGS = 1 | 2 | 4 | 8 | 16      # disambiguate, event types, alternates, all keys, text
PRESS, REPEAT, RELEASE = 1, 2, 3
SHIFT, ALT, CTRL, SUPER = 1, 2, 4, 8

# key number in the US PC-101 layout -> physical key (KeyboardEvent.code)
_BASE = {ord(c): "Key" + c.upper() for c in "abcdefghijklmnopqrstuvwxyz"}
_BASE.update({ord(c): "Digit" + c for c in "0123456789"})
_BASE.update({ord("`"): "Backquote", ord("-"): "Minus", ord("="): "Equal", ord("["): "BracketLeft",
              ord("]"): "BracketRight", ord("\\"): "Backslash", ord(";"): "Semicolon", ord("'"): "Quote",
              ord(","): "Comma", ord("."): "Period", ord("/"): "Slash", ord(" "): "Space",
              ord("<"): "IntlBackslash", 13: "Enter", 9: "Tab", 127: "Backspace", 27: "Escape",
              57414: "Enter", 57358: "CapsLock", 57441: "ShiftLeft", 57447: "ShiftRight",
              57442: "ControlLeft", 57448: "ControlRight", 57443: "AltLeft", 57449: "AltRight",
              57453: "AltRight", 57444: "MetaLeft", 57450: "MetaRight"})
_FUNC_NAMES = {27: "ESC", 13: "ENTER", 57414: "ENTER", 9: "TAB", 127: "BACKSPACE"}
_LETTER = {"A": ("UP", "ArrowUp"), "B": ("DOWN", "ArrowDown"), "C": ("RIGHT", "ArrowRight"),
           "D": ("LEFT", "ArrowLeft"), "H": ("HOME", None), "F": ("END", None)}
_TILDE = {3: ("DELETE", None)}


@dataclass
class KeyEvent:
    name: str | None        # what the game sees: a character, "ENTER", "LEFT"... or None
    code: str | None        # physical key, for the sound
    kind: int = PRESS       # PRESS, REPEAT or RELEASE
    text: str = ""


def likely_supported(env=os.environ) -> bool:
    """Only ask terminals known to speak the protocol (asking others is harmless but slow)."""
    if env.get("TMUX") or env.get("STY") or env.get("KG_NO_KITTY"):
        return False
    term = env.get("TERM", "")
    prog = env.get("TERM_PROGRAM", "").lower()
    return (bool(env.get("KITTY_WINDOW_ID")) or "kitty" in term or "ghostty" in term
            or term.startswith("foot") or "alacritty" in term or prog in ("wezterm", "ghostty")
            or bool(env.get("WEZTERM_PANE")))


def _write(s: str) -> None:
    try:
        sys.stdout.write(s)
        sys.stdout.flush()
    except (OSError, ValueError):
        pass


def probe(scr, timeout: float = 0.4) -> bool:
    """Ask for the current flags, then for the device attributes as a sentinel."""
    _write("\x1b[?u\x1b[c")
    buf = ""
    end = time.monotonic() + timeout
    scr.timeout(20)
    try:
        while time.monotonic() < end:
            try:
                k = scr.get_wch()
            except Exception:
                continue
            if isinstance(k, str):
                buf += k
            if "\x1b[?" in buf and buf.endswith("c"):
                break
    finally:
        scr.timeout(-1)
    i = buf.find("\x1b[?")
    while i >= 0:
        j = i + 3
        while j < len(buf) and (buf[j].isdigit() or buf[j] == ";"):
            j += 1
        if j < len(buf) and buf[j] == "u":
            return True
        i = buf.find("\x1b[?", j)
    return False


def enable() -> None:
    _write(f"\x1b[>{FLAGS}u")


def disable() -> None:
    _write("\x1b[<u")


def _int(s: str, default: int = 0) -> int:
    try:
        return int(s) if s else default
    except ValueError:
        return default


def decode_csi(params: str, final: str) -> KeyEvent | None:
    """One CSI sequence (without ESC [) -> KeyEvent, or None if it is not a key."""
    if params.startswith("?"):
        return None                                   # an answer to a query
    fields = params.split(";")
    mods_f = fields[1].split(":") if len(fields) > 1 else ["1"]
    mods = max(0, _int(mods_f[0], 1) - 1)
    kind = _int(mods_f[1], PRESS) if len(mods_f) > 1 else PRESS
    if final in _LETTER:
        name, code = _LETTER[final]
        return KeyEvent(name if not mods & (CTRL | ALT | SUPER) else None, code, kind)
    if final in "PQRS":
        return KeyEvent(None, None, kind)             # F1-F4
    if final == "~":
        name, code = _TILDE.get(_int(fields[0]), (None, None))
        return KeyEvent(name, code, kind)
    if final != "u":
        return None
    keys = fields[0].split(":")
    key = _int(keys[0])
    shifted = _int(keys[1]) if len(keys) > 1 else 0
    base = _int(keys[2]) if len(keys) > 2 else 0
    text = ""
    if len(fields) > 2 and fields[2]:
        try:
            text = "".join(chr(_int(c)) for c in fields[2].split(":") if c)
        except (ValueError, OverflowError):
            text = ""
    code = _BASE.get(base) or _BASE.get(key)          # None: a layout key we cannot place
    name = None
    if key in _FUNC_NAMES:
        name = _FUNC_NAMES[key]
        if key == 9 and mods & SHIFT:
            name = "BTAB"
        elif key == 127 and mods & (CTRL | ALT):
            name = "CTRL_W"
    elif mods & CTRL and not mods & ALT:
        letter = chr(base or key) if 0 < (base or key) < 0x110000 else ""
        name = {"c": "CTRL_C", "w": "CTRL_W", "h": "BACKSPACE"}.get(letter)
    elif text and text.isprintable():
        name = text
    # Keys that make text always carry it (flag 16): a printable key without text
    # is a dead key waiting for its letter (sound, but nothing typed), and
    # modifier keys only make a sound.
    del shifted
    return KeyEvent(name, code, kind, text)


class Parser:
    """Turns what curses reads (with keypad off) into KeyEvents."""

    def __init__(self):
        self.buf = ""
        self.since: float | None = None

    def feed(self, items, now: float) -> list[KeyEvent]:
        for k in items:
            if isinstance(k, str):
                self.buf += k
            else:
                import curses
                if k == curses.KEY_RESIZE:
                    self.buf += "\x00R"
        out: list[KeyEvent] = []
        i = 0
        buf = self.buf
        while i < len(buf):
            c = buf[i]
            if c == "\x00" and i + 1 < len(buf):
                out.append(KeyEvent("RESIZE", None))
                i += 2
                continue
            if c != "\x1b":
                out.append(_legacy(c))
                i += 1
                continue
            if i + 1 >= len(buf):
                break                                   # maybe the rest comes next frame
            if buf[i + 1] != "[":
                out.append(KeyEvent("ESC", "Escape"))
                i += 1
                continue
            j = i + 2
            while j < len(buf) and not ("\x40" <= buf[j] <= "\x7e"):
                j += 1
            if j >= len(buf):
                break                                   # incomplete sequence
            ev = decode_csi(buf[i + 2:j], buf[j])
            if ev is not None:
                out.append(ev)
            i = j + 1
        rest = buf[i:]
        if not rest:
            self.since = None
        elif self.since is None:
            self.since = now
        elif now - self.since > 0.15:
            # an ESC (or a broken sequence) left alone for a while: it was the Esc key
            out.append(KeyEvent("ESC", "Escape"))
            rest, self.since = "", None
        self.buf = rest
        return out


def _legacy(c: str) -> KeyEvent:
    from .ui import normalize_key
    return KeyEvent(normalize_key(c), None)
