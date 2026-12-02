"""Entry point.  Builds the miniature set, the two clay sheep and the carrot,
bakes the 10-second performance, then renders frames with Cycles.

Usage (after a bare '--'):
  blender -b -P blender/build.py -- --stills 1,120,200 --out preview
  blender -b -P blender/build.py -- --start 1 --end 24 --out frames
  blender -b -P blender/build.py -- --save-blend out/carrot_heist.blend
"""

import bpy
import sys
import os
import math
import time
import argparse
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ch_common
import ch_set
import ch_sheep
import ch_anim


def log(*a):
    print("[carrot]", *a, flush=True)


def area_light(name, loc, target, size, energy, color, shape='SQUARE'):
    l = bpy.data.lights.new(name, 'AREA')
    l.shape = shape
    l.size = size
    l.energy = energy
    l.color = color
    ob = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


def setup_world(scn):
    w = bpy.data.worlds.new("sky")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.62, 0.72, 0.88, 1.0)
    bg.inputs[1].default_value = 0.55


def setup_lights(scn):
    tgt = (0.0, 0.2, 0.45)
    area_light("key", (-2.55, -2.85, 3.55), tgt, 3.0, 950.0,
               (1.0, 0.955, 0.885))
    area_light("fill", (2.95, -2.60, 1.75), tgt, 5.0, 260.0,
               (0.855, 0.915, 1.0))
    area_light("rim", (0.95, 3.30, 2.55), tgt, 2.6, 620.0,
               (1.0, 0.925, 0.815))
    area_light("bounce", (0.0, -2.4, -0.6), tgt, 4.0, 90.0,
               (0.95, 0.93, 0.85))


def setup_camera(scn):
    cam_d = bpy.data.cameras.new("shot")
    cam_d.lens = 40.0
    cam_d.sensor_width = 36.0
    cam_d.sensor_fit = 'HORIZONTAL'
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 2.8
    cam_d.dof.aperture_blades = 7
    cam = bpy.data.objects.new("shot", cam_d)
    scn.collection.objects.link(cam)
    scn.camera = cam

    bpy.ops.object.empty_add(type='PLAIN_AXES', radius=0.06, location=(0, 0, 0))
    focus = bpy.context.active_object
    focus.name = "focus"
    cam_d.dof.focus_object = focus
    return cam, focus


def setup_render(scn, samples=64, pct=100):
    scn.render.engine = 'CYCLES'
    scn.render.resolution_x = 1920
    scn.render.resolution_y = 1080
    scn.render.resolution_percentage = pct
    scn.render.fps = 24
    scn.render.fps_base = 1.0
    scn.render.film_transparent = False
    scn.render.use_motion_blur = False
    scn.render.use_persistent_data = True
    scn.render.threads_mode = 'AUTO'
    scn.render.image_settings.file_format = 'PNG'
    scn.render.image_settings.color_mode = 'RGB'
    scn.render.image_settings.color_depth = '8'
    scn.render.image_settings.compression = 12

    cy = scn.cycles
    cy.device = 'CPU'
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.adaptive_min_samples = 8
    cy.use_denoising = True
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception as exc:
        log("denoiser fallback:", exc)
    try:
        cy.denoising_use_gpu = False
    except Exception:
        pass
    cy.max_bounces = 5
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 2
    cy.transmission_bounces = 2
    cy.transparent_max_bounces = 4
    cy.volume_bounces = 0
    cy.sample_clamp_indirect = 4.0
    cy.blur_glossy = 1.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False

    vs = scn.view_settings
    try:
        vs.view_transform = 'AgX'
        try:
            vs.look = 'AgX - Punchy'
        except Exception:
            vs.look = 'AgX - Medium High Contrast'
    except Exception:
        try:
            vs.view_transform = 'Filmic'
        except Exception:
            pass
    vs.exposure = 0.42
    vs.gamma = 1.0


def build_scene(args):
    scn = ch_common.reset_scene()
    setup_render(scn, samples=args.samples, pct=args.pct)
    setup_world(scn)

    log("materials")
    M = ch_set.build_materials()
    log("set")
    S = ch_set.build_set(M)
    log("sheep")
    white = ch_sheep.build_sheep("white", ch_sheep.white_cfg())
    brown = ch_sheep.build_sheep("brown", ch_sheep.brown_cfg())
    log("lights")
    setup_lights(scn)
    cam, focus = setup_camera(scn)

    log("bake")
    t0 = time.time()
    ch_anim.bake(scn, white, brown, S['carrot'], cam, focus, log=log)
    log("bake done in %.1fs" % (time.time() - t0))

    scn.frame_set(1)
    return scn, S


def main():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", default="")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=240)
    ap.add_argument("--out", default="/tmp/frames")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--pct", type=int, default=100)
    ap.add_argument("--save-blend", default="")
    ap.add_argument("--skip-render", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    scn, S = build_scene(args)

    if args.save_blend:
        os.makedirs(os.path.dirname(args.save_blend) or ".", exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))
        log("saved", args.save_blend)

    if args.skip_render:
        return

    frames = []
    if args.stills:
        frames = [int(x) for x in args.stills.split(",") if x.strip()]
    else:
        frames = list(range(args.start, args.end + 1))

    for f in frames:
        t0 = time.time()
        scn.frame_set(f)
        scn.render.filepath = os.path.join(args.out, "f%04d" % f)
        bpy.ops.render.render(write_still=True)
        log("frame %d rendered in %.1fs" % (f, time.time() - t0))


main()
