# Keyboard sound credits

The typing school plays real recordings of mechanical keyboards. They are not
made by this project and keep their own licenses (the game's code is MIT).

## Mechvibes built-in packs (`mv-*.kgs`)

Keyboard sounds from Mechvibes (https://mechvibes.com).

- Recorded and made by Hai Nguyen, the Mechvibes maintainer. Copyright (c) Hai Nguyen.
- Licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0):
  https://creativecommons.org/licenses/by/4.0/ . The material is provided as-is,
  without warranties of any kind (see section 5 of the license).
- Source: https://github.com/hainguyents13/mechvibes/tree/f36dceaf3143cbcbf26835f76aaa18e665667397/soundpacks/keyboard
- Packs used: cherrymx-black-abs, cherrymx-black-pbt, cherrymx-red-abs, cherrymx-brown-abs,
  cherrymx-brown-pbt, cherrymx-blue-abs, cherrymx-blue-pbt, topre-purple-hybrid-pbt,
  eg-crystal-purple, eg-oreo.

## kbs.im, Mechanical Keyboard Simulator (`kb-*.kgs`)

- Source: https://github.com/tplai/kbsim/tree/ba103f3b0afa9dab80447aa2e7e2ed80b6bd80e4/src/assets/audio
- Switches used: cream, holypanda, alpaca, turquoise, blackink, redink, mxblack, mxbrown,
  mxblue, boxnavy, buckling, bluealps, topre.
- License (MIT):

  > Copyright (c) Thomas Lai
  >
  > Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
  >
  > The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
  >
  > THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Changes made

Both sets were modified by `tools/build_soundpacks.py`: decoded, mixed down to mono
44.1 kHz, cut into one press and one release clip per key, the quiet part before each
hit removed so it plays the instant a key is typed, short fades added, and the volume
of each pack evened out. Clips are stored as raw 16-bit PCM inside the `.kgs` zip files.
