<div align="center">

# ⌨️ KEYCAP GAMBIT

### Balatro meets monkeytype, in your terminal.

**A typing roguelike where your keyboards are decks, your switches are seals,<br>and your fingers are the only strategy.**

[![GitHub stars](https://img.shields.io/github/stars/JoelDin/keycap-gambit?style=social)](https://github.com/JoelDin/keycap-gambit/stargazers)
[![tests](https://github.com/JoelDin/keycap-gambit/actions/workflows/tests.yml/badge.svg)](https://github.com/JoelDin/keycap-gambit/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Platforms](https://img.shields.io/badge/Linux%20%C2%B7%20macOS%20%C2%B7%20Windows-supported-informational)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![License](https://img.shields.io/badge/license-MIT-yellow)

<img src="docs/demo.gif" alt="Typing a hand in Keycap Gambit: every correct word scores chips, speed multiplies everything" width="800">

```bash
pipx install https://github.com/JoelDin/keycap-gambit/archive/refs/heads/main.zip
keycap-gambit
```

<sub>On Windows, <a href="#-play-in-30-seconds">use this line</a>.</sub>

[Play now](#-play-in-30-seconds) · [How to play](#-how-to-play) · [Learn to type](#-learn-to-type) · [My keyboard](#%EF%B8%8F-my-keyboard) · [Content](#-content) · [Leer en español](README.es.md)

</div>

---

Love chasing your best score on **monkeytype**? Lost whole nights to **Balatro**, whispering
*"just one more run"*? **Keycap Gambit** is both at once:

- every hand is a short text you **type against the clock**,
- every correct word scores **chips**, your switches and gadgets add **mult**,
- your **speed multiplies everything** (70 wpm = ×1.5, 100 wpm = ×2) and a few slips barely cost anything, so it pays to be bold,
- and **boss blinds** change the rules: type in Portuguese, read mirrored words, lose your backspace...

The only way to beat ante 8 is to **actually type better**. So it ships with a full **typing school**
(a touch-typing course, monkeytype-style tests and endless texts) and a **keyboard workshop** where you
build the mechanical keyboard of your dreams, which then **sounds like real switches** while you type.

<table>
<tr>
<td width="50%"><img src="docs/workshop-demo.gif" alt="The keyboard workshop: famous keyboards, colourways and pixel-art friends"><br><sub><b>My keyboard</b>: famous boards, 12 colourways, pixel-art friends, 49 switches.</sub></td>
<td width="50%"><img src="docs/lesson-demo.gif" alt="A touch-typing lesson with the keyboard coloured by finger"><br><sub><b>Typing school</b>: every key coloured by the finger that presses it.</sub></td>
</tr>
<tr>
<td><img src="docs/shop.svg" alt="The shop: gadgets, switches and manuals"><br><sub><b>The shop</b>: gadgets, switches and manuals between blinds.</sub></td>
<td><img src="docs/results.svg" alt="Speed test results with a wpm chart"><br><sub><b>Speed tests</b>: wpm, accuracy, consistency and personal bests.</sub></td>
</tr>
</table>

### ✨ Features

- 🎹 **7 keyboards** (decks), each with its own sound and its own trick.
- 🔩 **6 switches** (seals) you install on specific keys. Every one of them **sounds different**.
- ☠️ **15 boss blinds**: type in a foreign language, mandatory accents, mirrored words, fog, one mistake and you're out...
- 🧰 **16 desk gadgets**: coffee mugs, RGB lamps, a cat that walks across your keyboard...
- 🎓 **Typing school**: a 22-lesson touch-typing course with finger guides, timed or word-count speed tests and endless texts.
- 🛠️ **My keyboard**: build your own board (60 %, 65 %, 75 %, TKL or full size, 12 colourways and a little pixel-art friend on top) or pick a famous one (HP Victus 16, Keychron K3, Aula F75, HHKB, IBM Model M, ThinkPad...), with the legends in your language. It shows up in your runs too.
- 🔊 **49 real keyboard recordings** (Cherry MX, Gateron, Holy Panda, NovelKeys Cream, Kailh Box, HHKB Topre, IBM Model M and F, Alps, a typewriter...), with **real key-down and key-up** sounds in kitty, and support for any Mechvibes sound pack.
- 🎵 **Music synthesised in real time** and near-zero audio latency.
- 🌍 **Interface in 5 languages** and **typing in 7**.
- 💾 **Autosave**: pause with Esc → *Save & go to menu*, or just quit, and pick it up later with *Continue run*, right in the middle of the hand you were typing.
- 💻 **Linux, macOS and Windows**, with **zero dependencies** on Linux and macOS (just Python and a terminal).

<div align="center">

**If it made you smile, a ⭐ helps other typists find it.**

</div>

## 🚀 Play in 30 seconds

With [pipx](https://pipx.pypa.io), on macOS and Linux:

```bash
pipx install https://github.com/JoelDin/keycap-gambit/archive/refs/heads/main.zip
keycap-gambit
```

On **Windows**, use this line to install instead. It runs the game on Python 3.14, and downloads it if you
don't have it, because one of the libraries is not ready for Python 3.15 on Windows yet:

```powershell
pipx install --python 3.14 --fetch-python missing https://github.com/JoelDin/keycap-gambit/archive/refs/heads/main.zip
keycap-gambit
```

<details>
<summary><b>I don't have pipx yet</b></summary>

| System | Commands |
|---|---|
| Windows | Install [Python](https://www.python.org/downloads/), then `py -m pip install --user pipx` and `py -m pipx ensurepath`, and open a new terminal |
| macOS | `brew install pipx` and `pipx ensurepath`, and open a new terminal |
| Fedora | `sudo dnf install pipx` |
| Debian, Ubuntu | `sudo apt install pipx` and `pipx ensurepath`, and open a new terminal |

</details>

On Windows it looks best in [Windows Terminal](https://aka.ms/terminal), and the only dependency, [`windows-curses`](https://pypi.org/project/windows-curses/), is
installed for you.

**Without pipx**, clone it and play straight away:

```bash
git clone https://github.com/JoelDin/keycap-gambit
cd keycap-gambit
python3 -m keycap_gambit        # Windows: pip install windows-curses, then py -m keycap_gambit
```

**Updating:** `pipx upgrade keycap-gambit`. **Removing it:** `pipx uninstall keycap-gambit`.

> You need Python 3.9+ and a terminal of at least **80×24** (100×30 or bigger looks best).
> The game starts in your system's language; change it with `--lang en|es|pt|fr|gl` or in **Options**.

### One menu, four things to do

<img src="docs/menu.png" alt="Main menu: Play, Learn to type, Type freely, My keyboard" width="760">

| | |
|---|---|
| ♠ **Play** | The roguelike. If you have a run saved, **Continue run** waits at the top. |
| ✎ **Learn to type** | The touch-typing course, right where you left it (*next: lesson 5*). |
| ≋ **Type freely** | Endless texts or monkeytype-style speed tests, on one screen. |
| ⌨ **My keyboard** | The one place for how your keyboard looks and sounds. |

Every item shows your progress next to it (best ante, next lesson, best wpm, your keyboard), and
`Esc` always takes you back to where you came from.

## 🃏 How to play

1. **Pick a keyboard.** It's your deck: it sets your sound and a starting perk.
2. **Every ante has three blinds**: small, big and boss. Reach the target score before you run out of hands.
3. **One hand = one short text.** Type it like a typing test. Don't like it? Press `Tab` to discard it.
4. **Score:**

   ```
   score = chips × mult × speed × accuracy
   ```

   - **Chips:** your correctly typed words, plus switches and gadgets.
   - **Mult:** comes from your hand type, your switches and your gadgets.
   - **Speed:** multiplies everything. **40 wpm = ×1, 70 wpm = ×1.5, 100 wpm = ×2.**
   - **Accuracy:** up to 3 % mistakes is free; below 97 % every 1 % costs 2 % of the score. Going faster with a
     few slips usually beats typing slowly and perfectly.
5. **Cash out and shop.** Buy gadgets, switches (install them on the key you want) and manuals that level up your hands.
6. **Survive all 8 boss blinds.** Then, if you dare, keep going in endless mode.

<img src="docs/play.svg" alt="Typing a hand, with your keyboard and its switches below" width="760">

<img src="docs/blinds.svg" alt="Choosing the next blind" width="760">

### Hands

| Hand | When | Base |
|---|---|---|
| **Divine Typist** | 100 % accuracy at 60+ wpm | 80 × 8 |
| **Flawless** | 100 % accuracy, every word right | 45 × 4 |
| **Sprinter** | 60+ wpm with 92 % accuracy | 35 × 4 |
| **Streak** | 10 or more words in a row without a mistake | 25 × 3 |
| **Paragraph** | A normal hand | 10 × 2 |
| **Stumble** | Accuracy below 80 % | 5 × 1 |

<img src="docs/score.svg" alt="Score breakdown of a hand" width="760">

## 🎓 Learn to type

No blinds, no points: just you, the keyboard and your wpm. **Learn to type** (or
`keycap-gambit --practice`) opens the course; **Type freely** has the speed tests and endless texts.

<img src="docs/lesson-demo.gif" alt="A lesson, with the keyboard coloured by finger" width="760">

### Touch-typing course (22 lessons)

It teaches you to type **without looking, with all ten fingers**, like a proper typing course:

1. **Posture and home row**: where your index fingers go (the bumps on `F` and `J`) and the rest of your fingers.
2. **Key by key**: every lesson adds a couple of keys, home row first, then the top and bottom rows.
3. **Real words, capitals, punctuation, accents and numbers**, each with its technique (Shift with the opposite hand, the accent key before the vowel...).
4. **Rhythm with full texts** and a **final exam** (25 wpm and 95 % accuracy to pass).

Every exercise shows your keyboard **coloured by finger**, the next key lit up and a hint like
`Shift → left pinky + P → right pinky`. The cursor doesn't move on if you hit the wrong key, so you learn
the right key instead of a bad habit. At the end of each lesson you see **which keys slow you down** and
earn 1 to 3 stars for accuracy and speed. Once it feels natural, hide the keyboard with `Tab`.

The finger guide follows your **layout**: Spanish, English (US), Portuguese (PT and BR), French (AZERTY),
German (QWERTZ) and Italian.

### Type freely: speed tests and endless texts

One screen for both: pick the **mode** on its first row (*endless texts*, *timed test* or *word count
test*) and the options below change to match. Press `Enter` and type.

<img src="docs/free.png" alt="Type freely: choosing between endless texts and speed tests" width="760">

**Speed tests** are just like monkeytype: **timed** (15, 30, 60 or 120 s) or **by word count** (10, 25, 50 or 100), with or
without punctuation and capitals. At the end you get your **wpm, accuracy, raw wpm, consistency** and
correct / incorrect / extra / missed characters, with a second-by-second chart. It keeps your
**personal bests** for every mode and your recent results.

<img src="docs/results.svg" alt="Speed test results" width="760">

**Endless texts** are meaningful texts (not random words) that never end. You choose whether they have **punctuation,
capitals and accents**, or **just letters**. Press `Esc` whenever you want to stop and see your results.

<img src="docs/typing.svg" alt="Typing in endless mode" width="760">

### Keyboard sound

In the school (and in your runs, if you like), every key plays a **real recording** of a keyboard: 49
of them, sorted by switch type, all under licences that allow sharing them. Pick yours in
**My keyboard → Sound → Switches**: `←` `→` flick through them, `Enter` opens the full list, where each one
plays as you move and you can type to try it.

| Type | Recordings |
|---|---|
| Linear | Everglide Oreo, NovelKeys Cream, Cherry MX Red and Black (several), Gateron Black, Black Ink and Red Ink, Alpaca, Tealios, Razer Yellow, Leopold FC980M, WhiteFox, a *thocky* custom... |
| Tactile | Holy Panda, Everglide Crystal Purple, Cherry MX Brown (several) and Clear, Gateron Baby Kangaroo, Kinesis Advantage |
| Clicky | Cherry MX Blue (several), Gateron Blue, Kailh Box Jade and Box Navy, Cherry KC 1000 |
| Topre | HHKB Professional, Topre Purple Hybrid, Topre |
| Vintage | IBM Model M and Model F (buckling spring), Alps (SKCM Blue, Apple Standard Keyboard, Omnikey), Technics, an electric typewriter |
| Other | MacBook Pro 2013 (scissor), an office keyboard (membrane) |

<img src="docs/switches.png" alt="The full list of switches, with the current one marked" width="760">

How it sounds, taking the best ideas from [Mechvibes](https://mechvibes.com), Klack,
[Mechanify](https://github.com/abraraltaf92/mechanify) and [kbs.im](https://kbs.im):

- **Real key down and key up.** In terminals that speak the
  [kitty keyboard protocol](https://sw.kovidgoyal.net/kitty/keyboard-protocol/) (kitty, foot, WezTerm,
  Ghostty, Alacritty...), the game knows when each key goes down and when you **let go**: the press
  sounds on the way down and the release on the way up, like a real keyboard. **Holding a key down
  doesn't machine-gun.**
- **In other terminals** only the characters arrive, so the release plays after a natural press time,
  and key auto-repeat is detected and kept quiet.
- **Stereo:** every key sounds from its place on the board (Q on the left, Enter on the right).
- **Never twice the same:** each press varies slightly in pitch and volume (±3 %), and every key has its own recording.
- **No pile-ups, no clipping:** a key can't overlap itself and a limiter keeps fast typing clean.
- **Settings:** press only, release only or both; natural, deeper or brighter tone; stereo on or off.
- **Instant:** the hit starts on the very first sample of each recording and the audio goes straight to
  the sound system with a few milliseconds of buffer. The screen shows your real output delay.

> 🎧 With **Bluetooth headphones** there will always be some delay (100–250 ms, depending on the codec):
> that's Bluetooth, and it happens with every app. Speakers or wired headphones are instant.

**Want another keyboard?** Drop any [Mechvibes](https://mechvibes.com/sound-packs) pack (folder or
`.zip`, v1 or v2) into the `soundpacks` folder (see [Saving](#-saving)) and it shows up under
*Your packs*. Packs installed in Mechvibes itself are found too. Reading `.ogg` or `.mp3` packs needs
`ffmpeg`; they're converted once and cached.

## 🛠️ My keyboard

<img src="docs/workshop-demo.gif" alt="My keyboard: famous keyboards, colourways, drawings and the switch list" width="760">

**My keyboard** is the one place for how your keyboard looks and sounds, in three tabs (`Tab` moves
between them, and whatever you type sounds and lights up on the board):

- **Look**: model, size, colours, drawing and key legends.
- **Sound**: the switches (`Enter` opens the full list), when they sound (key down, up or both), tone and stereo.
- **In a run**: whether runs use your keyboard or the classic one, and whether typing in a run sounds
  like the game's switches or like your recording.

What you can build:

- **Custom**: pick the **size** (60 %, 65 %, 75 %, TKL or 100 % with numpad), the **colourway**
  (Gambit, Panda, Sakura, Ocean, Retro, Matcha, Synthwave, Coffee, Midnight, Rainbow, Mint and Carbon)
  and a pixel-art **drawing** sitting on top of it (chess knight, cat, cherry blossom, whale, floppy
  disk, cactus, rocket, rubber duck...).
- **Famous models**: HP Victus 16, Keychron K3, Aula F75 (with its knob), HHKB Professional, Apple
  Magic Keyboard, MacBook Air, ThinkPad (with the red TrackPoint), IBM Model M, Corsair K70 and Logitech
  MX Keys.
- **Switches**: the recording it sounds with.
- **Key legends**: every board can wear Spanish ISO legends (with `Ñ`, `Ç` and the L-shaped Enter),
  US ANSI, AZERTY, QWERTZ, ABNT2, Portuguese or Italian. Or none at all: **blank keycaps**, the classic
  way to learn not to look (the next key still lights up).

| | |
|---|---|
| <img src="docs/kb-sakura.svg" alt="Sakura 65 %" width="370"> | <img src="docs/kb-synthwave.svg" alt="Synthwave 75 %" width="370"> |
| <img src="docs/kb-ocean.svg" alt="Ocean TKL" width="370"> | <img src="docs/kb-mint.svg" alt="Mint 60 %" width="370"> |
| <img src="docs/kb-retro.svg" alt="Retro 100 %" width="370"> | <img src="docs/kb-victus.svg" alt="HP Victus 16, Spanish ISO" width="370"> |

Your keyboard appears **in your runs** (with the switches you install painted on their keys), in the
shop, in the pause menu and in the school, where lessons colour every key by the finger that presses it.
Prefer the game's classic keyboard? Switch it in **My keyboard → In a run**, where you can also choose
**how typing sounds in a run**: the game's switches (each one with its own sound, as always) or your
real keyboard recording.

In kitty, WezTerm, Ghostty, foot, Alacritty, iTerm2 and GNOME Terminal the colours are exact; elsewhere
the game uses the nearest of the 256 terminal colours. With the kitty keyboard protocol, keys light up
while you hold them (Shift, Ctrl and friends included).

## 🧩 Content

### Keyboards (decks)

| Keyboard | Effect | Unlock |
|---|---|---|
| Office Keyboard | Soft membrane, no tricks | From the start |
| Red Mechanical | Starts with Red Switches on `E` and `A` | From the start |
| Clicky Blue | Blue Switch on `O` and +1 discard | From the start |
| Chiclet Laptop | Start with $10, interest capped at $7 | Reach ante 3 |
| Compact 60% | Shorter texts, 3 hands, +3 mult | Reach ante 5 |
| Ergonomic Split | Sprinter from 50 wpm, accuracy penalty halved | Reach ante 7 |
| Typewriter | ×2 mult, **no backspace**. Ding! | Win a run |

### Switches (seals)

Buy them in the shop and choose which key gets them. Tip: put them on the most common letters of your language.

| Switch | Effect on every correct press | Sound |
|---|---|---|
| 🟥 Red Switch | +3 chips | smooth linear |
| 🟦 Blue Switch | +0.3 mult | clicky double click |
| 🟫 Brown Switch | 25 % chance of $1 | tactile bump |
| 🟨 Golden Panda | ×1.03 mult | deep *thock* |
| 🩵 Glass Switch | ×1.1 mult, but an 8 % chance to **shatter** | glass chime |
| 🟪 Silent Switch | erases one mistake from your accuracy | muted |

<img src="docs/shop.svg" alt="The shop" width="760">

### Boss blinds

| Boss | Rule |
|---|---|
| The Tourist | Every word in another language |
| The Polyglot | Each word in a different language |
| The Academy | Words with mandatory accents (`canción`, `pingüino`...) |
| The Mirror | Words are shown backwards |
| The Fog | You only see the current and the next word |
| The Ghost | Once you start a word it fades: you only see its next letter |
| The Shouter | EVERYTHING IN CAPITALS |
| The Grammarian | Capitals and punctuation |
| The Accountant | Numbers between the words |
| The Perfectionist | The third mistake ends the hand |
| Point of No Return | No backspace |
| The Thief | Your switches don't work |
| The Lefty | Only words typed with the left hand |
| The Coder | Code and symbols: `x==y`, `arr[0]`, `=>` |
| The Clock | Time limit per hand |
| **Grandmaster** | The final boss: two of the above at once (never The Perfectionist or The Mirror) |

### Desk gadgets

Coffee Mug, Wrist Rest, RGB Lamp, Rubber Duck, Metronome, Coiled Cable, Desk Plant (grows every blind),
Dictionary, Sticky Note, Trash Bin, Headphones, Piggy Bank, Correction Tape, Energy Drink, Cat on the Keyboard
and Ergonomic Chair. Carry up to 5 and sell them for half their price.

## 🔊 Sound and music

- The roguelike **synthesises its audio on the fly**, no samples: every switch has its own sound (click,
  tactile bump, *thock*, glass, typewriter) and the space bar sounds deeper, like a stabiliser.
- Five music themes: the menu (casino lounge), the shop (jazz), loading screens (arpeggios), hands
  (soft lo-fi) and bosses (tension).
- The mixer talks straight to the sound system with a tiny buffer, so every key sounds the moment you press it:

| System | Audio output |
|---|---|
| Linux | PulseAudio / PipeWire through `libpulse-simple` (~20 ms); otherwise `pacat`, `pw-cat` or `aplay` |
| macOS | CoreAudio (AudioQueue), ~30 ms; `afplay` as a last resort |
| Windows | WinMM (waveOut), ~40 ms |

Everything goes through Python's `ctypes`: nothing to install. With no sound device the game still
works, silently. Adjust or mute music and effects in **Options**.

## 💾 Saving

- Your run saves itself all the time, down to the hand you are typing (words, what you typed and
  the clock). Press Esc → **Save & go to menu** to do something else (a lesson, a speed test...),
  or just close the game, and **Continue run** puts you back at the same letter.
- Stats (best wpm, best hand, words typed...) and unlocked keyboards are saved immediately, even if
  you don't finish the run.
- Course progress, speed-test records and your keyboard setup are saved too.

| System | Save file | Your sound packs |
|---|---|---|
| Linux / macOS | `~/.local/share/keycap-gambit/save.json` | `~/.local/share/keycap-gambit/soundpacks/` |
| Windows | `%APPDATA%\keycap-gambit\save.json` | `%APPDATA%\keycap-gambit\soundpacks\` |

## 🌍 Languages

- **Interface:** English, español, português, français, galego.
- **Typing:** English, Spanish, Portuguese, French, German, Italian and Galician. Chosen in **Options**,
  separately from the interface language.

## ⌨️ Controls

| Key | Action |
|---|---|
| Type | type the current word |
| `Space` | next word |
| `Backspace` / `Ctrl+W` | delete a letter / delete a word |
| `Tab` | discard the text (before you start) |
| `Enter` | confirm / speed up scoring |
| `Esc` | pause (see hands, see your keyboard, options) |
| `←` `→` `↑` `↓` | move around menus and the shop |

In the school: `Tab` restarts the test (or shows / hides the keyboard in lessons) and `Esc` leaves.

Command line: `--practice` (straight to the typing course), `--lang en|es|pt|fr|gl`, `--mute`, `--seed N`
(replay a run), `--unlock-all` and `--no-kitty` (don't use the kitty keyboard protocol).

### Best terminals

Anything with Unicode and 256 colours works: GNOME Terminal, Konsole, Terminal.app, Windows Terminal...
For exact colours and real key-up sounds, use [kitty](https://sw.kovidgoyal.net/kitty/),
[WezTerm](https://wezfurlong.org/wezterm/), [Ghostty](https://ghostty.org) or
[foot](https://codeberg.org/dnkl/foot). On Windows, use Windows Terminal rather than the old console.

## 🧑‍💻 Development

```bash
python3 -m unittest discover -s tests -t .
python3 tools/smoke.py      # runs the real game in a pseudo-terminal and plays a few sounds
```

CI runs the tests and the smoke test on Linux, macOS and Windows.

| File | What's inside |
|---|---|
| `engine.py` | Rules: typing session, scoring, runs and the shop |
| `content.py` | Keyboards, switches, gadgets and bosses |
| `synth.py` / `audio.py` | Sound and music synthesis, and the real-time mixer with its audio outputs |
| `app.py` / `ui.py` | `curses` screens and drawing helpers |
| `practice.py` / `trainer.py` | The typing school: screens, layouts and fingers, lessons, monkeytype-style tests |
| `keysound.py` / `sounds/` | Real keyboard recordings and Mechvibes packs |
| `kbproto.py` | The kitty keyboard protocol: real key down, repeat and up |
| `kbdesign.py` / `workshop.py` | Keyboard designs (shapes, colours, drawings, famous models) and the workshop |
| `tools/` | How the sound packs are built (`build_soundpacks.py`, `slicer.py`) and the smoke test |
| `i18n*.py` / `words.py` / `texts.py` | Translations, word lists and practice texts |

Ideas? A new boss, a gadget, another language, your own keyboard? Open an issue or a pull request.
Adding a typing language is just a word list in `words.py`.

---

<div align="center">

### Enjoying Keycap Gambit?

**[⭐ Star it on GitHub](https://github.com/JoelDin/keycap-gambit)**, share your best wpm in an
[issue](https://github.com/JoelDin/keycap-gambit/issues), or tell a friend who types too slowly.

</div>

<sub>A fan project inspired by the feel of Balatro and Monkeytype. It isn't affiliated with either, and
its content, code and music are original. Keyboard names belong to their makers; the designs here are
drawings made for the game. Code under the MIT license. The keyboard recordings come from Mechvibes
(CC BY 4.0), kbs.im (MIT), the Sony Keyboard Sound Dataset (MIT) and CC0 Freesound recordings: see
[keycap_gambit/sounds/CREDITS.md](keycap_gambit/sounds/CREDITS.md).</sub>
