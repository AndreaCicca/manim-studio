<div align="center">

# ManimStudio

**IDE e video editor in stile NLE per creare animazioni matematiche con [Manim Community](https://www.manim.community/), costruito in Python + PySide6 (Qt Widgets & `QPainter`).**

![Python](https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776ab?logo=python&logoColor=white)
![Qt 6 / PySide6](https://img.shields.io/badge/Qt%206-PySide6%20%2B%20QPainter-41cd52?logo=qt&logoColor=white)
![Manim CE](https://img.shields.io/badge/Manim%20CE-0.22%2B-38bdf8)
![Tests](https://img.shields.io/badge/pytest-24%20passed-10b981)
[![License: MIT](https://img.shields.io/badge/License-MIT-f06449.svg)](LICENSE)

[Funzionalità](#-funzionalità-principali) • [Architettura](#-architettura-e-performance) • [Installazione](#-installazione) • [Utilizzo](#-utilizzo-rapido) • [Compilatore 2D](#-compilatore-manim-2d--editor) • [Esempi](#-esempi-inclusi) • [Riconoscimenti](#-riconoscimenti-e-fonti)

<br>

![ManimStudio IDE — Epicicli di Fourier](docs/screenshot.png)

</div>

---

## Panoramica

**ManimStudio** porta il flusso di lavoro di un video editor non lineare (NLE) sopra **Manim Community**: puoi posizionare oggetti vettoriali direttamente sul canvas interattivo, animarli lungo una timeline multi-traccia con snapping magnetico, passare liberamente alla modalità **Custom Code IDE** ed esportare video `.mp4` o `.gif` pronti per la pubblicazione.

Include inoltre un **compilatore trace-driven Manim 2D → Editor** che converte script Manim CE esistenti (`Scene`) in progetti visuali editabili `.mstudio.json`.

---

## Funzionalità principali

- **Canvas Manim interattivo (`QPainter`)**
  - Drag, resize (8 maniglie), rotazione (con snap a 15° tenendo `Shift`) e snapping magnetico agli assi e alla griglia.
  - Overlay attivabili: griglia coordinate Manim, safe margins / regola dei terzi e motion path delle clip `MoveTo`/`Shift`.
  - Zoom/pan (`Ctrl+Space` o tasto centrale del mouse), doppio click su `Text`/`MathTex` per modifica rapida e menu contestuale.
  - Anteprima scalabile da **`180p (Ultra Fast)`** a **`720p (Crisp)`**.
- **Timeline multi-traccia NLE (`QPainter`)**
  - Tracce sincronizzate con visibilità, lock e pulsante rapido `+` per aggiungere animazioni al playhead.
  - Clip colorate per categoria (`Entrance`, `Transform`, `Emphasis`, `Exit`) con drag & trim e snapping magnetico.
  - Righello adattivo con scrubbing fluido e playhead ambra.
- **Dual Mode: *Visual Sync* & *Custom Code IDE***
  - Editor Python con numeri di riga, evidenziatore sintassi Manim CE e snippet rapidi.
  - *Visual Sync*: genera codice Manim CE pulito e standalone (con clustering automatico in `AnimationGroup` + `Succession`).
  - *Custom IDE*: modifica liberamente lo script e premi **`F5`** per renderizzarlo via `manim` + `ffmpeg` ed esplorarlo frame-by-frame sul canvas.
- **Oggetto procedurale `fourier_epicycles`**
  - Calcolo DFT reale (`np.fft.fft`) con preset `heart`, `star`, `infinity`, `clover`, numero di armoniche e colori configurabili.
  - Renderizza cerchi annidati, vettori tip-to-tail e curva tracciata dal vivo sia nel canvas sia nell'MP4 esportato (`ValueTracker` + `always_redraw` + `TracedPath`).
- **Compilatore Manim 2D → Editor** (UI & CLI `manim-compile`)
  - Esegue qualsiasi scena 2D in una harness dry-run strumentata convertendo primitive, `VGroup`, `AnimationGroup`/`LaggedStart`/`Succession`, `.animate.*`, `Transform`/`ReplacementTransform` e `TracedPath` in tracce e clip `.mstudio.json`.
- **Undo/Redo completo**, salvataggio progetti **`.mstudio.json`** (con campo `credits` nell'Inspector), esportazione **`.mp4` / `.gif` / `.py`** e **font Google inclusi** (`Bricolage Grotesque` e `JetBrains Mono`, zero dipendenza dai font di sistema).

---

## Perché Qt Widgets + `QPainter` invece di Qt Quick (QML)?

| Aspetto | Qt Widgets + `QPainter` *(scelto)* | Qt Quick / QML |
|---|---|---|
| **Canvas Manim live** | Blit diretto del buffer RGBA di Manim (`Camera.pixel_array` → `QImage(Format_RGBA8888)`) con gizmo vettoriali e griglia a 60 fps | Richiede `QQuickImageProvider` o texture GPU custom per trasferire buffer da Python a QML |
| **Timeline NLE** | Hit-testing di precisione, trim, snapping e scrubbing interamente in Python senza bridge Python ↔ QML/JS | Più boilerplate per modelli sincronizzati e layout tabellari complessi |
| **Shell da IDE** | `QMainWindow`, `QDockWidget`, `QUndoStack` e `QPlainTextEdit` maturi e nativi | Meno adatto nativamente a docking multi-pannello ed editor di codice |
| **Quando preferire Qt Quick** | — | Shader GLSL/Metal integrati, transizioni UI animate o interfacce touch/mobile |

---

## Architettura e performance

```mermaid
flowchart LR
    UI["Qt Widgets GUI\n(Canvas + Timeline + Inspector + Code IDE)"]
    Client["ManimRenderClient\n(LRU Cache 300 frame + coalescing)"]
    Worker["manim_worker.py\n(Camera reuse + fast-forward in-place)"]
    Exporter["VideoExporter\n(Manim CLI + ffmpeg)"]
    Compiler["manim_compiler.py\n(Dry-run 2D → .mstudio.json)"]

    UI -->|"sync_project(rev)\nrender(rev, t, w, h)"| Client
    Client -->|"stdin/stdout isolato\n(JSON + RGBA raw)"| Worker
    Worker -->|"QImage + bboxes"| UI
    UI -->|"Export MP4/GIF\no Custom Preview (F5)"| Exporter
    Compiler -.->|"Project .mstudio.json"| UI
```

Ottimizzazioni principali contro lag e blocchi:
- **Protocollo stateful `set_project` / `render`**: il progetto viene serializzato e inviato al worker **una sola volta per modifica (`rev`)**; ogni frame è un pacchetto `render` da ~80 byte senza `to_dict()` o hashing sul thread GUI.
- **Riuso `Camera` Cairo e fast-forward in-place**: le clip concluse (`end_time <= t`) vengono applicate direttamente sul `Mobject` senza istanziare oggetti `Animation`.
- **UI reattiva**: aggiornamento leggero della sola playhead (`set_playhead`), rigenerazione codice Python **lazy** (solo quando il tab `Code IDE` è attivo, o forzata al passaggio a `Custom IDE`/export) e throttling non bloccante del playback mentre la cache LRU si scalda.

---

## Prerequisiti

- **Python** `3.11` – `3.13` (consigliato `3.12`)
- **ffmpeg** (per esportazione video e anteprima `Custom IDE`)
- **Cairo** e **Pango** (richiesti da Manim)
- *(Opzionale)* **LaTeX** con pacchetto `standalone` se vuoi usare `MathTex` completo; in assenza di LaTeX il worker esegue automaticamente un fallback pulito a `Text` senza bloccare il canvas.

### Dipendenze di sistema

**macOS (Homebrew):**
```bash
brew install cairo pango ffmpeg
```

**Ubuntu / Debian:**
```bash
sudo apt install libcairo2-dev libpango1.0-dev ffmpeg python3-dev
```

---

## Installazione

Clona il repository e installa il pacchetto in modalità editable:

```bash
git clone https://github.com/AndreaCicca/manim-studio.git
cd manim-studio
```

**Con [`uv`](https://docs.astral.sh/uv/) (consigliato):**
```bash
uv venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"
```

**Con `pip` standard:**
```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

---

## Utilizzo rapido

All'avvio `./run.sh` apre una **scena vuota** pronta per iniziare:

```bash
./run.sh
```

Puoi aprire direttamente un progetto `.mstudio.json` o uno script `.py` da terminale:

```bash
# Apri un esempio visuale editabile
./run.sh examples/fourier_epicycles_heart.mstudio.json

# Oppure apri uno script Manim custom in modalità Code IDE
./run.sh path/to/my_scene.py
```

Dalla barra menu trovi inoltre:
- `File → Showcase Examples (3B1B / Gallery)` — apre gli esempi selezionati pronti all'uso.
- `File → Open Example Project…` — apre la cartella `examples/`.
- `File → Compile Manim 2D Script (.py) to Editor…` — importa uno script 2D nella timeline.
- `Help → About & Credits…` — riepilogo completo di riconoscimenti e licenze font.

### Scorciatoie da tastiera

| Scorciatoia | Azione |
|---|---|
| `Space` | Play / Pause |
| `←` / `→` | Frame precedente / successivo |
| `Cmd+N` / `Ctrl+N` | Nuovo progetto vuoto |
| `Cmd+O` / `Ctrl+O` | Apri progetto `.mstudio.json` o script `.py` |
| `Cmd+S` / `Ctrl+S` | Salva progetto |
| `Cmd+Z` / `Cmd+Shift+Z` | Undo / Redo |
| `Cmd+D` / `Ctrl+D` | Duplica oggetto selezionato |
| `Delete` | Elimina oggetto o clip selezionata |
| `Ctrl+Shift+I` | Compila script Manim 2D (`.py`) nell'editor |
| `F5` | Esegui e visualizza codice in `Custom IDE` |
| `Cmd+E` / `Ctrl+E` | Esporta video (`.mp4` / `.gif`) |

---

## Compilatore Manim 2D → Editor

Trasforma uno script Manim CE 2D (`Scene`) in un progetto `.mstudio.json` completamente editabile:

```bash
.venv/bin/manim-compile my_scene.py -o my_scene.mstudio.json
# Se lo script contiene più classi Scene:
.venv/bin/manim-compile my_scene.py --scene MyScene -o my_scene.mstudio.json
```

Oppure dalla UI tramite `File → Compile Manim 2D Script (.py) to Editor…` (`Ctrl+Shift+I`) o il pulsante **`⇄ To Editor`** nel `Code IDE`.

- **Oggetti supportati**: `Circle`, `Square`, `Rectangle`, `RoundedRectangle`, `Polygon`, `RegularPolygon`, `Star`, `Triangle`, `Annulus`, `Arc`, `Dot`, `Line`, `DashedLine`, `Arrow`, `Vector`, `Axes`, `NumberPlane`, `Text`, `MathTex` + fallback lossless `bezier_path` per qualsiasi `VMobject`/`ParametricFunction`/`TracedPath` 2D.
- **Animazioni e composizione**: `VGroup`/`Group` annidati, `AnimationGroup`/`LaggedStart`/`Succession`, `Transform`/`ReplacementTransform`, metodi `.animate.*` (`move_to`, `shift`, `scale`, `rotate`, `set_color`, `set_opacity`, `apply_matrix`, `next_to`, `to_corner`, `to_edge`, `align_to`) e baking di `ValueTracker` + `TracedPath`.
- **Scene 3D**: le classi `ThreeDScene` vengono segnalate con diagnostica esplicita e restano eseguibili in modalità `Custom IDE`.

---

## Esempi inclusi

Tutti gli esempi in `examples/` sono progetti visuali `.mstudio.json` salvati in formato compatto `orjson` senza padding (~84 KB complessivi) con metadati `credits` integrati:

| File | Dimensione | Durata | Tempo/frame *(640×360)* | Descrizione |
|---|---:|---:|---:|---|
| [`fourier_epicycles_heart.mstudio.json`](examples/fourier_epicycles_heart.mstudio.json) | 2.2 KB | 9.6 s | ~28 ms | Epicicli di Fourier procedurali (15 armoniche via DFT) con curva a cuore tracciata live |
| [`linear_transformation_grid.mstudio.json`](examples/linear_transformation_grid.mstudio.json) | 15.5 KB | 10.0 s | ~138 ms | Trasformazioni lineari di `NumberPlane` (shear, rotazione+stretch, inversa), quadrato unitario e vettori base `î`/`ĵ` |
| [`riemann_integral_convergence.mstudio.json`](examples/riemann_integral_convergence.mstudio.json) | 50.6 KB | 8.3 s | ~69 ms | Convergenza delle somme di Riemann (`N = 4 → 8 → 16 → 32`) fino all'area esatta |
| [`lorenz_butterfly.mstudio.json`](examples/lorenz_butterfly.mstudio.json) | 15.3 KB | 8.6 s | ~36 ms | Attrattore strano di Lorenz (proiezione isometrica 2D di 3 traiettorie RK4) |

---

## Struttura del progetto

```text
manim-studio/
├── docs/
│   └── screenshot.png              # Screenshot dell'interfaccia
├── examples/                       # 4 progetti showcase .mstudio.json
├── manim_studio/
│   ├── app.py                      # Entrypoint Qt + caricamento font Google
│   ├── assets/fonts/               # Bricolage Grotesque & JetBrains Mono (.ttf, OFL 1.1)
│   ├── codegen/
│   │   └── generator.py            # Visual Project → codice Manim CE standalone
│   ├── compiler/
│   │   ├── decompiler.py           # Mobject Manim 2D → SceneObject
│   │   └── manim_compiler.py       # Compilatore dry-run & CLI `manim-compile`
│   ├── engine/
│   │   ├── manim_worker.py         # Worker headless stateful (Camera Cairo + cache)
│   │   ├── render_client.py        # Client QProcess non bloccante + cache LRU
│   │   └── video_exporter.py       # Export MP4/GIF & anteprima custom via ffmpeg
│   ├── models/
│   │   ├── commands.py             # Comandi Undo/Redo (`QUndoCommand`)
│   │   ├── fourier_math.py         # DFT condivisa per `fourier_epicycles`
│   │   ├── project.py              # Data model, cataloghi e I/O `.mstudio.json`
│   │   └── templates.py            # Template starter e catalogo showcase
│   └── ui/
│       ├── canvas_widget.py        # Canvas Manim interattivo `QPainter` + transport
│       ├── code_editor_widget.py   # Code IDE con syntax highlighting Manim
│       ├── console_widget.py       # Log rendering, barra progresso e cancel
│       ├── inspector_widget.py     # Inspector Object / Clip / Scene (inclusi Credits)
│       ├── library_widget.py       # Palette oggetti e Scene Outliner
│       ├── main_window.py          # Shell principale QMainWindow
│       ├── theme.py                # Tema dark NLE & helper font
│       └── timeline_widget.py      # Timeline multi-traccia `QPainter`
├── tests/                          # Suite pytest (24 test)
├── pyproject.toml
└── run.sh                          # Launcher rapido
```

---

## Test

Esegui l'intera suite (modelli, codegen, compilatore 2D, worker stateful, UI headless, font Google inclusi ed export MP4 reale):

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -v
```

---

## Riconoscimenti e Fonti

- **Manim**: creato originariamente da **Grant Sanderson** ([3Blue1Brown](https://www.3blue1brown.com/)) e mantenuto dai **Manim Community Developers** ([manim.community](https://www.manim.community/)).
- **Esempi inclusi (`examples/`)** *(adattamenti e rielaborazioni per ManimStudio)*:
  - **`linear_transformation_grid.mstudio.json`**: ispirato a *Essence of Linear Algebra* di **Grant Sanderson (3Blue1Brown)** e alla [Manim Community Example Gallery](https://docs.manim.community/).
  - **`fourier_epicycles_heart.mstudio.json`**: ispirato a *"But what is a Fourier series? From heat flow to drawing with circles"* di **Grant Sanderson (3Blue1Brown)** e agli esempi della Manim Community.
  - **`riemann_integral_convergence.mstudio.json`**: ispirato a *Essence of Calculus* di **Grant Sanderson (3Blue1Brown)** e alla documentazione ufficiale Manim Community (`Axes.get_riemann_rectangles` / `Axes.get_area`).
  - **`lorenz_butterfly.mstudio.json`**: sistema di equazioni differenziali di **Edward N. Lorenz** (1963, *"Deterministic Nonperiodic Flow"*), ispirato alle visualizzazioni dei sistemi dinamici di 3Blue1Brown e della Manim Community.
- **Font inclusi (licenza SIL OFL 1.1 via Google Fonts)**:
  - **Bricolage Grotesque** — Mathieu Triay / Ateliê
  - **JetBrains Mono** — JetBrains

---

## Licenza

Distribuito con licenza **MIT**. Consulta il file [LICENSE](LICENSE) per i dettagli.
