<div align="center">

# ⌨️ KEYCAP GAMBIT

### Un roguelike de mecanografía para tu terminal

**Tus teclados son barajas. Tus switches son sellos. Tus dedos son la única estrategia.**

[![tests](https://github.com/JoelDin/keycap-gambit/actions/workflows/tests.yml/badge.svg)](https://github.com/JoelDin/keycap-gambit/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Sistemas](https://img.shields.io/badge/Linux%20%C2%B7%20macOS%20%C2%B7%20Windows-compatible-informational)
![Dependencias](https://img.shields.io/badge/dependencias-0-brightgreen)
![Licencia](https://img.shields.io/badge/licencia-MIT-yellow)

<img src="docs/demo.gif" alt="Partida de Keycap Gambit: escribiendo una mano y puntuándola" width="760">

[Jugar ahora](#-jugar-en-30-segundos) · [Cómo se juega](#-cómo-se-juega) · [Aprender a escribir](#-aprender-a-escribir) · [Mi teclado](#%EF%B8%8F-mi-teclado) · [Contenido](#-contenido) · [English](README.md)

</div>

---

¿Te gusta hacer tests de velocidad en **monkeytype**? ¿Te has pasado horas con un roguelike de cartas
como **Balatro** diciendo *"una partida más"*? **Keycap Gambit** junta las dos cosas: cada mano es un
texto que escribes contra el reloj, cada palabra bien escrita suma fichas, tu velocidad multiplica la
puntuación y las ciegas jefe te cambian las reglas a mitad de partida.

La única forma de llegar al ante 8 es **escribir mejor**: más rápido, con pocos fallos y con un teclado bien montado.
Y para eso trae su propia **escuela de mecanografía**: un curso que te enseña a escribir con los diez
dedos, tests de velocidad como los de monkeytype y textos para practicar sin parar, sonando como el
teclado mecánico que elijas.

- 🎹 **7 teclados** (barajas), cada uno con su sonido y su truco.
- 🔩 **6 switches** (sellos) que instalas en teclas concretas. Cada uno **suena distinto** al pulsarlo.
- ☠️ **15 ciegas jefe**: escribir en inglés, poner tildes, leer palabras al revés, niebla, un solo error y fuera...
- 🧰 **16 accesorios de escritorio**: tazas de café, lámparas RGB, un gato que se sube al teclado...
- 🎓 **Escuela de mecanografía**: curso de 22 lecciones con guía de dedos, test de velocidad por tiempo o por palabras y textos sin parar.
- ⌨️ **49 grabaciones reales de teclados** para practicar (Cherry MX, Gateron, Holy Panda, NovelKeys Cream, Kailh Box, HHKB Topre, IBM Model M y F, Alps, máquina de escribir...), con **bajada y subida de verdad** en kitty, y puedes añadir cualquier pack de Mechvibes.
- 🛠️ **Mi teclado**: monta el tuyo (60 %, 65 %, 75 %, TKL o 100 %, 12 combinaciones de colores y un dibujito encima) o elige uno famoso (HP Victus 16, Keychron K3, Aula F75, HHKB, Model M, ThinkPad...), con las teclas en tu idioma. Sale también en la partida.
- 🎵 **Música sintetizada en tiempo real** y sonido con latencia mínima.
- 🌍 **Interfaz en 5 idiomas** (gallego incluido) y **7 idiomas para escribir**.
- 💾 **Guardado automático**: pausa con Esc → *Guardar y salir al menú*, o simplemente cierra, y sigue luego con *Continuar partida* en mitad de la mano que estabas escribiendo.
- 💻 **Linux, macOS y Windows**, sin dependencias en Linux y macOS: solo Python y una terminal.

## 🚀 Jugar en 30 segundos

Con [pipx](https://pipx.pypa.io), en macOS y Linux:

```bash
pipx install https://github.com/JoelDin/keycap-gambit/archive/refs/heads/main.zip
keycap-gambit
```

En **Windows**, instálalo con esta otra línea. Usa Python 3.14 para el juego, y lo descarga si no lo tienes,
porque una de las librerías todavía no está lista para Python 3.15 en Windows:

```powershell
pipx install --python 3.14 --fetch-python missing https://github.com/JoelDin/keycap-gambit/archive/refs/heads/main.zip
keycap-gambit
```

<details>
<summary><b>Todavía no tengo pipx</b></summary>

| Sistema | Comandos |
|---|---|
| Windows | Instala [Python](https://www.python.org/downloads/), luego `py -m pip install --user pipx` y `py -m pipx ensurepath`, y abre otra terminal |
| macOS | `brew install pipx` y `pipx ensurepath`, y abre otra terminal |
| Fedora | `sudo dnf install pipx` |
| Debian, Ubuntu | `sudo apt install pipx` y `pipx ensurepath`, y abre otra terminal |

</details>

Para actualizar, `pipx upgrade keycap-gambit`. Para quitarlo, `pipx uninstall keycap-gambit`.

¿Sin `pipx`? Clona y juega directamente:

```bash
git clone https://github.com/JoelDin/keycap-gambit
cd keycap-gambit
python3 -m keycap_gambit        # Windows: pip install windows-curses, y luego py -m keycap_gambit
```

> Necesitas Python 3.9+ y una terminal de al menos **80×24** (mejor 100×30).
> En Windows se ve mejor en [Windows Terminal](https://aka.ms/terminal), y la única dependencia (`windows-curses`) se instala sola.

### Un menú, cuatro cosas que hacer

<img src="docs/menu.png" alt="Menú principal: Jugar, Aprender a escribir, Escribir sin parar, Mi teclado" width="760">

| | |
|---|---|
| ♠ **Jugar** | El roguelike. Si tienes una partida guardada, **Continuar partida** aparece arriba del todo. |
| ✎ **Aprender a escribir** | El curso de mecanografía, justo por donde ibas (*siguiente: lección 5*). |
| ≋ **Escribir sin parar** | Textos sin fin o tests de velocidad como en monkeytype, en una sola pantalla. |
| ⌨ **Mi teclado** | El único sitio para cómo se ve y cómo suena tu teclado. |

Cada opción muestra tu progreso al lado (mejor ante, siguiente lección, récord de ppm, tu teclado) y
`Esc` siempre te devuelve a donde estabas.

## 🃏 Cómo se juega

1. **Elige un teclado.** Es tu baraja: define tu sonido y una ventaja inicial.
2. **Cada ante tiene tres ciegas**: pequeña, grande y jefe. Llega a la puntuación objetivo antes de quedarte sin manos.
3. **Una mano = un texto corto.** Escríbelo como en un test de mecanografía. Si no te gusta, pulsa `Tab` para descartarlo.
4. **Puntúa:**

   ```
   puntuación = fichas × multi × velocidad × precisión
   ```

   - **Fichas:** las palabras bien escritas, más los switches y los accesorios.
   - **Multi:** sale de tu jugada, de los switches y de los accesorios.
   - **Velocidad:** multiplica todo. **40 ppm = ×1, 70 ppm = ×1,5, 100 ppm = ×2.**
   - **Precisión:** hasta un 3 % de fallos es gratis; por debajo del 97 %, cada 1 % quita un 2 % de la
     puntuación. Ir más rápido con algún fallo suele dar más que ir lento y perfecto.
5. **Cobra y compra.** En la tienda hay accesorios, switches (que instalas en la tecla que quieras) y manuales para subir de nivel tus jugadas.
6. **Sobrevive a las 8 ciegas jefe.** Después, si te atreves, sigue en modo infinito.

### Jugadas

| Jugada | Cuándo ocurre | Base |
|---|---|---|
| **Mecanógrafo Divino** | 100 % de precisión y 60+ ppm | 80 × 8 |
| **Impecable** | 100 % de precisión, todo bien escrito | 45 × 4 |
| **Velocista** | 60+ ppm con un 92 % de precisión | 35 × 4 |
| **Racha** | 10 o más palabras seguidas sin fallo | 25 × 3 |
| **Párrafo** | Una mano normal | 10 × 2 |
| **Tropiezo** | Precisión por debajo del 80 % | 5 × 1 |

<img src="docs/score.svg" alt="Desglose de la puntuación de una mano" width="760">

## 🎓 Aprender a escribir

Aquí no hay ciegas ni puntos: solo tú, el teclado y tus ppm. **Aprender a escribir** (o
`keycap-gambit --practice`) abre el curso; **Escribir sin parar** tiene los tests de velocidad y los
textos sin fin, en una sola pantalla: eliges el **modo** en la primera fila (*textos sin fin*, *test por
tiempo* o *test por palabras*) y debajo cambian las opciones.

<img src="docs/lesson-demo.gif" alt="Lección del curso con el teclado coloreado por dedos" width="760">

### Curso de mecanografía (22 lecciones)

Te enseña a escribir **sin mirar el teclado y con los diez dedos**, igual que un curso de toda la vida:

1. **Postura y fila base**: dónde van los índices (los bultitos de la `F` y la `J`) y el resto de dedos.
2. **Letra a letra**: cada lección añade un par de teclas, primero la fila base, luego la de arriba y la de abajo.
3. **Palabras reales, mayúsculas, puntuación, tildes y números**, cada cosa con su técnica (Mayús con la mano contraria, tecla de acento antes de la vocal...).
4. **Ritmo con textos** y un **examen final** (25 ppm y 95 % de precisión para aprobar).

En cada ejercicio ves el teclado **coloreado por dedos**, la siguiente tecla iluminada y una pista del
tipo `Mayús → meñique izquierdo + P → meñique derecho`. El cursor no avanza si te equivocas, así que
aprendes la tecla correcta y no una mala costumbre. Al final de cada lección te dice **qué teclas te cuestan
más** y te da de 1 a 3 estrellas según tu precisión y velocidad. Cuando ya te salga solo, oculta el teclado con `Tab`.

La guía de dedos se adapta a tu **distribución**: español, inglés (US), portugués (PT y BR), francés (AZERTY), alemán (QWERTZ) e italiano.

### Test de velocidad

Como en monkeytype: **por tiempo** (15, 30, 60 o 120 s) o **por número de palabras** (10, 25, 50 o 100), con o
sin puntuación y mayúsculas. Al acabar ves tus **ppm, precisión, ppm brutas, constancia** y los caracteres
bien/mal/de más/que faltan, con una gráfica segundo a segundo. Guarda tus **récords** de cada modo y tus últimos resultados.

<img src="docs/results.svg" alt="Resultados de un test de velocidad" width="760">

### Textos sin parar

Textos con sentido (no palabras sueltas) que se encadenan sin fin. Tú decides si llevan **puntuación,
mayúsculas y tildes**, o si prefieres **solo letras**. Pulsa `Esc` cuando quieras parar y verás tus resultados.

<img src="docs/typing.svg" alt="Escribiendo en el modo de textos sin parar" width="760">

### Sonido del teclado

En la escuela (y en la partida, si quieres), cada tecla suena con una **grabación real** de un teclado:
49 en total, ordenadas por tipo de switch, todas con licencias que permiten compartirlas. Elige la tuya
en **Mi teclado → Sonido → Switches**: con `←` `→` las vas pasando y con `Enter` abres la lista completa,
donde cada una suena al moverte y puedes escribir para probarla:

| Tipo | Grabaciones |
|---|---|
| Lineales | Everglide Oreo, NovelKeys Cream, Cherry MX Red y Black (varias), Gateron Black, Black Ink y Red Ink, Alpaca, Tealios, Razer Yellow, Leopold FC980M, WhiteFox, un custom *thocky*... |
| Táctiles | Holy Panda, Everglide Crystal Purple, Cherry MX Brown (varias) y Clear, Gateron Baby Kangaroo, Kinesis Advantage |
| Clicky | Cherry MX Blue (varias), Gateron Blue, Kailh Box Jade y Box Navy, Cherry KC 1000 |
| Topre | HHKB Professional, Topre Purple Hybrid, Topre |
| Clásicos | IBM Model M y Model F (muelle de pandeo), Alps (SKCM Blue, Apple Standard Keyboard, Omnikey), Technics, máquina de escribir eléctrica |
| Otros | MacBook Pro 2013 (tijera), teclado de oficina (membrana) |

<img src="docs/switches.png" alt="La lista completa de switches, con el actual marcado" width="760">

Cómo suena, tomando lo mejor de [Mechvibes](https://mechvibes.com), Klack,
[Mechanify](https://github.com/abraraltaf92/mechanify) y [kbs.im](https://kbs.im):

- **Bajada y subida de verdad.** En terminales con el
  [protocolo de teclado de kitty](https://sw.kovidgoyal.net/kitty/keyboard-protocol/) (kitty, foot,
  WezTerm, Ghostty, Alacritty...), el juego sabe cuándo bajas y cuándo **sueltas** cada tecla: el golpe
  suena al bajar y la subida al soltar, como en un teclado real. **Mantener una tecla pulsada no
  repite el sonido.**
- **En los demás terminales** solo llegan las letras, así que la subida suena tras un tiempo de
  pulsación natural y la autorrepetición (tecla mantenida) se detecta y no hace ruido.
- **Estéreo:** cada tecla suena desde su sitio del teclado (la Q a la izquierda, el Enter a la derecha).
- **Nunca suena igual dos veces:** cada pulsación varía un poco de tono y volumen (±3 %), y cada
  tecla tiene su propia grabación.
- **Sin solapes ni saturación:** una tecla no puede sonar dos veces a la vez y un limitador evita
  que se sature al escribir rápido.
- **Ajustes:** solo bajada, solo subida o las dos; tono natural, más grave o más brillante;
  estéreo sí o no.
- **Al instante:** el golpe empieza justo al principio de cada grabación y el audio va directo a
  PulseAudio / PipeWire con unos 20 ms de búfer. La pantalla te enseña el retraso real de tu salida.

> 🎧 Con **auriculares Bluetooth** siempre habrá algo de retraso (100–250 ms, según el códec): lo pone
> el Bluetooth y pasa con cualquier programa. Con altavoces o con cable es instantáneo.

**¿Quieres otro teclado?** Copia cualquier pack de [Mechvibes](https://mechvibes.com/sound-packs)
(carpeta o `.zip`, formato v1 o v2) en `~/.local/share/keycap-gambit/soundpacks/` y aparecerá en
*Tus packs*. También encuentra los que tengas instalados en Mechvibes. Para leer `.ogg` o `.mp3`
hace falta `ffmpeg`; se convierte una sola vez y se guarda en caché.

Las grabaciones vienen de Mechvibes (CC BY 4.0), kbs.im (MIT), el Keyboard Sound Dataset de Sony
(MIT) y grabaciones CC0 de Freesound. Créditos y licencias en
[`keycap_gambit/sounds/CREDITS.md`](keycap_gambit/sounds/CREDITS.md).

## 🛠️ Mi teclado

<img src="docs/workshop-demo.gif" alt="Mi teclado: modelos famosos, colores, dibujos y la lista de switches" width="760">

**Mi teclado** es el único sitio para cómo se ve y cómo suena tu teclado, en tres pestañas (`Tab` pasa
de una a otra, y todo lo que escribes suena y se ilumina en el teclado):

- **Aspecto**: modelo, tamaño, colores, dibujo e idioma de las teclas.
- **Sonido**: los switches (`Enter` abre la lista completa), cuándo suenan (al bajar, al subir o ambos), tono y estéreo.
- **En la partida**: si la partida usa tu teclado o el clásico, y si al escribir suenan los switches del
  juego o tu grabación.

Lo que puedes montar:

- **Personalizado**: tú eliges el **tamaño** (60 %, 65 %, 75 %, TKL u 100 % con teclado numérico),
  los **colores** (Gambito, Panda, Sakura, Océano, Retro, Matcha, Synthwave, Café, Medianoche,
  Arcoíris, Menta y Carbono) y un **dibujo** pixel art sentado encima del teclado (caballo de ajedrez,
  gato, flor de cerezo, ballena, disquete, cactus, cohete, patito de goma...).
- **Switches**: la grabación con la que suena.
- **Modelos famosos**: HP Victus 16, Keychron K3, Aula F75 (con su rueda), HHKB Professional, Apple
  Magic Keyboard, MacBook Air, ThinkPad (con su punto rojo), IBM Model M, Corsair K70 y Logitech MX Keys.
- **Idioma de las teclas**: todos se pueden poner en español ISO (con su `Ñ`, su `Ç` y el Enter en L),
  inglés ANSI, AZERTY, QWERTZ, ABNT2, portugués o italiano. O sin letras: **teclas lisas**, el truco
  clásico para aprender a no mirar (la siguiente tecla se sigue iluminando).

<img src="docs/victus.svg" alt="HP Victus 16 en español" width="760">

Tu teclado aparece **en la partida** (con los switches que vas instalando pintados en sus teclas), en
la tienda, en la pausa y en la escuela, donde las lecciones colorean cada tecla según el dedo que la
pulsa. Si prefieres el teclado clásico del juego, cámbialo en **Mi teclado → En la partida**.

También puedes elegir **cómo suena al escribir en la partida**: los switches del juego (cada switch
con su sonido, como siempre) o la grabación de teclado real que elegiste en **Mi teclado**.

En kitty los colores son exactos y las teclas se iluminan mientras las mantienes pulsadas (también
`Shift`, `Ctrl` y compañía); en otros terminales se usa el color más parecido de los 256.

## 🧩 Contenido

### Teclados (barajas)

| Teclado | Efecto | Cómo se consigue |
|---|---|---|
| Teclado de Oficina | Membrana blandita, sin trucos | Desde el principio |
| Mecánico Rojo | Empieza con Switches Rojos en `E` y `A` | Desde el principio |
| Clicky Azul | Switch Azul en `O` y +1 descarte | Desde el principio |
| Portátil Chiclet | Empiezas con $10, interés máximo $7 | Llega al ante 3 |
| 60% Compacto | Textos más cortos, 3 manos, +3 multi | Llega al ante 5 |
| Split Ergonómico | Velocista desde 50 ppm, la precisión penaliza la mitad | Llega al ante 7 |
| Máquina de Escribir | ×2 multi, **sin tecla de retroceso**. ¡Ding! | Gana una partida |

### Switches (sellos)

Los compras en la tienda y eliges en qué tecla instalarlos. Truco: ponlos en las letras más
frecuentes de tu idioma.

| Switch | Efecto por cada pulsación correcta | Sonido |
|---|---|---|
| 🟥 Rojo | +3 fichas | lineal y suave |
| 🟦 Azul | +0.3 multi | clicky, doble clic |
| 🟫 Marrón | 25 % de ganar $1 | táctil |
| 🟨 Panda Dorado | ×1.03 multi | *thock* profundo |
| 🩵 Cristal | ×1.1 multi, pero un 8 % de **romperse** | campanita de cristal |
| 🟪 Silencioso | borra un error de tu precisión | apagado |

<img src="docs/shop.svg" alt="La tienda" width="760">

### Ciegas jefe

| Jefe | Regla |
|---|---|
| El Turista | Todas las palabras en otro idioma |
| El Políglota | Cada palabra en un idioma distinto |
| La Academia | Palabras con tildes obligatorias (`canción`, `pingüino`...) |
| El Espejo | Las palabras se ven al revés |
| La Niebla | Solo ves la palabra actual y la siguiente |
| El Fantasma | Al empezar una palabra se desvanece: solo ves su siguiente letra |
| El Gritón | TODO EN MAYÚSCULAS |
| La Gramática | Mayúsculas y puntuación |
| El Contable | Números entre las palabras |
| El Perfeccionista | Al tercer error se acaba la mano |
| El Sin Retorno | Sin tecla de retroceso |
| El Ladrón | Tus switches no funcionan |
| El Zurdo | Solo palabras de la mano izquierda |
| El Programador | Código y símbolos: `x==y`, `arr[0]`, `=>` |
| El Reloj | Tiempo límite por mano |
| **Gran Maestro** | El jefe final: combina dos de los anteriores (nunca El Perfeccionista ni El Espejo) |

### Accesorios de escritorio

Taza de Café, Reposamuñecas, Lámpara RGB, Patito de Goma, Metrónomo, Cable en Espiral, Planta de
Escritorio (crece con cada ciega), Diccionario, Post-it, Papelera, Auriculares, Hucha, Típex, Bebida
Energética, Gato en el Teclado y Silla Ergonómica. Puedes llevar hasta 5 y venderlos por la mitad de
su precio.

## 🔊 Sonido y música

El juego roguelike **sintetiza su audio al vuelo**, sin samples:
- Cada switch tiene su propio sonido: clic, bump táctil, *thock*, cristal o máquina de escribir. El espacio suena más grave, como un estabilizador.
- En la escuela de mecanografía suenan grabaciones reales de teclados (mira [Sonido del teclado](#sonido-del-teclado)).
- Hay cinco temas musicales: el menú (lounge de casino), la tienda (jazz), las pantallas de carga (arpegios), las manos (lo-fi suave) y los jefes (tensión).
- El mezclador habla directamente con el sistema de sonido con un búfer mínimo, para que cada tecla suene en cuanto la pulsas:

| Sistema | Salida de audio |
|---|---|
| Linux | PulseAudio / PipeWire con `libpulse-simple` (~20 ms); si no, `pacat`, `pw-cat` o `aplay` |
| macOS | CoreAudio (AudioQueue), ~30 ms; `afplay` como último recurso |
| Windows | WinMM (waveOut), ~40 ms |

Todo va por `ctypes` de Python: no hay que instalar nada. Sin tarjeta de sonido también se puede jugar,
en silencio. Puedes ajustar o quitar la música y los efectos en **Opciones**.

## 💾 Guardado

- La partida se guarda sola todo el rato, incluida la mano que estás escribiendo (palabras, lo que
  llevas escrito y el reloj). Pulsa Esc → **Guardar y salir al menú** para hacer otra cosa (una
  lección, un test...), o cierra el juego, y **Continuar partida** te deja en la misma letra.
- Tus estadísticas (mejor ppm, mejor mano, palabras escritas...) y los teclados desbloqueados se
  guardan al momento, aunque no termines la partida.
- El progreso del curso, tus récords de velocidad y tu teclado elegido también se guardan.
- Todo está en `~/.local/share/keycap-gambit/save.json` (Linux y macOS) o en `%APPDATA%\keycap-gambit\save.json` (Windows). Tus packs de sonido van en la carpeta `soundpacks` de al lado.

## 🌍 Idiomas

- **Interfaz:** español, English, português, français, galego.
- **Para escribir:** español, inglés, portugués, francés, alemán, italiano y gallego. Se elige en **Opciones**, por separado de la interfaz.

## ⌨️ Controles

| Tecla | Acción |
|---|---|
| Escribir | escribir la palabra actual |
| `Espacio` | pasar a la siguiente palabra |
| `Retroceso` / `Ctrl+W` | borrar letra / borrar palabra |
| `Tab` | descartar el texto (antes de empezar) |
| `Enter` | aceptar / acelerar la puntuación |
| `Esc` | pausa (ver jugadas, ver teclado, opciones) |
| `←` `→` `↑` `↓` | moverse por menús y tienda |

En la escuela: `Tab` reinicia el test (o muestra/oculta el teclado en las lecciones) y `Esc` sale.

Opciones de línea de comandos: `--practice` (abre el curso de mecanografía), `--no-kitty` (no usar
el protocolo de teclado de kitty), `--mute`,
`--lang es|en|pt|fr|gl`, `--seed N` (para repetir una partida) y `--unlock-all`.

## 🛠️ Desarrollo

```bash
python3 -m unittest discover -s tests -t .
python3 tools/smoke.py      # arranca el juego de verdad en una pseudoterminal
```

El CI pasa los tests y la prueba de humo en Linux, macOS y Windows.

El código está en `keycap_gambit/`:

| Archivo | Contenido |
|---|---|
| `engine.py` | Reglas: sesión de escritura, puntuación, partida y tienda |
| `content.py` | Teclados, switches, accesorios y jefes |
| `synth.py` / `audio.py` | Síntesis de sonido y música, y el mezclador en tiempo real |
| `app.py` / `ui.py` | Pantallas con `curses` |
| `practice.py` | Pantallas de la escuela de mecanografía |
| `trainer.py` | Distribuciones de teclado y dedos, lecciones, tests al estilo monkeytype |
| `keysound.py` / `sounds/` | Grabaciones reales de teclados y packs de Mechvibes |
| `kbproto.py` | Protocolo de teclado de kitty: bajada, repetición y subida reales de cada tecla |
| `kbdesign.py` / `workshop.py` | Diseños de teclado (formas, colores, dibujos, modelos famosos) y el taller |
| `tools/` | Cómo se construyen los packs de sonido (`build_soundpacks.py`, `slicer.py`) |
| `i18n*.py` / `words.py` / `texts.py` | Traducciones, listas de palabras y textos para practicar |

¿Ideas? ¿Un jefe nuevo, un accesorio, otro idioma? Abre un *issue* o un *pull request*.
Añadir un idioma de escritura es añadir una lista de palabras en `words.py`.

---

<sub>Fan project inspired by the feel of Balatro and Monkeytype. It is not affiliated with either, and
its content, code and music are original. MIT license. The keyboard recordings of the typing school
come from Mechvibes (CC BY 4.0), kbs.im (MIT), the Sony Keyboard Sound Dataset (MIT) and CC0 Freesound
recordings, see
[keycap_gambit/sounds/CREDITS.md](keycap_gambit/sounds/CREDITS.md).</sub>
