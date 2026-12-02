"""The performance.

Every pose is computed procedurally at 12 fps and baked onto CONSTANT keys on
a 24 fps timeline: each pose is held two frames, exactly like a stop-motion
camera firing twice per puppet adjustment. A seeded 'boil' keeps the puppets
from sitting too perfectly still between adjustments, and it is fully
deterministic so every render shard builds the identical scene.
"""

import bpy
import math
import random
from mathutils import Vector, Euler, Matrix, Quaternion

from ch_common import (clamp, lerp, seg, smooth, smoother, ease_in_out,
                       ease_out, ease_in, vlerp, pulse)
from ch_set import CARROT_REST, CARROT_YAW, TABLE_Z

D = math.radians
TAU = math.tau

FRAME_START = 1
STEPS = 120
FPS_POSES = 12.0

# ---- key beats (seconds) ---------------------------------------------------
T_BITE = 3.96
T_FREEZE = 4.22
T_THAW = 5.26
T_HIDE0 = 6.44
T_HIDE1 = 7.10
T_GRAB = 8.16
T_RELEASE = 8.34

BITE_POINT = Vector((-0.575, 0.02, 0.655))     # the carrot's tip
LAND_POINT = Vector((-0.30, 0.00, TABLE_Z + 0.055))

W_WALK0 = Vector((-2.45, -0.16, 0.0))
W_WALK1 = Vector((-1.55, -0.10, 0.0))
W_SNEAK1 = Vector((-1.06, -0.02, 0.0))

B_START = Vector((-0.15, 0.42, 0.0))
B_END = Vector((-1.62, 0.56, 0.0))
B_HIDDEN_Z = -1.05
B_YAW0 = D(132)
B_YAW1 = D(-156)


# ----------------------------------------------------------------------------
def blank():
    return dict(
        loc=(0.0, 0.0, 0.0), yaw=0.0, tilt=0.0, roll=0.0,
        tpitch=0.0, troll=0.0, tyaw=0.0, sq=(1.0, 1.0, 1.0),
        hpitch=0.0, hyaw=0.0, hroll=0.0, hoff=(0.0, 0.0, 0.0),
        earL=(0.0, 0.0), earR=(0.0, 0.0),
        eye_scale=1.0, eye_lid=1.0, eye_look=(0.0, 0.0),
        browL=(0.0, 0.0), browR=(0.0, 0.0),
        legs=(0.0, 0.0, 0.0, 0.0),
        tail=(0.0, 0.0),
        mouth='flat',
    )


def boil(frame, seed, amp):
    r = random.Random(int(seed * 7919 + frame * 104729))
    return ((r.random() - 0.5) * 2 * amp,
            (r.random() - 0.5) * 2 * amp,
            (r.random() - 0.5) * 2 * amp)


def gait(t, freq, amp):
    """Trot: FL+BR together, FR+BL opposite."""
    out = []
    for ph in (0.0, 0.5, 0.5, 0.0):
        a = math.sin(TAU * (freq * t + ph))
        out.append(amp * math.copysign(abs(a) ** 0.75, a))
    return out


def apply(rig, p, frame):
    o, RL = rig.o, rig.rest_loc
    seed = rig.seed

    bx, by, bz = boil(frame, seed, 0.0016)
    root = o['root']
    root.location = Vector(p['loc']) + Vector((bx, by, 0.0))
    root.rotation_euler = Euler((p['tilt'] + bz * 0.4, p['roll'], p['yaw']),
                                'XYZ')

    tor = o['torso']
    tor.rotation_euler = Euler((p['tpitch'], p['troll'], p['tyaw']), 'XYZ')
    tor.scale = Vector(p['sq'])

    hd = o['head']
    hd.location = RL['head'] + Vector(p['hoff'])
    jx, jy, jz = boil(frame + 31, seed + 11.0, 0.0018)
    hd.rotation_euler = Euler((p['hpitch'] + jx, p['hroll'] + jy,
                               p['hyaw'] + jz), 'XYZ')

    for side, sign in (('L', 1.0), ('R', -1.0)):
        droop, swing = p['ear' + side]
        o['ear' + side].rotation_euler = Euler(
            (swing, sign * droop, sign * 0.10), 'XYZ')
        lift, tilt = p['brow' + side]
        b = o['brow' + side]
        b.location = RL['brow' + side] + Vector((0.0, 0.0, lift))
        b.rotation_euler = Euler((0.0, -sign * tilt, 0.0), 'XYZ')

    for side in ('L', 'R'):
        e = o['eye' + side]
        e.location = RL['eye' + side] + Vector((p['eye_look'][0], 0.0,
                                                p['eye_look'][1]))
        s = p['eye_scale']
        rs = rig.rest_scale['eye' + side]
        e.scale = Vector((rs.x * s, rs.y * s, rs.z * s * p['eye_lid']))

    for i, k in enumerate(('legFL', 'legFR', 'legBL', 'legBR')):
        o[k].rotation_euler = Euler((p['legs'][i], 0.0, 0.0), 'XYZ')

    o['tail'].rotation_euler = Euler((p['tail'][0], 0.0, p['tail'][1]), 'XYZ')

    for shape in ('flat', 'smile', 'o'):
        v = 1.0 if p['mouth'] == shape else 0.0012
        rs = rig.rest_scale['mouth_' + shape]
        o['mouth_' + shape].scale = Vector((rs.x * v, rs.y * v, rs.z * v))

    for key, ob in o.items():
        ob.keyframe_insert("location", frame=frame)
        ob.keyframe_insert("rotation_euler", frame=frame)
        ob.keyframe_insert("scale", frame=frame)


def anchor(rig, key):
    return rig.o[key].matrix_world.translation.copy()


def anchor_matrix(rig, key):
    return rig.o[key].matrix_world.copy()


def apply_reach(rig, target, maxoff=0.16, frame=None, weight=1.0):
    """Nudge the head so the mouth meets a world point (one-bone mini IK)."""
    bpy.context.view_layer.update()
    d = Vector(target) - anchor(rig, 'anchor_mouth')
    if d.length < 1e-7 or weight <= 0.0:
        return d.length
    head = rig.o['head']
    parent_world = rig.o['torso'].matrix_world @ head.matrix_parent_inverse
    dloc = parent_world.to_3x3().inverted() @ d
    if dloc.length > maxoff:
        dloc = dloc.normalized() * maxoff
    head.location = head.location + dloc * weight
    if frame is not None:
        head.keyframe_insert("location", frame=frame)
    bpy.context.view_layer.update()
    return (Vector(target) - anchor(rig, 'anchor_mouth')).length


# ----------------------------------------------------------------------------
# WHITE SHEEP -- small, white, criminally over-confident
# ----------------------------------------------------------------------------

def white_pose(t):
    p = blank()
    p['yaw'] = D(-92)
    x, y, z = W_WALK0.x, W_WALK0.y, 0.0
    legs = (0.0, 0.0, 0.0, 0.0)

    # ---- 0.00-0.55 waiting off stage
    if t < 0.55:
        p['hpitch'] = D(3) * math.sin(TAU * 0.3 * t)
        p['earL'] = (D(5), 0.0)
        p['earR'] = (D(5), 0.0)

    # ---- 0.55-1.95 walks in from the left
    elif t < 1.95:
        u = smooth(seg(t, 0.55, 1.95))
        x = lerp(W_WALK0.x, W_WALK1.x, u)
        y = lerp(W_WALK0.y, W_WALK1.y, u)
        p['yaw'] = D(lerp(-101, -92, u))
        tt = t - 0.55
        legs = gait(tt, 1.9, D(28))
        z = 0.011 * math.sin(TAU * 3.8 * tt)
        p['hpitch'] = D(3) + D(3) * math.sin(TAU * 3.8 * tt)
        p['earL'] = (D(6), D(5) * math.sin(TAU * 2.0 * t))
        p['earR'] = (D(6), -D(5) * math.sin(TAU * 2.0 * t))
        p['tail'] = (0.0, D(10) * math.sin(TAU * 2.4 * t))

    # ---- 1.95+ planted at the table
    else:
        x, y = W_WALK1.x, W_WALK1.y

    # ---- 1.95-2.15 braking
    if 1.95 <= t < 2.15:
        u = ease_out(1.95, 2.15, t)
        legs = tuple(v * (1.0 - u) for v in gait(1.40, 1.9, D(28)))
        p['hpitch'] = D(lerp(3, -5, u))
        p['earL'] = (D(6), 0.0)
        p['earR'] = (D(6), 0.0)

    # ---- spots the carrot
    lock = ease_in_out(2.02, 2.34, t)
    p['eye_look'] = (0.0, -0.004 * lock)
    p['hpitch'] += D(-7) * lock
    flick = pulse(t, 2.16, 2.30) + pulse(t, 2.44, 2.58)
    p['earL'] = (p['earL'][0] - D(17) * flick, p['earL'][1])
    p['browL'] = (0.011 * lock, -D(6) * lock)
    p['browR'] = (0.011 * lock, -D(6) * lock)

    # ---- 2.34-3.02 checking over both shoulders
    lookL = pulse(t, 2.34, 2.66)
    lookR = pulse(t, 2.70, 3.02)
    if lookL > 0:
        p['hyaw'] = D(-46) * lookL
        p['hroll'] = D(5) * lookL
    if lookR > 0:
        p['hyaw'] = D(40) * lookR
        p['hroll'] = -D(5) * lookR
    p['eye_look'] = (0.007 * (lookR - lookL), p['eye_look'][1])

    # ---- 3.00-3.22 anticipation crouch
    crouch = ease_in_out(3.00, 3.22, t)
    if crouch > 0:
        p['tilt'] = D(-4) * crouch
        z = -0.028 * crouch
        p['tpitch'] = D(6) * crouch
        p['hpitch'] += D(7) * crouch
        p['browL'] = (0.016 * crouch, -D(11) * crouch)
        p['browR'] = (0.016 * crouch, -D(11) * crouch)

    # ---- 3.22-3.90 the tip-toe sneak
    if 3.22 <= t < 3.90:
        u = smoother(seg(t, 3.22, 3.90))
        x = lerp(W_WALK1.x, W_SNEAK1.x, u)
        y = lerp(W_WALK1.y, W_SNEAK1.y, u)
        p['yaw'] = D(lerp(-92, -84, u))
        tt = t - 3.22
        fade = 1.0 - smooth(seg(t, 3.78, 3.90))
        legs = tuple(v * fade for v in gait(tt, 0.87, D(42)))
        z = -0.024 + 0.020 * math.sin(TAU * 1.74 * tt + 0.6) * (1.0 - u)
        p['tpitch'] = D(7)
        p['hpitch'] += D(4)
        p['earL'] = (D(-15), D(11))
        p['earR'] = (D(-15), -D(11))
        p['tail'] = (D(-16), 0.0)
        p['browL'] = (0.016, -D(9))
        p['browR'] = (0.016, -D(9))
    elif t >= 3.90:
        x, y, z = W_SNEAK1.x, W_SNEAK1.y, -0.024

    # ---- 3.86-3.97 the neck stretch
    reach = ease_in_out(3.86, 3.97, t)
    if reach > 0:
        z += 0.030 * reach
        p['tilt'] = D(lerp(-4, 3, reach))
        p['tpitch'] = D(lerp(7, 2, reach))
        p['hpitch'] += D(lerp(4, 38, reach))
        p['hoff'] = (0.0, 0.016 * reach, 0.026 * reach)
        p['mouth'] = 'o' if reach > 0.6 else 'flat'
        p['eye_scale'] = lerp(1.0, 1.08, reach)
        p['earL'] = (D(-24), D(7))
        p['earR'] = (D(-24), -D(7))

    # ---- 3.97-4.22 bolts upright with the prize
    back = ease_out(3.97, 4.22, t)
    if back > 0:
        z = lerp(z, 0.012, back)
        p['tilt'] = D(lerp(3, 0, back))
        p['tpitch'] = D(lerp(2, -4, back))
        p['hpitch'] = D(lerp(45, -3, back))
        p['hoff'] = (0.0, lerp(0.016, 0.0, back),
                     lerp(0.026, 0.0, back))
        p['mouth'] = 'flat'
        p['eye_scale'] = lerp(1.08, 1.0, back)
        p['legs'] = (D(-8) * back, D(-8) * back, D(6) * back, D(6) * back)
        p['earL'] = (D(lerp(-24, 3, back)), 0.0)
        p['earR'] = (D(lerp(-24, 3, back)), 0.0)

    # ---- 4.14-4.22 the double take (before the freeze)
    shock = ease_out(4.14, 4.22, t)
    if shock > 0:
        p['eye_scale'] = lerp(p['eye_scale'], 1.46, shock)
        p['browL'] = (0.030 * shock, -D(4) * shock)
        p['browR'] = (0.030 * shock, -D(4) * shock)
        p['earL'] = (D(lerp(p['earL'][0] / D(1), -32, shock)),
                     D(16 * shock))
        p['earR'] = (D(lerp(p['earR'][0] / D(1), -32, shock)),
                     -D(16 * shock))
        p['hpitch'] = lerp(p['hpitch'], D(10), shock)
        p['mouth'] = 'o' if shock > 0.45 else 'flat'

    # ---- 5.26-6.10 creeps its head round to look at the brown one
    turn = ease_in_out(5.26, 6.10, t)
    if turn > 0:
        p['hyaw'] = D(-40) * turn
        p['tyaw'] = D(-10) * turn
        p['hroll'] = D(-7) * turn
        p['hpitch'] = lerp(p['hpitch'], D(2), turn)
        p['eye_look'] = (-0.004 * turn, 0.0)
        p['earL'] = (D(lerp(-32, -6, turn)), D(lerp(16, 6, turn)))
        p['earR'] = (D(lerp(-32, -6, turn)), -D(lerp(16, 6, turn)))

    # ---- 6.44-7.10 hides the carrot behind its back (badly)
    hid = ease_in_out(T_HIDE0, T_HIDE1, t)
    if hid > 0:
        p['hyaw'] = D(lerp(-40, 6, hid))
        p['tyaw'] = D(lerp(-10, 4, hid))
        p['hroll'] = D(lerp(-7, 0, hid))
        p['hpitch'] = D(lerp(2, -9, hid))
        p['eye_scale'] = lerp(1.46, 1.10, hid)
        p['eye_look'] = (0.0, 0.004 * hid)
        p['browL'] = (lerp(0.030, 0.006, hid), 0.0)
        p['browR'] = (lerp(0.030, 0.006, hid), 0.0)
        p['earL'] = (D(lerp(-6, 10, hid)), 0.0)
        p['earR'] = (D(lerp(-6, 10, hid)), 0.0)
        p['tpitch'] = D(lerp(0, -5, hid))
        p['legs'] = (0.0, 0.0, 0.0, 0.0)
        z = lerp(0.012, 0.004, hid)
        p['mouth'] = 'flat'

    # ---- 7.06-7.52 the innocent smile
    smi = ease_in_out(7.06, 7.52, t)
    if smi > 0:
        p['mouth'] = 'smile' if smi > 0.55 else 'flat'
        p['eye_scale'] = lerp(p['eye_scale'], 1.02, smi)
        p['eye_lid'] = lerp(1.0, 0.74, smi)
        p['hroll'] = D(lerp(0, 13, smi))
        p['hpitch'] = D(lerp(-9, -13, smi))
        p['hyaw'] = D(lerp(6, 14, smi))
        p['browL'] = (0.021, -D(9) * smi)
        p['browR'] = (0.021, -D(9) * smi)
        p['earL'] = (D(16), D(-4))
        p['earR'] = (D(14), D(4))
        p['tpitch'] = D(lerp(-5, -2, smi))

    if t > 7.55:
        p['tail'] = (0.0, D(24) * math.sin(TAU * 2.2 * (t - 7.55)))

    # ---- 8.12-8.30 yanked off balance
    yank = ease_in(8.12, 8.30, t)
    if yank > 0:
        pull = Vector((-0.72, 0.70, 0.0)) * (0.15 * yank)
        x += pull.x
        y += pull.y
        z += 0.022 * yank
        p['tilt'] = D(34) * yank
        p['tpitch'] = lerp(p['tpitch'], D(-12), yank)
        p['hpitch'] = lerp(p['hpitch'], D(-26), yank)
        p['eye_scale'] = lerp(p['eye_scale'], 1.50, yank)
        p['eye_lid'] = 1.0
        p['mouth'] = 'o'
        p['earL'] = (D(-34), D(18))
        p['earR'] = (D(-34), -D(18))
        p['legs'] = (D(52) * yank, D(48) * yank, D(-8) * yank, D(-8) * yank)

    # ---- 8.32-8.62 down onto the bottom
    fall = ease_in(8.32, 8.62, t)
    if fall > 0:
        pull = Vector((-0.72, 0.70, 0.0)) * (0.15 + 0.05 * fall)
        x = W_SNEAK1.x + pull.x
        y = W_SNEAK1.y + pull.y
        p['tilt'] = D(lerp(34, 50, fall))
        p['tpitch'] = D(lerp(-12, -4, fall))
        p['hpitch'] = D(lerp(-26, -14, fall))
        p['legs'] = (D(lerp(52, 88, fall)), D(lerp(48, 84, fall)),
                     D(lerp(-8, 28, fall)), D(lerp(-8, 28, fall)))
        z = lerp(0.022, -0.050, fall)
        p['sq'] = (1.0 + 0.11 * fall, 1.0 - 0.06 * fall, 1.0 - 0.08 * fall)
        p['eye_lid'] = lerp(1.0, 0.22, seg(t, 8.55, 8.62))
        p['mouth'] = 'o'

    bnc = pulse(t, 8.62, 8.86)
    if bnc > 0:
        z = -0.050 - 0.018 * bnc
        p['sq'] = (1.0 + 0.05 * bnc, 1.0 - 0.03 * bnc, 1.0 - 0.03 * bnc)
        p['eye_lid'] = lerp(0.22, 0.9, ease_out(8.62, 8.86, t))
        p['mouth'] = 'flat'

    # ---- 8.86-9.42 settles and stares at the carrot
    if t >= 8.86:
        u = ease_in_out(8.90, 9.42, t)
        p['tilt'] = D(lerp(50, 47, u))
        p['tpitch'] = D(lerp(-4, -7, u))
        p['hpitch'] = D(lerp(-14, -46, u))
        p['hyaw'] = D(lerp(0, -5, u))
        p['hroll'] = D(lerp(0, 6, u))
        p['eye_scale'] = 1.06
        p['eye_lid'] = lerp(p['eye_lid'], 1.0, u)
        p['mouth'] = 'flat'
        p['browL'] = (0.006, D(4))
        p['browR'] = (0.006, D(4))
        p['earL'] = (D(30), D(4))
        p['earR'] = (D(26), D(-4))
        p['legs'] = (D(86), D(82), D(28), D(28))
        p['sq'] = (1.02, 0.98, 0.99)
        p['tail'] = (D(-12), 0.0)
        z = -0.050

    if 9.52 <= t <= 9.60:
        p['eye_lid'] = 0.12

    p['hpitch'] += D(0.35 * math.sin(TAU * 0.55 * t))
    p['loc'] = (x, y, z)
    if p['legs'] == (0.0, 0.0, 0.0, 0.0):
        p['legs'] = legs
    return p


# ----------------------------------------------------------------------------
# BROWN SHEEP -- bigger, browner, unimpressed
# ----------------------------------------------------------------------------

def brown_pose(t):
    p = blank()
    x, y, z = B_START.x, B_START.y, B_HIDDEN_Z
    p['yaw'] = B_YAW0
    legs = (0.0, 0.0, 0.0, 0.0)

    # ---- 4.05-4.44 pops up from behind the table
    if t >= 4.05:
        u = ease_out(4.05, 4.44, t)
        z = B_HIDDEN_Z + (-B_HIDDEN_Z) * u
        p['hpitch'] = D(-15) * math.sin(math.pi * u)
        p['browL'] = (-0.010 * u, D(14) * u)
        p['browR'] = (-0.010 * u, D(14) * u)
        p['earL'] = (D(15) * u, 0.0)
        p['earR'] = (D(15) * u, 0.0)
        p['eye_lid'] = lerp(1.0, 0.62, u)

    settle = pulse(t, 4.44, 4.78)
    if settle > 0:
        z = -0.030 * settle
        p['earL'] = (D(15 + 11 * settle), 0.0)
        p['earR'] = (D(15 + 11 * settle), 0.0)

    # ---- 4.78-8.06 the deadpan
    if 4.78 <= t < 8.06:
        p['browL'] = (-0.012, D(16))
        p['browR'] = (-0.012, D(16))
        p['eye_lid'] = 0.60
        p['earL'] = (D(13), 0.0)
        p['earR'] = (D(13), 0.0)
        p['hpitch'] = D(-2)
    if 5.55 <= t <= 5.63:
        p['eye_lid'] = 0.10

    # ---- 6.20-7.34 walks round the table
    if 6.20 <= t < 7.34:
        u = smoother(seg(t, 6.20, 7.34))
        x = lerp(B_START.x, B_END.x, u)
        y = lerp(B_START.y, B_END.y, u)
        p['yaw'] = lerp(B_YAW0, B_YAW1, u)
        tt = t - 6.20
        legs = gait(tt, 1.55, D(38))
        z = 0.013 * math.sin(TAU * 3.1 * tt)
        p['tpitch'] = D(3) + D(2) * math.sin(TAU * 3.1 * tt)
        p['hpitch'] = D(-2) + D(4) * math.sin(TAU * 3.1 * tt + 1.0)
        p['browL'] = (-0.012, D(16))
        p['browR'] = (-0.012, D(16))
        p['eye_lid'] = 0.60
        p['earL'] = (D(13 + 6 * math.sin(TAU * 3.1 * tt)), 0.0)
        p['earR'] = (D(13 - 6 * math.sin(TAU * 3.1 * tt)), 0.0)
    elif t >= 7.34:
        x, y, z = B_END.x, B_END.y, 0.0
        p['yaw'] = B_YAW1
        p['browL'] = (-0.012, D(16))
        p['browR'] = (-0.012, D(16))
        p['eye_lid'] = 0.60
        p['earL'] = (D(13), 0.0)
        p['earR'] = (D(13), 0.0)

    st = pulse(t, 7.34, 7.62)
    if st > 0:
        z = -0.014 * st
        p['tpitch'] = D(4) * st

    # ---- 7.62-7.98 one eyebrow, one head tilt
    brow = ease_in_out(7.62, 7.98, t)
    if brow > 0:
        p['browL'] = (0.016 * brow, -D(26) * brow)
        p['browR'] = (-0.014 * brow, D(6) * brow)
        p['hroll'] = D(-13) * brow
        p['hpitch'] = D(-5) * brow
        p['hyaw'] = D(-6) * brow
        p['eye_lid'] = lerp(0.60, 0.42, brow)

    # ---- 8.02-8.32 the lunge, the grab, the yank
    lunge = ease_in(8.02, 8.14, t)
    yank = ease_out(8.16, 8.32, t)
    if lunge > 0:
        hp = lerp(-5.0, 26.0, lunge)
        if yank > 0:
            hp = lerp(hp, -20.0, yank)
        p['hpitch'] = D(hp)
        p['tpitch'] = D(lerp(0.0, 14.0, lunge) - 22.0 * yank)
        p['hroll'] = D(lerp(-13, 0, lunge))
        p['eye_lid'] = lerp(0.42, 1.0, lunge)
        p['browL'] = (0.006, D(30))
        p['browR'] = (0.006, D(30))
        p['earL'] = (D(-12), D(-18))
        p['earR'] = (D(-12), D(18))
        p['mouth'] = 'o'
        p['legs'] = (D(-16) * lunge, D(-16) * lunge,
                     D(14) * lunge, D(14) * lunge)
        p['hoff'] = (0.0, 0.055 * lunge, 0.0)
        z += 0.012 * yank

    # ---- 8.32-8.72 recoil
    rec = ease_out(8.32, 8.72, t)
    if rec > 0:
        p['tpitch'] = D(-9) * rec
        p['hpitch'] = D(lerp(-20, 10, rec))
        p['hroll'] = 0.0
        p['eye_lid'] = lerp(1.0, 0.55, rec)
        p['browL'] = (lerp(0.006, -0.010, rec), D(12))
        p['browR'] = (lerp(0.006, -0.010, rec), D(12))
        p['earL'] = (D(lerp(-12, 18, rec)), 0.0)
        p['earR'] = (D(lerp(-12, 18, rec)), 0.0)
        p['mouth'] = 'flat'
        p['legs'] = (D(lerp(-16, 0, rec)), D(lerp(-16, 0, rec)),
                     D(lerp(14, 0, rec)), D(lerp(14, 0, rec)))
        p['hoff'] = (0.0, 0.055 * (1.0 - rec), 0.0)
        z = 0.012 * (1.0 - rec)

    # ---- 8.72-9.42 turns and stares at the carrot
    if t >= 8.72:
        u = ease_in_out(8.78, 9.42, t)
        p['yaw'] = D(lerp(-156, -80, u))
        p['hpitch'] = D(lerp(10, -6, u))
        p['hyaw'] = D(lerp(0, 10, u))
        p['hroll'] = D(lerp(0, 6, u))
        p['eye_lid'] = lerp(0.55, 0.70, u)
        p['tpitch'] = D(lerp(-9, 0, u))
        p['browL'] = (lerp(-0.010, -0.014, u), D(10))
        p['browR'] = (lerp(-0.010, -0.014, u), D(10))
        p['earL'] = (D(lerp(18, 21, u)), 0.0)
        p['earR'] = (D(lerp(18, 19, u)), 0.0)
        p['mouth'] = 'flat'
        z = 0.0

    p['loc'] = (x, y, z)
    if p['legs'] == (0.0, 0.0, 0.0, 0.0):
        p['legs'] = legs
    return p


# ----------------------------------------------------------------------------
# CARROT
#
# Holding conventions (carrot's long axis is its local +X):
#   * in a mouth  -- sticks forward out of the muzzle like a cigar:
#       q = anchor_q @ Rz(+90) @ Rx(-8)
#   * behind the back -- points up out of the wool, plainly visible:
#       q = anchor_q @ Ry(-90)
# ----------------------------------------------------------------------------

def _held(mw, fwd=0.23):
    q = mw.to_quaternion() @ Quaternion((0, 0, 1), D(90)) @ \
        Quaternion((1, 0, 0), D(-8))
    pos = mw.translation + (mw.to_3x3() @ Vector((0.0, fwd, 0.0)))
    return pos, q


def _back_held(mw, out=0.02):
    q = mw.to_quaternion() @ Quaternion((0, 1, 0), -math.pi / 2)
    pos = mw.translation + (mw.to_3x3() @ Vector((0.0, -out, out)))
    return pos, q


def carrot_pose(t, w_mouth, w_back, b_mouth, state):
    q_table = Euler((0, 0, CARROT_YAW), 'XYZ').to_quaternion()

    if t < T_BITE:
        return CARROT_REST.copy(), q_table

    if t < T_BITE + 0.22:
        u = smoother(seg(t, T_BITE, T_BITE + 0.22))
        pos1, q1 = _held(w_mouth)
        pos = vlerp(CARROT_REST, pos1, u)
        pos.z += math.sin(math.pi * u) * 0.030
        return pos, q_table.slerp(q1, u)

    if t < T_HIDE0:
        return _held(w_mouth)

    if t < T_HIDE1:
        u = smoother(seg(t, T_HIDE0, T_HIDE1))
        pos0, q0 = _held(w_mouth)
        pos1, q1 = _back_held(w_back)
        pos = vlerp(pos0, pos1, u)
        pos.z += math.sin(math.pi * u) * 0.09
        return pos, q0.slerp(q1, u)

    if t < T_GRAB:
        return _back_held(w_back)

    if t < T_GRAB + 0.11:
        u = smoother(seg(t, T_GRAB, T_GRAB + 0.11))
        pos0, q0 = _back_held(w_back)
        pos1, q1 = _held(b_mouth)
        return vlerp(pos0, pos1, u), q0.slerp(q1, u)

    if t < T_RELEASE:
        return _held(b_mouth)

    if not state.get('released'):
        pos0, q0 = _held(b_mouth)
        T = 0.72
        vel = (LAND_POINT - pos0) / T
        vel.z += 0.5 * 6.0 * T
        state.update(released=True, p=pos0.copy(), v=vel, q=q0.copy(),
                     spin=Quaternion((0.35, 0.9, 0.25), 9.0),
                     rest=False)
        return state['p'], state['q']

    if state['rest']:
        return state['p'], state['q']

    dt = 1.0 / FPS_POSES
    p = state['p']
    v = state['v']
    for _ in range(2):
        v = v + Vector((0.0, 0.0, -6.0 * dt * 0.5))
        p = p + v * (dt * 0.5)

    on_table = abs(p.x) < 0.50 and abs(p.y) < 0.30
    floor = (TABLE_Z + 0.055) if on_table else 0.055
    if p.z <= floor:
        p.z = floor
        if abs(v.z) > 0.35:
            v.z = -v.z * 0.42
            v.x *= 0.55
            v.y *= 0.55
            state['spin'] = Quaternion((0.2, 1.0, 0.1), 2.5)
        else:
            v = Vector((0.0, 0.0, 0.0))
            state['rest'] = True

    state['p'], state['v'] = p, v
    q = state['q']
    if not state['rest']:
        q = state['spin'] @ q
        state['q'] = q
    return p, q


# ----------------------------------------------------------------------------
# camera
# ----------------------------------------------------------------------------

CAM_A = Vector((-0.86, -3.58, 1.06))
CAM_B = Vector((-0.72, -3.30, 1.00))
TGT_A = Vector((-0.12, 0.30, 0.47))
TGT_B = Vector((-0.58, 0.22, 0.45))
FOC_A = Vector((-0.42, 0.04, 0.60))
FOC_B = Vector((-0.75, 0.10, 0.56))


def bake_camera(cam, focus, t, frame):
    u = smoother(seg(t, 0.0, 9.6))
    pos = vlerp(CAM_A, CAM_B, u)
    tgt = vlerp(TGT_A, TGT_B, u)
    r = random.Random(int(frame * 7717))
    pos += Vector(((r.random() - 0.5) * 0.005, 0.0,
                   (r.random() - 0.5) * 0.004))
    cam.location = pos
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = (tgt - pos).to_track_quat('-Z', 'Y')
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_quaternion", frame=frame)

    focus.location = vlerp(FOC_A, FOC_B, u)
    focus.keyframe_insert("location", frame=frame)


# ----------------------------------------------------------------------------
def bake(scn, white, brown, carrot, cam, focus, log=print):
    carrot.rotation_mode = 'QUATERNION'
    state = {}
    prev_q = None
    bite_err = None
    grab_err = None

    for k in range(STEPS):
        t = k / FPS_POSES
        frame = FRAME_START + 2 * k

        tw = T_FREEZE if (T_FREEZE <= t < T_THAW) else t
        pw = white_pose(tw)
        pb = brown_pose(t)

        apply(white, pw, frame)
        apply(brown, pb, frame)
        bpy.context.view_layer.update()

        if 3.86 <= t <= 4.20:
            w = smooth(seg(t, 3.86, 3.94)) * (1.0 - smooth(seg(t, 4.00, 4.18)))
            err = apply_reach(white, BITE_POINT, maxoff=0.10, frame=frame,
                              weight=w)
            if 3.93 <= t <= 4.00 and (bite_err is None or err < bite_err):
                bite_err = err

        w_mouth = anchor_matrix(white, 'anchor_mouth')
        w_back = anchor_matrix(white, 'anchor_back')

        if 8.02 <= t <= 8.44:
            target = w_back.translation + Vector((0.0, 0.0, -0.02))
            w = smooth(seg(t, 8.02, 8.13)) * (1.0 - smooth(seg(t, 8.24, 8.42)))
            err = apply_reach(brown, target, maxoff=0.20, frame=frame,
                              weight=w)
            if 8.12 <= t <= 8.18 and (grab_err is None or err < grab_err):
                grab_err = err

        b_mouth = anchor_matrix(brown, 'anchor_mouth')

        pos, q = carrot_pose(t, w_mouth, w_back, b_mouth, state)
        if prev_q is not None and q.dot(prev_q) < 0.0:
            q = Quaternion((-q.w, -q.x, -q.y, -q.z))
        prev_q = q
        carrot.location = pos
        carrot.rotation_quaternion = q
        carrot.keyframe_insert("location", frame=frame)
        carrot.keyframe_insert("rotation_quaternion", frame=frame)

        bake_camera(cam, focus, t, frame)

        if k % 12 == 0:
            log("DIAG t=%.2f white=(%.2f,%.2f,%.2f) bmouth=(%.2f,%.2f,%.2f) "
                "carrot=(%.2f,%.2f,%.2f)" %
                (t, pw['loc'][0], pw['loc'][1], pw['loc'][2],
                 b_mouth.translation.x, b_mouth.translation.y,
                 b_mouth.translation.z, pos.x, pos.y, pos.z))

    for objs in (list(white.o.values()), list(brown.o.values()),
                 (carrot, cam, focus)):
        for ob in objs:
            ad = ob.animation_data
            if ad and ad.action:
                for fc in ad.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'

    scn.frame_start = 1
    scn.frame_end = 240
    log("CHECK bite_error = %s" %
        ("n/a" if bite_err is None else "%.4f" % bite_err))
    log("CHECK grab_error = %s" %
        ("n/a" if grab_err is None else "%.4f" % grab_err))
    return bite_err, grab_err
