"""Hand-sculpted clay sheep.

Each sheep is a hierarchy of empties (the animation controls) with clay meshes
parented to them: root -> torso -> head -> (ears, brows, eyes, mouths).
Wool is built from individually rolled clumps, never a smooth sphere.
The sheep faces +Y in its own space, with its origin on the ground.
"""

import bpy
import math
import random
from mathutils import Vector, Euler, Matrix

from ch_common import (add_sphere, add_box, clay_material, join_objs,
                       clay_stroke, add_empty, parent_keep, shade_smooth)

# reference proportions for size = 1.0
BODY_C = Vector((0.0, 0.0, 0.360))
BODY_R = Vector((0.235, 0.305, 0.215))
HEAD_C = Vector((0.0, 0.315, 0.545))
HEAD_R = Vector((0.145, 0.160, 0.140))
NECK_P = Vector((0.0, 0.240, 0.500))
MUZZLE_C = Vector((0.0, 0.432, 0.503))
MOUTH_P = Vector((0.0, 0.505, 0.468))
EYE_P = Vector((0.080, 0.430, 0.590))
HIP_Y = 0.175
HIP_X = 0.135
HIP_Z = 0.300


class Rig:
    def __init__(self, name):
        self.name = name
        self.o = {}
        self.rest_loc = {}
        self.rest_rot = {}
        self.rest_scale = {}
        self.seed = 1.0

    def add(self, key, ob):
        self.o[key] = ob
        self.rest_loc[key] = ob.location.copy()
        self.rest_rot[key] = Euler(ob.rotation_euler)
        self.rest_scale[key] = Vector(ob.scale)
        return ob


def _spin_dirs(n):
    ga = math.pi * (3.0 - math.sqrt(5.0))
    out = []
    for i in range(n):
        z = 1.0 - 2.0 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = ga * i
        out.append(Vector((math.cos(th) * r, math.sin(th) * r, z)))
    return out


def wool_shell(prefix, center, radii, count, rmin, rmax, mat, seed,
               skip_belly=True, skip_face=False, out=0.90, squash=1.0,
               seg=16, ring=10):
    rnd = random.Random(seed)
    dirs = _spin_dirs(count)
    clumps = []
    for i, d in enumerate(dirs):
        if skip_belly and d.z < -0.42:
            continue
        if skip_face and (d.y * 0.86 + d.z * 0.30) > 0.52:
            continue
        p = Vector((center.x + d.x * radii.x * out,
                    center.y + d.y * radii.y * out,
                    center.z + d.z * radii.z * out))
        s = rnd.uniform(rmin, rmax)
        clumps.append(add_sphere(
            "%s_clump%d" % (prefix, i), loc=p,
            scale=(s, s * rnd.uniform(0.85, 1.15), s * squash),
            rot=(rnd.uniform(0, 3.1), rnd.uniform(0, 3.1), rnd.uniform(0, 3.1)),
            seg=seg, ring=ring, mat=mat, amp=0.10, freq=13.0,
            seed=seed + i * 0.31))
    if not clumps:
        return None
    ob = join_objs(clumps, prefix)
    m = ob.modifiers.new("sub", 'SUBSURF')
    m.levels = 1
    m.render_levels = 1
    shade_smooth(ob)
    return ob


def build_sheep(tag, cfg):
    """cfg keys: size, wool, wool2, skin, skin2, inner, hoof, eye, brow."""
    rig = Rig(tag)
    seed = cfg.get('seed', 1.0)
    size = cfg.get('size', 1.0)
    rig.seed = seed

    M_wool = clay_material("%s.wool" % tag, cfg['wool'], cfg['wool2'],
                           rough=0.70, subsurf=0.16, bump=0.30, grain=26.0,
                           mottle=6.0, fingerprint=1.3)
    M_skin = clay_material("%s.skin" % tag, cfg['skin'], cfg['skin2'],
                           rough=0.60, subsurf=0.22, bump=0.24, grain=32.0,
                           mottle=4.0, fingerprint=1.5)
    M_inner = clay_material("%s.inner" % tag, cfg['inner'],
                            tuple(min(1.0, c * 1.18) for c in cfg['inner']),
                            rough=0.62, subsurf=0.20, bump=0.22)
    M_hoof = clay_material("%s.hoof" % tag, cfg['hoof'],
                           tuple(min(1.0, c * 1.2 + 0.02) for c in cfg['hoof']),
                           rough=0.55, subsurf=0.12, bump=0.28, grain=36.0)
    M_eye = clay_material("%s.eye" % tag, cfg['eye'],
                          tuple(min(1.0, c * 1.6) for c in cfg['eye']),
                          rough=0.20, subsurf=0.02, bump=0.05, spec=0.55,
                          fingerprint=0.0)
    M_white = clay_material("%s.glint" % tag, (0.97, 0.97, 0.96),
                            (1.0, 1.0, 1.0), rough=0.16, subsurf=0.0,
                            bump=0.02, spec=0.7, fingerprint=0.0)
    M_brow = clay_material("%s.brow" % tag, cfg.get('brow', cfg['skin']),
                           tuple(min(1.0, c * 1.25) for c in
                                 cfg.get('brow', cfg['skin'])),
                           rough=0.58, subsurf=0.10, bump=0.20)
    M_mouth = clay_material("%s.mouth" % tag, (0.115, 0.070, 0.072),
                            (0.150, 0.095, 0.095), rough=0.60, subsurf=0.10,
                            bump=0.24)

    root = add_empty("%s_root" % tag, (0, 0, 0), size=0.16)
    rig.add('root', root)

    torso = add_empty("%s_torso" % tag, BODY_C, size=0.09, parent=root)
    rig.add('torso', torso)

    # ---- body ------------------------------------------------------------
    base = add_sphere("%s_body" % tag, loc=BODY_C, scale=BODY_R,
                      seg=28, ring=18, mat=M_wool, amp=0.05, freq=7.0,
                      seed=seed + 0.5)
    parent_keep(base, torso)
    wool = wool_shell("%s_wool" % tag, BODY_C, BODY_R, 58, 0.070, 0.098,
                      M_wool, seed + 3.0, out=0.94)
    parent_keep(wool, torso)

    # ---- head ------------------------------------------------------------
    head = add_empty("%s_head" % tag, NECK_P, size=0.10, parent=torso)
    rig.add('head', head)

    neck = add_sphere("%s_neck" % tag, loc=(0.0, 0.245, 0.500),
                      scale=(0.110, 0.115, 0.105), seg=20, ring=14,
                      mat=M_wool, amp=0.06, freq=9.0, seed=seed + 7.1)
    parent_keep(neck, head)

    hbase = add_sphere("%s_headbase" % tag, loc=HEAD_C, scale=HEAD_R,
                       seg=26, ring=18, mat=M_skin, amp=0.045, freq=8.0,
                       seed=seed + 1.3)
    parent_keep(hbase, head)

    hwool = wool_shell("%s_headwool" % tag, HEAD_C,
                       Vector((HEAD_R.x * 1.02, HEAD_R.y * 0.98,
                               HEAD_R.z * 1.02)),
                       30, 0.055, 0.079, M_wool, seed + 5.5,
                       skip_belly=True, skip_face=True, out=0.92)
    parent_keep(hwool, head)

    muzzle = add_sphere("%s_muzzle" % tag, loc=MUZZLE_C,
                        scale=(0.082, 0.076, 0.063), seg=22, ring=16,
                        mat=M_skin, amp=0.05, freq=11.0, seed=seed + 2.2)
    parent_keep(muzzle, head)
    # nostrils
    for sx in (-1, 1):
        n = add_sphere("%s_nostril" % tag,
                       loc=(sx * 0.022, 0.500, 0.512),
                       scale=(0.009, 0.007, 0.007), seg=10, ring=8,
                       mat=M_mouth, amp=0.04, seed=seed + sx)
        parent_keep(n, head)

    # ---- ears ------------------------------------------------------------
    for side, sx in (('L', 1), ('R', -1)):
        piv = add_empty("%s_ear%s" % (tag, side),
                        (sx * 0.120, 0.300, 0.568), size=0.03, parent=head)
        rig.add('ear' + side, piv)
        ear = add_sphere("%s_earmesh%s" % (tag, side),
                         loc=(sx * 0.180, 0.300, 0.588),
                         scale=(0.055, 0.032, 0.021),
                         rot=(0, math.radians(-sx * 16), 0),
                         seg=18, ring=12, mat=M_skin, amp=0.06, freq=12.0,
                         seed=seed + 3.3 + sx)
        parent_keep(ear, piv)
        inner = add_sphere("%s_earin%s" % (tag, side),
                           loc=(sx * 0.178, 0.306, 0.590),
                           scale=(0.038, 0.022, 0.013),
                           rot=(0, math.radians(-sx * 16), 0),
                           seg=16, ring=10, mat=M_inner, amp=0.05, freq=14.0,
                           seed=seed + 4.4 + sx)
        parent_keep(inner, piv)

    # ---- eyes ------------------------------------------------------------
    for side, sx in (('L', 1), ('R', -1)):
        eye = add_sphere("%s_eye%s" % (tag, side),
                         loc=(sx * EYE_P.x, EYE_P.y, EYE_P.z),
                         scale=(0.028, 0.028, 0.030), seg=18, ring=12,
                         mat=M_eye, amp=0.03, freq=18.0, seed=seed + sx * 2.0)
        parent_keep(eye, head)
        rig.add('eye' + side, eye)
        glint = add_sphere("%s_glint%s" % (tag, side),
                           loc=(sx * EYE_P.x - 0.007, EYE_P.y + 0.019,
                                EYE_P.z + 0.012),
                           scale=(0.0085, 0.0085, 0.0085), seg=10, ring=8,
                           mat=M_white, amp=0.02, seed=seed + sx)
        parent_keep(glint, eye)

    # ---- eyebrows --------------------------------------------------------
    for side, sx in (('L', 1), ('R', -1)):
        piv = add_empty("%s_brow%s" % (tag, side),
                        (sx * 0.040, 0.424, 0.630), size=0.02, parent=head)
        rig.add('brow' + side, piv)
        pts = []
        for i in range(4):
            t = i / 3.0
            pts.append((sx * (0.042 + t * 0.070),
                        0.426 - t * 0.012,
                        0.630 + math.sin(t * math.pi) * 0.010 - t * 0.004))
        bw = clay_stroke("%s_browmesh%s" % (tag, side), pts,
                         cfg.get('brow_r', 0.011), M_brow, taper=False,
                         seed=seed + 9.0 + sx, jitter=0.0015)
        parent_keep(bw, piv)

    # ---- mouths ----------------------------------------------------------
    def mouth_pts(shape):
        y = 0.506
        if shape == 'flat':
            return [(-0.030 + i * 0.020, y - abs(i - 1.5) * 0.002, 0.468)
                    for i in range(4)]
        if shape == 'smile':
            return [(-0.034, y - 0.004, 0.475),
                    (-0.017, y, 0.464),
                    (0.0, y + 0.002, 0.461),
                    (0.017, y, 0.464),
                    (0.034, y - 0.004, 0.475)]
        # 'o' - a little round hole of surprise
        return [(math.cos(i / 8.0 * math.tau) * 0.014,
                 y + 0.004,
                 0.468 + math.sin(i / 8.0 * math.tau) * 0.013)
                for i in range(9)]

    for shape in ('flat', 'smile', 'o'):
        mo = clay_stroke("%s_mouth_%s" % (tag, shape), mouth_pts(shape),
                         0.0085, M_mouth, taper=False, seed=seed + 11.0)
        parent_keep(mo, head)
        rig.add('mouth_' + shape, mo)

    # ---- legs ------------------------------------------------------------
    for key, sx, sy in (('legFL', 1, 1), ('legFR', -1, 1),
                        ('legBL', 1, -1), ('legBR', -1, -1)):
        px = sx * HIP_X
        py = sy * HIP_Y
        piv = add_empty("%s_%s" % (tag, key), (px, py, HIP_Z), size=0.03,
                        parent=torso)
        rig.add(key, piv)
        leg = add_sphere("%s_%s_m" % (tag, key),
                         loc=(px, py, HIP_Z - 0.145),
                         scale=(0.042, 0.044, 0.150), seg=16, ring=14,
                         mat=M_skin, amp=0.05, freq=10.0, seed=seed + px * 3 + py)
        parent_keep(leg, piv)
        hoof = add_sphere("%s_%s_h" % (tag, key),
                          loc=(px, py + 0.004, 0.034),
                          scale=(0.046, 0.050, 0.032), seg=16, ring=12,
                          mat=M_hoof, amp=0.06, freq=14.0,
                          seed=seed + px * 5 + py * 2)
        parent_keep(hoof, piv)

    # ---- tail ------------------------------------------------------------
    tpiv = add_empty("%s_tail" % tag, (0.0, -0.268, 0.470), size=0.03,
                     parent=torso)
    rig.add('tail', tpiv)
    for i, (dx, dy, dz, s) in enumerate(((0.0, -0.322, 0.480, 0.062),
                                         (0.030, -0.300, 0.500, 0.048),
                                         (-0.028, -0.302, 0.495, 0.046))):
        tb = add_sphere("%s_tailm%d" % (tag, i), loc=(dx, dy, dz),
                        scale=(s, s, s * 0.9), seg=14, ring=10, mat=M_wool,
                        amp=0.09, freq=14.0, seed=seed + 13.0 + i)
        parent_keep(tb, tpiv)

    # ---- anchors ---------------------------------------------------------
    amouth = add_empty("%s_anchor_mouth" % tag, MOUTH_P, size=0.02,
                       parent=head)
    rig.add('anchor_mouth', amouth)
    aback = add_empty("%s_anchor_back" % tag, (0.0, -0.300, 0.640),
                      size=0.02, parent=torso)
    rig.add('anchor_back', aback)

    # scale the whole puppet about its own origin, after every parent inverse
    # has been measured at scale 1 (otherwise the inverse cancels the scale)
    root.scale = (size, size, size)
    bpy.context.view_layer.update()

    return rig


def white_cfg():
    return dict(size=1.0, seed=1.0,
                wool=(0.905, 0.893, 0.858), wool2=(0.968, 0.960, 0.930),
                skin=(0.518, 0.472, 0.438), skin2=(0.565, 0.518, 0.482),
                inner=(0.855, 0.545, 0.545), hoof=(0.400, 0.355, 0.310),
                eye=(0.040, 0.036, 0.038), brow_r=0.010,
                brow=(0.318, 0.285, 0.262))


def brown_cfg():
    return dict(size=1.16, seed=21.0,
                wool=(0.218, 0.118, 0.062), wool2=(0.290, 0.168, 0.094),
                skin=(0.400, 0.245, 0.130), skin2=(0.455, 0.290, 0.160),
                inner=(0.630, 0.360, 0.320), hoof=(0.180, 0.105, 0.065),
                eye=(0.030, 0.026, 0.028), brow_r=0.014,
                brow=(0.105, 0.062, 0.040))
