import os
import sys
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, r"f:\Antigravity\Klassenraum\blender_scripts")
import importlib
import b_helpers as H
importlib.reload(H)


def hex_to_rgba(hex_str):
    h = hex_str.lstrip('#')
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    # sRGB to linear approx for Blender viewport/cycles consistency
    def s2l(c):
        return ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
    return (s2l(r), s2l(g), s2l(b), 1.0)


def shared_mats():
    m = {}
    m['desk_top'] = H.make_pbr_material(
        'Furn_DeskTop_Melamine',
        base_color=(0.90, 0.89, 0.86, 1.0),
        tex_prefix='desk_top_light',
        roughness=0.40,
        uv_scale=(1.4, 1.4),
        normal_strength=0.25,
    )
    m['edge_band'] = H.make_pbr_material('Furn_DeskEdge', base_color=(0.55, 0.56, 0.58, 1.0), roughness=0.48)
    m['steel'] = H.make_pbr_material(
        'Furn_BrushedSteel',
        base_color=(0.76, 0.78, 0.80, 1.0),
        tex_prefix='brushed_metal',
        roughness=0.28,
        metallic=0.86,
        uv_scale=(2.5, 2.5),
        normal_strength=0.25,
    )
    m['chrome'] = H.make_pbr_material('Furn_Chrome', base_color=(0.88, 0.90, 0.92, 1.0), roughness=0.14, metallic=0.95)
    m['rubber'] = H.make_pbr_material('Furn_DarkRubber', base_color=(0.08, 0.09, 0.11, 1.0), roughness=0.78, metallic=0.0)
    m['dark_plastic'] = H.make_pbr_material('Furn_DarkPlastic', base_color=(0.14, 0.15, 0.17, 1.0), roughness=0.46, metallic=0.05)
    m['oak'] = H.make_pbr_material(
        'Furn_Oak',
        base_color=(0.74, 0.54, 0.33, 1.0),
        tex_prefix='wood_oak_warm',
        roughness=0.46,
        uv_scale=(1.4, 1.4),
        normal_strength=0.45,
    )
    m['soil'] = H.make_pbr_material('Furn_Soil', base_color=(0.11, 0.06, 0.03, 1.0), roughness=0.95)
    m['stem'] = H.make_pbr_material('Furn_PlantStem', base_color=(0.24, 0.18, 0.10, 1.0), roughness=0.82)
    m['leaf1'] = H.make_pbr_material('Furn_LeafDark', base_color=(0.06, 0.24, 0.07, 1.0), roughness=0.38)
    m['leaf2'] = H.make_pbr_material('Furn_LeafMid', base_color=(0.10, 0.33, 0.10, 1.0), roughness=0.42)
    m['leaf3'] = H.make_pbr_material('Furn_LeafBright', base_color=(0.16, 0.42, 0.13, 1.0), roughness=0.36)
    m['screen_laptop'] = H.make_pbr_material(
        'Furn_ScreenLaptop',
        base_color=(0.05, 0.10, 0.20, 1.0),
        roughness=0.10,
        metallic=0.1,
        emission=(0.12, 0.28, 0.56, 1.0),
        emission_strength=0.65,
    )
    m['screen_ipad'] = H.make_pbr_material(
        'Furn_ScreenIpad',
        base_color=(0.04, 0.12, 0.22, 1.0),
        roughness=0.08,
        metallic=0.1,
        emission=(0.08, 0.34, 0.58, 1.0),
        emission_strength=0.55,
    )
    m['white_plastic'] = H.make_pbr_material('Furn_WhitePlastic', base_color=(0.93, 0.94, 0.95, 1.0), roughness=0.32)
    m['paper'] = H.make_pbr_material('Furn_Paper', base_color=(0.94, 0.93, 0.90, 1.0), roughness=0.85)
    m['tray_teal'] = H.make_pbr_material('Furn_TrayTeal', base_color=(0.08, 0.38, 0.36, 1.0), roughness=0.52)
    m['tray_amber'] = H.make_pbr_material('Furn_TrayAmber', base_color=(0.76, 0.44, 0.08, 1.0), roughness=0.52)
    return m


def make_colorable_mat(type_name, default_hex, tex_prefix=None, roughness=0.48, metallic=0.0, uv_scale=(2.0, 2.0), normal_strength=0.5):
    """Material named Colorable_<type> so Three.js automatically binds it to color pickers."""
    return H.make_pbr_material(
        f"Colorable_{type_name}",
        base_color=hex_to_rgba(default_hex),
        tex_prefix=tex_prefix,
        roughness=roughness,
        metallic=metallic,
        uv_scale=uv_scale,
        normal_strength=normal_strength,
        tint_albedo=(tex_prefix is not None),
        reuse=False,
    )


def add_rounded_rect_plate(name, center_t, w, h, d, corner_r, mat, collection, bevel_v=0.004):
    """Create a tabletop or shelf with truly rounded XZ corners (horizontal in Three.js)."""
    bm = bmesh.new()
    segs = 6
    hw, hd = w / 2.0 - corner_r, d / 2.0 - corner_r
    pts_2d = []
    corners = [(hw, hd, 0), (-hw, hd, math.pi / 2), (-hw, -hd, math.pi), (hw, -hd, 3 * math.pi / 2)]
    for cx, cy, a0 in corners:
        for i in range(segs + 1):
            a = a0 + (i / segs) * (math.pi / 2.0)
            pts_2d.append((cx + math.cos(a) * corner_r, cy + math.sin(a) * corner_r))
    bot_verts = [bm.verts.new((x, y, -h / 2.0)) for (x, y) in pts_2d]
    top_verts = [bm.verts.new((x, y, h / 2.0)) for (x, y) in pts_2d]
    bm.faces.new(list(reversed(bot_verts)))
    bm.faces.new(top_verts)
    n = len(pts_2d)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
    if bevel_v > 0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-5]
        bmesh.ops.bevel(bm, geom=cap_edges, offset=min(bevel_v, h * 0.35), segments=2, affect='EDGES', clamp_overlap=True)
    obj = H.create_mesh_object(name, bm, mat=mat, collection=collection, uv_scale=1.4, smooth=True)
    obj.location = H.t2b(*center_t)
    return obj


def add_leaf_mesh(name, root_t, direction_t, length, width, arch, roll, mat, collection):
    """Create a sculpted, gently arched, pointed organic botanical leaf."""
    bm = bmesh.new()
    # Build leaf along local +Y (length), X (width), Z (arch)
    steps = 7
    rings = []
    for i in range(steps + 1):
        t = i / steps
        # Tear-drop botanical width profile
        w_t = math.sin(math.pow(t, 0.72) * math.pi) * (width * 0.5)
        y = t * length
        z = math.sin(t * math.pi) * arch - (t ** 2) * arch * 0.65
        if i == 0 or i == steps:
            v = bm.verts.new((0.0, y, z))
            rings.append([v])
        else:
            # Slight V-fold along center midrib for natural realism
            vl = bm.verts.new((-w_t, y, z + w_t * 0.14))
            vm = bm.verts.new((0.0, y, z))
            vr = bm.verts.new((w_t, y, z + w_t * 0.14))
            rings.append([vl, vm, vr])

    # Connect faces
    # Tip triangles at base
    bm.faces.new([rings[0][0], rings[1][1], rings[1][0]])
    bm.faces.new([rings[0][0], rings[1][2], rings[1][1]])
    for i in range(1, steps - 1):
        r0, r1 = rings[i], rings[i + 1]
        bm.faces.new([r0[0], r0[1], r1[1], r1[0]])
        bm.faces.new([r0[1], r0[2], r1[2], r1[1]])
    bm.faces.new([rings[steps - 1][0], rings[steps - 1][1], rings[steps][0]])
    bm.faces.new([rings[steps - 1][1], rings[steps - 1][2], rings[steps][0]])

    # Slight thickness via solidify-like extrusion so leaves look solid from both sides
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.0025)

    # Orient local +Y towards direction_t (converted to Blender space)
    dir_b = Vector((direction_t[0], -direction_t[2], direction_t[1])).normalized()
    quat = Vector((0, 1, 0)).rotation_difference(dir_b)
    rot_m = quat.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Y')
    bmesh.ops.transform(bm, matrix=rot_m, verts=bm.verts)

    obj = H.create_mesh_object(name, bm, mat=mat, collection=collection, uv_scale=3.0, smooth=True)
    obj.location = H.t2b(*root_t)
    return obj


# ============================================================================
# 1) STUDENT DESK (75 x 65 cm, top at y = 0.74)
# ============================================================================
def build_student_desk(mats):
    col = H.ensure_collection("furn_student_desk")
    # Rounded tabletop (top at 0.740 m, thickness 0.026 m -> center y = 0.727)
    add_rounded_rect_plate("SD_Top", (0, 0.727, 0), 0.75, 0.026, 0.65, 0.028, mats['desk_top'], col, bevel_v=0.004)
    # Under-desk structural frame & wire/perforated book shelf (y = 0.59)
    H.add_beveled_box("SD_Crossbar", (0, 0.695, -0.095), (0.63, 0.032, 0.032), mats['steel'], bevel=0.003, collection=col)
    H.add_beveled_box("SD_BookShelf", (0, 0.585, -0.04), (0.56, 0.012, 0.34), mats['steel'], bevel=0.003, collection=col)
    H.add_beveled_box("SD_BookBack", (0, 0.640, -0.205), (0.56, 0.11, 0.010), mats['steel'], bevel=0.002, collection=col)

    # Twin-tube C-frame legs on left & right (x = +-0.31)
    for side_i, lx in enumerate((-0.31, 0.31)):
        # Bottom runner ski
        H.add_beveled_box(f"SD_Foot_{side_i}", (lx, 0.020, 0.0), (0.032, 0.026, 0.56), mats['steel'], bevel=0.005, collection=col, smooth=True)
        # Molded black rubber end caps / glides
        for fz_i, fz in enumerate((-0.285, 0.285)):
            H.add_beveled_box(f"SD_Cap_{side_i}_{fz_i}", (lx, 0.018, fz), (0.038, 0.034, 0.055), mats['rubber'], bevel=0.006, collection=col, smooth=True)
        # Upper horizontal support arm under desktop
        H.add_beveled_box(f"SD_TopArm_{side_i}", (lx, 0.700, 0.0), (0.030, 0.024, 0.52), mats['steel'], bevel=0.004, collection=col)
        # Twin vertical steel columns (characteristic German school desk double-post C-frame)
        for bz_i, bz in enumerate((-0.145, -0.055)):
            H.add_cyl(f"SD_Leg_{side_i}_{bz_i}", (lx, 0.360, bz), 0.015, 0.015, 0.68, axis='Y', mat=mats['steel'], segs=20, collection=col)
        # Side schoolbag hook!
        s_sign = -1 if side_i == 0 else 1
        hook_pts = [
            (lx + s_sign * 0.015, 0.68, 0.10),
            (lx + s_sign * 0.055, 0.67, 0.10),
            (lx + s_sign * 0.058, 0.635, 0.10),
            (lx + s_sign * 0.048, 0.625, 0.10),
        ]
        H.add_tube_path(f"SD_Hook_{side_i}", hook_pts, 0.0045, mats['chrome'], fillet_radius=0.012, collection=col)

    H.export_collection_glb(col, "student_desk.glb")


# ============================================================================
# 2 & 3) STUDENT CHAIR & TEACHER CHAIR (Cantilever Freischwinger)
# ============================================================================
def build_chair(type_name, default_hex, scale_f, with_armrests, mats):
    col = H.ensure_collection(f"furn_{type_name}")
    c_mat = make_colorable_mat(type_name, default_hex, roughness=0.40, metallic=0.0)
    s = scale_f

    # Continuous bent cantilever chrome tubular steel frame (left & right rails)
    for si, side in enumerate((-1, 1)):
        lx = side * 0.195 * s
        frame_pts = [
            (lx, 0.016, -0.21 * s),    # front floor runner tip
            (lx, 0.016, 0.20 * s),     # rear floor runner bend
            (lx, 0.415 * s, 0.175 * s),  # rises up rear (matching original cantilever orientation!)
            (lx, 0.425 * s, -0.16 * s),  # under-seat support bar forward
        ]
        H.add_tube_path(f"{type_name}_Frame_{si}", frame_pts, 0.0125 * s, mats['chrome'], fillet_radius=0.045 * s, collection=col)
        # Backrest upright support bar rising behind seat
        back_pts = [
            (lx * 0.72, 0.425 * s, 0.14 * s),
            (lx * 0.72, 0.450 * s, 0.195 * s),
            (lx * 0.72, 0.680 * s, 0.215 * s),
        ]
        H.add_tube_path(f"{type_name}_BackBar_{si}", back_pts, 0.010 * s, mats['chrome'], fillet_radius=0.03 * s, collection=col)
        # Anti-slip black glides under floor runner
        for gi, gz in enumerate((-0.17 * s, 0.15 * s)):
            H.add_beveled_box(f"{type_name}_Glide_{si}_{gi}", (lx, 0.012, gz), (0.032 * s, 0.022, 0.065 * s), mats['rubber'], bevel=0.005, collection=col, smooth=True)

        if with_armrests:
            arm_pts = [
                (lx, 0.425 * s, 0.15 * s),
                (lx, 0.63 * s, 0.15 * s),
                (lx, 0.63 * s, -0.14 * s),
                (lx, 0.425 * s, -0.14 * s),
            ]
            H.add_tube_path(f"{type_name}_ArmFrame_{si}", arm_pts, 0.010 * s, mats['chrome'], fillet_radius=0.035 * s, collection=col)
            H.add_beveled_box(f"{type_name}_ArmPad_{si}", (lx, 0.642 * s, 0.0), (0.042 * s, 0.018 * s, 0.24 * s), mats['dark_plastic'], bevel=0.007, collection=col, smooth=True)

    # Horizontal steel cross-brace under seat & rear floor crossbar
    H.add_cyl(f"{type_name}_CrossFront", (0, 0.016, -0.205 * s), 0.011 * s, 0.011 * s, 0.39 * s, axis='X', mat=mats['chrome'], segs=16, collection=col)
    H.add_cyl(f"{type_name}_CrossSeat", (0, 0.422 * s, 0.02 * s), 0.010 * s, 0.010 * s, 0.38 * s, axis='X', mat=mats['chrome'], segs=16, collection=col)

    # Ergonomically contoured seat shell with waterfall front edge
    bm = bmesh.new()
    nx, nz = 12, 12
    sw, sd = 0.42 * s, 0.41 * s
    thick = 0.026 * s
    grid_top = []
    grid_bot = []
    for iz in range(nz + 1):
        vz = -0.5 + iz / nz  # -0.5 (front) .. +0.5 (back)
        row_t, row_b = [], []
        for ix in range(nx + 1):
            vx = -0.5 + ix / nx
            # Subtle ergonomic bucket scoop + waterfall front drop
            scoop = -0.012 * s * math.cos(vx * math.pi) * math.cos(vz * math.pi)
            waterfall = -0.024 * s * max(0.0, (-vz - 0.25) / 0.25) ** 2
            # Corner rounding in XZ
            r_scale = 1.0 - 0.08 * (vx * vx * vz * vz * 16.0)
            tx = vx * sw * r_scale
            tz = vz * sd * r_scale
            ty = 0.445 * s + scoop + waterfall
            row_t.append(bm.verts.new(H.t2b(tx, ty + thick * 0.5, tz)))
            row_b.append(bm.verts.new(H.t2b(tx, ty - thick * 0.5, tz)))
        grid_top.append(row_t)
        grid_bot.append(row_b)

    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new([grid_top[iz][ix], grid_top[iz][ix + 1], grid_top[iz + 1][ix + 1], grid_top[iz + 1][ix]])
            bm.faces.new([grid_bot[iz][ix], grid_bot[iz + 1][ix], grid_bot[iz + 1][ix + 1], grid_bot[iz][ix + 1]])
    # Stitch perimeter edges
    for ix in range(nx):
        bm.faces.new([grid_bot[0][ix], grid_bot[0][ix + 1], grid_top[0][ix + 1], grid_top[0][ix]])
        bm.faces.new([grid_bot[nz][ix + 1], grid_bot[nz][ix], grid_top[nz][ix], grid_top[nz][ix + 1]])
    for iz in range(nz):
        bm.faces.new([grid_bot[iz + 1][0], grid_bot[iz][0], grid_top[iz][0], grid_top[iz + 1][0]])
        bm.faces.new([grid_bot[iz][nx], grid_bot[iz + 1][nx], grid_top[iz + 1][nx], grid_top[iz][nx]])

    H.create_mesh_object(f"{type_name}_Seat", bm, mat=c_mat, collection=col, uv_scale=2.0, smooth=True)

    # Ergonomically curved backrest with rounded carry-handle cutout (Griffloch)
    # Build curved backrest segments around the carry hole
    def add_curved_back_part(pname, x0, x1, y0, y1):
        bm2 = bmesh.new()
        sx_n, sy_n = 8, 6
        gt, gb = [], []
        for iy in range(sy_n + 1):
            ty = y0 + (y1 - y0) * (iy / sy_n)
            # Gentle ergonomic lean back as Y increases
            lean_z = 0.185 * s + (ty - 0.50 * s) * 0.12
            rt, rb = [], []
            for ix in range(sx_n + 1):
                tx = x0 + (x1 - x0) * (ix / sx_n)
                # Gentle wrap-around curve around the back
                curve_z = -0.022 * s * ((tx / (0.21 * s)) ** 2)
                tz = lean_z + curve_z
                rt.append(bm2.verts.new(H.t2b(tx, ty, tz - 0.013 * s)))
                rb.append(bm2.verts.new(H.t2b(tx, ty, tz + 0.013 * s)))
            gt.append(rt)
            gb.append(rb)
        for iy in range(sy_n):
            for ix in range(sx_n):
                bm2.faces.new([gt[iy][ix], gt[iy][ix + 1], gt[iy + 1][ix + 1], gt[iy + 1][ix]])
                bm2.faces.new([gb[iy][ix], gb[iy + 1][ix], gb[iy + 1][ix + 1], gb[iy][ix + 1]])
        for ix in range(sx_n):
            bm2.faces.new([gb[0][ix], gb[0][ix + 1], gt[0][ix + 1], gt[0][ix]])
            bm2.faces.new([gb[sy_n][ix + 1], gb[sy_n][ix], gt[sy_n][ix], gt[sy_n][ix + 1]])
        for iy in range(sy_n):
            bm2.faces.new([gb[iy + 1][0], gb[iy][0], gt[iy][0], gt[iy + 1][0]])
            bm2.faces.new([gb[iy][sx_n], gb[iy + 1][sx_n], gt[iy + 1][sx_n], gt[iy][sx_n]])
        H.create_mesh_object(pname, bm2, mat=c_mat, collection=col, uv_scale=2.0, smooth=True)

    # Lower lumbar panel, top crest rail, left & right sides framing the handle hole
    add_curved_back_part(f"{type_name}_BackBot", -0.205 * s, 0.205 * s, 0.50 * s, 0.67 * s)
    add_curved_back_part(f"{type_name}_BackTop", -0.205 * s, 0.205 * s, 0.745 * s, 0.825 * s)
    add_curved_back_part(f"{type_name}_BackL", -0.205 * s, -0.075 * s, 0.665 * s, 0.750 * s)
    add_curved_back_part(f"{type_name}_BackR", 0.075 * s, 0.205 * s, 0.665 * s, 0.750 * s)

    # Chrome rivet fasteners on front of backrest
    for ri, rx in enumerate((-0.14 * s, 0.14 * s)):
        H.add_cyl(f"{type_name}_Rivet_{ri}", (rx, 0.59 * s, 0.175 * s), 0.008 * s, 0.008 * s, 0.008, axis='Z', mat=mats['chrome'], segs=12, collection=col)

    H.export_collection_glb(col, f"{type_name}.glb")


# ============================================================================
# 4) TEACHER DESK (120 x 70 cm, height 76 cm, height-adjustable with crank)
#    (ohne Sichtschutz und ohne Kabelloch)
# ============================================================================
def build_teacher_desk(mats):
    col = H.ensure_collection("furn_teacher_desk")
    # Rounded desktop (top at 0.760 m) — clean continuous surface, no cable grommet hole
    add_rounded_rect_plate("TD_Top", (0, 0.744, 0), 1.20, 0.032, 0.70, 0.025, mats['desk_top'], col, bevel_v=0.004)
    # Under-desk structural beam & slim pencil drawer (no lower modesty panel)
    H.add_beveled_box("TD_Beam", (0, 0.70, 0.0), (1.08, 0.045, 0.06), mats['steel'], bevel=0.003, collection=col)
    H.add_beveled_box("TD_Drawer", (0.28, 0.68, -0.08), (0.42, 0.065, 0.36), mats['steel'], bevel=0.004, collection=col)
    H.add_beveled_box("TD_DrawerPull", (0.28, 0.68, -0.265), (0.14, 0.014, 0.016), mats['chrome'], bevel=0.003, collection=col)

    # Telescoping T-legs left & right
    for si, lx in enumerate((-0.53, 0.53)):
        H.add_beveled_box(f"TD_Foot_{si}", (lx, 0.022, 0), (0.056, 0.030, 0.64), mats['steel'], bevel=0.006, collection=col, smooth=True)
        for gz_i, gz in enumerate((-0.28, 0.28)):
            H.add_cyl(f"TD_Glide_{si}_{gz_i}", (lx, 0.006, gz), 0.022, 0.022, 0.012, axis='Y', mat=mats['rubber'], segs=16, collection=col)
        # Outer & inner telescoping rectangular steel columns
        H.add_beveled_box(f"TD_ColBot_{si}", (lx, 0.24, 0), (0.064, 0.42, 0.064), mats['steel'], bevel=0.005, collection=col)
        H.add_beveled_box(f"TD_ColTop_{si}", (lx, 0.57, 0), (0.052, 0.30, 0.052), mats['chrome'], bevel=0.004, collection=col)

    # Folding hand crank on right-teacher side
    crank_pts = [
        (0.55, 0.695, -0.22),
        (0.61, 0.695, -0.22),
        (0.61, 0.610, -0.22),
        (0.66, 0.610, -0.22),
    ]
    H.add_tube_path("TD_CrankArm", crank_pts, 0.0065, mats['chrome'], fillet_radius=0.014, collection=col)
    H.add_cyl("TD_CrankKnob", (0.665, 0.610, -0.22), 0.012, 0.011, 0.055, axis='X', mat=mats['dark_plastic'], segs=16, collection=col)

    H.export_collection_glb(col, "teacher_desk.glb")


# ============================================================================
# 5) STATION TABLE (140 x 70 cm, height 74 cm)
# ============================================================================
def build_station_table(mats):
    col = H.ensure_collection("furn_station_table")
    add_rounded_rect_plate("ST_Top", (0, 0.726, 0), 1.40, 0.028, 0.70, 0.025, mats['desk_top'], col, bevel_v=0.004)
    # Recessed perimeter steel apron frame
    H.add_beveled_box("ST_ApronF", (0, 0.694, -0.28), (1.26, 0.036, 0.024), mats['steel'], bevel=0.002, collection=col)
    H.add_beveled_box("ST_ApronB", (0, 0.694, 0.28), (1.26, 0.036, 0.024), mats['steel'], bevel=0.002, collection=col)
    H.add_beveled_box("ST_ApronL", (-0.63, 0.694, 0), (0.024, 0.036, 0.56), mats['steel'], bevel=0.002, collection=col)
    H.add_beveled_box("ST_ApronR", (0.63, 0.694, 0), (0.024, 0.036, 0.56), mats['steel'], bevel=0.002, collection=col)
    for i, (lx, lz) in enumerate(((-0.63, -0.28), (0.63, -0.28), (-0.63, 0.28), (0.63, 0.28))):
        H.add_cyl(f"ST_Leg_{i}", (lx, 0.36, lz), 0.022, 0.020, 0.70, axis='Y', mat=mats['steel'], segs=20, collection=col)
        H.add_cyl(f"ST_Cap_{i}", (lx, 0.010, lz), 0.023, 0.022, 0.020, axis='Y', mat=mats['rubber'], segs=16, collection=col)
    H.export_collection_glb(col, "station_table.glb")


# ============================================================================
# 6) ROUND TABLE (Ø 110 cm, height 74 cm)
# ============================================================================
def build_round_table(mats):
    col = H.ensure_collection("furn_round_table")
    H.add_cyl("RT_Top", (0, 0.725, 0), 0.55, 0.55, 0.030, axis='Y', mat=mats['desk_top'], segs=48, bevel=0.005, collection=col)
    H.add_cyl("RT_MountPlate", (0, 0.702, 0), 0.16, 0.16, 0.016, axis='Y', mat=mats['dark_plastic'], segs=24, collection=col)
    H.add_cyl("RT_Column", (0, 0.365, 0), 0.042, 0.038, 0.67, axis='Y', mat=mats['steel'], segs=28, collection=col)
    H.add_cyl("RT_Base", (0, 0.018, 0), 0.33, 0.30, 0.028, axis='Y', mat=mats['steel'], segs=36, bevel=0.006, collection=col)
    H.add_cyl("RT_BaseRing", (0, 0.004, 0), 0.332, 0.332, 0.008, axis='Y', mat=mats['rubber'], segs=36, collection=col)
    H.export_collection_glb(col, "round_table.glb")


# ============================================================================
# 7) STANDING DESK (75 x 55 cm, height 105 cm)
# ============================================================================
def build_standing_desk(mats):
    col = H.ensure_collection("furn_standing_desk")
    add_rounded_rect_plate("STD_Top", (0, 1.035, 0), 0.75, 0.030, 0.55, 0.024, mats['desk_top'], col, bevel_v=0.004)
    H.add_cyl("STD_PostBot", (0, 0.34, 0), 0.038, 0.038, 0.64, axis='Y', mat=mats['steel'], segs=24, collection=col)
    H.add_cyl("STD_PostTop", (0, 0.82, 0), 0.030, 0.030, 0.38, axis='Y', mat=mats['chrome'], segs=24, collection=col)
    # Footrest ring
    ring_pts = [(math.cos(a) * 0.21, 0.26, math.sin(a) * 0.21) for a in [i * math.pi * 2 / 24 for i in range(24)]]
    H.add_tube_path("STD_FootRing", ring_pts, 0.009, mats['chrome'], cyclic=True, collection=col)
    for si in range(3):
        a = si * math.pi * 2 / 3
        H.add_tube_path(f"STD_Spoke_{si}", [(0, 0.26, 0), (math.cos(a) * 0.21, 0.26, math.sin(a) * 0.21)], 0.008, mats['steel'], collection=col)
    add_rounded_rect_plate("STD_Base", (0, 0.015, 0), 0.52, 0.022, 0.46, 0.04, mats['steel'], col, bevel_v=0.004)
    H.export_collection_glb(col, "standing_desk.glb")


# ============================================================================
# 8) LAPTOP (34 x 23 cm, placeable)
# ============================================================================
def build_laptop(mats):
    col = H.ensure_collection("furn_laptop")
    c_mat = make_colorable_mat("laptop", "#64748b", tex_prefix="brushed_metal", roughness=0.30, metallic=0.82, uv_scale=(3.0, 3.0), normal_strength=0.2)
    # Unibody base
    add_rounded_rect_plate("Lap_Base", (0, 0.008, 0), 0.34, 0.013, 0.23, 0.012, c_mat, col, bevel_v=0.0025)
    # Rubber feet
    for i, (fx, fz) in enumerate(((-0.14, -0.09), (0.14, -0.09), (-0.14, 0.09), (0.14, 0.09))):
        H.add_cyl(f"Lap_Foot_{i}", (fx, 0.001, fz), 0.008, 0.008, 0.003, axis='Y', mat=mats['rubber'], segs=10, collection=col)
    # Recessed keyboard deck & trackpad
    H.add_beveled_box("Lap_KeyDeck", (0, 0.0148, -0.024), (0.285, 0.002, 0.105), mats['dark_plastic'], bevel=0.001, collection=col)
    # Rows of crisp keycaps
    for r in range(5):
        kz = -0.066 + r * 0.020
        H.add_beveled_box(f"Lap_KeyRow_{r}", (0, 0.0162, kz), (0.275, 0.0025, 0.015), mats['rubber'], bevel=0.001, collection=col)
    H.add_beveled_box("Lap_Trackpad", (0, 0.0148, 0.068), (0.105, 0.0015, 0.064), mats['edge_band'], bevel=0.001, collection=col)
    # Cylindrical hinge at z = -0.112 (front of desk = away from student)
    H.add_cyl("Lap_Hinge", (0, 0.016, -0.110), 0.007, 0.007, 0.24, axis='X', mat=mats['dark_plastic'], segs=14, collection=col)

    # Open screen lid tilted back by 18 deg around X (in Blender, tilting around +X towards +Y is positive rotation)
    tilt = math.radians(18)  # opens back towards -Z (Three.js) = +Y (Blender)
    lid_h = 0.22
    # Center of lid rotated around hinge (0, 0.016, -0.110) in Three.js
    ly = 0.016 + (lid_h / 2.0) * math.cos(tilt)
    lz = -0.110 - (lid_h / 2.0) * math.sin(tilt)
    H.add_beveled_box("Lap_Lid", (0, ly, lz), (0.34, lid_h, 0.008), c_mat, bevel=0.003, collection=col, rot_euler_b=(-tilt, 0, 0), smooth=True)
    # Dark bezel + glowing display facing +Z (towards student)
    sy = ly - 0.0048 * math.sin(tilt)
    sz = lz + 0.0048 * math.cos(tilt)
    H.add_beveled_box("Lap_Bezel", (0, sy, sz), (0.328, lid_h - 0.012, 0.002), mats['dark_plastic'], bevel=0.001, collection=col, rot_euler_b=(-tilt, 0, 0))
    dy = ly - 0.0060 * math.sin(tilt)
    dz = lz + 0.0060 * math.cos(tilt)
    H.add_beveled_box("Lap_Display", (0, dy, dz), (0.308, lid_h - 0.028, 0.0015), mats['screen_laptop'], bevel=0.0, collection=col, rot_euler_b=(-tilt, 0, 0))

    H.export_collection_glb(col, "laptop.glb")


# ============================================================================
# 9) IPAD / TABLET (24 x 17.5 cm, placeable)
# ============================================================================
def build_ipad(mats):
    col = H.ensure_collection("furn_ipad")
    c_mat = make_colorable_mat("ipad", "#334155", tex_prefix="brushed_metal", roughness=0.28, metallic=0.84, uv_scale=(3.0, 3.0), normal_strength=0.18)
    add_rounded_rect_plate("Ipad_Body", (0, 0.0055, 0), 0.245, 0.009, 0.178, 0.014, c_mat, col, bevel_v=0.002)
    add_rounded_rect_plate("Ipad_Bezel", (0, 0.0102, 0), 0.236, 0.0016, 0.169, 0.011, mats['dark_plastic'], col, bevel_v=0.0005)
    H.add_beveled_box("Ipad_Screen", (0, 0.0112, 0), (0.214, 0.001, 0.148), mats['screen_ipad'], bevel=0.0, collection=col)
    # Magnetic white stylus resting along upper edge
    H.add_cyl("Ipad_Stylus", (0.0, 0.0065, -0.096), 0.0045, 0.0045, 0.165, axis='X', mat=mats['white_plastic'], segs=14, collection=col)
    H.add_cyl("Ipad_StylusTip", (0.088, 0.0065, -0.096), 0.0045, 0.001, 0.014, axis='X', mat=mats['white_plastic'], segs=14, collection=col)
    H.export_collection_glb(col, "ipad.glb")


# ============================================================================
# 10 & 11) PLANTS (Large organic indoor plant & Small tabletop plant)
# ============================================================================
def build_plant_large(mats):
    col = H.ensure_collection("furn_plant_large")
    c_mat = make_colorable_mat("plant_large", "#b45309", roughness=0.68, metallic=0.0)
    # Ceramic saucer + tapered terracotta pot with rolled collar rim
    H.add_cyl("PL_Saucer", (0, 0.014, 0), 0.155, 0.172, 0.028, axis='Y', mat=c_mat, segs=32, bevel=0.004, collection=col)
    H.add_cyl("PL_PotBody", (0, 0.175, 0), 0.135, 0.185, 0.30, axis='Y', mat=c_mat, segs=32, bevel=0.006, collection=col)
    H.add_cyl("PL_PotRim", (0, 0.315, 0), 0.196, 0.198, 0.040, axis='Y', mat=c_mat, segs=32, bevel=0.008, collection=col)
    H.add_cyl("PL_Soil", (0, 0.308, 0), 0.176, 0.176, 0.024, axis='Y', mat=mats['soil'], segs=24, collection=col)

    # 3 organic woody trunks branching gracefully upward
    rng = random.Random(77)
    leaf_mats = [mats['leaf1'], mats['leaf2'], mats['leaf3']]
    trunks = [
        [(0.0, 0.30, 0.0), (0.02, 0.50, -0.01), (0.04, 0.72, 0.02), (0.02, 0.92, 0.04)],
        [(-0.02, 0.30, 0.02), (-0.07, 0.48, 0.05), (-0.11, 0.68, 0.07)],
        [(0.02, 0.30, -0.02), (0.08, 0.46, -0.06), (0.12, 0.64, -0.08)],
    ]
    for ti, pts in enumerate(trunks):
        H.add_tube_path(f"PL_Trunk_{ti}", pts, 0.012 - ti * 0.002, mats['stem'], fillet_radius=0.04, collection=col)
        # Cluster of arched botanical leaves radiating from upper nodes of each trunk
        for ni in range(1, len(pts)):
            px, py, pz = pts[ni]
            count = 5 if ni == len(pts) - 1 else 3
            for li in range(count):
                ang = (li / count) * math.pi * 2.0 + ti * 1.1 + ni * 0.6 + rng.uniform(-0.25, 0.25)
                elev = rng.uniform(0.18, 0.62)
                dx = math.cos(ang) * math.cos(elev)
                dy = math.sin(elev)
                dz = math.sin(ang) * math.cos(elev)
                l_len = rng.uniform(0.20, 0.30)
                l_wid = l_len * rng.uniform(0.42, 0.56)
                l_arch = l_len * rng.uniform(0.20, 0.32)
                roll = rng.uniform(-0.35, 0.35)
                # Petiole stem
                p_end = (px + dx * 0.06, py + dy * 0.06, pz + dz * 0.06)
                H.add_tube_path(f"PL_Petiole_{ti}_{ni}_{li}", [(px, py, pz), p_end], 0.003, mats['stem'], collection=col)
                add_leaf_mesh(
                    f"PL_Leaf_{ti}_{ni}_{li}",
                    p_end,
                    (dx, dy, dz),
                    l_len,
                    l_wid,
                    l_arch,
                    roll,
                    leaf_mats[(ti + ni + li) % 3],
                    col,
                )

    H.export_collection_glb(col, "plant_large.glb")


def build_plant_small(mats):
    col = H.ensure_collection("furn_plant_small")
    c_mat = make_colorable_mat("plant_small", "#d97706", roughness=0.58, metallic=0.0)
    H.add_cyl("PS_PotBody", (0, 0.072, 0), 0.058, 0.078, 0.140, axis='Y', mat=c_mat, segs=28, bevel=0.005, collection=col)
    H.add_cyl("PS_PotRim", (0, 0.138, 0), 0.082, 0.083, 0.018, axis='Y', mat=c_mat, segs=28, bevel=0.004, collection=col)
    H.add_cyl("PS_Soil", (0, 0.132, 0), 0.072, 0.072, 0.014, axis='Y', mat=mats['soil'], segs=20, collection=col)

    # Lush rosette of 16 arching tabletop foliage leaves in 2 tiers
    rng = random.Random(88)
    leaf_mats = [mats['leaf1'], mats['leaf2'], mats['leaf3']]
    for tier, (cnt, elev_base, l_min, l_max) in enumerate(((10, 0.32, 0.12, 0.16), (6, 0.78, 0.09, 0.13))):
        for i in range(cnt):
            ang = (i / cnt) * math.pi * 2.0 + tier * 0.45 + rng.uniform(-0.18, 0.18)
            elev = elev_base + rng.uniform(-0.10, 0.14)
            dx = math.cos(ang) * math.cos(elev)
            dy = math.sin(elev)
            dz = math.sin(ang) * math.cos(elev)
            l_len = rng.uniform(l_min, l_max)
            l_wid = l_len * rng.uniform(0.45, 0.58)
            root = (math.cos(ang) * 0.015, 0.138 + tier * 0.012, math.sin(ang) * 0.015)
            add_leaf_mesh(
                f"PS_Leaf_{tier}_{i}",
                root,
                (dx, dy, dz),
                l_len,
                l_wid,
                l_len * 0.30,
                rng.uniform(-0.25, 0.25),
                leaf_mats[(i + tier) % 3],
                col,
            )

    H.export_collection_glb(col, "plant_small.glb")


# ============================================================================
# 12) BEANBAG (Organic soft fabric reading-corner lounger)
# ============================================================================
def build_beanbag(mats):
    col = H.ensure_collection("furn_beanbag")
    c_mat = make_colorable_mat("beanbag", "#0f766e", tex_prefix="fabric_weave", roughness=0.86, uv_scale=(4.0, 4.0), normal_strength=0.7)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.44)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Blender Z is up! Flatten bottom, create cozy lounger back rise (towards -Y = Three.js +Z), gentle seated dip
        if z < -0.18:
            z = -0.22 + (z + 0.18) * 0.12
        else:
            z *= 0.68
        # Raised backrest mound on +Z (Three.js) = -Y (Blender)
        if y < 0:
            z += (-y / 0.44) ** 1.6 * 0.22 * max(0.0, (z + 0.22) / 0.45)
        # Subtle seated hollow in center-front
        dist_seat = math.hypot(x, y - 0.06)
        if z > 0.02 and dist_seat < 0.28:
            z -= (1.0 - dist_seat / 0.28) ** 2 * 0.07
        # Soft organic fabric wrinkle waves
        ang = math.atan2(y, x)
        wrinkle = 0.014 * math.sin(ang * 7.0 + z * 8.0) + 0.008 * math.cos(ang * 11.0 - z * 5.0)
        r_xy = math.hypot(x, y) + 1e-6
        x += (x / r_xy) * wrinkle * (1.0 - abs(z) * 1.4)
        y += (y / r_xy) * wrinkle * (1.0 - abs(z) * 1.4)
        # Widen slightly at base (gravity sag)
        sag = 1.0 + max(0.0, -z) * 0.45
        v.co = Vector((x * sag, y * sag, z + 0.235))

    H.create_mesh_object("Beanbag_Body", bm, mat=c_mat, collection=col, uv_scale=3.0, smooth=True)
    H.export_collection_glb(col, "beanbag.glb")


# ============================================================================
# 13) STOOL (Upholstered flexible classroom stool)
# ============================================================================
def build_stool(mats):
    col = H.ensure_collection("furn_stool")
    c_mat = make_colorable_mat("stool", "#d97706", tex_prefix="fabric_weave", roughness=0.84, uv_scale=(3.5, 3.5), normal_strength=0.6)
    # Plush rounded cushion top
    H.add_cyl("Stool_Cushion", (0, 0.455, 0), 0.195, 0.190, 0.068, axis='Y', mat=c_mat, segs=32, bevel=0.018, collection=col)
    # Oak wood ring under cushion
    H.add_cyl("Stool_WoodRing", (0, 0.412, 0), 0.182, 0.176, 0.022, axis='Y', mat=mats['oak'], segs=28, bevel=0.004, collection=col)
    # 4 splayed tapered wooden/metal legs + steel footrest ring
    for i in range(4):
        a = (i / 4.0) * math.pi * 2.0 + math.pi / 4.0
        top_p = (math.cos(a) * 0.125, 0.41, math.sin(a) * 0.125)
        bot_p = (math.cos(a) * 0.175, 0.014, math.sin(a) * 0.175)
        H.add_tube_path(f"Stool_Leg_{i}", [top_p, bot_p], 0.015, mats['oak'], collection=col)
        H.add_cyl(f"Stool_Cap_{i}", (bot_p[0], 0.009, bot_p[2]), 0.016, 0.016, 0.018, axis='Y', mat=mats['rubber'], segs=12, collection=col)
    # Circular brushed steel footrest ring at y = 0.16
    ring_pts = [(math.cos(a) * 0.155, 0.16, math.sin(a) * 0.155) for a in [i * math.pi * 2 / 24 for i in range(24)]]
    H.add_tube_path("Stool_FootRing", ring_pts, 0.008, mats['steel'], cyclic=True, collection=col)
    H.export_collection_glb(col, "stool.glb")


# ============================================================================
# 14) RUG (200 x 140 cm woven reading-zone rug)
# ============================================================================
def build_rug(mats):
    col = H.ensure_collection("furn_rug")
    c_mat = make_colorable_mat("rug", "#64748b", tex_prefix="fabric_weave", roughness=0.90, uv_scale=(4.0, 4.0), normal_strength=0.8)
    add_rounded_rect_plate("Rug_Main", (0, 0.008, 0), 2.00, 0.016, 1.40, 0.04, c_mat, col, bevel_v=0.006)
    # Subtle woven border trim slightly raised around perimeter
    border_pts = [
        (-0.96, 0.015, -0.66),
        (0.96, 0.015, -0.66),
        (0.96, 0.015, 0.66),
        (-0.96, 0.015, 0.66),
    ]
    H.add_tube_path("Rug_BorderTrim", border_pts, 0.005, c_mat, cyclic=True, fillet_radius=0.03, collection=col)
    H.export_collection_glb(col, "rug.glb")


# ============================================================================
# 15) MATERIAL ROLLING CART (65 x 42 cm, top at y = 0.86 m)
# ============================================================================
def build_cart(mats):
    col = H.ensure_collection("furn_cart")
    # Tubular side frames with curved ergonomic push handles
    for si, lx in enumerate((-0.315, 0.315)):
        pts = [
            (lx, 0.08, -0.19),
            (lx, 0.86, -0.19),
            (lx, 0.94, -0.22),
            (lx, 0.94, 0.22),
            (lx, 0.86, 0.19),
            (lx, 0.08, 0.19),
        ]
        H.add_tube_path(f"Cart_Frame_{si}", pts, 0.012, mats['steel'], fillet_radius=0.04, collection=col)
    # 3 Shelves (bottom 0.14, mid 0.50, top 0.85 -> surface top at 0.86)
    for idx, sy in enumerate((0.14, 0.50, 0.85)):
        add_rounded_rect_plate(f"Cart_Shelf_{idx}", (0, sy, 0), 0.63, 0.020, 0.40, 0.015, mats['desk_top'], col, bevel_v=0.003)
        # Protective steel lip rail around lower/mid shelves
        if idx < 2:
            lip_pts = [(-0.30, sy + 0.04, -0.18), (0.30, sy + 0.04, -0.18), (0.30, sy + 0.04, 0.18), (-0.30, sy + 0.04, 0.18)]
            H.add_tube_path(f"Cart_Lip_{idx}", lip_pts, 0.005, mats['chrome'], cyclic=True, fillet_radius=0.02, collection=col)

    # 2 colorful material trays on the middle shelf for lived-in realism
    H.add_beveled_box("Cart_Tray1", (-0.14, 0.56, 0), (0.24, 0.10, 0.31), mats['tray_teal'], bevel=0.008, collection=col)
    H.add_beveled_box("Cart_Tray2", (0.14, 0.56, 0), (0.24, 0.10, 0.31), mats['tray_amber'], bevel=0.008, collection=col)

    # 4 realistic swivel caster wheels (bracket + dark rubber tire + chrome hub)
    for ci, (wx, wz) in enumerate(((-0.30, -0.18), (0.30, -0.18), (-0.30, 0.18), (0.30, 0.18))):
        H.add_beveled_box(f"Cart_Fork_{ci}", (wx, 0.062, wz), (0.028, 0.036, 0.034), mats['chrome'], bevel=0.003, collection=col)
        H.add_cyl(f"Cart_Wheel_{ci}", (wx, 0.032, wz), 0.032, 0.032, 0.022, axis='X', mat=mats['rubber'], segs=20, bevel=0.004, collection=col)
        H.add_cyl(f"Cart_Hub_{ci}", (wx, 0.032, wz), 0.012, 0.012, 0.026, axis='X', mat=mats['chrome'], segs=14, collection=col)

    H.export_collection_glb(col, "cart.glb")


# ============================================================================
# 16) ACOUSTIC ROOM DIVIDER (140 x 155 cm)
# ============================================================================
def build_divider(mats):
    col = H.ensure_collection("furn_divider")
    c_mat = make_colorable_mat("divider", "#475569", tex_prefix="fabric_weave", roughness=0.88, uv_scale=(3.5, 3.5), normal_strength=0.75)
    # Main acoustic felt panel with rounded edges
    H.add_beveled_box("Div_Panel", (0, 0.88, 0), (1.38, 1.48, 0.052), c_mat, bevel=0.018, segments=3, uv_scale=3.0, collection=col, smooth=True)
    # Subtle horizontal decorative acoustic seam lines
    for hy in (0.50, 0.88, 1.26):
        H.add_beveled_box(f"Div_Seam_{hy:.2f}", (0, hy, 0), (1.36, 0.006, 0.055), mats['steel'], bevel=0.001, collection=col)
    # Slim brushed aluminum perimeter trim
    H.add_beveled_box("Div_TrimL", (-0.70, 0.88, 0), (0.022, 1.50, 0.058), mats['steel'], bevel=0.004, collection=col)
    H.add_beveled_box("Div_TrimR", (0.70, 0.88, 0), (0.022, 1.50, 0.058), mats['steel'], bevel=0.004, collection=col)
    H.add_beveled_box("Div_TrimT", (0, 1.63, 0), (1.42, 0.022, 0.058), mats['steel'], bevel=0.004, collection=col)
    H.add_beveled_box("Div_TrimB", (0, 0.13, 0), (1.42, 0.022, 0.058), mats['steel'], bevel=0.004, collection=col)

    # 2 T-feet with swivel casters
    for fi, fx in enumerate((-0.52, 0.52)):
        H.add_beveled_box(f"Div_Stem_{fi}", (fx, 0.09, 0), (0.042, 0.09, 0.042), mats['steel'], bevel=0.003, collection=col)
        H.add_beveled_box(f"Div_Foot_{fi}", (fx, 0.052, 0), (0.048, 0.024, 0.44), mats['steel'], bevel=0.005, collection=col)
        for wi, wz in enumerate((-0.19, 0.19)):
            H.add_cyl(f"Div_Wheel_{fi}_{wi}", (fx, 0.022, wz), 0.022, 0.022, 0.018, axis='X', mat=mats['rubber'], segs=16, collection=col)

    H.export_collection_glb(col, "divider.glb")


# ============================================================================
# 17 & 18) PAPER BIN & RESIDUAL WASTE BIN
# ============================================================================
def build_tapered_hollow_bin(name, bot_w, bot_d, top_w, top_d, height, wall_t, mat, collection):
    """Create a realistic tapered open-top hollow bin with rolled top lip."""
    bm = bmesh.new()
    def rect_loop(w, d, z_b):
        hw, hd = w / 2.0, d / 2.0
        # Beveled corners (8 points)
        c = min(w, d) * 0.12
        pts = [
            (-hw + c, -hd), (hw - c, -hd),
            (hw, -hd + c), (hw, hd - c),
            (hw - c, hd), (-hw + c, hd),
            (-hw, hd - c), (-hw, -hd + c),
        ]
        return [bm.verts.new((px, py, z_b)) for (px, py) in pts]

    # Outer bottom, outer top, rolled lip out, inner top, inner bottom
    ob = rect_loop(bot_w, bot_d, 0.0)
    ot = rect_loop(top_w, top_d, height - 0.015)
    ol = rect_loop(top_w + 0.022, top_d + 0.022, height)
    it = rect_loop(top_w - wall_t * 2, top_d - wall_t * 2, height - 0.008)
    ib = rect_loop(bot_w - wall_t * 2, bot_d - wall_t * 2, wall_t)

    n = len(ob)
    bm.faces.new(list(reversed(ob)))
    bm.faces.new(ib)
    rings = [ob, ot, ol, it, ib]
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])

    return H.create_mesh_object(name, bm, mat=mat, collection=collection, uv_scale=2.5, smooth=True)


def build_bin_paper(mats):
    col = H.ensure_collection("furn_bin_paper")
    c_mat = make_colorable_mat("bin_paper", "#2563eb", roughness=0.45)
    build_tapered_hollow_bin("BinP_Body", 0.27, 0.19, 0.32, 0.24, 0.38, 0.010, c_mat, col)
    # Subtle folded paper sheets inside so it reads immediately as paper recycling
    H.add_beveled_box("BinP_Paper1", (-0.04, 0.20, 0.01), (0.16, 0.22, 0.005), mats['paper'], bevel=0.001, collection=col, rot_euler_b=(0.15, 0.12, 0.3))
    H.add_beveled_box("BinP_Paper2", (0.05, 0.18, -0.02), (0.14, 0.19, 0.005), mats['paper'], bevel=0.001, collection=col, rot_euler_b=(-0.18, -0.10, -0.4))
    H.export_collection_glb(col, "bin_paper.glb")


def build_bin_residual(mats):
    col = H.ensure_collection("furn_bin_residual")
    c_mat = make_colorable_mat("bin_residual", "#475569", roughness=0.42)
    build_tapered_hollow_bin("BinR_Body", 0.21, 0.19, 0.24, 0.22, 0.46, 0.010, c_mat, col)
    # Dark swing/pedal lid on top
    add_rounded_rect_plate("BinR_LidFrame", (0, 0.475, 0), 0.255, 0.032, 0.235, 0.025, mats['dark_plastic'], col, bevel_v=0.006)
    add_rounded_rect_plate("BinR_LidFlap", (0, 0.500, 0), 0.21, 0.024, 0.19, 0.020, mats['dark_plastic'], col, bevel_v=0.006)
    # Chrome foot pedal at bottom front (-X or +Z)
    H.add_beveled_box("BinR_Pedal", (0, 0.024, 0.115), (0.075, 0.012, 0.045), mats['chrome'], bevel=0.003, collection=col)
    H.export_collection_glb(col, "bin_residual.glb")


# ============================================================================
# 19) FOLDER SET (Ordner-Set: 4 Leitz-Ordner mit Etikett & Griffloch, schranktauglich)
# ============================================================================
def build_folder_set(mats):
    col = H.ensure_collection("furn_folder_set")
    c_mat = make_colorable_mat("folder_set", "#1e3a8a", roughness=0.62)
    # 4 ring binders standing side-by-side along Z (spines facing -X into the room when in shelf!)
    widths = [0.068, 0.062, 0.072, 0.064]
    total_z = sum(widths) + 0.006 * (len(widths) - 1)
    cur_z = -total_z / 2.0
    for i, bw in enumerate(widths):
        cz = cur_z + bw / 2.0
        h = 0.312
        d = 0.280
        # Binder body
        H.add_beveled_box(f"Folder_Body_{i}", (0.0, h / 2.0, cz), (d, h, bw), c_mat, bevel=0.004, collection=col)
        # Paper sheets slightly visible at top/back edge
        H.add_beveled_box(f"Folder_Pages_{i}", (0.006, h / 2.0, cz), (d - 0.016, h - 0.018, bw - 0.016), mats['paper'], bevel=0.001, collection=col)
        # White spine label on -X side
        H.add_beveled_box(f"Folder_Label_{i}", (-d / 2.0 - 0.0015, 0.215, cz), (0.003, 0.092, bw * 0.68), mats['white_plastic'], bevel=0.001, collection=col)
        # Chrome finger-pull ring on spine
        H.add_cyl(f"Folder_Ring_{i}", (-d / 2.0 - 0.002, 0.078, cz), 0.011, 0.011, 0.004, axis='X', mat=mats['chrome'], segs=16, collection=col)
        H.add_cyl(f"Folder_Hole_{i}", (-d / 2.0 - 0.003, 0.078, cz), 0.007, 0.007, 0.004, axis='X', mat=mats['dark_plastic'], segs=14, collection=col)
        cur_z += bw + 0.006
    H.export_collection_glb(col, "folder_set.glb")


# ============================================================================
# 20) BOOK STACK (Bücherstapel: 4 Schulbücher, schrank- & tischtauglich)
# ============================================================================
def build_book_stack(mats):
    col = H.ensure_collection("furn_book_stack")
    c_mat = make_colorable_mat("book_stack", "#b91c1c", roughness=0.66)
    specs = [
        (0.24, 0.036, 0.31, 0.00, 0.0),
        (0.23, 0.034, 0.295, 0.005, 0.04),
        (0.22, 0.032, 0.285, -0.006, -0.05),
        (0.21, 0.030, 0.275, 0.004, 0.03),
    ]
    cur_y = 0.0
    for i, (bw, bh, bd, ox, rot_z) in enumerate(specs):
        cy = cur_y + bh / 2.0
        # Top cover, bottom cover, and spine (colorable)
        H.add_beveled_box(f"Book_Bot_{i}", (ox, cur_y + 0.003, 0), (bw, 0.005, bd), c_mat, bevel=0.0015, collection=col, rot_euler_b=(0, 0, rot_z))
        H.add_beveled_box(f"Book_Top_{i}", (ox, cur_y + bh - 0.003, 0), (bw, 0.005, bd), c_mat, bevel=0.0015, collection=col, rot_euler_b=(0, 0, rot_z))
        H.add_beveled_box(f"Book_Spine_{i}", (ox - bw / 2.0 + 0.004, cy, 0), (0.008, bh, bd), c_mat, bevel=0.002, collection=col, rot_euler_b=(0, 0, rot_z))
        # Off-white page block inside covers
        H.add_beveled_box(f"Book_Pages_{i}", (ox + 0.004, cy, 0), (bw - 0.012, bh - 0.009, bd - 0.012), mats['paper'], bevel=0.001, collection=col, rot_euler_b=(0, 0, rot_z))
        cur_y += bh + 0.001
    H.export_collection_glb(col, "book_stack.glb")


# ============================================================================
# 21) STORAGE BOX (Aufbewahrungskiste mit Deckel, Griffen & Etikett)
# ============================================================================
def build_storage_box(mats):
    col = H.ensure_collection("furn_storage_box")
    c_mat = make_colorable_mat("storage_box", "#d97706", roughness=0.72)
    # Main sturdy crate body (0.34 x 0.24 x 0.28 m — fits neatly in built-in shelves!)
    H.add_beveled_box("SBox_Body", (0, 0.115, 0), (0.34, 0.23, 0.28), c_mat, bevel=0.008, collection=col)
    # Slightly wider fitted lid on top
    H.add_beveled_box("SBox_Lid", (0, 0.235, 0), (0.354, 0.032, 0.294), c_mat, bevel=0.007, collection=col)
    # Front chrome label frame & white index card (on -X side so it faces room inside shelf!)
    H.add_beveled_box("SBox_LblFrame", (-0.171, 0.135, 0), (0.005, 0.062, 0.105), mats['chrome'], bevel=0.002, collection=col)
    H.add_beveled_box("SBox_LblCard", (-0.173, 0.135, 0), (0.003, 0.048, 0.088), mats['white_plastic'], bevel=0.001, collection=col)
    # Recessed grip slot accent on front & sides
    H.add_beveled_box("SBox_GripF", (-0.171, 0.190, 0), (0.006, 0.022, 0.085), mats['dark_plastic'], bevel=0.004, collection=col)
    H.add_beveled_box("SBox_GripL", (0, 0.190, -0.141), (0.085, 0.022, 0.006), mats['dark_plastic'], bevel=0.004, collection=col)
    H.add_beveled_box("SBox_GripR", (0, 0.190, 0.141), (0.085, 0.022, 0.006), mats['dark_plastic'], bevel=0.004, collection=col)
    H.export_collection_glb(col, "storage_box.glb")


def arrange_showcase():
    """Place each exported collection side-by-side in Blender for quick visual QA, then restore or save."""
    cols = [
        "furn_student_desk", "furn_student_chair", "furn_teacher_desk", "furn_teacher_chair",
        "furn_station_table", "furn_round_table", "furn_standing_desk", "furn_laptop",
        "furn_ipad", "furn_plant_large", "furn_plant_small", "furn_beanbag",
        "furn_stool", "furn_rug", "furn_cart", "furn_divider",
        "furn_bin_paper", "furn_bin_residual",
        "furn_folder_set", "furn_book_stack", "furn_storage_box",
    ]
    for idx, cname in enumerate(cols):
        if cname not in bpy.data.collections:
            continue
        col = bpy.data.collections[cname]
        row = idx // 6
        c_i = idx % 6
        offset = H.t2b((c_i - 2.5) * 1.9, 0, (row - 1) * 1.9)
        for o in col.objects:
            o.location += offset


def main():
    H.clear_scene()
    mats = shared_mats()

    # Build and export each furniture model centered cleanly at world origin (0,0,0)!
    build_student_desk(mats)
    build_chair("student_chair", "#1d4ed8", 1.0, False, mats)
    build_chair("teacher_chair", "#1d4ed8", 1.08, True, mats)
    build_teacher_desk(mats)
    build_station_table(mats)
    build_round_table(mats)
    build_standing_desk(mats)
    build_laptop(mats)
    build_ipad(mats)
    build_plant_large(mats)
    build_plant_small(mats)
    build_beanbag(mats)
    build_stool(mats)
    build_rug(mats)
    build_cart(mats)
    build_divider(mats)
    build_bin_paper(mats)
    build_bin_residual(mats)
    build_folder_set(mats)
    build_book_stack(mats)
    build_storage_box(mats)

    # Arrange for visual showcase inspection & lighting
    arrange_showcase()
    scene = bpy.context.scene
    world = bpy.data.worlds.new("FurnWorld")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.85, 0.88, 0.92, 1.0)
    bg.inputs['Strength'].default_value = 0.9

    sun_d = bpy.data.lights.new("Sun", type='SUN')
    sun_d.energy = 3.0
    sun_o = bpy.data.objects.new("Sun", sun_d)
    sun_o.rotation_euler = Euler((math.radians(48), math.radians(-20), math.radians(35)), 'XYZ')
    bpy.context.scene.collection.objects.link(sun_o)

    bpy.ops.wm.save_as_mainfile(filepath=r"f:\Antigravity\Klassenraum\blender_scripts\classroom_furniture.blend")
    print("ALL_18_FURNITURE_BUILT_AND_EXPORTED_OK")


if __name__ == "__main__":
    main()
