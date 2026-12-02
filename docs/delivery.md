# Delivery checklist

| Deliverable | Where | Status |
|---|---|---|
| 10 s MP4, 1920x1080, 24 fps, H.264 + sound | `out/carrot_heist.mp4` (committed to main by the render workflow) | pending render |
| Blender project file | artifact `carrot-heist-blend` on run #5, also rebuilt by any stills run | built (project job) |
| Generator scripts | `blender/*.py` | done |
| Sound design | `tools/make_audio.py` | done |
| Lookdev stills | `preview/` | pending re-run with QC fixes |
| Poster frame | `preview/poster.png` | pending render |
| Beat sheet | `docs/beat-sheet.md` | done |

## Render run

- Run: https://github.com/Free-Palestine-4EVER/carrot-heist/actions/runs/46953860049
- Triggered by merge commit c9c9e95 (contains every QC fix)
- 10 shards x 24 frames, Cycles CPU 64 spp + OIDN, ~25 min

## To re-run the whole thing

Push any commit that touches `RENDER_FULL` to `main`.
