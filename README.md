# ManimStudio

IDE e video editor in stile NLE per creare animazioni con **Manim Community**, costruito con **Python + PySide6 (Qt Widgets + custom `QPainter`)**.

## Perché Qt Widgets + `QPainter` invece di Qt Quick (QML)?

- **Blit diretto dei frame di Manim**: `CairoCamera` produce un buffer RGBA `uint8` passato direttamente a `QImage(Format_RGBA8888)` e disegnato con `QPainter` insieme a griglia, guide, motion path e gizmo di selezione a 60fps.
- **Timeline multi-traccia precisa**: righello adattivo, clip trascinabili/ridimensionabili, snapping magnetico e playhead scrubbing realizzati interamente in Python senza overhead del bridge Python ↔ QML/JS.
- **IDE nativo**: `QMainWindow` con pannelli dockabili, `QUndoStack` nativo e `QPlainTextEdit` con syntax highlighting per Manim.

## Avvio rapido

```bash
cd /Users/andrea/git-stuff/github/manim-studio
./run.sh
```

Oppure:

```bash
.venv/bin/manim-studio
```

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
