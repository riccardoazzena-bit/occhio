#!/usr/bin/env python3
"""Generatore STL ad alto dettaglio scultoreo di "Il Ratto di Proserpina" (Bernini).

Combina:
  - Anatomia muscolare dettagliata (quadricipiti, rotule, polpacci, pettorali,
    addominali, dorsali, clavicole, impronte delle dita nella carne della coscia)
  - Volti classici scolpiti (arcate sopracciliari, orbite, naso, labbra, zigomi),
    barba a riccioli e corona radiata per Plutone; volto e chioma mossa per Proserpina
  - Mani articolate a 5 dita (che afferrano coscia/fianco, respingono il volto, si protendono)
  - Drappeggio barocco a pieghe scolpite (mesh pieghettata spessa, non cilindri)
  - Cerbero a tre teste scolpite con musi, orecchie e zampe sul basamento roccioso
  - Remesh voxel ad alta risoluzione (0.38 mm), manifold e singolo solido connesso.

Esecuzione:
  /Users/studente/Desktop/Blender.app/Contents/MacOS/Blender -b -P genera_proserpina.py
"""

import math
import os
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def make_obj(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def bool_union(target, tool):
    set_active(target)
    mod = target.modifiers.new("BoolUnion", "BOOLEAN")
    mod.operation = "UNION"
    mod.solver = "EXACT"
    mod.object = tool
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gauss(x, mu, sigma):
    d = (x - mu) / sigma
    return math.exp(-0.5 * d * d)


# ---------------------------------------------------------------------------
# Metaball helpers per muscolatura organica fusa
# ---------------------------------------------------------------------------
def add_ball(mball, pos, r, stiffness=2.0, negative=False):
    el = mball.elements.new(type="BALL")
    el.co = Vector(pos)
    el.radius = r
    el.stiffness = stiffness
    el.use_negative = negative
    return el


def add_ellipsoid(mball, pos, rx, ry, rz, rot_deg=(0, 0, 0), stiffness=2.0, negative=False):
    el = mball.elements.new(type="ELLIPSOID")
    el.co = Vector(pos)
    el.radius = 1.0
    el.size_x = rx
    el.size_y = ry
    el.size_z = rz
    el.rotation = Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_quaternion()
    el.stiffness = stiffness
    el.use_negative = negative
    return el


def add_ellipsoid_dir(mball, p0, p1, rx, ry, stiffness=2.0, negative=False):
    """Posiziona un ellissoide allungato tra p0 e p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    mid = (v0 + v1) * 0.5
    diff = v1 - v0
    length = diff.length
    if length < 1e-4:
        return None
    el = mball.elements.new(type="ELLIPSOID")
    el.co = mid
    el.radius = 1.0
    el.size_x = rx
    el.size_y = ry
    el.size_z = length * 0.58
    el.rotation = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    el.stiffness = stiffness
    el.use_negative = negative
    return el


def add_chain(mball, pts, stiffness=2.0):
    """Catena fluida di metaball lungo (x, y, z, r)."""
    for idx in range(len(pts) - 1):
        x0, y0, z0, r0 = pts[idx]
        x1, y1, z1, r1 = pts[idx + 1]
        p0 = Vector((x0, y0, z0))
        p1 = Vector((x1, y1, z1))
        seg_len = (p1 - p0).length
        n = max(4, int(math.ceil(seg_len / max(0.85, min(r0, r1) * 0.35))))
        end_off = 1 if idx == len(pts) - 2 else 0
        for s in range(n + end_off):
            t = s / n
            add_ball(mball, p0.lerp(p1, t), r0 + (r1 - r0) * t, stiffness=stiffness)


# ---------------------------------------------------------------------------
# Teste scolpite con lineamenti anatomici classici
# ---------------------------------------------------------------------------
def build_anatomical_head(name, male=True, scale=1.0, pos=(0, 0, 0), rot_deg=(0, 0, 0)):
    """Costruisce una testa classica chiusa con orbite, naso, labbra, zigomi e mento."""
    r_segs = 56
    h_segs = 56
    bm = bmesh.new()
    grid = []
    # Altezza base testa ~16 mm * scale
    h_tot = 16.5 * scale

    for iy in range(h_segs + 1):
        v = iy / h_segs
        z = (v - 0.5) * h_tot
        row = []
        lathe = math.sin(math.pow(clamp(v, 0.002, 0.998), 0.78) * math.pi)
        rx_base = (6.4 if male else 5.5) * scale * lathe
        ry_base = (7.4 if male else 6.5) * scale * lathe

        for ix in range(r_segs):
            theta = (2.0 * math.pi * ix) / r_segs
            s = math.sin(theta)   # +X / -X
            c = math.cos(theta)   # -c = fronte (-Y), +c = nuca (+Y)
            front_c = -c          # +1 = fronte (-Y)

            rx = rx_base
            ry = ry_base
            # Mascella leggermente più stretta alle guance in basso
            jaw = 1.0 - (0.10 if male else 0.16) * gauss(v, 0.20, 0.14) * smoothstep(-0.1, 0.6, front_c)
            rx *= jaw

            if front_c > -0.15 and 0.05 < v < 0.95:
                fmask = smoothstep(-0.15, 0.32, front_c)
                # Mento pronunciato
                chin = (1.35 if male else 0.95) * scale * gauss(v, 0.14, 0.065) * gauss(s, 0.0, 0.25)
                # Labbra e bocca semiaperta drammatica
                u_lip = 0.72 * scale * gauss(v, 0.29, 0.022) * gauss(s, 0.0, 0.20)
                l_lip = 0.65 * scale * gauss(v, 0.23, 0.022) * gauss(s, 0.0, 0.18)
                mouth_open = -0.75 * scale * gauss(v, 0.26, 0.016) * gauss(s, 0.0, 0.16)
                # Naso greco/barocco pronunciato
                nose = (
                    (2.15 if male else 1.75) * scale
                    * smoothstep(0.32, 0.39, v)
                    * (1.0 - smoothstep(0.59, 0.68, v))
                    * gauss(s, 0.0, 0.09)
                    * (0.70 + 0.45 * smoothstep(0.57, 0.37, v))
                )
                # Orbite profonde + globi oculari + palpebre
                eye_l = -1.05 * scale * gauss(v, 0.55, 0.05) * gauss(s, -0.34, 0.13)
                eye_r = -1.05 * scale * gauss(v, 0.55, 0.05) * gauss(s, 0.34, 0.13)
                globe_l = 0.52 * scale * gauss(v, 0.545, 0.026) * gauss(s, -0.34, 0.07)
                globe_r = 0.52 * scale * gauss(v, 0.545, 0.026) * gauss(s, 0.34, 0.07)
                # Arcata sopracciliare intensa
                brow = (1.15 if male else 0.65) * scale * gauss(v, 0.62, 0.036) * (
                    gauss(s, -0.30, 0.18) + gauss(s, 0.30, 0.18)
                )
                # Zigomi scolpiti
                cheek = 0.72 * scale * gauss(v, 0.44, 0.07) * (
                    gauss(s, -0.52, 0.18) + gauss(s, 0.52, 0.18)
                )
                ry += (chin + u_lip + l_lip + mouth_open + nose + eye_l + eye_r + globe_l + globe_r + brow + cheek) * fmask

            # Orecchie laterali
            ear = 0.85 * scale * gauss(v, 0.48, 0.07) * (gauss(s, -0.98, 0.08) + gauss(s, 0.98, 0.08)) * gauss(front_c, -0.05, 0.16)
            rx += ear

            cap = 0.001 if (iy == 0 or iy == h_segs) else 1.0
            vx = s * rx * cap
            vy = c * ry * cap
            row.append(bm.verts.new((vx, vy, z)))
        grid.append(row)

    for iy in range(h_segs):
        r0 = grid[iy]
        r1 = grid[iy + 1]
        for ix in range(r_segs):
            nx = (ix + 1) % r_segs
            bm.faces.new((r0[ix], r0[nx], r1[nx], r1[ix]))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    xf = Matrix.Translation(Vector(pos)) @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=xf, verts=bm.verts)
    return make_obj(name, bm)


# ---------------------------------------------------------------------------
# Mani anatomiche a 5 dita articolate
# ---------------------------------------------------------------------------
def add_sculpted_hand(mball, wrist_pos, palm_dir, palm_normal, spread=0.35, curl=0.55, scale=1.0, thumb_side=1.0):
    """Aggiunge una mano anatomica con palmo, pollice e 4 dita a 3 falangi."""
    w = Vector(wrist_pos)
    fwd = Vector(palm_dir).normalized()
    nrm = Vector(palm_normal).normalized()
    side = fwd.cross(nrm).normalized()
    nrm = side.cross(fwd).normalized()

    palm_len = 5.4 * scale
    palm_w = 4.2 * scale
    # Palmo piatto ma muscoloso (eminenza tenar/ipotenar)
    p_mid = w + fwd * (palm_len * 0.5)
    add_ellipsoid_dir(mball, w, w + fwd * palm_len, palm_w * 0.52, 1.35 * scale, stiffness=2.1)
    add_ball(mball, p_mid + side * (thumb_side * palm_w * 0.25) - nrm * (0.4 * scale), 1.65 * scale)

    # Pollice (2 falangi + metacarpo)
    t0 = w + fwd * (1.2 * scale) + side * (thumb_side * palm_w * 0.44)
    t1 = t0 + fwd * (2.2 * scale) + side * (thumb_side * 1.4 * scale) - nrm * (0.8 * scale)
    t2 = t1 + fwd * (2.0 * scale) + side * (thumb_side * 0.4 * scale) - nrm * (1.1 * scale)
    add_chain(mball, [
        (t0.x, t0.y, t0.z, 1.35 * scale),
        (t1.x, t1.y, t1.z, 1.05 * scale),
        (t2.x, t2.y, t2.z, 0.80 * scale),
    ])

    # 4 dita (indice, medio, anulare, mignolo)
    finger_specs = [
        (0.36, 4.4, 0.85),
        (0.12, 4.8, 0.88),
        (-0.12, 4.5, 0.84),
        (-0.36, 3.6, 0.74),
    ]
    knuckle_base = w + fwd * (palm_len * 0.92)
    for lat_frac, flen, r_mul in finger_specs:
        k_pos = knuckle_base + side * (thumb_side * lat_frac * palm_w)
        splay = (fwd + side * (thumb_side * lat_frac * spread)).normalized()
        l1 = flen * 0.42 * scale
        l2 = flen * 0.32 * scale
        l3 = flen * 0.26 * scale
        d1 = (splay - nrm * (curl * 0.35)).normalized()
        d2 = (splay - nrm * (curl * 0.95)).normalized()
        d3 = (splay - nrm * (curl * 1.35)).normalized()
        j1 = k_pos + d1 * l1
        j2 = j1 + d2 * l2
        j3 = j2 + d3 * l3
        add_chain(mball, [
            (k_pos.x, k_pos.y, k_pos.z, 1.02 * r_mul * scale),
            (j1.x, j1.y, j1.z, 0.88 * r_mul * scale),
            (j2.x, j2.y, j2.z, 0.76 * r_mul * scale),
            (j3.x, j3.y, j3.z, 0.64 * r_mul * scale),
        ])


# ---------------------------------------------------------------------------
# Drappeggio barocco scolpito a nastri pieghettati solidi
# ---------------------------------------------------------------------------
def build_pleated_drapery(name, spine_pts, width=14.0, pleat_count=4.5, pleat_amp=1.8, thickness=2.2):
    """Genera un manto pieghettato spesso lungo una spina 3D [(x,y,z,w_scale,twist_deg), ...]."""
    bm = bmesh.new()
    u_segs = 18
    v_segs = 28

    # Campiona spline lineare morbida (Catmull-Rom)
    raw = [Vector(p[:3]) for p in spine_pts]
    w_scales = [p[3] if len(p) > 3 else 1.0 for p in spine_pts]
    twists = [math.radians(p[4]) if len(p) > 4 else 0.0 for p in spine_pts]

    def interp_list(arr, t_norm):
        n = len(arr) - 1
        f = clamp(t_norm * n, 0.0, float(n))
        i = min(n - 1, int(f))
        u = f - i
        u = u * u * (3.0 - 2.0 * u)
        return arr[i] * (1.0 - u) + arr[i + 1] * u

    def interp_vec(t_norm):
        n = len(raw) - 1
        f = clamp(t_norm * n, 0.0, float(n))
        i = min(n - 1, int(f))
        u = f - i
        p0 = raw[max(0, i - 1)]
        p1 = raw[i]
        p2 = raw[min(n, i + 1)]
        p3 = raw[min(n, i + 2)]
        u2 = u * u
        u3 = u2 * u
        return 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * u
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
        )

    front_grid = []
    back_grid = []
    for iv in range(v_segs + 1):
        tv = iv / v_segs
        center = interp_vec(tv)
        c_next = interp_vec(min(1.0, tv + 0.02))
        c_prev = interp_vec(max(0.0, tv - 0.02))
        tang = (c_next - c_prev).normalized()
        ref = Vector((0.0, -1.0, 0.15)).normalized()
        if abs(tang.dot(ref)) > 0.92:
            ref = Vector((1.0, 0.0, 0.0))
        binorm = tang.cross(ref).normalized()
        normal = binorm.cross(tang).normalized()
        tw = interp_list(twists, tv)
        rot_m = Matrix.Rotation(tw, 3, tang)
        binorm = (rot_m @ binorm).normalized()
        normal = (rot_m @ normal).normalized()

        cur_w = width * interp_list(w_scales, tv)
        row_f = []
        row_b = []
        for iu in range(u_segs + 1):
            tu = (iu / u_segs) * 2.0 - 1.0  # [-1, 1]
            # Pieghe barocche nette (onde + creste affilate)
            phase = tu * math.pi * pleat_count + tv * 3.5
            pleat = math.sin(phase) * pleat_amp * (0.45 + 0.55 * (1.0 - abs(tu) * 0.4))
            # Leggera curvatura a C del tessuto avvolgente
            wrap = -0.35 * (tu * tu) * (cur_w * 0.25)
            base_pt = center + binorm * (tu * cur_w * 0.5) + normal * (pleat + wrap)
            row_f.append(bm.verts.new(base_pt + normal * (thickness * 0.5)))
            row_b.append(bm.verts.new(base_pt - normal * (thickness * 0.5)))
        front_grid.append(row_f)
        back_grid.append(row_b)

    for iv in range(v_segs):
        for iu in range(u_segs):
            # Fronte
            bm.faces.new((
                front_grid[iv][iu],
                front_grid[iv][iu + 1],
                front_grid[iv + 1][iu + 1],
                front_grid[iv + 1][iu],
            ))
            # Retro
            bm.faces.new((
                back_grid[iv][iu],
                back_grid[iv + 1][iu],
                back_grid[iv + 1][iu + 1],
                back_grid[iv][iu + 1],
            ))

    # Bordi laterali e terminali per solido chiuso
    for iv in range(v_segs):
        bm.faces.new((front_grid[iv][0], front_grid[iv + 1][0], back_grid[iv + 1][0], back_grid[iv][0]))
        bm.faces.new((front_grid[iv][u_segs], back_grid[iv][u_segs], back_grid[iv + 1][u_segs], front_grid[iv + 1][u_segs]))
    for iu in range(u_segs):
        bm.faces.new((front_grid[0][iu], back_grid[0][iu], back_grid[0][iu + 1], front_grid[0][iu + 1]))
        bm.faces.new((front_grid[v_segs][iu], front_grid[v_segs][iu + 1], back_grid[v_segs][iu + 1], back_grid[v_segs][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return make_obj(name, bm)


# ---------------------------------------------------------------------------
# Costruzione anatomica principale (Plutone, Proserpina, Cerbero)
# ---------------------------------------------------------------------------
def build_bodies_and_details():
    mdata = bpy.data.metaballs.new("SculptBody")
    mdata.resolution = 0.52
    mdata.render_resolution = 0.52
    mdata.threshold = 0.58

    mobj = bpy.data.objects.new("SculptBody", mdata)
    bpy.context.collection.objects.link(mobj)

    # =========================================================
    # 1. PLUTONE — muscolatura eroica barocca
    # =========================================================
    # Gamba destra (tesa indietro a sinistra)
    add_chain(mdata, [
        (-25.5, 4.5, 11.4, 3.6),   # tallone
        (-23.2, -2.5, 11.4, 3.3),  # avampiede
        (-22.8, 3.8, 19.5, 3.6),   # caviglia
        (-20.5, 3.5, 35.0, 5.4),   # tibia/polpaccio
        (-17.2, 1.5, 53.0, 5.7),   # ginocchio
        (-13.2, 0.8, 72.0, 8.2),   # coscia
        (-8.2, 1.4, 89.0, 9.2),    # anca
    ])
    # Muscoli polpaccio e quadricipite destro
    add_ellipsoid_dir(mdata, (-21.0, 5.2, 27.0), (-18.5, 5.0, 44.0), 4.2, 4.0)  # gastrocnemio
    add_ball(mdata, (-17.2, -2.5, 53.0), 2.9)  # rotula dx
    add_ellipsoid_dir(mdata, (-15.5, -1.8, 56.0), (-11.0, -1.5, 79.0), 5.4, 5.2)  # retto femorale
    add_ellipsoid_dir(mdata, (-18.0, 0.5, 58.0), (-13.5, 1.5, 81.0), 4.8, 5.0)   # vasto laterale
    # Dita piede dx
    for dx in (-1.6, -0.5, 0.6, 1.6):
        add_ellipsoid_dir(mdata, (-23.2 + dx, -2.0, 11.2), (-23.0 + dx, -4.8, 11.0), 0.9, 0.8)

    # Gamba sinistra (affondo piegato in avanti a destra)
    add_chain(mdata, [
        (4.2, -13.0, 11.4, 3.7),
        (5.5, -20.5, 11.4, 3.4),
        (5.2, -12.0, 20.0, 3.8),
        (8.2, -13.0, 38.0, 5.8),
        (10.5, -15.0, 56.0, 6.0),
        (7.2, -8.5, 73.5, 8.5),
        (4.2, -1.5, 89.0, 9.2),
    ])
    add_ellipsoid_dir(mdata, (7.5, -10.0, 28.0), (10.5, -10.5, 46.0), 4.6, 4.4)  # polpaccio sx
    add_ball(mdata, (10.8, -19.2, 56.2), 3.1)  # rotula sporgente sx
    add_ellipsoid_dir(mdata, (9.8, -16.2, 59.0), (6.5, -7.0, 82.0), 5.6, 5.5)   # quadricipite sx
    add_ellipsoid_dir(mdata, (12.2, -14.0, 60.0), (8.5, -5.0, 83.0), 4.8, 5.0)   # vasto laterale sx
    for dx in (-1.6, -0.5, 0.6, 1.6):
        add_ellipsoid_dir(mdata, (5.5 + dx, -19.8, 11.2), (5.8 + dx, -22.6, 11.0), 0.95, 0.85)

    # Bacino, fianchi, addome scolpito e torace eroico di Plutone
    add_ellipsoid(mdata, (-2.0, 0.2, 89.5), 11.8, 8.8, 7.8, (0, 0, -10))
    add_ellipsoid(mdata, (-4.5, 5.0, 89.0), 7.8, 6.2, 7.0)  # gluteo dx
    add_ellipsoid(mdata, (2.5, 4.5, 89.0), 7.6, 6.0, 7.0)   # gluteo sx
    add_chain(mdata, [
        (-2.2, 0.0, 90.0, 9.5),
        (-4.0, 0.5, 102.0, 9.2),
        (-5.5, 0.8, 115.0, 11.4),
        (-6.2, 0.2, 124.5, 11.0),
    ])
    # Blocchi addominali (retto dell'addome) + obliqui
    for az, ar in [(96.5, 2.7), (102.0, 2.9), (107.5, 3.0)]:
        add_ball(mdata, (-5.8, -6.2, az), ar)
        add_ball(mdata, (-1.8, -6.4, az), ar)
    add_ellipsoid_dir(mdata, (-9.5, -3.5, 93.0), (-11.5, -2.5, 109.0), 3.6, 3.6)
    add_ellipsoid_dir(mdata, (2.5, -4.0, 93.0), (3.5, -3.5, 109.0), 3.5, 3.5)

    # Pettorali possenti, deltoidi e dorsali
    add_ellipsoid(mdata, (-10.8, -5.2, 119.5), 6.4, 4.5, 4.6, (8, 0, -16))
    add_ellipsoid(mdata, (-0.8, -5.4, 119.0), 6.2, 4.5, 4.6, (8, 0, 16))
    add_ellipsoid(mdata, (-15.0, 1.5, 123.5), 5.6, 5.2, 5.0)  # deltoide dx
    add_ellipsoid(mdata, (4.2, -1.8, 123.5), 5.5, 5.2, 5.0)   # deltoide sx
    add_ellipsoid_dir(mdata, (-9.5, 4.5, 110.0), (-13.5, 4.0, 125.0), 5.4, 4.2)  # dorsale

    # Collo taurino di Plutone
    add_chain(mdata, [
        (-7.2, 0.2, 126.5, 5.8),
        (-10.0, 0.0, 133.5, 5.0),
        (-12.2, -0.5, 139.0, 5.0),
    ])

    # Barba riccia a ciocche scolpite + capigliatura leonina + corona
    beard_locks = [
        (-11.2, -5.5, 136.5, 2.7), (-13.6, -4.8, 136.0, 2.6), (-8.8, -5.2, 136.8, 2.5),
        (-11.6, -6.2, 133.8, 2.4), (-14.2, -5.0, 133.2, 2.3), (-9.2, -5.6, 133.5, 2.3),
        (-11.8, -5.5, 131.0, 2.1), (-13.6, -4.2, 131.5, 1.9), (-9.8, -4.8, 131.5, 1.9),
        # Basette e riccioli laterali/posteriori
        (-16.2, -1.5, 140.5, 2.6), (-17.2, 1.2, 142.5, 2.8), (-16.8, 3.8, 144.5, 2.8),
        (-14.2, 5.5, 145.5, 2.9), (-11.0, 5.8, 145.0, 2.8), (-8.5, 4.0, 143.5, 2.6),
        (-15.5, 2.2, 147.8, 2.7), (-12.5, 3.5, 148.5, 2.8), (-10.0, 2.5, 148.0, 2.6),
    ]
    for bx, by, bz, br in beard_locks:
        add_ball(mdata, (bx, by, bz), br)

    # Corona radiata scolpita
    add_ellipsoid(mdata, (-12.8, -0.6, 149.2), 5.6, 6.2, 2.2, (-12, 0, -22))
    crown_center = Vector((-12.8, -0.6, 149.0))
    for i in range(7):
        ang = math.radians(-135 + i * 45)
        p_base = crown_center + Vector((math.cos(ang) * 4.2, math.sin(ang) * 4.2, 0.2))
        p_tip = crown_center + Vector((math.cos(ang) * 5.8, math.sin(ang) * 5.6, 5.8))
        add_chain(mdata, [
            (p_base.x, p_base.y, p_base.z, 2.0),
            (p_tip.x, p_tip.y, p_tip.z, 1.05),
        ])

    # Braccio destro di Plutone (attraversa davanti per afferrare la coscia di Proserpina)
    add_chain(mdata, [
        (-14.8, 1.5, 123.5, 4.9),
        (-7.5, -6.2, 120.5, 4.6),
        (3.8, -10.2, 118.5, 4.1),
        (13.5, -10.4, 117.8, 3.8),
        (19.2, -8.8, 117.5, 3.3),
    ])
    add_ellipsoid_dir(mdata, (-11.0, -3.5, 121.5), (-1.5, -9.0, 119.5), 4.2, 3.8)  # bicipite dx
    add_sculpted_hand(
        mdata,
        wrist_pos=(19.2, -8.8, 117.5),
        palm_dir=(0.82, 0.55, -0.10),
        palm_normal=(-0.45, 0.72, 0.52),
        spread=0.35,
        curl=0.82,
        scale=1.18,
        thumb_side=1.0,
    )

    # Braccio sinistro di Plutone (avvolge il fianco/schiena di Proserpina)
    add_chain(mdata, [
        (4.2, -1.5, 123.5, 4.8),
        (13.8, 5.8, 123.0, 4.2),
        (21.8, 5.4, 124.8, 3.8),
        (21.6, 0.2, 127.8, 3.2),
    ])
    add_sculpted_hand(
        mdata,
        wrist_pos=(21.6, 0.2, 127.8),
        palm_dir=(-0.72, -0.68, 0.15),
        palm_normal=(-0.55, 0.65, 0.52),
        spread=0.32,
        curl=0.75,
        scale=1.12,
        thumb_side=-1.0,
    )

    # =========================================================
    # 2. PROSERPINA — figura femminile in torsione barocca
    # =========================================================
    add_ellipsoid(mdata, (18.2, -2.0, 116.5), 8.2, 6.8, 6.5, (8, -10, 15))
    add_ellipsoid(mdata, (15.0, 2.2, 115.0), 5.6, 5.4, 5.8)
    add_ellipsoid(mdata, (20.8, 2.0, 116.0), 5.8, 5.4, 5.8)

    # Impronte negative delle dita di Plutone che affondano nella coscia/fianco (foto 1!)
    for ix, iy, iz, ir in [
        (22.5, -5.8, 118.8, 1.5),
        (23.2, -5.2, 117.2, 1.5),
        (23.4, -4.6, 115.6, 1.4),
        (22.8, -4.2, 114.2, 1.3),
        (19.5, -3.2, 129.2, 1.5),
        (18.8, -3.4, 127.8, 1.4),
    ]:
        add_ball(mdata, (ix, iy, iz), ir, stiffness=2.4, negative=True)

    # Gamba destra (pendente davanti)
    add_chain(mdata, [
        (15.0, -4.2, 114.5, 6.4),
        (12.2, -9.8, 102.5, 5.3),
        (11.6, -11.6, 91.5, 4.1),
        (16.6, -9.2, 77.5, 3.8),
        (21.0, -6.5, 66.5, 2.5),
        (23.8, -8.5, 61.5, 2.2),
    ])
    add_ball(mdata, (11.5, -14.8, 91.5), 2.3)  # rotula dx

    # Gamba sinistra (piegata più in alto)
    add_chain(mdata, [
        (21.2, -2.2, 116.0, 6.5),
        (23.2, -11.2, 106.5, 5.5),
        (24.2, -14.0, 98.5, 4.2),
        (27.0, -11.2, 85.5, 3.7),
        (29.0, -9.2, 76.0, 2.5),
        (31.2, -10.8, 71.5, 2.2),
    ])
    add_ball(mdata, (24.5, -17.0, 98.5), 2.3)  # rotula sx

    # Torace snello e arcuato di Proserpina
    add_chain(mdata, [
        (18.0, -1.5, 118.0, 6.6),
        (16.4, -0.5, 128.0, 5.8),
        (15.8, -0.8, 138.5, 6.9),
        (16.5, 0.8, 146.5, 6.5),
    ])
    add_ellipsoid(mdata, (13.4, -4.8, 138.0), 3.3, 3.1, 3.1, stiffness=1.8)
    add_ellipsoid(mdata, (18.4, -4.4, 138.4), 3.3, 3.1, 3.1, stiffness=1.8)
    add_ellipsoid(mdata, (10.2, -0.2, 146.5), 4.0, 3.8, 3.6)
    add_ellipsoid(mdata, (22.4, 2.0, 146.5), 4.0, 3.8, 3.6)

    # Collo slanciato e onde della chioma raccolta dietro la nuca
    add_chain(mdata, [
        (17.8, 1.0, 147.8, 3.6),
        (20.8, 2.0, 154.0, 3.2),
        (22.8, 2.4, 158.0, 3.4),
    ])
    hair_curls = [
        (25.2, 4.8, 161.0, 3.4), (27.5, 6.0, 158.5, 3.2), (26.5, 6.2, 155.0, 3.0),
        (23.5, 5.8, 162.5, 3.2), (25.5, 3.0, 164.0, 3.0), (28.0, 4.2, 162.0, 2.6),
    ]
    for hx, hy, hz, hr in hair_curls:
        add_ball(mdata, (hx, hy, hz), hr)

    # Braccio destro di Proserpina (spinge via la tempia di Plutone)
    add_chain(mdata, [
        (10.2, -0.2, 146.5, 3.4),
        (2.2, -4.8, 141.5, 3.1),
        (-5.2, -5.2, 145.0, 2.7),
        (-9.4, -4.4, 147.8, 2.3),
    ])
    add_sculpted_hand(
        mdata,
        wrist_pos=(-9.4, -4.4, 147.8),
        palm_dir=(-0.72, 0.45, 0.52),
        palm_normal=(0.40, 0.85, -0.35),
        spread=0.42,
        curl=0.28,
        scale=0.96,
        thumb_side=1.0,
    )

    # Braccio sinistro di Proserpina (teso verso il cielo con mano espressiva)
    add_chain(mdata, [
        (22.4, 2.0, 146.5, 3.4),
        (17.2, 0.5, 157.5, 3.1),
        (12.5, -1.2, 166.5, 2.6),
        (10.2, -2.2, 172.5, 2.3),
    ])
    add_sculpted_hand(
        mdata,
        wrist_pos=(10.2, -2.2, 172.5),
        palm_dir=(-0.22, -0.15, 0.96),
        palm_normal=(0.25, -0.95, -0.15),
        spread=0.45,
        curl=0.22,
        scale=0.98,
        thumb_side=-1.0,
    )

    # =========================================================
    # 3. CERBERO (cane a tre teste con musi, orecchie e zampe)
    # =========================================================
    add_ellipsoid(mdata, (17.0, 9.5, 28.5), 8.8, 10.2, 9.5, (22, 0, 15))
    add_chain(mdata, [(14.5, 12.5, 11.4, 3.8), (16.8, 10.5, 25.0, 5.2)])
    # Zampa anteriore destra (artigliata sulla base)
    add_chain(mdata, [(26.5, -2.5, 11.4, 3.2), (25.0, 1.5, 29.0, 4.4), (21.5, 5.8, 48.0, 6.4)])
    add_chain(mdata, [(18.5, -2.0, 11.4, 3.1), (19.0, 2.5, 28.0, 4.2), (19.5, 6.2, 46.0, 6.0)])
    # Petto e colli
    add_chain(mdata, [(18.0, 8.0, 36.0, 7.8), (21.5, 5.5, 54.0, 7.2)])
    # Tre teste canine con crani, musi superiori/inferiori a fauci aperte e orecchie
    for hx, hy, hz, mx, my, mz in [
        (16.8, 3.5, 66.5, 13.8, -2.2, 68.5),
        (22.5, 2.0, 69.0, 22.8, -4.2, 71.0),
        (27.2, 6.5, 65.0, 31.2, 2.5, 66.5),
    ]:
        add_chain(mdata, [(21.5, 5.5, 54.5, 4.0), (hx, hy, hz, 4.2)])
        # Muso superiore
        add_ellipsoid_dir(mdata, (hx, hy, hz + 0.6), (mx, my, mz + 0.8), 2.3, 2.2)
        # Mandibola inferiore (fauci semiaperte)
        add_ellipsoid_dir(mdata, (hx, hy, hz - 1.2), (mx, my, mz - 2.2), 1.8, 1.6)
        # Orecchie appuntite
        add_ellipsoid_dir(mdata, (hx - 2.0, hy + 1.5, hz + 2.2), (hx - 3.0, hy + 2.8, hz + 5.5), 1.2, 1.1)
        add_ellipsoid_dir(mdata, (hx + 2.0, hy + 1.5, hz + 2.2), (hx + 3.0, hy + 2.8, hz + 5.5), 1.2, 1.1)

    bpy.context.view_layer.update()
    set_active(mobj)
    bpy.ops.object.convert(target="MESH")
    return bpy.context.active_object


def build_rocky_plinth():
    """Costruisce il basamento in marmo a gradini con piano roccioso scolpito."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(82.0, 62.0, 4.2), verts=bm.verts)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.8, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, vec=(1.0, -1.5, 2.1), verts=bm.verts)
    o_low = make_obj("BaseLow", bm)

    bm2 = bmesh.new()
    bmesh.ops.create_cube(bm2, size=1.0)
    bmesh.ops.subdivide_edges(bm2, edges=list(bm2.edges), cuts=12, use_grid_fill=True)
    bmesh.ops.scale(bm2, vec=(75.0, 55.0, 9.2), verts=bm2.verts)
    bmesh.ops.translate(bm2, vec=(1.0, -1.5, 7.6), verts=bm2.verts)
    # Rilievo roccioso scolpito sulla faccia superiore del piedistallo
    for v in bm2.verts:
        if v.co.z > 11.5:
            rock = (
                1.4 * math.sin(v.co.x * 0.14) * math.cos(v.co.y * 0.16)
                + 0.7 * math.sin(v.co.x * 0.35 + v.co.y * 0.28)
            )
            # Bordo smussato morbido
            edge_fade = smoothstep(37.5, 30.0, abs(v.co.x - 1.0)) * smoothstep(27.5, 20.0, abs(v.co.y + 1.5))
            v.co.z += max(-0.5, rock) * edge_fade
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    o_top = make_obj("BaseTop", bm2)

    bool_union(o_low, o_top)
    return o_low


def count_connected_components(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    comps = []
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur.index)
            for e in cur.link_edges:
                other = e.other_vert(cur)
                if other.index not in visited:
                    visited.add(other.index)
                    stack.append(other)
        comps.append(comp)
    bm.free()
    return comps


def keep_largest_component(obj):
    comps = count_connected_components(obj)
    if len(comps) <= 1:
        return len(comps)
    comps.sort(key=len, reverse=True)
    keep_set = set(comps[0])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    to_del = [v for v in bm.verts if v.index not in keep_set]
    bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    print(f"Rimossi {len(comps) - 1} frammenti isolati.")
    return len(comps)


def finalize_and_render():
    clear_scene()
    body = build_bodies_and_details()

    # Teste scolpite con lineamenti del volto
    head_pluto = build_anatomical_head(
        "HeadPluto", male=True, scale=0.95, pos=(-12.6, -0.8, 143.2), rot_deg=(-14.0, 6.0, -24.0)
    )
    head_proserpina = build_anatomical_head(
        "HeadProserpina", male=False, scale=0.84, pos=(23.6, 2.2, 159.8), rot_deg=(-22.0, 22.0, 32.0)
    )
    bool_union(body, head_pluto)
    bool_union(body, head_proserpina)

    # Drappeggio barocco a pieghe scolpite (1: manto diagonale davanti, 2: cascata posteriore)
    drape_front = build_pleated_drapery(
        "DrapeFront",
        spine_pts=[
            (13.5, -3.5, 108.0, 0.72, -18.0),
            (4.0, -7.2, 95.0, 1.05, -24.0),
            (-4.2, -5.8, 78.0, 1.15, -14.0),
            (-7.5, -2.5, 56.0, 1.10, -5.0),
            (-8.5, 0.8, 32.0, 1.05, 4.0),
            (-7.2, 2.5, 11.5, 1.15, 8.0),
        ],
        width=15.0,
        pleat_count=4.5,
        pleat_amp=1.9,
        thickness=2.5,
    )
    drape_back = build_pleated_drapery(
        "DrapeBack",
        spine_pts=[
            (20.5, 4.2, 146.0, 0.58, 12.0),
            (25.2, 6.5, 128.0, 0.85, 8.0),
            (24.0, 7.2, 106.0, 1.05, -4.0),
            (16.5, 6.5, 84.0, 1.12, -10.0),
            (6.0, 6.0, 58.0, 1.10, -6.0),
            (2.0, 5.5, 28.0, 1.05, 0.0),
            (1.5, 4.8, 11.5, 1.10, 0.0),
        ],
        width=14.0,
        pleat_count=4.0,
        pleat_amp=1.8,
        thickness=2.4,
    )
    bool_union(body, drape_front)
    bool_union(body, drape_back)

    plinth = build_rocky_plinth()
    bool_union(plinth, body)

    set_active(plinth)
    plinth.name = "Ratto_di_Proserpina"

    # Remesh voxel fine (0.40 mm) per fondere tutti i dettagli mantenendo i lineamenti
    rem = plinth.modifiers.new("VoxelRemesh", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.40
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    sm = plinth.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.22
    sm.iterations = 1
    bpy.ops.object.modifier_apply(modifier=sm.name)

    dec = plinth.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = 0.36
    bpy.ops.object.modifier_apply(modifier=dec.name)

    orig_comps = keep_largest_component(plinth)
    final_comps = len(count_connected_components(plinth))

    min_z = min(v.co.z for v in plinth.data.vertices)
    for v in plinth.data.vertices:
        v.co.z -= min_z
    plinth.data.update()

    bm = bmesh.new()
    bm.from_mesh(plinth.data)
    bm.edges.ensure_lookup_table()
    non_manifold = [e for e in bm.edges if not e.is_manifold]
    zero_faces = [f for f in bm.faces if f.calc_area() < 1e-8]
    verts_cnt = len(bm.verts)
    faces_cnt = len(bm.faces)
    bm.free()

    dims = plinth.dimensions
    print(
        f"[Ratto_di_Proserpina] verts={verts_cnt} faces={faces_cnt} "
        f"non_manifold={len(non_manifold)} zero_faces={len(zero_faces)} "
        f"components={orig_comps}->{final_comps} "
        f"dims=({dims.x:.2f}, {dims.y:.2f}, {dims.z:.2f}) mm"
    )

    stl_path = os.path.join(OUT_DIR, "ratto_di_proserpina.stl")
    set_active(plinth)
    bpy.ops.wm.stl_export(
        filepath=stl_path,
        export_selected_objects=True,
        global_scale=1.0,
        ascii_format=False,
    )
    print(f"Esportato: {stl_path} (manifold={len(non_manifold) == 0})")

    # Render preview
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 1400
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 48

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.042, 0.052, 1.0)
        bg.inputs[1].default_value = 0.6

    mat = bpy.data.materials.new("CarraraMarble")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Base Color"].default_value = (0.92, 0.905, 0.88, 1.0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    plinth.data.materials.append(mat)

    def add_sun(name, loc, energy, angle_deg=14.0):
        ld = bpy.data.lights.new(name, type="SUN")
        ld.energy = energy
        ld.angle = math.radians(angle_deg)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0, 0, dims.z * 0.5)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_sun("Key", (140, -180, 220), 3.4, 14.0)
    add_sun("Fill", (-180, -120, 120), 1.1, 35.0)
    add_sun("Rim", (-30, 200, 210), 1.8, 18.0)

    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    cz = dims.z * 0.5
    views = [
        ("34", (-170, -270, cz + 25), (2, 0, cz), 50),
        ("front", (0, -320, cz + 10), (2, 0, cz), 50),
        ("side", (320, 0, cz + 10), (0, 0, cz), 50),
        ("closeup", (55, -85, 130), (14, -4, 122), 75),
    ]
    for tag, loc, tgt, lens in views:
        cam_data.lens = lens
        cam_obj.location = loc
        direction = Vector(tgt) - Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT_DIR, f"proserpina_{tag}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    finalize_and_render()
