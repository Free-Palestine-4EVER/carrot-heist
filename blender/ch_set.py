"""The miniature farmyard set: sculpted clay ground, grass, flowers, a wooden
table, a wonky fence, distant trees and hills, and the carrot.

All measurements are in 'set units'. The white sheep is ~0.72 units tall and
the table top sits at z = 0.60, which is miniature-table height relative to a
real 35 mm frame photographed from about 3.5 units away.
"""

import bpy
import math
import random
from mathutils import Vector, Euler, Matrix, noise as mnoise

from ch_common import (add_sphere, add_box, add_cyl, add_cone, add_empty,
                       join_objs, deselect_all, clay_stroke, arc_pts,
                       shade_smooth, handify, assign)

TABLE_Z = 0.60       # top surface
TABLE_HX = 0.50
TABLE_HY = 0.30
CARROT_REST = Vector((-0.38, 0.02, 0.655))
CARROT_YAW = math.radians(187.0)


def build_materials():
    from ch_common import clay_material
    M = {}
    M['grass'] = clay_material("clay.grass", (0.196, 0.352, 0.118),
                               (0.243, 0.404, 0.140), rough=0.74, subsurf=0.10,
                               bump=0.42, grain=18.0, mottle=2.2)
    M['grass_tuft'] = clay_material("clay.grass_tuft", (0.243, 0.435, 0.133),
                                    (0.322, 0.502, 0.176), rough=0.70,
                                    subsurf=0.12, bump=0.3, grain=40.0)
    M['wood'] = clay_material("clay.wood", (0.494, 0.318, 0.157),
                              (0.573, 0.396, 0.216), rough=0.68, subsurf=0.10,
                              bump=0.34, grain=34.0, mottle=4.0)
    M['wood_dark'] = clay_material("clay.wood_dark", (0.361, 0.216, 0.102),
                                   (0.435, 0.275, 0.133), rough=0.70,
                                   subsurf=0.09, bump=0.34, grain=36.0)
    M['carrot'] = clay_material("clay.carrot", (0.851, 0.286, 0.051),
                                (0.925, 0.396, 0.086), rough=0.58,
                                subsurf=0.18, bump=0.30, grain=30.0)
    M['leaf'] = clay_material("clay.leaf", (0.192, 0.404, 0.145),
                              (0.259, 0.494, 0.180), rough=0.66, subsurf=0.14,
                              bump=0.28, grain=30.0)
    M['petal_white'] = clay_material("clay.petal_white", (0.906, 0.882, 0.831),
                                     (0.949, 0.929, 0.878), rough=0.60,
                                     subsurf=0.16, bump=0.22)
    M['petal_yellow'] = clay_material("clay.petal_yellow", (0.906, 0.690, 0.129),
                                      (0.949, 0.776, 0.192), rough=0.58,
                                      subsurf=0.16, bump=0.22)
    M['petal_pink'] = clay_material("clay.petal_pink", (0.784, 0.412, 0.451),
                                    (0.851, 0.494, 0.514), rough=0.60,
                                    subsurf=0.16, bump=0.22)
    M['pollen'] = clay_material("clay.pollen", (0.886, 0.616, 0.098),
                                (0.925, 0.694, 0.161), rough=0.62, subsurf=0.16)
    M['trunk'] = clay_material("clay.trunk", (0.361, 0.251, 0.145),
                               (0.427, 0.302, 0.180), rough=0.72, subsurf=0.08,
                               bump=0.38, grain=22.0)
    M['foliage'] = clay_material("clay.foliage", (0.180, 0.318, 0.114),
                                 (0.224, 0.376, 0.137), rough=0.76,
                                 subsurf=0.10, bump=0.40, grain=16.0)
    M['hill'] = clay_material("clay.hill", (0.251, 0.404, 0.220),
                              (0.290, 0.451, 0.259), rough=0.80, subsurf=0.06,
                              bump=0.30, grain=10.0)
    M['hill_far'] = clay_material("clay.hill_far", (0.361, 0.478, 0.361),
                                  (0.404, 0.522, 0.404), rough=0.82,
                                  subsurf=0.04, bump=0.24)
    M['pebble'] = clay_material("clay.pebble", (0.435, 0.420, 0.396),
                                (0.510, 0.494, 0.467), rough=0.62, subsurf=0.14,
                                bump=0.34, grain=30.0)
    return M


# ----------------------------------------------------------------------------

def build_ground(M):
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=110, y_subdivisions=110,
                                    size=1.0, location=(0, 0, 0))
    g = bpy.context.active_object
    g.name = "ground"
    g.scale = (30.0, 30.0, 1.0)
    deselect_all()
    g.select_set(True)
    bpy.context.view_layer.objects.active = g
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    me = g.data
    for v in me.vertices:
        x, y, z = v.co
        r = math.hypot(x, y)
        # keep the performance area dead flat, roll the land up further out
        flat = min(1.0, max(0.0, (r - 2.6) / 3.4))
        flat = flat * flat * (3.0 - 2.0 * flat)
        n = mnoise.noise(Vector((x * 0.55, y * 0.55, 0.0))) * 0.10
        n += mnoise.noise(Vector((x * 1.9, y * 1.9, 3.0))) * 0.022
        v.co.z = z + n * flat
    me.update()
    shade_smooth(g)
    assign(g, M['grass'])
    return g


def build_grass_tufts(M, count=120, seed=5):
    rnd = random.Random(seed)
    blades = []
    for i in range(count):
        for attempt in range(40):
            a = rnd.uniform(0, math.tau)
            r = 1.05 + rnd.random() ** 0.65 * 5.4
            x = math.cos(a) * r
            y = math.sin(a) * r * 0.85 + 0.5
            if abs(x) < 0.66 and abs(y) < 0.46:
                continue
            if abs(x) < 1.35 and abs(y) < 0.55:      # keep the sheep's path clear
                continue
            break
        h = rnd.uniform(0.045, 0.115)
        nb = rnd.randint(3, 5)
        for b in range(nb):
            aa = rnd.uniform(0, math.tau)
            lean = rnd.uniform(0.1, 0.42)
            bx = x + math.cos(aa) * 0.018
            by = y + math.sin(aa) * 0.018
            bl = add_cone("blade", loc=(bx, by, h * 0.5),
                          r1=h * 0.16, r2=h * 0.012, depth=h, verts=5,
                          rot=(math.sin(aa) * lean, math.cos(aa) * lean, 0),
                          mat=M['grass_tuft'], amp=0.05, seed=i + b * 0.11)
            blades.append(bl)
    ob = join_objs(blades, "grass_tufts")
    return ob


def build_flowers(M, seed=11):
    rnd = random.Random(seed)
    parts = []
    spots = [(-1.35, 0.55), (-0.95, 0.72), (-1.75, 0.30), (0.85, 0.62),
             (1.25, 0.40), (-1.55, -0.65), (0.55, -0.85), (1.55, -0.30),
             (-0.60, 0.95), (0.15, 1.15), (-2.15, 0.85), (2.05, 0.95)]
    cols = ['petal_white', 'petal_yellow', 'petal_pink', 'petal_white',
            'petal_yellow', 'petal_pink', 'petal_white', 'petal_yellow',
            'petal_pink', 'petal_white', 'petal_yellow', 'petal_pink']
    for i, (x, y) in enumerate(spots):
        hgt = rnd.uniform(0.13, 0.21)
        lean = rnd.uniform(-0.18, 0.18)
        stem = add_cyl("stem", loc=(x + lean * 0.5, y, hgt * 0.5),
                       radius=0.006, depth=hgt, verts=8, mat=M['leaf'],
                       rot=(lean, 0, 0), bevel=0.002, amp=0.03,
                       seed=i * 0.3, freq=30.0)
        parts.append(stem)
        top = Vector((x + lean, y, hgt))
        for p in range(5):
            a = p / 5.0 * math.tau + rnd.uniform(0, 1.0)
            parts.append(add_sphere(
                "petal", loc=(top.x + math.cos(a) * 0.026,
                              top.y + math.sin(a) * 0.026,
                              top.z + 0.004),
                scale=(0.024, 0.015, 0.007),
                rot=(0, 0, a), mat=M[cols[i]], seg=12, ring=8,
                amp=0.06, seed=i + p * 0.2))
        parts.append(add_sphere("pollen", loc=(top.x, top.y, top.z + 0.008),
                                scale=(0.012, 0.012, 0.008), mat=M['pollen'],
                                seg=12, ring=8, amp=0.05, seed=i * 0.7))
        # a pair of leaves on the stem
        for lf in (0, 1):
            a = rnd.uniform(0, math.tau)
            parts.append(add_sphere(
                "leafp", loc=(x + math.cos(a) * 0.028, y + math.sin(a) * 0.028,
                              hgt * rnd.uniform(0.2, 0.45)),
                scale=(0.030, 0.014, 0.006), rot=(0, 0, a), mat=M['leaf'],
                seg=10, ring=6, amp=0.08, seed=i + lf * 1.3))
    return join_objs(parts, "flowers")


def build_table(M, seed=3):
    parts = []
    top = add_box("table_top", loc=(0, 0, TABLE_Z - 0.032),
                  scale=(TABLE_HX, TABLE_HY, 0.032), mat=M['wood'],
                  bevel=0.20, segs=4, subsurf=1)
    parts.append(top)
    # plank grooves: a few thin dark strips sunk into the top
    for i, yy in enumerate((-0.19, -0.02, 0.15)):
        parts.append(add_box("plank", loc=(0.0, yy, TABLE_Z - 0.004),
                             scale=(TABLE_HX * 0.985, 0.006, 0.004),
                             mat=M['wood_dark'], bevel=0.05, segs=2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(add_cyl(
                "leg", loc=(sx * 0.395, sy * 0.215, (TABLE_Z - 0.06) * 0.5),
                radius=0.043, depth=TABLE_Z - 0.06, verts=18,
                mat=M['wood_dark'], rot=(math.radians(rnd_angle(seed, sx, sy)),
                                         0, 0),
                bevel=0.012, segs=3, amp=0.02, freq=9.0,
                seed=seed + sx * 1.7 + sy * 2.3))
    # aprons under the top
    for sy in (-1, 1):
        parts.append(add_box("apron", loc=(0, sy * 0.255, TABLE_Z - 0.09),
                             scale=(0.44, 0.016, 0.030), mat=M['wood_dark'],
                             bevel=0.25, segs=3))
    for sx in (-1, 1):
        parts.append(add_box("apron", loc=(sx * 0.44, 0, TABLE_Z - 0.09),
                             scale=(0.016, 0.24, 0.030), mat=M['wood_dark'],
                             bevel=0.25, segs=3))
    return join_objs(parts, "table")


def rnd_angle(seed, a, b):
    return random.Random(seed * 31 + a * 7 + b).uniform(-1.6, 1.6)


def build_fence(M, seed=7):
    rnd = random.Random(seed)
    parts = []
    y0 = 3.05
    for i in range(7):
        x = -2.85 + i * 0.95
        h = rnd.uniform(0.72, 0.82)
        parts.append(add_box("post", loc=(x, y0 + rnd.uniform(-0.05, 0.05),
                                          h * 0.5),
                             scale=(0.045, 0.030, h * 0.5),
                             rot=(rnd.uniform(-0.05, 0.05), 0,
                                  rnd.uniform(-0.06, 0.06)),
                             mat=M['wood'], bevel=0.22, segs=3, subsurf=1))
    for zz in (0.30, 0.58):
        parts.append(add_box("rail", loc=(0.0, y0 + 0.02, zz),
                             scale=(3.05, 0.022, 0.036),
                             rot=(0, 0, math.radians(0.6)),
                             mat=M['wood'], bevel=0.20, segs=3, subsurf=1))
    return join_objs(parts, "fence")


def build_trees(M, seed=13):
    rnd = random.Random(seed)
    parts = []
    trees = [(-3.35, 7.6, 0.78), (1.15, 8.6, 0.88), (3.95, 7.2, 0.72),
             (-2.60, 8.4, 0.95)]
    for i, (x, y, s) in enumerate(trees):
        h = 1.5 * s
        parts.append(add_cyl("trunk", loc=(x, y, h * 0.5), radius=0.075 * s,
                             depth=h, verts=14, mat=M['trunk'],
                             rot=(rnd.uniform(-0.05, 0.05), 0, 0),
                             bevel=0.02, segs=2, amp=0.03, seed=i * 1.9))
        for b in range(4):
            a = b / 4.0 * math.tau + rnd.uniform(0, 0.9)
            r = rnd.uniform(0.0, 0.30) * s
            parts.append(add_sphere(
                "blob", loc=(x + math.cos(a) * r, y + math.sin(a) * r,
                             h + rnd.uniform(-0.10, 0.30) * s),
                scale=(0.55 * s, 0.55 * s, 0.42 * s), mat=M['foliage'],
                seg=18, ring=12, amp=0.06, freq=5.0, seed=i + b * 0.7))
    return join_objs(parts, "trees")


def build_hills(M):
    parts = []
    parts.append(add_sphere("hill_near", loc=(-1.0, 14.5, -2.6),
                            scale=(14.0, 6.0, 5.6), mat=M['hill'],
                            seg=48, ring=28, amp=0.03, freq=1.6, seed=2.0))
    parts.append(add_sphere("hill_far", loc=(5.0, 26.0, -3.5),
                            scale=(24.0, 9.0, 7.0), mat=M['hill_far'],
                            seg=40, ring=24, amp=0.02, freq=1.2, seed=6.0))
    return join_objs(parts, "hills")


def build_pebbles(M, seed=17):
    rnd = random.Random(seed)
    parts = []
    spots = [(-1.62, 0.92), (1.10, 0.78), (0.42, -0.72), (-0.88, -0.92),
             (1.85, 1.35), (-2.05, -0.42), (0.78, 1.55), (-0.25, 1.42)]
    for i, (x, y) in enumerate(spots):
        s = rnd.uniform(0.022, 0.045)
        parts.append(add_sphere("pebble", loc=(x, y, s * 0.45),
                                scale=(s, s * rnd.uniform(0.7, 1.0), s * 0.6),
                                rot=(0, 0, rnd.uniform(0, 3.0)),
                                mat=M['pebble'], seg=12, ring=8,
                                amp=0.10, freq=18.0, seed=i * 1.1))
    return join_objs(parts, "pebbles")


# ----------------------------------------------------------------------------

def build_carrot(M):
    """Carrot modelled lying along +X, centred on its own origin."""
    parts = []
    body = add_cone("carrot_body", loc=(0, 0, 0), r1=0.058, r2=0.020,
                    depth=0.42, verts=20, rot=(0, math.radians(90), 0),
                    mat=M['carrot'], amp=0.05, freq=14.0, seed=1.0)
    parts.append(body)
    parts.append(add_sphere("carrot_tip", loc=(0.212, 0, 0),
                            scale=(0.024, 0.020, 0.020), mat=M['carrot'],
                            seg=14, ring=10, amp=0.05, seed=2.0))
    parts.append(add_sphere("carrot_base", loc=(-0.208, 0, 0),
                            scale=(0.030, 0.058, 0.058), mat=M['carrot'],
                            seg=16, ring=12, amp=0.05, seed=3.0))
    # ridge rings
    for i in range(6):
        t = i / 6.0
        x = -0.17 + t * 0.33
        r = 0.058 * (1.0 - t * 0.62)
        parts.append(add_sphere("ridge", loc=(x, 0, 0),
                                scale=(0.010, r * 1.02, r * 1.02),
                                mat=M['carrot'], seg=14, ring=10,
                                amp=0.04, seed=4.0 + i))
    # leafy top
    for i in range(5):
        a = i / 5.0 * math.tau
        parts.append(add_sphere(
            "carrot_leaf", loc=(-0.235 - 0.03, math.cos(a) * 0.016,
                                math.sin(a) * 0.016),
            scale=(0.048, 0.011, 0.020),
            rot=(a, math.radians(-28 - i * 6), 0),
            mat=M['leaf'], seg=10, ring=6, amp=0.06, seed=5.0 + i))
    ob = join_objs(parts, "carrot")
    ob.modifiers.clear()
    m = ob.modifiers.new("sub", 'SUBSURF')
    m.levels = 1
    m.render_levels = 2
    shade_smooth(ob)
    # bake the lying rotation into the mesh so animation can set pure yaw
    from mathutils import Matrix
    ob.data.transform(
        Matrix.Rotation(math.radians(90.0), 4, 'Y'))
    ob.rotation_euler = Euler((0, 0, 0), 'XYZ')
    return ob


def build_set(M):
    S = {}
    S['ground'] = build_ground(M)
    S['grass'] = build_grass_tufts(M)
    S['flowers'] = build_flowers(M)
    S['table'] = build_table(M)
    S['fence'] = build_fence(M)
    S['trees'] = build_trees(M)
    S['hills'] = build_hills(M)
    S['pebbles'] = build_pebbles(M)
    S['carrot'] = build_carrot(M)
    S['carrot'].location = CARROT_REST
    S['carrot'].rotation_euler = Euler((0, 0, CARROT_YAW), 'XYZ')
    return S
