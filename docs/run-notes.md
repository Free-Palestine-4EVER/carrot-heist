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
- Stills race: two stills runs published to main at once; the stale one won.
  Fixed with a concurrency group; run #8 re-rendered the stills with the
  QC fixes — verified frame by frame: carrot lies flat on the table, white
  sheep's grey face reads, brown hidden until 4.05 s, carrot sticks up
  out of the wool during the "hide", the fall gag and the final
  both-sheep-stare-at-the-carrot composition all read correctly.


