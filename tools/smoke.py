"""End-to-end smoke test, used by CI on Linux, macOS and Windows.

* Audio: opens this platform's native output (PulseAudio, CoreAudio, WinMM), plays a few
  sounds and closes it. A machine without a sound device is fine (the game is silent then),
  but a crash in the backend code is not.
* Linux / macOS: runs the real game in a pseudo-terminal and walks through the menu, a run,
  the pause menu, the typing school and the keyboard workshop, then quits with Ctrl+C.
  Fails on any traceback.
* Windows: there is no pseudo-terminal, so it imports curses (windows-curses) and the game
  and builds the screens' data instead.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def check_audio() -> None:
    from keycap_gambit import audio, keysound
    print("opening the audio output...")
    m = audio.Mixer(44100, channels=2, name="smoke")
    print("audio backend:", m.backend, "latency:", m.latency())
    pack = keysound.load(keysound.info(None))
    for i in range(6):
        m.play_pcm(pack.keys["KeyA"][0], 0.5, delay=i * 0.05, pan=-0.5 + i * 0.2)
    time.sleep(0.6)
    print("closing...")
    m.close()
    print("closed")
    eng = audio.AudioEngine(True, 0.5, 0.5)
    print("game audio backend:", eng.backend)
    eng.play("select")
    time.sleep(0.3)
    eng.close()


def run_game() -> None:
    import pty
    import select

    tmp = tempfile.mkdtemp()
    env = dict(os.environ, TERM="xterm-256color", KG_SAVE=os.path.join(tmp, "save.json"),
               XDG_CACHE_HOME=os.path.join(tmp, "cache"), XDG_DATA_HOME=os.path.join(tmp, "data"),
               LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    for k in ("KITTY_WINDOW_ID", "TMUX"):
        env.pop(k, None)
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe(sys.executable, [sys.executable, "-m", "keycap_gambit", "--lang", "en", "--seed", "7"], env)
    import fcntl
    import struct
    import termios
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 32, 100, 0, 0))
    out = bytearray()

    def pump(dt: float) -> None:
        end = time.monotonic() + dt
        while time.monotonic() < end:
            r, _, _ = select.select([fd], [], [], 0.05)
            if r:
                try:
                    data = os.read(fd, 65536)
                except OSError:
                    return
                if not data:
                    return
                out.extend(data)

    up, down = "\x1bOA", "\x1bOB"     # what xterm sends in keypad mode
    steps = [
        (4.0, ""),                                   # boot screen
        (1.0, "\r"), (1.0, "\r"), (1.0, "\r"),       # new run, keyboard, blind
        (0.3, "a"), (0.3, "b"), (0.3, " "), (0.5, "\x1b"),   # type, pause
        (0.5, down), (0.5, down), (0.8, "\r"), (0.8, "q"), (0.8, "\x1b"),   # view keyboard
        (0.8, "\x1b"),                               # resume
        (0.3, "c"), (0.5, "\x1b"), (0.4, up), (0.4, up), (1.5, "\r"),   # pause -> save & go to menu
        (3.5, "\r"), (0.3, "d"),                      # home -> continue the run, same hand
        (0.5, "\x1b"), (0.4, up), (0.8, "\r"),       # pause -> abandon -> menu
    ]
    for wait, keys in steps:
        if keys:
            os.write(fd, keys.encode())
        pump(wait)
    # whatever screen we are on, quit cleanly
    import json
    with open(env["KG_SAVE"], encoding="utf-8") as f:
        saved = json.load(f)
    if "run" in saved:
        import re
        print(re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", " ", out.decode("utf-8", "replace"))[-4000:])
        print(json.dumps(saved["run"])[:600])
        raise SystemExit("the abandoned run is still saved")
    os.write(fd, b"\x03")
    pump(2.0)
    try:
        _, status = os.waitpid(pid, 0)
    except ChildProcessError:
        status = 0
    text = out.decode("utf-8", "replace")
    if "Traceback" in text:
        print(text[text.index("Traceback"):][:3000])
        raise SystemExit("the game crashed")
    if "KEYCAP" not in text.upper() and "█" not in text:
        raise SystemExit("the game drew nothing")
    if "Continue run" not in text:
        raise SystemExit("saving the run and going to the menu did not work")
    print("game ran and quit, exit status", status)
    workshop()


def workshop() -> None:
    """Second run: straight into the keyboard workshop and the typing school."""
    import pty
    import select
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, TERM="xterm-256color", KG_SAVE=os.path.join(tmp, "save.json"),
               XDG_CACHE_HOME=os.path.join(tmp, "cache"), LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    with open(env["KG_SAVE"], "w", encoding="utf-8") as f:
        f.write('{"ui_lang": "en"}')
    for screen, keys in (("workshop", ["\x1b[C"] * 3 + ["\x1b[B", "\x1b[C", "\x1b[B", "\x1b[C", "h", "i",
                                       "\t", "\x1b[B", "\x1b[C", "\x1b[A", "\r", "\x1b[B", "a", "\r",
                                       "\t", "\x1b[C", "\t"]),
                         ("text", ["\x1b[A"] * 6 + ["\x1b[C", "\x1b[C", "\x1b[C", "\r", "h", "e", "\x1b",
                                                    "\x1b"]),
                         ("course", ["\r", "\r", "f", "j", "\t"]),
                         ("sound", ["\x1b[B", "a", "\t", "\x1b[C"])):
        pid, fd = pty.fork()
        if pid == 0:
            os.execvpe(sys.executable, [sys.executable, "-m", "keycap_gambit", "--debug-screen", screen], env)
        out = bytearray()
        end = time.monotonic() + 2.5
        for k in [""] + keys:
            if k:
                os.write(fd, k.encode())
            end = time.monotonic() + 0.4
            while time.monotonic() < end:
                r, _, _ = select.select([fd], [], [], 0.05)
                if r:
                    try:
                        data = os.read(fd, 65536)
                    except OSError:
                        break
                    if not data:                # macOS: EOF is an empty read, not EIO
                        break
                    out.extend(data)
        os.write(fd, b"\x03")
        time.sleep(1.0)
        try:
            while True:
                r, _, _ = select.select([fd], [], [], 0.1)
                data = os.read(fd, 65536) if r else b""
                if not data:
                    break
                out.extend(data)
        except OSError:
            pass
        os.waitpid(pid, 0)
        text = out.decode("utf-8", "replace")
        if "Traceback" in text:
            print(text[text.index("Traceback"):][:3000])
            raise SystemExit(f"{screen} crashed")
        print(screen, "ok")


def windows_checks() -> None:
    import curses  # windows-curses

    from keycap_gambit import app, kbdesign, save, trainer, workshop  # noqa: F401
    print("curses:", curses.version if hasattr(curses, "version") else "ok")
    print("save folder:", save.app_dir())
    for m in kbdesign.MODEL_IDS:
        kbdesign.design_for({"kb_model": m}, trainer.LAYOUTS["es"])
    print("designs ok")


if __name__ == "__main__":
    import faulthandler
    faulthandler.dump_traceback_later(150, exit=True)       # a hang prints where every thread is
    sys.stdout.reconfigure(line_buffering=True)
    check_audio()
    if sys.platform == "win32":
        windows_checks()
    else:
        run_game()
    print("smoke test passed")
