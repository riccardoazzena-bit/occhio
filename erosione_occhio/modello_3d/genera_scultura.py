#!/usr/bin/env python3
"""Generatore parametrico STL della scultura "Surveillance Camera and Plinth"
per il progetto EROSIONE // OCCHIO.

Esecuzione:
  /Users/studente/Desktop/Blender.app/Contents/MacOS/Blender -b -P genera_scultura.py

Esporta nella stessa cartella:
  - scultura_occhio_completa.stl  (scultura intera con plinto e colonna, ~180 mm)
  - scultura_occhio_testa.stl     (solo telecamera + snodo pan-tilt, ~60 mm)
  - preview_34.png, preview_front.png, preview_side.png
"""

import math
import os
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_obj(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def set_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def bool_op(target, tool, operation="UNION"):
    """Applica booleana EXACT e rimuove l'oggetto tool."""
    set_active(target)
    mod = target.modifiers.new(name="BoolOp", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = tool
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def check_manifold(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    non_manifold = [e for e in bm.edges if not e.is_manifold]
    zero_faces = [f for f in bm.faces if f.calc_area() < 1e-8]
    verts_cnt = len(bm.verts)
    faces_cnt = len(bm.faces)
    bm.free()
    dims = obj.dimensions
    print(
        f"[{obj.name}] verts={verts_cnt} faces={faces_cnt} "
        f"non_manifold={len(non_manifold)} zero_faces={len(zero_faces)} "
        f"dims=({dims.x:.2f}, {dims.y:.2f}, {dims.z:.2f}) mm"
    )
    return len(non_manifold) == 0


def finalize_and_export(obj, filename):
    # Triangola e pulisci
    set_active(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

    # Porta la base esattamente a Z = 0
    min_z = min(v.co.z for v in obj.data.vertices)
    if abs(min_z) > 1e-5:
        for v in obj.data.vertices:
            v.co.z -= min_z
        obj.data.update()

    ok = check_manifold(obj)
    path = os.path.join(OUT_DIR, filename)
    set_active(obj)
    bpy.ops.wm.stl_export(
        filepath=path,
        export_selected_objects=True,
        global_scale=1.0,
        ascii_format=False,
    )
    print(f"Esportato: {path} (manifold={ok})")
    return path


def create_box(name, sx, sy, sz, center=(0, 0, 0), bevel=0.0, bevel_segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=bevel_segs,
            profile=0.5,
            affect="EDGES",
        )
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    return make_obj(name, bm)


def create_revolved(name, profile_rz, segs=64, rot_z=0.0):
    """Crea un solido di rivoluzione chiuso da una lista di (r, z) dal basso verso l'alto."""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs + rot_z
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)

    for j in range(len(rings) - 1):
        r0 = rings[j]
        r1 = rings[j + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    # Tappo inferiore e superiore
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return make_obj(name, bm)


def create_extruded_yz_profile(name, pts_yz, width_x, bevel=0.0, bevel_segs=3):
    """Estrude un poligono chiuso nel piano (Y, Z) simmetricamente lungo X."""
    bm = bmesh.new()
    half_x = width_x * 0.5
    v_left = [bm.verts.new((-half_x, y, z)) for (y, z) in pts_yz]
    v_right = [bm.verts.new((half_x, y, z)) for (y, z) in pts_yz]

    n = len(pts_yz)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v_left[i], v_left[ni], v_right[ni], v_right[i]))

    bm.faces.new(list(reversed(v_left)))
    bm.faces.new(v_right)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if bevel > 0:
        # Smussa solo gli spigoli vivi (evita auto-intersezioni lungo archi già curvi)
        sharp_edges = [e for e in bm.edges if e.calc_face_angle(0.0) > 0.42]
        if sharp_edges:
            bmesh.ops.bevel(
                bm,
                geom=sharp_edges,
                offset=bevel,
                segments=bevel_segs,
                profile=0.5,
                affect="EDGES",
                clamp_overlap=True,
            )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return make_obj(name, bm)


def build_plinth_and_column():
    """Costruisce plinto quadrato, base ottagonale, colonna rastremata e capitello."""
    # 1. Sotto-base rientrante (effetto ombra alla base del plinto)
    sub_base = create_box("SubBase", 68.0, 68.0, 2.4, center=(0, 0, 1.2))

    # 2. Plinto quadrato in marmo
    plinth = create_box("Plinth", 74.0, 74.0, 10.6, center=(0, 0, 7.2), bevel=0.6, bevel_segs=2)
    bool_op(plinth, sub_base, "UNION")

    # 3. Base ottagonale + modanatura + fusto ottagonale rastremato (faccia piatta verso -Y)
    oct_rot = math.pi / 8.0
    oct_profile = [
        (19.8, 12.0),   # affonda 0.5 mm nel plinto
        (19.8, 25.4),
        (17.8, 27.6),   # spalla smussata
        (15.6, 27.6),
        (15.6, 29.8),   # collarino ottagonale
        (14.1, 31.2),
        (11.3, 96.5),   # fusto ottagonale rastremato
    ]
    oct_col = create_revolved("OctColumn", oct_profile, segs=8, rot_z=oct_rot)
    bool_op(plinth, oct_col, "UNION")

    # 4. Capitello cilindrico con coppa arrotondata in basso
    cap_profile = []
    z_start = 95.8
    z_curve_end = 107.0
    r_bot = 10.6
    r_top = 16.4
    steps = 12
    for i in range(steps + 1):
        t = i / steps
        # Curva quarto di ellisse verso l'esterno
        r = r_bot + (r_top - r_bot) * math.sin(t * math.pi * 0.5)
        z = z_start + (z_curve_end - z_start) * (1.0 - math.cos(t * math.pi * 0.5))
        cap_profile.append((r, z))
    cap_profile.append((r_top, 122.6))
    cap_profile.append((r_top - 0.7, 123.5))
    capital = create_revolved("Capital", cap_profile, segs=64)
    bool_op(plinth, capital, "UNION")
    return plinth


def build_camera_head(z_collar_base=123.0):
    """Costruisce piedistallo circolare, corpo pan-tilt e corpo telecamera con visiera."""
    # 1. Collare circolare svasato sotto lo snodo pan-tilt
    collar_profile = [
        (11.2, z_collar_base),
        (11.2, z_collar_base + 1.8),
        (10.2, z_collar_base + 2.5),
        (8.6, z_collar_base + 3.6),
        (8.3, z_collar_base + 4.8),
        (9.1, z_collar_base + 6.0),
        (10.3, z_collar_base + 6.8),
    ]
    base = create_revolved("Collar", collar_profile, segs=64)

    # 2. Corpo snodo pan-tilt (profilo Y-Z estruso lungo X)
    z0 = z_collar_base + 6.4  # leggero overlap 0.4 mm nel collare
    arch_cy = -2.0
    arch_cz = z0 + 21.8
    arch_r = 7.4

    pts = [
        (-8.2, z0),
        (13.6, z0),
        (17.2, z0 + 3.6),
        (5.4, arch_cz),
    ]
    # Arco superiore arrotondato da retro (+Y) a fronte (-Y)
    arc_steps = 14
    for i in range(1, arc_steps):
        ang = (math.pi * i) / arc_steps  # da 0 (+Y) a pi (-Y)
        py = arch_cy + arch_r * math.cos(ang)
        pz = arch_cz + arch_r * math.sin(ang)
        pts.append((py, pz))
    pts.append((arch_cy - arch_r, arch_cz))
    pts.append((-10.8, z0 + 3.6))

    pan_tilt = create_extruded_yz_profile("PanTilt", pts, width_x=23.0, bevel=0.85, bevel_segs=3)
    bool_op(base, pan_tilt, "UNION")

    # Tasca centrale superiore per il braccio di inclinazione
    slot = create_box(
        "TiltSlot",
        7.8,
        14.0,
        18.0,
        center=(0.0, arch_cy - 5.2, arch_cz + 2.0),
    )
    bool_op(base, slot, "DIFFERENCE")

    # Tappi circolari laterali sui perni del pan-tilt
    for sx in (-1.0, 1.0):
        cap_prof = [
            (3.9, 0.0),
            (3.9, 1.0),
            (3.4, 1.5),
        ]
        cap = create_revolved("PivotCap", cap_prof, segs=40)
        # Ruota in modo che l'asse Z locale punti verso sx * X
        cap.rotation_euler = (0.0, math.pi * 0.5 * sx, 0.0)
        cap.location = (sx * 11.2, arch_cy, arch_cz)
        bpy.context.view_layer.update()
        bool_op(base, cap, "UNION")

    # Braccio di inclinazione dal centro della tasca fino all'attacco camera
    arm = create_box(
        "TiltArm",
        6.0,
        7.6,
        14.0,
        center=(0.0, arch_cy - 0.5, arch_cz + 4.5),
        bevel=0.4,
        bevel_segs=2,
    )
    bool_op(base, arm, "UNION")

    # 3. Corpo telecamera inclinato leggermente verso il basso (-Y)
    pivot = Vector((0.0, arch_cy - 0.5, arch_cz + 9.2))
    tilt_rad = math.radians(5.0)  # fronte (-Y) punta leggermente verso il basso
    cam_xf = Matrix.Translation(pivot) @ Euler((tilt_rad, 0.0, 0.0), "XYZ").to_matrix().to_4x4()

    # Sotto-piastra di aggancio
    mount_plate = create_box("MountPlate", 12.2, 16.5, 2.8, center=(0, 0, 1.0), bevel=0.35, bevel_segs=2)
    mount_plate.matrix_world = cam_xf @ mount_plate.matrix_world
    bool_op(base, mount_plate, "UNION")

    # Corpo principale telecamera (con parte bassa leggermente sagomata)
    cam_pts = [
        (-22.8, 3.0),
        (26.5, 3.0),
        (27.2, 4.2),
        (27.2, 14.2),
        (-22.8, 14.2),
    ]
    cam_body = create_extruded_yz_profile("CamBody", cam_pts, width_x=21.0, bevel=0.5, bevel_segs=2)
    cam_body.matrix_world = cam_xf @ cam_body.matrix_world
    bool_op(base, cam_body, "UNION")

    # Incavo frontale della lente (sulla faccia -Y)
    lens_pocket = create_box("LensPocket", 15.6, 4.0, 8.2, center=(0.0, -22.2, 8.6))
    lens_pocket.matrix_world = cam_xf @ lens_pocket.matrix_world
    bool_op(base, lens_pocket, "DIFFERENCE")

    # Pannello interno frontale leggermente sporgente + 4 borchie d'angolo
    lens_plate = create_box("LensPlate", 11.4, 1.4, 5.8, center=(0.0, -20.5, 8.6), bevel=0.25, bevel_segs=2)
    lens_plate.matrix_world = cam_xf @ lens_plate.matrix_world
    bool_op(base, lens_plate, "UNION")

    for bx in (-6.5, 6.5):
        for bz in (5.6, 11.6):
            bolt_prof = [(0.75, 0.0), (0.75, 0.7), (0.5, 0.95)]
            bolt = create_revolved("CornerBolt", bolt_prof, segs=16)
            bolt.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
            bolt.location = (bx, -20.1, bz)
            bpy.context.view_layer.update()
            bolt.matrix_world = cam_xf @ bolt.matrix_world
            bool_op(base, bolt, "UNION")

    # 4. Visiera / Cappuccio superiore con sbalzo anteriore cavo e bordo inclinato
    # Profilo X-Z ad arco rovesciato (spessore ~2.2 mm)
    # Punti in senso antiorario sul piano X-Z per estrusione lungo Y:
    hood_xz = [
        (-12.6, 9.2),
        (-12.6, 13.8),
        (-8.6, 17.6),
        (8.6, 17.6),
        (12.6, 13.8),
        (12.6, 9.2),
        (10.4, 9.2),
        (10.4, 13.2),
        (7.7, 15.5),
        (-7.7, 15.5),
        (-10.4, 13.2),
        (-10.4, 9.2),
    ]
    bm_h = bmesh.new()
    y_front_top = -31.5
    y_back = 27.6
    v_front = []
    v_back = []
    for (hx, hz) in hood_xz:
        # Bordo anteriore inclinato indietro in basso (tipico della visiera)
        rake = max(0.0, (17.6 - hz) / 8.4) * 5.2
        v_front.append(bm_h.verts.new((hx, y_front_top + rake, hz)))
        v_back.append(bm_h.verts.new((hx, y_back, hz)))

    n_h = len(hood_xz)
    for i in range(n_h):
        ni = (i + 1) % n_h
        bm_h.faces.new((v_front[i], v_front[ni], v_back[ni], v_back[i]))
    bm_h.faces.new(list(reversed(v_front)))
    bm_h.faces.new(v_back)
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    bmesh.ops.bevel(
        bm_h,
        geom=list(bm_h.edges),
        offset=0.35,
        segments=2,
        profile=0.5,
        affect="EDGES",
    )
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    hood = make_obj("Hood", bm_h)
    hood.matrix_world = cam_xf @ hood.matrix_world
    bool_op(base, hood, "UNION")

    # Tappo superiore interno del cappuccio sopra il corpo telecamera (Y da -22.5 a +27.4)
    # così la giunzione sopra il corpo è completamente piena e robusta
    hood_fill = create_box("HoodCore", 21.2, 49.4, 4.0, center=(0.0, 2.4, 14.5))
    hood_fill.matrix_world = cam_xf @ hood_fill.matrix_world
    bool_op(base, hood_fill, "UNION")

    return base


def setup_render_and_preview(obj, prefix):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1400
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 48

    # Sfondo scuro da galleria per massimo contrasto sul marmo bianco
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
        bg.inputs[1].default_value = 0.6

    # Materiale marmo di Carrara procedurale per la preview
    mat = bpy.data.materials.new("CarraraMarble")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.34
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 0.022
    wave.inputs["Distortion"].default_value = 8.5
    wave.inputs["Detail"].default_value = 5.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.05
    ramp.color_ramp.elements[0].color = (0.70, 0.69, 0.68, 1.0)
    ramp.color_ramp.elements[1].position = 0.25
    ramp.color_ramp.elements[1].color = (0.95, 0.94, 0.92, 1.0)

    nt.links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    obj.data.materials.append(mat)

    # Luci SUN (indipendenti dalla scala in mm) per modellazione netta di smussi e spigoli
    def add_sun(name, loc, energy, angle_deg=12.0):
        ld = bpy.data.lights.new(name, type="SUN")
        ld.energy = energy
        ld.angle = math.radians(angle_deg)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0, 0, obj.dimensions.z * 0.5)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_sun("Key", (140, -180, 220), 3.4, angle_deg=14.0)
    add_sun("Fill", (-180, -120, 120), 1.1, angle_deg=35.0)
    add_sun("Rim", (-30, 200, 210), 1.8, angle_deg=18.0)

    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    cz = obj.dimensions.z * 0.5
    views = [
        ("34", (185, -295, cz + 42), (0, -2, cz), 50),
        ("front", (0, -340, cz + 12), (0, 0, cz), 50),
        ("side", (340, 0, cz + 12), (0, -2, cz), 50),
    ]
    for tag, loc, tgt, lens in views:
        cam_data.lens = lens
        cam_obj.location = loc
        direction = Vector(tgt) - Vector(loc)
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(OUT_DIR, f"{prefix}_{tag}.png")
        bpy.ops.render.render(write_still=True)


def subdivide_long_edges(obj, max_edge_len=5.5, max_iters=4):
    """Suddivide gli spigoli lunghi preservando la geometria piatta per frattura Voronoi uniforme."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for _ in range(max_iters):
        long_edges = [e for e in bm.edges if e.calc_length() > max_edge_len]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def main():
    # 1) Scultura completa con plinto e colonna
    clear_scene()
    plinth = build_plinth_and_column()
    head = build_camera_head(z_collar_base=123.0)
    bool_op(plinth, head, "UNION")
    plinth.name = "Scultura_Occhio_Completa"
    finalize_and_export(plinth, "scultura_occhio_completa.stl")

    # Versione suddivisa uniformemente per frattura Voronoi nell'app WebGL
    web_obj = plinth.copy()
    web_obj.data = plinth.data.copy()
    web_obj.name = "Scultura_Occhio_Web"
    bpy.context.collection.objects.link(web_obj)
    subdivide_long_edges(web_obj, max_edge_len=5.5, max_iters=4)
    finalize_and_export(web_obj, "scultura_occhio_web.stl")
    bpy.data.objects.remove(web_obj, do_unlink=True)

    # 2) Solo testa telecamera + snodo pan-tilt (su collare circolare)
    clear_scene()
    head_only = build_camera_head(z_collar_base=0.0)
    head_only.name = "Scultura_Occhio_Testa"
    finalize_and_export(head_only, "scultura_occhio_testa.stl")


if __name__ == "__main__":
    main()
