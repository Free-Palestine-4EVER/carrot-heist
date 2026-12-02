"""Shared helpers: scene reset, clay materials, primitive builders, easing.

Everything here is deliberately version-tolerant (Blender 4.x Principled BSDF
renamed several sockets) and deterministic (all randomness is seeded).
"""

import bpy
import math
import random
from mathutils import Vector, Euler, Matrix
from mathutils import noise as mnoise


# ----------------------------------------------------------------------------
# scene
# ----------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.unit_settings.system = 'METRIC'
    scn.unit_settings.scale_length = 1.0
    scn.render.engine = 'CYCLES'
    return scn


def set_input(node, names, value):
    """Assign a socket value trying several possible socket names."""
    if isinstance(names, str):
        names = [names]
    for n in names:
        sock = node.inputs.get(n)
        if sock is not None:
            try:
                sock.default_value = value
                return True
            except (TypeError, ValueError):
                pass
    return False


# ----------------------------------------------------------------------------
# clay material
# ----------------------------------------------------------------------------

def clay_material(name, color, color2=None, rough=0.62, subsurf=0.14,
                  bump=0.30, fingerprint=1.0, spec=0.22, grain=26.0,
                  mottle=3.2, sheen=0.0):
    """Matte plasticine: soft subsurface, broad colour mottling, fine grain
    bump plus a stretched wave layer that reads as thumb / fingerprint ridges."""
    if color2 is None:
        color2 = tuple(min(1.0, c * 1.22 + 0.03) for c in color)

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes.get("Principled BSDF")

    set_input(bsdf, "Base Color", (color[0], color[1], color[2], 1.0))
    set_input(bsdf, "Roughness", rough)
    set_input(bsdf, ["Specular IOR Level", "Specular"], spec)
    set_input(bsdf, ["Subsurface Weight", "Subsurface"], subsurf)
    set_input(bsdf, "Subsurface Radius", (0.10, 0.075, 0.055))
    set_input(bsdf, "Subsurface Scale", 0.015)
    set_input(bsdf, ["Sheen Weight"], sheen)
    set_input(bsdf, ["Sheen Roughness"], 0.5)
    set_input(bsdf, ["Coat Weight", "Clearcoat"], 0.0)
    set_input(bsdf, "IOR", 1.42)

    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = (-1200, 0)

    m1 = nodes.new("ShaderNodeMapping")
    m1.location = (-1000, 120)
    links.new(coord.outputs["Object"], m1.inputs["Vector"])

    # -- broad colour mottling, as if two batches of clay were kneaded together
    n_col = nodes.new("ShaderNodeTexNoise")
    n_col.location = (-800, 300)
    set_input(n_col, "Scale", mottle)
    set_input(n_col, "Detail", 5.0)
    set_input(n_col, "Roughness", 0.55)
    links.new(m1.outputs["Vector"], n_col.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-600, 300)
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[0].color = (color[0], color[1], color[2], 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (color2[0], color2[1], color2[2], 1.0)
    links.new(n_col.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    # -- fine clay grain
    n_b1 = nodes.new("ShaderNodeTexNoise")
    n_b1.location = (-800, -100)
    set_input(n_b1, "Scale", grain)
    set_input(n_b1, "Detail", 8.0)
    set_input(n_b1, "Roughness", 0.68)
    links.new(m1.outputs["Vector"], n_b1.inputs["Vector"])

    b1 = nodes.new("ShaderNodeBump")
    b1.location = (-560, -100)
    set_input(b1, "Strength", bump)
    set_input(b1, "Distance", 0.008)
    links.new(n_b1.outputs["Fac"], b1.inputs["Height"])

    # -- fingerprint ridges: wave texture squashed on one axis
    m2 = nodes.new("ShaderNodeMapping")
    m2.location = (-1000, -420)
    set_input(m2, "Scale", (1.0, 1.0, 7.0))
    links.new(coord.outputs["Object"], m2.inputs["Vector"])

    n_w = nodes.new("ShaderNodeTexWave")
    n_w.location = (-800, -420)
    set_input(n_w, "Scale", 11.0)
    set_input(n_w, "Distortion", 14.0)
    set_input(n_w, "Detail", 3.0)
    set_input(n_w, "Detail Scale", 1.6)
    links.new(m2.outputs["Vector"], n_w.inputs["Vector"])

    b2 = nodes.new("ShaderNodeBump")
    b2.location = (-560, -420)
    set_input(b2, "Strength", bump * 0.45 * fingerprint)
    set_input(b2, "Distance", 0.006)
    links.new(n_w.outputs["Fac"], b2.inputs["Height"])
    links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ----------------------------------------------------------------------------
# mesh helpers
# ----------------------------------------------------------------------------

def shade_smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


def handify(ob, amp=0.02, freq=9.0, seed=0.0):
    """Push vertices along their normals with layered noise: the 'pressed by
    thumbs' irregularity that keeps a primitive from reading as CGI."""
    me = ob.data
    off = Vector((seed * 11.3 + 1.7, seed * 5.7 + 4.1, seed * 3.1 + 0.9))
    for v in me.vertices:
        p = v.co * freq + off
        d = mnoise.noise(p)
        d += 0.5 * mnoise.noise(p * 2.7 + Vector((3.0, 1.0, 2.0)))
        d += 0.25 * mnoise.noise(p * 6.1 + Vector((7.0, 5.0, 3.0)))
        v.co += v.normal * (d * amp)
    me.update()


def assign(ob, mat):
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def add_sphere(name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0),
               seg=24, ring=16, mat=None, amp=0.02, freq=9.0, seed=0.0,
               smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring,
                                         radius=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    if amp:
        handify(ob, amp=amp, freq=freq, seed=seed)
    ob.scale = Vector(scale)
    ob.rotation_euler = Euler(rot, 'XYZ')
    ob.location = Vector(loc)
    if smooth:
        shade_smooth(ob)
    assign(ob, mat)
    return ob


def add_box(name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None,
            bevel=0.16, segs=3, amp=0.006, freq=14.0, seed=0.0, subsurf=0):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    if bevel:
        m = ob.modifiers.new("bevel", 'BEVEL')
        m.width = bevel
        m.segments = segs
        m.limit_method = 'NONE'
    if amp:
        # handify after bevel geometry exists is not possible cheaply; the
        # bevel modifier handles the softness, small noise still helps corners
        pass
    if subsurf:
        m = ob.modifiers.new("sub", 'SUBSURF')
        m.levels = subsurf
        m.render_levels = subsurf
    ob.scale = Vector(scale)
    ob.rotation_euler = Euler(rot, 'XYZ')
    ob.location = Vector(loc)
    shade_smooth(ob)
    assign(ob, mat)
    return ob


def add_cyl(name, loc=(0, 0, 0), radius=1.0, depth=2.0, rot=(0, 0, 0),
            scale=(1, 1, 1), verts=24, mat=None, bevel=0.06, segs=2,
            amp=0.012, freq=11.0, seed=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius,
                                        depth=depth, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    if amp:
        handify(ob, amp=amp, freq=freq, seed=seed)
    if bevel:
        m = ob.modifiers.new("bevel", 'BEVEL')
        m.width = bevel
        m.segments = segs
        m.limit_method = 'NONE'
    ob.scale = Vector(scale)
    ob.rotation_euler = Euler(rot, 'XYZ')
    ob.location = Vector(loc)
    shade_smooth(ob)
    assign(ob, mat)
    return ob


def add_cone(name, loc=(0, 0, 0), r1=1.0, r2=0.05, depth=2.0, rot=(0, 0, 0),
             verts=16, mat=None, amp=0.02, freq=12.0, seed=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=depth, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    if amp:
        handify(ob, amp=amp, freq=freq, seed=seed)
    ob.rotation_euler = Euler(rot, 'XYZ')
    ob.location = Vector(loc)
    shade_smooth(ob)
    assign(ob, mat)
    return ob


def add_empty(name, loc=(0, 0, 0), size=0.05, parent=None):
    bpy.ops.object.empty_add(type='PLAIN_AXES', radius=size, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.empty_display_size = size
    ob.location = Vector(loc)
    if parent is not None:
        parent_keep(ob, parent)
    return ob


def parent_keep(child, parent):
    """Parent without moving the child (rotations then hinge on the parent)."""
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def deselect_all():
    for o in bpy.context.selected_objects:
        o.select_set(False)


def join_objs(objs, name):
    objs = [o for o in objs if o is not None]
    deselect_all()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    return ob


def clay_stroke(name, pts, radius, mat, taper=True, seed=0.0,
                seg=14, ring=10, jitter=0.0):
    """A hand-rolled clay worm through a list of points: used for mouths,
    eyebrows, flower stems; reads as a real rolled coil of plasticine."""
    balls = []
    n = len(pts)
    rnd = random.Random(int(seed * 521) + 7)
    for i, p in enumerate(pts):
        t = i / max(1, n - 1)
        r = radius
        if taper:
            r = radius * (0.45 + 0.55 * math.sin(math.pi * (0.15 + 0.85 * t)))
        jx = (rnd.random() - 0.5) * jitter
        jy = (rnd.random() - 0.5) * jitter
        jz = (rnd.random() - 0.5) * jitter
        b = add_sphere("%s_%02d" % (name, i),
                       loc=(p[0] + jx, p[1] + jy, p[2] + jz),
                       scale=(r, r, r), seg=seg, ring=ring, mat=mat,
                       amp=0.05, freq=22.0, seed=seed + i * 0.37)
        balls.append(b)
    ob = join_objs(balls, name)
    return ob


def arc_pts(center, radius, a0, a1, n, plane='XZ'):
    """Points along an arc, handy for smiles and eyebrows."""
    pts = []
    for i in range(n):
        a = a0 + (a1 - a0) * (i / (n - 1))
        if plane == 'XZ':
            pts.append((center[0] + math.cos(a) * radius,
                        center[1],
                        center[2] + math.sin(a) * radius))
        else:
            pts.append((center[0] + math.cos(a) * radius,
                        center[1] + math.sin(a) * radius,
                        center[2]))
    return pts


# ----------------------------------------------------------------------------
# easing / maths
# ----------------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    return clamp((t - t0) / (t1 - t0))


def smooth(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def smoother(t):
    t = clamp(t)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def ease_in_out(t0, t1, t):
    return smoother(seg(t, t0, t1))


def ease_out(t0, t1, t):
    s = seg(t, t0, t1)
    return 1.0 - (1.0 - s) ** 3


def ease_in(t0, t1, t):
    s = seg(t, t0, t1)
    return s ** 3


def vlerp(a, b, t):
    return Vector((lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)))


def pulse(t, t0, t1):
    """0 at t0, 1 in the middle, 0 at t1."""
    if t <= t0 or t >= t1:
        return 0.0
    return math.sin(math.pi * seg(t, t0, t1))


def key(ob, path, frame, index=-1):
    ob.keyframe_insert(data_path=path, frame=frame, index=index)
