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

## Esempi selezionati (solo `.mstudio.json` in `examples/`)

Quattro showcase compatti, veloci e completamente editabili in `examples/`:

```bash
./run.sh examples/linear_transformation_grid.mstudio.json
```

- **`linear_transformation_grid.mstudio.json`**: trasformazioni lineari di `NumberPlane` (shear, rotazione+stretch, inversa) con quadrato unitario, vettori base `î`/`ĵ` e determinante.
- **`riemann_integral_convergence.mstudio.json`**: convergenza delle somme di Riemann (`N = 4 → 8 → 16 → 32`) fino all'area esatta.
- **`fourier_epicycles_heart.mstudio.json`**: epicicli di Fourier (DFT 15 armoniche) con curva a cuore tracciata e overlay phasor.
- **`lorenz_butterfly.mstudio.json`**: attrattore strano di Lorenz (proiezione isometrica 2D delle 3 traiettorie RK4).

## Ottimizzazioni di rendering

- **Sync stateful `set_project` / `render`**: il worker Manim riceve il progetto una sola volta per modifica (`rev`), pre-costruisce mobject/bbox base e riutilizza la `Camera` Cairo tra un frame e l'altro.
- **Fast-forward in-place delle clip concluse**: introducer, remover, emphasis e trasformazioni completate aggiornano direttamente lo stato senza creare oggetti `Animation`.
- **UI non bloccante**: playhead leggero (`set_playhead`), rigenerazione codice Python lazy (solo quando il tab `Code IDE` è aperto) e playback che salta i tick se il worker è occupato a scaldare la cache LRU (300 frame).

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

## Riconoscimenti e Fonti

- **Manim**: creato originariamente da **Grant Sanderson** ([3Blue1Brown](https://www.3blue1brown.com/)) e mantenuto dai **Manim Community Developers** ([manim.community](https://www.manim.community/)).
- **Esempi inclusi (`examples/`)** *(rielaborazioni/adattamenti per ManimStudio)*:
  - **`linear_transformation_grid.mstudio.json`**: ispirato a *Essence of Linear Algebra* di **Grant Sanderson (3Blue1Brown)** e alla Manim Community Example Gallery.
  - **`fourier_epicycles_heart.mstudio.json`**: ispirato alla serie su Fourier di **Grant Sanderson (3Blue1Brown)** (*"But what is a Fourier series? From heat flow to drawing with circles"*) e agli esempi della Manim Community.
  - **`riemann_integral_convergence.mstudio.json`**: ispirato a *Essence of Calculus* di **Grant Sanderson (3Blue1Brown)** e alla documentazione ufficiale Manim Community (`Axes.get_riemann_rectangles` / `Axes.get_area`).
  - **`lorenz_butterfly.mstudio.json`**: modello matematico di **Edward N. Lorenz** (1963, *"Deterministic Nonperiodic Flow"*), ispirato alle visualizzazioni dei sistemi dinamici di 3Blue1Brown e della Manim Community.
- **Font inclusi (licenza OFL 1.1 via Google Fonts)**:
  - **Inter** — Rasmus Andersson
  - **JetBrains Mono** — JetBrains
