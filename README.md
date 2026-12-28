# ManimStudio

IDE e video editor in stile NLE per creare animazioni con **Manim Community**, costruito con **Python + PySide6 (Qt Widgets + custom `QPainter`)**.

## Perché Qt Widgets + `QPainter` invece di Qt Quick (QML)?

- **Blit diretto dei frame di Manim**: `CairoCamera` produce un buffer RGBA `uint8` passato direttamente a `QImage(Format_RGBA8888)` e disegnato con `QPainter` insieme a griglia, guide, motion path e gizmo di selezione a 60fps.
- **Timeline multi-traccia precisa**: righello adattivo, clip trascinabili/ridimensionabili, snapping magnetico e playhead scrubbing realizzati interamente in Python senza overhead del bridge Python ↔ QML/JS.
- **IDE nativo**: `QMainWindow` con pannelli dockabili, `QUndoStack` nativo e `QPlainTextEdit` con syntax highlighting per Manim.

## Avvio rapido

All'avvio `./run.sh` apre una **scena vuota** pronta per iniziare.

```bash
cd /Users/andrea/git-stuff/github/manim-studio
./run.sh
```

Puoi anche aprire direttamente un progetto `.mstudio.json` da terminale:

```bash
./run.sh examples/fourier_harmonic_synthesis.mstudio.json
```

Oppure tramite `File → Open Example Project…` / `File → New from Template`.

## Compilatore Manim 2D → Editor

Trasforma qualsiasi script Manim CE 2D (`Scene`) in un progetto editabile `.mstudio.json` (con oggetti sbloccati, tracce, clip e keyframe su timeline) eseguendo la scena in modalità dry-run strumentata.

- **Dalla UI**: `File → Compile Manim 2D Script (.py) to Editor…` (`Ctrl+Shift+I`) oppure pulsante **`⇄ To Editor`** nella barra del `Code IDE`.
- **Da CLI**:
  ```bash
  .venv/bin/manim-compile my_scene.py -o my_scene.mstudio.json
  ```
- Supporta: primitive 2D native (`Circle`, `Square`, `Rectangle`, `RoundedRectangle`, `Polygon`, `RegularPolygon`, `Star`, `Triangle`, `Annulus`, `Arc`, `Dot`, `Line`, `DashedLine`, `Arrow`, `Vector`, `Axes`, `NumberPlane`, `Text`, `MathTex`), fallback lossless `bezier_path` per qualsiasi `VMobject`/`ParametricFunction`/`TracedPath`, `VGroup` annidati, `AnimationGroup`/`LaggedStart`/`Succession`, `Transform`/`ReplacementTransform`, `.animate.*` (`move_to`, `shift`, `scale`, `rotate`, `set_color`, `set_opacity`, `apply_matrix`, `next_to`, `to_corner`), e baking di `ValueTracker` + `TracedPath`. Le scene `ThreeDScene` restano in modalità `Custom IDE`.

## Esempi pronti (solo `.mstudio.json` in `examples/`)

Tutti gli esempi sono compilati come progetti visuali editabili **`.mstudio.json`**, apribili da `File → Showcase Examples (3B1B / Gallery)`, `File → Open Example Project…` oppure:

```bash
./run.sh examples/linear_transformation_grid.mstudio.json
```

**Showcase compilati (stile 3Blue1Brown / Manim Gallery):**
- **`fourier_epicycles_heart.mstudio.json`** (9.7s): epicicli di Fourier (15 armoniche via DFT) con curva tracciata a cuore.
- **`unit_circle_sine_wave.mstudio.json`** (9.2s): circonferenza goniometrica proiettata su `sin(θ)` / `cos(θ)`.
- **`linear_transformation_grid.mstudio.json`** (10.0s): trasformazioni lineari di `NumberPlane` (shear, rotazione+stretch, inversa) con vettori base `î`/`ĵ`.
- **`riemann_integral_convergence.mstudio.json`** (10.8s): convergenza delle somme di Riemann fino all'area esatta.
- **`lorenz_butterfly.mstudio.json`** (8.6s): attrattore strano di Lorenz (proiezione isometrica 2D delle 3 traiettorie RK4).

**Altri progetti visuali:**

- **`fourier_harmonic_synthesis.mstudio.json`** (14s): sintesi di un'onda quadra tramite armoniche dispari di Fourier, legenda e focus sul fenomeno di Gibbs.
- **`solar_orbital_mechanics.mstudio.json`** (14s): orbita di trasferimento di Hohmann Terra → Marte con vettori velocità/gravità, accensione e cattura orbitale.
- **`neural_network_forward_pass.mstudio.json`** (15s): forward pass in una rete neurale `3 → 4 → 2` con impulsi di segnale e card di predizione.
- **`sorting_algorithm_visualizer.mstudio.json`** (14s): visualizzazione di Bubble Sort su `[4, 2, 5, 1, 3]` con finestra di confronto e scambi simultanei.

## Funzionalità principali

- **Canvas Manim interattivo (`QPainter`)**: drag, resize (8 maniglie), rotazione, snapping magnetico, zoom/pan, griglia coordinate, safe margins, motion path e doppio click per modificare testo/LaTeX.
- **Timeline multi-traccia (`QPainter`)**: clip colorate per categoria (`Entrance`, `Exit`, `Transform`, `Emphasis`), drag & trim con snapping, playhead con scrubbing fluido e cache LRU dei frame.
- **Sincronizzazione bidirezionale / Dual mode**:
  - *Visual → Code*: genera codice Manim CE pulito e eseguibile in tempo reale.
  - *Custom Code IDE*: modifica liberamente lo script e premi **Run & Preview in Canvas** (`F5` / `Cmd+R`) per renderizzare ed esplorare il video frame-by-frame.
- **Esportazione video**: esporta direttamente `.mp4` o `.gif` tramite CLI `manim` (`480p`, `720p`, `1080p`, `4K`).
- **Undo/Redo completo** con `QUndoStack` e salvataggio progetti `.mstudio.json`.

## Test

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -v
```
