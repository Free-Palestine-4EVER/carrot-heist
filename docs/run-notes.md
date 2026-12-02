# Run log

Trigger branches exist only to fire the render pipeline (this project is
edited through an API that emits no push events... turns out merges and
pushes do fire them — see below).

- Lookdev pass 1 (PR #1) — first stills: composition, clay shading, contact
  shadows. Found and fixed: carrot standing upright on the table (baked
  rotation), white face illegible against cream wool, the buried brown
  sheep's wool poking through the grass, the hidden carrot clipping the
  brown's face.
- Merged to main as c9c9e95 — the merge fired the full 240-frame render
  (Render The Great Carrot Heist #5).

