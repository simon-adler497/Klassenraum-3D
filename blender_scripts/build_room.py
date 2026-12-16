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

# Exact classroom scale from klassenraum_planer_3d.html
ROOM_W = 7.5
ROOM_D = 10.0
ROOM_H = 3.2
HALF_W = ROOM_W / 2.0  # 3.75 m
HALF_D = ROOM_D / 2.0  # 5.00 m

SILL_TOP_Y = 0.92
SILL_DEPTH = 0.48
SILL_THICK = 0.10
SILL_INNER_X = -HALF_W + 0.34  # -3.41 m


def create_room_materials():
    mats = {}
    mats['floor'] = H.make_pbr_material(
        'Room_Floor_Terrazzo',
        base_color=(0.82, 0.81, 0.78, 1.0),
        tex_prefix='floor_terrazzo',
        roughness=0.45,
        metallic=0.02,
        uv_scale=(0.65, 0.65),
        normal_strength=0.45,
    )
    mats['wall_white'] = H.make_pbr_material(
        'Room_Wall_Plaster',
        base_color=(0.94, 0.93, 0.91, 1.0),
        tex_prefix='plaster_wall',
        roughness=0.86,
        uv_scale=(0.5, 0.5),
        normal_strength=0.35,
    )
    mats['trim_white'] = H.make_pbr_material(
        'Room_Trim_White',
        base_color=(0.95, 0.95, 0.94, 1.0),
        roughness=0.42,
        metallic=0.0,
    )
    mats['door_white'] = H.make_pbr_material(
        'Room_Door_White',
        base_color=(0.93, 0.93, 0.91, 1.0),
        roughness=0.38,
        metallic=0.0,
    )
    mats['door_jamb'] = H.make_pbr_material(
        'Room_Door_Jamb',
        base_color=(0.84, 0.85, 0.86, 1.0),
        roughness=0.42,
        metallic=0.15,
    )
    mats['brick'] = H.make_pbr_material(
        'Room_Back_Brick',
        base_color=(0.68, 0.35, 0.24, 1.0),
        tex_prefix='brick_wall',
        roughness=0.82,
        uv_scale=(0.85, 0.85),
        normal_strength=1.15,
    )
    mats['oak'] = H.make_pbr_material(
        'Room_Wood_Oak',
        base_color=(0.72, 0.52, 0.31, 1.0),
        tex_prefix='wood_oak_warm',
        roughness=0.48,
        uv_scale=(0.9, 0.9),
        normal_strength=0.5,
    )
    mats['win_wood'] = H.make_pbr_material(
        'Room_Wood_Window',
        base_color=(0.78, 0.58, 0.35, 1.0),
        tex_prefix='wood_window',
        roughness=0.44,
        uv_scale=(1.2, 1.2),
        normal_strength=0.45,
    )
    mats['stone'] = H.make_pbr_material(
        'Room_Stone_Sill',
        base_color=(0.60, 0.61, 0.62, 1.0),
        tex_prefix='stone_sill',
        roughness=0.35,
        uv_scale=(0.9, 0.9),
        normal_strength=0.4,
    )
    mats['perf'] = H.make_pbr_material(
        'Room_Acoustic_Perf',
        base_color=(0.98, 0.98, 0.98, 1.0),
        tex_prefix='acoustic_perf',
        roughness=0.84,
        uv_scale=(1.4, 1.4),
        normal_strength=1.0,
    )
    mats['metal_brushed'] = H.make_pbr_material(
        'Room_Metal_Brushed',
        base_color=(0.76, 0.78, 0.80, 1.0),
        tex_prefix='brushed_metal',
        roughness=0.28,
        metallic=0.88,
        uv_scale=(2.0, 2.0),
        normal_strength=0.3,
    )
    mats['chrome'] = H.make_pbr_material(
        'Room_Chrome',
        base_color=(0.88, 0.90, 0.92, 1.0),
        roughness=0.14,
        metallic=0.96,
    )
    mats['dark_metal'] = H.make_pbr_material(
        'Room_Dark_Metal',
        base_color=(0.14, 0.16, 0.19, 1.0),
        roughness=0.38,
        metallic=0.65,
    )
    mats['radiator'] = H.make_pbr_material(
        'Room_Radiator_Enamel',
        base_color=(0.91, 0.91, 0.89, 1.0),
        roughness=0.32,
        metallic=0.12,
    )
    mats['glass'] = H.make_pbr_material(
        'Room_Window_Glass',
        base_color=(0.82, 0.92, 0.98, 1.0),
        roughness=0.06,
        metallic=0.05,
        alpha=0.26,
    )
    mats['tile'] = H.make_pbr_material(
        'Room_Sink_Tiles',
        base_color=(0.93, 0.94, 0.95, 1.0),
        tex_prefix='tile_ceramic',
        roughness=0.22,
        uv_scale=(1.5, 1.5),
        normal_strength=0.55,
    )
    mats['porcelain'] = H.make_pbr_material(
        'Room_Porcelain',
        base_color=(0.96, 0.96, 0.95, 1.0),
        roughness=0.14,
        metallic=0.0,
    )
    mats['mirror'] = H.make_pbr_material(
        'Room_Mirror',
        base_color=(0.86, 0.89, 0.91, 1.0),
        roughness=0.04,
        metallic=0.96,
    )
    mats['exit_sign'] = H.make_pbr_material(
        'Room_Exit_Sign',
        base_color=(1.0, 1.0, 1.0, 1.0),
        tex_prefix='exit_sign',
        roughness=0.25,
        emission=(0.10, 0.55, 0.28, 1.0),
        emission_strength=0.55,
    )
    mats['baseboard'] = H.make_pbr_material(
        'Room_Baseboard',
        base_color=(0.48, 0.49, 0.51, 1.0),
        roughness=0.52,
    )
    mats['marker_blue'] = H.make_pbr_material('Marker_Blue', base_color=(0.10, 0.32, 0.78, 1.0), roughness=0.35)
    mats['marker_red'] = H.make_pbr_material('Marker_Red', base_color=(0.76, 0.14, 0.14, 1.0), roughness=0.35)
    mats['marker_green'] = H.make_pbr_material('Marker_Green', base_color=(0.12, 0.52, 0.24, 1.0), roughness=0.35)
    mats['marker_black'] = H.make_pbr_material('Marker_Black', base_color=(0.10, 0.11, 0.13, 1.0), roughness=0.35)
    mats['eraser_sponge'] = H.make_pbr_material('Eraser_Sponge', base_color=(0.18, 0.42, 0.68, 1.0), roughness=0.65)
    mats['led_green'] = H.make_pbr_material('LED_Green', base_color=(0.1, 0.9, 0.3, 1.0), roughness=0.2, emission=(0.1, 0.95, 0.3, 1.0), emission_strength=1.5)
    mats['lens_glass'] = H.make_pbr_material('Beamer_Lens', base_color=(0.06, 0.12, 0.22, 1.0), roughness=0.05, metallic=0.35)
    # Folder colors for realistic shelf clutter
    folder_palette = [
        ('Folder_Navy', (0.14, 0.25, 0.45, 1.0)),
        ('Folder_Terracotta', (0.68, 0.28, 0.20, 1.0)),
        ('Folder_Sage', (0.28, 0.46, 0.34, 1.0)),
        ('Folder_Ochre', (0.76, 0.56, 0.22, 1.0)),
        ('Folder_Cream', (0.86, 0.83, 0.76, 1.0)),
        ('Folder_Slate', (0.34, 0.38, 0.44, 1.0)),
    ]
    mats['folders'] = [H.make_pbr_material(n, base_color=c, roughness=0.68) for n, c in folder_palette]
    mats['cardboard'] = H.make_pbr_material('Box_Cardboard', base_color=(0.68, 0.54, 0.38, 1.0), roughness=0.82)
    return mats


def build_door(col, prefix, center_t, width, height, facing_t, mats, has_exit_sign=False):
    """Build a highly detailed classroom door (jamb, leaf, lever handle, hinges, closer, exit sign).
    facing_t: '+Z' (front wall), '-Z' (back wall), '-X' (right wall entrance).
    """
    cx, cy, cz = center_t
    # Helper to map local door coords (lx=right along door, ly=up, lz=out into room) -> Three.js world
    def loc(lx, ly, lz):
        if facing_t == '+Z':
            return (cx + lx, cy + ly, cz + lz)
        elif facing_t == '-Z':
            return (cx - lx, cy + ly, cz - lz)
        elif facing_t == '-X':
            return (cx - lz, cy + ly, cz + lx)
        return (cx + lx, cy + ly, cz + lz)

    def sz(sx, sy, sz_):
        if facing_t in ('+Z', '-Z'):
            return (sx, sy, sz_)
        return (sz_, sy, sx)

    # Outer frame jambs (left, right, top)
    jamb_t = 0.065
    jamb_d = 0.09
    H.add_beveled_box(f"{prefix}_JambL", loc(-width / 2 - jamb_t / 2, height / 2, 0.015), sz(jamb_t, height + jamb_t, jamb_d), mats['door_jamb'], bevel=0.004, collection=col)
    H.add_beveled_box(f"{prefix}_JambR", loc(width / 2 + jamb_t / 2, height / 2, 0.015), sz(jamb_t, height + jamb_t, jamb_d), mats['door_jamb'], bevel=0.004, collection=col)
    H.add_beveled_box(f"{prefix}_JambT", loc(0, height + jamb_t / 2, 0.015), sz(width + jamb_t * 2, jamb_t, jamb_d), mats['door_jamb'], bevel=0.004, collection=col)

    # Door leaf (slightly recessed with clean bevel)
    H.add_beveled_box(f"{prefix}_Leaf", loc(0, height / 2, 0.022), sz(width - 0.012, height - 0.008, 0.046), mats['door_white'], bevel=0.004, collection=col)
    # Bottom kick plate (brushed stainless steel)
    H.add_beveled_box(f"{prefix}_Kickplate", loc(0, 0.14, 0.047), sz(width - 0.05, 0.24, 0.004), mats['metal_brushed'], bevel=0.001, collection=col)

    # Escutcheon plate & lock cylinder
    hx = -width / 2 + 0.10
    H.add_beveled_box(f"{prefix}_Plate", loc(hx, 1.00, 0.048), sz(0.045, 0.16, 0.008), mats['chrome'], bevel=0.003, collection=col)
    # Lever handle neck + horizontal grip (L-shape tube)
    pts = [
        loc(hx, 1.03, 0.048),
        loc(hx, 1.03, 0.105),
        loc(hx + 0.125, 1.03, 0.105),
    ]
    H.add_tube_path(f"{prefix}_Handle", pts, 0.010, mats['chrome'], fillet_radius=0.018, collection=col)

    # 3 barrel hinges on right side
    for hy in (0.28, 1.05, height - 0.24):
        H.add_cyl(f"{prefix}_Hinge_{hy:.2f}", loc(width / 2 - 0.004, hy, 0.048), 0.009, 0.009, 0.09, axis='Y', mat=mats['metal_brushed'], segs=12, collection=col)

    # Overhead hydraulic door closer box + scissor arm
    H.add_beveled_box(f"{prefix}_CloserBox", loc(0.18, height - 0.07, 0.068), sz(0.24, 0.055, 0.045), mats['metal_brushed'], bevel=0.004, collection=col)
    arm_pts = [
        loc(0.10, height - 0.04, 0.08),
        loc(-0.04, height + 0.02, 0.14),
        loc(0.06, height + 0.03, 0.05),
    ]
    H.add_tube_path(f"{prefix}_CloserArm", arm_pts, 0.006, mats['dark_metal'], fillet_radius=0.01, collection=col)

    # Illuminated Emergency Exit Sign above door
    if has_exit_sign:
        sy = height + 0.22
        H.add_beveled_box(f"{prefix}_ExitHousing", loc(0, sy, 0.028), sz(0.35, 0.185, 0.046), mats['trim_white'], bevel=0.005, collection=col)
        H.add_uv_plane(f"{prefix}_ExitFace", loc(0, sy, 0.053), 0.32, 0.16, normal_axis_t=facing_t, mat=mats['exit_sign'], collection=col)


def build_whiteboard_frame(col, prefix, center_t, width, height, facing_t, mats, with_markers=True):
    """Build a detailed brushed aluminum whiteboard frame + marker tray + markers/eraser.
    Note: The writable drawing surface is placed by Three.js right inside this frame!
    """
    cx, cy, cz = center_t

    def loc(lx, ly, lz):
        if facing_t == '+Z':
            return (cx + lx, cy + ly, cz + lz)
        elif facing_t == '-Z':
            return (cx - lx, cy + ly, cz - lz)
        elif facing_t == '-X':
            return (cx - lz, cy + ly, cz + lx)
        return (cx + lx, cy + ly, cz + lz)

    def sz(sx, sy, sz_):
        if facing_t in ('+Z', '-Z'):
            return (sx, sy, sz_)
        return (sz_, sy, sx)

    ft = 0.028  # frame profile width
    fd = 0.026  # frame depth
    # Back plate slightly recessed behind the Three.js canvas plane (at lz=+0.015)
    H.add_beveled_box(f"{prefix}_Back", loc(0, 0, 0.002), sz(width + 0.01, height + 0.01, 0.014), mats['trim_white'], bevel=0.002, collection=col)
    # 4 aluminum frame rails
    H.add_beveled_box(f"{prefix}_Top", loc(0, height / 2 + ft / 2, 0.009), sz(width + ft * 2, ft, fd), mats['metal_brushed'], bevel=0.003, collection=col)
    H.add_beveled_box(f"{prefix}_Bot", loc(0, -height / 2 - ft / 2, 0.009), sz(width + ft * 2, ft, fd), mats['metal_brushed'], bevel=0.003, collection=col)
    H.add_beveled_box(f"{prefix}_Left", loc(-width / 2 - ft / 2, 0, 0.009), sz(ft, height, fd), mats['metal_brushed'], bevel=0.003, collection=col)
    H.add_beveled_box(f"{prefix}_Right", loc(width / 2 + ft / 2, 0, 0.009), sz(ft, height, fd), mats['metal_brushed'], bevel=0.003, collection=col)

    # Corner caps (dark plastic)
    for sx_s in (-1, 1):
        for sy_s in (-1, 1):
            H.add_beveled_box(
                f"{prefix}_Cap_{sx_s}_{sy_s}",
                loc(sx_s * (width / 2 + ft / 2), sy_s * (height / 2 + ft / 2), 0.011),
                sz(ft + 0.004, ft + 0.004, fd + 0.004),
                mats['dark_metal'],
                bevel=0.003,
                collection=col,
            )

    if with_markers:
        tray_w = min(width * 0.65, 1.0)
        tray_y = -height / 2 - ft - 0.004
        H.add_beveled_box(f"{prefix}_Tray", loc(0, tray_y, 0.045), sz(tray_w, 0.012, 0.075), mats['metal_brushed'], bevel=0.002, collection=col)
        H.add_beveled_box(f"{prefix}_TrayLip", loc(0, tray_y + 0.010, 0.080), sz(tray_w, 0.022, 0.008), mats['metal_brushed'], bevel=0.002, collection=col)

        # Markers lying horizontally in tray
        axis = 'X' if facing_t in ('+Z', '-Z') else 'Z'
        for idx, m_mat in enumerate((mats['marker_black'], mats['marker_blue'], mats['marker_red'])):
            mx = -tray_w * 0.30 + idx * 0.16
            H.add_cyl(f"{prefix}_MarkerBody_{idx}", loc(mx, tray_y + 0.014, 0.046), 0.009, 0.009, 0.12, axis=axis, mat=mats['trim_white'], segs=12, collection=col)
            H.add_cyl(f"{prefix}_MarkerCap_{idx}", loc(mx + 0.055, tray_y + 0.014, 0.046), 0.0095, 0.0085, 0.035, axis=axis, mat=m_mat, segs=12, collection=col)
        # Magnetic sponge eraser
        H.add_beveled_box(f"{prefix}_Eraser", loc(tray_w * 0.32, tray_y + 0.022, 0.046), sz(0.11, 0.032, 0.048), mats['eraser_sponge'], bevel=0.006, collection=col)


def build_floor(mats):
    col = H.ensure_collection("room_floor")
    H.add_beveled_box("Floor_Slab", (0, -0.04, 0), (ROOM_W + 0.20, 0.08, ROOM_D + 0.20), mats['floor'], bevel=0.002, uv_scale=0.65, collection=col)
    H.export_collection_glb(col, "room_floor.glb")
    return col


def build_front_wall(mats):
    col = H.ensure_collection("room_wall_front")
    # Main white wall
    H.add_beveled_box("Front_Wall", (0, ROOM_H / 2, -HALF_D - 0.11), (ROOM_W + 0.40, ROOM_H, 0.22), mats['wall_white'], bevel=0.003, uv_scale=0.5, collection=col)
    # Baseboards split around exit door at x = +2.35 (width 1.0 -> 1.78..2.92)
    H.add_beveled_box("Front_Baseboard_L", (-0.985, 0.045, -HALF_D + 0.008), (5.53, 0.09, 0.016), mats['baseboard'], bevel=0.002, collection=col)
    H.add_beveled_box("Front_Baseboard_R", (3.335, 0.045, -HALF_D + 0.008), (0.83, 0.09, 0.016), mats['baseboard'], bevel=0.002, collection=col)

    # Whiteboard frame (120 x 120 cm) at (-2.35, 1.55, -5.0 + 0.02)
    build_whiteboard_frame(col, "WB_Front", (-2.35, 1.55, -HALF_D + 0.006), 1.20, 1.20, '+Z', mats, with_markers=True)

    # Media / HDMI / Blinds / Beamer key-switch control panel at (-3.18, 1.25, -5.0)
    H.add_beveled_box("MediaPanel_Box", (-3.18, 1.25, -HALF_D + 0.014), (0.17, 0.34, 0.028), mats['trim_white'], bevel=0.005, collection=col)
    H.add_beveled_box("MediaPanel_Insert", (-3.18, 1.25, -HALF_D + 0.028), (0.13, 0.29, 0.006), mats['door_jamb'], bevel=0.002, collection=col)
    for idx, sy in enumerate((1.34, 1.25, 1.16)):
        H.add_cyl(f"MediaPanel_Key_{idx}", (-3.18, sy, -HALF_D + 0.034), 0.018, 0.018, 0.012, axis='Z', mat=mats['chrome'], segs=16, collection=col)
        H.add_beveled_box(f"MediaPanel_Slot_{idx}", (-3.18, sy, -HALF_D + 0.041), (0.004, 0.016, 0.004), mats['dark_metal'], bevel=0.001, collection=col)
    H.add_cyl("MediaPanel_LED", (-3.13, 1.38, -HALF_D + 0.032), 0.004, 0.004, 0.004, axis='Z', mat=mats['led_green'], segs=10, collection=col)

    # Beamer projection screen top casing & bottom weighted bar (projection surface is 2.60 x 1.55 at (-0.15, 1.75))
    H.add_beveled_box("Screen_Casing", (-0.15, 2.58, -HALF_D + 0.045), (2.76, 0.085, 0.09), mats['trim_white'], bevel=0.008, collection=col)
    H.add_beveled_box("Screen_EndL", (-0.15 - 1.39, 2.58, -HALF_D + 0.045), (0.024, 0.09, 0.094), mats['dark_metal'], bevel=0.004, collection=col)
    H.add_beveled_box("Screen_EndR", (-0.15 + 1.39, 2.58, -HALF_D + 0.045), (0.024, 0.09, 0.094), mats['dark_metal'], bevel=0.004, collection=col)
    H.add_beveled_box("Screen_BotBar", (-0.15, 0.96, -HALF_D + 0.018), (2.64, 0.024, 0.022), mats['dark_metal'], bevel=0.004, collection=col)

    # Front Emergency Exit Door at x = +2.35
    build_door(col, "Front_ExitDoor", (2.35, 0.0, -HALF_D + 0.005), 1.0, 2.1, '+Z', mats, has_exit_sign=True)

    H.export_collection_glb(col, "room_wall_front.glb")
    return col


def build_beamer(mats):
    col = H.ensure_collection("room_beamer")
    bx, bz = -0.15, -2.10
    # Ceiling flange + telescopic mount tube
    H.add_cyl("Beamer_CeilingPlate", (bx, ROOM_H - 0.015, bz), 0.085, 0.085, 0.025, axis='Y', mat=mats['metal_brushed'], segs=24, collection=col)
    H.add_cyl("Beamer_PoleUpper", (bx, ROOM_H - 0.18, bz), 0.026, 0.026, 0.34, axis='Y', mat=mats['metal_brushed'], segs=20, collection=col)
    H.add_cyl("Beamer_PoleLower", (bx, ROOM_H - 0.42, bz), 0.020, 0.020, 0.24, axis='Y', mat=mats['chrome'], segs=20, collection=col)
    # Spider bracket
    H.add_beveled_box("Beamer_Bracket", (bx, ROOM_H - 0.515, bz), (0.24, 0.018, 0.20), mats['dark_metal'], bevel=0.003, collection=col)
    # Main sculpted projector chassis
    H.add_beveled_box("Beamer_Chassis", (bx, ROOM_H - 0.585, bz), (0.38, 0.115, 0.31), mats['trim_white'], bevel=0.016, segments=3, collection=col, smooth=True)
    # Top accent panel & vents
    H.add_beveled_box("Beamer_TopAccent", (bx, ROOM_H - 0.525, bz + 0.02), (0.30, 0.008, 0.20), mats['door_jamb'], bevel=0.003, collection=col)
    for vx in (-0.192, 0.192):
        for vz_off in (-0.08, -0.04, 0.0, 0.04, 0.08):
            H.add_beveled_box(f"Beamer_Vent_{vx:.2f}_{vz_off:.2f}", (bx + vx, ROOM_H - 0.585, bz + vz_off), (0.008, 0.065, 0.012), mats['dark_metal'], bevel=0.001, collection=col)
    # Recessed optical lens housing facing -Z (front wall)
    H.add_cyl("Beamer_LensRing", (bx + 0.06, ROOM_H - 0.585, bz - 0.158), 0.046, 0.042, 0.036, axis='Z', mat=mats['dark_metal'], segs=24, collection=col)
    H.add_cyl("Beamer_LensGlass", (bx + 0.06, ROOM_H - 0.585, bz - 0.172), 0.034, 0.034, 0.012, axis='Z', mat=mats['lens_glass'], segs=24, collection=col)
    # Power status LED
    H.add_cyl("Beamer_LED", (bx - 0.10, ROOM_H - 0.522, bz + 0.10), 0.006, 0.006, 0.006, axis='Y', mat=mats['led_green'], segs=10, collection=col)

    H.export_collection_glb(col, "room_beamer.glb")
    return col


def build_back_wall(mats):
    col = H.ensure_collection("room_wall_back")
    # Warm red brick back wall
    H.add_beveled_box("Back_Wall_Brick", (0, ROOM_H / 2, HALF_D + 0.11), (ROOM_W + 0.40, ROOM_H, 0.22), mats['brick'], bevel=0.003, uv_scale=0.85, collection=col)
    # Baseboard split around back exit door at x = +2.35
    H.add_beveled_box("Back_Baseboard_L", (-0.985, 0.045, HALF_D - 0.008), (5.53, 0.09, 0.016), mats['baseboard'], bevel=0.002, collection=col)
    H.add_beveled_box("Back_Baseboard_R", (3.335, 0.045, HALF_D - 0.008), (0.83, 0.09, 0.016), mats['baseboard'], bevel=0.002, collection=col)

    # Large 4.0 x 1.20 m Whiteboard frame at (-0.75, 1.50, HALF_D - 0.006)
    build_whiteboard_frame(col, "WB_Back", (-0.75, 1.50, HALF_D - 0.006), 4.0, 1.20, '-Z', mats, with_markers=True)

    # Back Emergency Exit Door at x = +2.35 facing -Z
    build_door(col, "Back_ExitDoor", (2.35, 0.0, HALF_D - 0.005), 1.0, 2.1, '-Z', mats, has_exit_sign=True)

    H.export_collection_glb(col, "room_wall_back.glb")
    return col


def build_left_wall(mats):
    col = H.ensure_collection("room_wall_left")
    sill_center_y = SILL_TOP_Y - SILL_THICK / 2.0
    sill_bottom_y = SILL_TOP_Y - SILL_THICK

    # Lower parapet wall stops cleanly BELOW the stone windowsill (prevents coplanar Z-fighting!)
    parapet_h = sill_bottom_y - 0.004
    H.add_beveled_box("Left_Parapet", (-HALF_W - 0.12, parapet_h / 2.0, 0), (0.24, parapet_h, ROOM_D), mats['wall_white'], bevel=0.002, uv_scale=0.5, collection=col)
    H.add_beveled_box("Left_Baseboard", (-HALF_W + 0.010, 0.045, 0), (0.016, 0.09, ROOM_D), mats['baseboard'], bevel=0.002, collection=col)
    # Upper lintel
    H.add_beveled_box("Left_Lintel", (-HALF_W - 0.12, ROOM_H - 0.175, 0), (0.24, 0.35, ROOM_D), mats['wall_white'], bevel=0.003, uv_scale=0.5, collection=col)

    # Wide grey polished stone windowsill (top at y = 0.92, cleanly separated from front edge & parapet -> ZERO Z-fighting)
    stone_w = 0.468
    stone_cx = (-HALF_W - 0.14) + stone_w / 2.0
    H.add_beveled_box("Left_SillStone", (stone_cx, sill_center_y, 0), (stone_w, SILL_THICK, ROOM_D - 0.004), mats['stone'], bevel=0.006, segments=2, uv_scale=0.9, collection=col)
    # White front edge trim flush in front of stone without overlapping faces
    H.add_beveled_box("Left_SillFrontEdge", (SILL_INNER_X, sill_center_y, 0), (0.020, SILL_THICK - 0.006, ROOM_D - 0.004), mats['trim_white'], bevel=0.003, collection=col)
    # White apron cleanly below sill & slightly proud of parapet (no coplanar overlap)
    apron_h = 0.106
    apron_y = sill_bottom_y - apron_h / 2.0 - 0.004
    H.add_beveled_box("Left_WhiteApron", (-HALF_W + 0.028, apron_y, 0), (0.048, apron_h, ROOM_D - 0.004), mats['trim_white'], bevel=0.003, collection=col)

    # 4 Pillars (front, 2 intermediate, back)
    pillar_zs = [-HALF_D + 0.18, -1.66, 1.66, HALF_D - 0.18]
    for i, pz in enumerate(pillar_zs):
        H.add_beveled_box(f"Left_Pillar_{i}", (-HALF_W - 0.04, ROOM_H / 2, pz), (0.32, ROOM_H, 0.36), mats['wall_white'], bevel=0.006, uv_scale=0.5, collection=col)

    # 3 Window Groups x 3 Wooden Windows = 9 Windows
    group_centers = [-3.33, 0.0, 3.33]
    group_span = 2.94
    single_w = group_span / 3.0  # 0.98 m
    win_bottom = SILL_TOP_Y
    win_top = ROOM_H - 0.35  # 2.85 m
    win_h = win_top - win_bottom  # 1.93 m

    for gi, gz in enumerate(group_centers):
        for i in range(3):
            wz = gz - group_span / 2.0 + single_w * (i + 0.5)
            wx = -HALF_W - 0.12
            ft = 0.065

            # Architectural glass pane
            H.add_beveled_box(f"Win_Glass_{gi}_{i}", (wx, win_bottom + win_h / 2, wz), (0.014, win_h - 0.10, single_w - 0.09), mats['glass'], bevel=0.0, collection=col)

            # Outer vertical oak mullions
            for side_i, dz in enumerate((-single_w / 2 + 0.032, single_w / 2 - 0.032)):
                H.add_beveled_box(f"Win_VBar_{gi}_{i}_{side_i}", (wx, win_bottom + win_h / 2, wz + dz), (0.095, win_h, ft), mats['win_wood'], bevel=0.005, uv_scale=1.2, collection=col)

            # Horizontal oak rails (bottom lifted 3mm above sill to prevent Z-fighting)
            for hi, hy in enumerate((win_bottom + 0.036, win_bottom + 0.34, win_top - 0.46, win_top - 0.032)):
                H.add_beveled_box(f"Win_HBar_{gi}_{i}_{hi}", (wx, hy, wz), (0.095, ft, single_w), mats['win_wood'], bevel=0.005, uv_scale=1.2, collection=col)

            # Inner casement sash depth accent (gives crisp shadow lines around the main pane)
            main_mid_y = (win_bottom + 0.34 + win_top - 0.46) / 2.0
            main_h = (win_top - 0.46) - (win_bottom + 0.34) - 0.06
            for s_i, dz in enumerate((-single_w / 2 + 0.075, single_w / 2 - 0.075)):
                H.add_beveled_box(f"Win_SashV_{gi}_{i}_{s_i}", (wx + 0.025, main_mid_y, wz + dz), (0.042, main_h, 0.026), mats['win_wood'], bevel=0.003, collection=col)

            # Brushed steel window handle on right stile of each main casement
            h_z = wz + single_w / 2.0 - 0.068
            h_y = win_bottom + 0.92
            H.add_beveled_box(f"Win_HandleBase_{gi}_{i}", (wx + 0.052, h_y, h_z), (0.014, 0.055, 0.024), mats['chrome'], bevel=0.003, collection=col)
            h_pts = [
                (wx + 0.055, h_y, h_z),
                (wx + 0.095, h_y, h_z),
                (wx + 0.095, h_y - 0.11, h_z),
            ]
            H.add_tube_path(f"Win_Handle_{gi}_{i}", h_pts, 0.007, mats['chrome'], fillet_radius=0.012, collection=col)

        # Detailed Multi-fin Steel Radiator under each window group
        rad_len = 2.20
        rad_h = 0.54
        rad_y = 0.38
        rad_x = -HALF_W + 0.085
        # Main radiator core + top perforated grille + end plates
        H.add_beveled_box(f"Rad_Core_{gi}", (rad_x, rad_y, gz), (0.09, rad_h - 0.03, rad_len - 0.04), mats['radiator'], bevel=0.004, collection=col)
        H.add_beveled_box(f"Rad_TopGrille_{gi}", (rad_x, rad_y + rad_h / 2, gz), (0.115, 0.018, rad_len), mats['radiator'], bevel=0.004, collection=col)
        for end_s in (-1, 1):
            H.add_beveled_box(f"Rad_End_{gi}_{end_s}", (rad_x, rad_y, gz + end_s * (rad_len / 2)), (0.115, rad_h, 0.018), mats['radiator'], bevel=0.004, collection=col)
        # 22 vertical fluted ribs on room-facing front panel
        num_ribs = 22
        for r_i in range(num_ribs):
            rz = gz - (rad_len - 0.10) / 2.0 + (r_i / (num_ribs - 1)) * (rad_len - 0.10)
            H.add_beveled_box(f"Rad_Rib_{gi}_{r_i}", (rad_x + 0.048, rad_y, rz), (0.016, rad_h - 0.04, 0.042), mats['radiator'], bevel=0.004, collection=col)
        # Thermostatic valve (TRV) & pipes on front end
        vz = gz - rad_len / 2.0 - 0.055
        H.add_cyl(f"Rad_ValveKnob_{gi}", (rad_x, rad_y + 0.20, vz - 0.03), 0.022, 0.025, 0.07, axis='Z', mat=mats['trim_white'], segs=16, collection=col)
        H.add_cyl(f"Rad_PipeIn_{gi}", (rad_x - 0.02, rad_y - 0.10, vz + 0.02), 0.010, 0.010, 0.62, axis='Y', mat=mats['chrome'], segs=10, collection=col)
        H.add_cyl(f"Rad_PipeOut_{gi}", (rad_x - 0.02, rad_y - 0.22, gz + rad_len / 2 + 0.03), 0.010, 0.010, 0.28, axis='Y', mat=mats['chrome'], segs=10, collection=col)

        # Twin Schuko power outlet strip on apron under sill
        oz = gz - 0.60
        H.add_beveled_box(f"Outlet_Frame_{gi}", (-HALF_W + 0.056, apron_y, oz), (0.018, 0.072, 0.155), mats['trim_white'], bevel=0.004, collection=col)
        for sd in (-0.036, 0.036):
            H.add_cyl(f"Outlet_Cup_{gi}_{sd:.2f}", (-HALF_W + 0.063, apron_y, oz + sd), 0.022, 0.022, 0.008, axis='X', mat=mats['door_jamb'], segs=16, collection=col)

    H.export_collection_glb(col, "room_wall_left.glb")
    return col


def build_right_wall(mats):
    col = H.ensure_collection("room_wall_right")
    recess_d = 0.58
    unit_h = 2.02

    # Outer back wall behind built-in units + front/back end-caps to seal recess cleanly
    H.add_beveled_box("Right_BackWall", (HALF_W + recess_d + 0.08, ROOM_H / 2, 0), (0.16, ROOM_H, ROOM_D + 0.40), mats['wall_white'], bevel=0.002, uv_scale=0.5, collection=col)
    H.add_beveled_box("Right_EndCapFront", (HALF_W + recess_d / 2 + 0.04, ROOM_H / 2, -HALF_D - 0.11), (recess_d + 0.24, ROOM_H, 0.22), mats['wall_white'], bevel=0.002, uv_scale=0.5, collection=col)
    H.add_beveled_box("Right_EndCapBack", (HALF_W + recess_d / 2 + 0.04, ROOM_H / 2, HALF_D + 0.11), (recess_d + 0.24, ROOM_H, 0.22), mats['brick'], bevel=0.002, uv_scale=0.85, collection=col)

    # Continuous seamless white perforated acoustic panel above built-in wall (y = 2.02..3.20, no vertical seam strips)
    upper_h = ROOM_H - unit_h
    H.add_beveled_box("Right_AcousticUpper", (HALF_W + 0.04, unit_h + upper_h / 2.0, 0), (0.08, upper_h, ROOM_D), mats['perf'], bevel=0.003, uv_scale=1.4, collection=col)

    # 5a) SINK NICHE (z = -4.90 to -3.95)
    sink_s, sink_e = -4.90, -3.95
    sink_mid = (sink_s + sink_e) / 2.0
    sink_w = sink_e - sink_s
    # Tiled back & side walls
    H.add_beveled_box("Sink_BackTiles", (HALF_W + recess_d - 0.015, unit_h / 2, sink_mid), (0.03, unit_h, sink_w), mats['tile'], bevel=0.002, uv_scale=1.5, collection=col)
    H.add_beveled_box("Sink_SideTilesL", (HALF_W + recess_d / 2, unit_h / 2, sink_s - 0.02), (recess_d, unit_h, 0.04), mats['tile'], bevel=0.002, uv_scale=1.5, collection=col)
    # Partition wall between sink niche and entrance door
    H.add_beveled_box("Sink_Divider", (HALF_W + recess_d / 2, unit_h / 2, sink_e), (recess_d, unit_h, 0.08), mats['wall_white'], bevel=0.004, collection=col)

    # Sculpted porcelain ceramic washbasin (outer rim + recessed inner bowl + tap deck + siphon)
    bx = HALF_W + recess_d - 0.25
    by = 0.86
    # Outer rim walls forming a true hollow basin
    H.add_beveled_box("Basin_Bottom", (bx, by - 0.055, sink_mid), (0.40, 0.035, 0.52), mats['porcelain'], bevel=0.010, segments=2, collection=col, smooth=True)
    H.add_beveled_box("Basin_TapDeck", (bx + 0.145, by, sink_mid), (0.13, 0.13, 0.56), mats['porcelain'], bevel=0.012, segments=2, collection=col, smooth=True)
    H.add_beveled_box("Basin_FrontRim", (bx - 0.18, by, sink_mid), (0.055, 0.13, 0.56), mats['porcelain'], bevel=0.014, segments=2, collection=col, smooth=True)
    H.add_beveled_box("Basin_SideL", (bx - 0.01, by, sink_mid - 0.25), (0.38, 0.13, 0.055), mats['porcelain'], bevel=0.012, segments=2, collection=col, smooth=True)
    H.add_beveled_box("Basin_SideR", (bx - 0.01, by, sink_mid + 0.25), (0.38, 0.13, 0.055), mats['porcelain'], bevel=0.012, segments=2, collection=col, smooth=True)
    # Chrome drain & siphon trap below basin
    H.add_cyl("Basin_Drain", (bx - 0.01, by - 0.034, sink_mid), 0.024, 0.024, 0.01, axis='Y', mat=mats['chrome'], segs=16, collection=col)
    siphon_pts = [
        (bx - 0.01, by - 0.06, sink_mid),
        (bx - 0.01, by - 0.22, sink_mid),
        (bx + 0.06, by - 0.26, sink_mid),
        (bx + 0.10, by - 0.18, sink_mid),
        (HALF_W + recess_d - 0.02, by - 0.18, sink_mid),
    ]
    H.add_tube_path("Basin_Siphon", siphon_pts, 0.018, mats['chrome'], fillet_radius=0.03, collection=col)

    # Curved chrome gooseneck faucet + mixer lever
    fx = bx + 0.14
    H.add_cyl("Faucet_Base", (fx, by + 0.08, sink_mid), 0.024, 0.020, 0.04, axis='Y', mat=mats['chrome'], segs=18, collection=col)
    faucet_pts = [
        (fx, by + 0.09, sink_mid),
        (fx, by + 0.24, sink_mid),
        (fx - 0.06, by + 0.29, sink_mid),
        (fx - 0.13, by + 0.26, sink_mid),
        (fx - 0.14, by + 0.20, sink_mid),
    ]
    H.add_tube_path("Faucet_Spout", faucet_pts, 0.011, mats['chrome'], fillet_radius=0.035, collection=col)
    H.add_beveled_box("Faucet_Lever", (fx - 0.02, by + 0.13, sink_mid + 0.045), (0.06, 0.012, 0.014), mats['chrome'], bevel=0.003, collection=col)

    # Wall-mounted mirror + chrome mounting clips + soap & paper towel dispensers
    mx = HALF_W + recess_d - 0.042
    H.add_beveled_box("Sink_MirrorFrame", (mx, 1.46, sink_mid), (0.016, 0.60, 0.48), mats['chrome'], bevel=0.003, collection=col)
    H.add_beveled_box("Sink_MirrorGlass", (mx - 0.009, 1.46, sink_mid), (0.006, 0.57, 0.45), mats['mirror'], bevel=0.001, collection=col)
    H.add_beveled_box("Sink_PaperDispenser", (HALF_W + recess_d - 0.09, 1.38, sink_e - 0.10), (0.12, 0.28, 0.22), mats['trim_white'], bevel=0.010, collection=col)
    H.add_beveled_box("Sink_SoapDispenser", (HALF_W + recess_d - 0.075, 1.15, sink_s + 0.13), (0.085, 0.17, 0.09), mats['trim_white'], bevel=0.008, collection=col)

    # 5b) ENTRANCE DOOR (z = -3.95 to -2.90, centered at -3.42, facing -X)
    build_door(col, "Entrance_Door", (HALF_W + 0.045, 0.0, -3.42), 0.98, 2.02, '-X', mats, has_exit_sign=False)

    # 5c) LIGHT SWITCH STRIP (z = -2.90 to -2.45)
    sw_s, sw_e = -2.90, -2.45
    sw_mid = (sw_s + sw_e) / 2.0
    H.add_beveled_box("Switch_Wall", (HALF_W + recess_d / 2, unit_h / 2, sw_mid), (recess_d, unit_h, sw_e - sw_s), mats['wall_white'], bevel=0.003, uv_scale=0.5, collection=col)
    H.add_beveled_box("Switch_Baseboard", (HALF_W - 0.008, 0.045, sw_mid), (0.016, 0.09, sw_e - sw_s), mats['baseboard'], bevel=0.002, collection=col)
    for idx, sy in enumerate((1.12, 1.24)):
        H.add_beveled_box(f"LightSwitch_Frame_{idx}", (HALF_W - 0.006, sy, sw_mid), (0.012, 0.082, 0.082), mats['trim_white'], bevel=0.003, collection=col)
        H.add_beveled_box(f"LightSwitch_Rocker_{idx}", (HALF_W - 0.014, sy, sw_mid), (0.010, 0.056, 0.056), mats['trim_white'], bevel=0.002, collection=col)

    # 5d) BUILT-IN WOODEN SHELVES (z = -2.45 to +2.40, 4.85 m, 6 compartments)
    shelf_s, shelf_e = sw_e, 2.40
    shelf_len = shelf_e - shelf_s
    shelf_mid = (shelf_s + shelf_e) / 2.0
    comp_w = shelf_len / 6.0

    # Oak back panel & bottom kick plinth
    H.add_beveled_box("Shelf_Back", (HALF_W + recess_d - 0.035, unit_h / 2, shelf_mid), (0.03, unit_h, shelf_len), mats['oak'], bevel=0.002, uv_scale=0.9, collection=col)
    H.add_beveled_box("Shelf_Plinth", (HALF_W + 0.04, 0.035, shelf_mid), (0.04, 0.07, shelf_len), mats['baseboard'], bevel=0.002, collection=col)

    shelf_ys = [0.07, 0.44, 0.80, 1.20, 1.60, 1.995]
    for si, sy in enumerate(shelf_ys):
        H.add_beveled_box(f"Shelf_Board_{si}", (HALF_W + recess_d / 2 + 0.01, sy, shelf_mid), (recess_d - 0.05, 0.028, shelf_len), mats['oak'], bevel=0.003, uv_scale=0.9, collection=col)

    for di in range(7):
        dz = shelf_s + comp_w * di
        H.add_beveled_box(f"Shelf_Div_{di}", (HALF_W + recess_d / 2 + 0.01, unit_h / 2, dz), (recess_d - 0.05, unit_h, 0.028), mats['oak'], bevel=0.003, uv_scale=0.9, collection=col)

    # Cozy, authentic classroom shelf items (binders, books, storage boxes) neatly inside lower/mid bays
    rng = random.Random(42)
    for bay in range(6):
        bay_z0 = shelf_s + comp_w * bay + 0.04
        bay_z1 = shelf_s + comp_w * (bay + 1) - 0.04
        bay_mid = (bay_z0 + bay_z1) / 2.0
        # Bottom tier (y = 0.085): storage boxes
        if bay in (0, 2, 4, 5):
            H.add_beveled_box(f"Shelf_BoxA_{bay}", (HALF_W + 0.28, 0.085 + 0.13, bay_mid - 0.17), (0.34, 0.25, 0.28), mats['cardboard'], bevel=0.006, collection=col)
            H.add_beveled_box(f"Shelf_BoxB_{bay}", (HALF_W + 0.28, 0.085 + 0.13, bay_mid + 0.17), (0.34, 0.25, 0.28), mats['folders'][bay % len(mats['folders'])], bevel=0.006, collection=col)
        # Second tier (y = 0.455): rows of Leitz-style ring binders
        if bay in (0, 1, 3, 5):
            cur_z = bay_z0 + 0.04
            for b_i in range(7):
                bw = rng.uniform(0.055, 0.075)
                if cur_z + bw > bay_z1:
                    break
                fmat = mats['folders'][(bay * 3 + b_i) % len(mats['folders'])]
                H.add_beveled_box(f"Binder_{bay}_{b_i}", (HALF_W + 0.26, 0.455 + 0.16, cur_z + bw / 2), (0.28, 0.31, bw - 0.005), fmat, bevel=0.004, collection=col)
                # White spine label
                H.add_beveled_box(f"BinderLbl_{bay}_{b_i}", (HALF_W + 0.118, 0.455 + 0.21, cur_z + bw / 2), (0.004, 0.09, bw * 0.65), mats['trim_white'], bevel=0.001, collection=col)
                cur_z += bw + 0.004
        # Upper tiers behind sliding boards (y = 0.815 & 1.215): neat book stacks
        if bay in (1, 2, 4):
            for st_i in range(4):
                fmat = mats['folders'][(bay + st_i * 2) % len(mats['folders'])]
                H.add_beveled_box(f"BookStack_{bay}_{st_i}", (HALF_W + 0.27, 0.815 + 0.018 + st_i * 0.036, bay_mid - 0.12), (0.24, 0.032, 0.30), fmat, bevel=0.003, collection=col)

    # Aluminum sliding rails (top y=1.97, bottom y=0.77) with realistic C-channel profile
    for rname, ry in (("TopRail", 1.97), ("BotRail", 0.77)):
        H.add_beveled_box(f"Shelf_{rname}_Back", (HALF_W + 0.012, ry, shelf_mid), (0.038, 0.042, shelf_len), mats['metal_brushed'], bevel=0.003, collection=col)
        H.add_beveled_box(f"Shelf_{rname}_Lip", (HALF_W - 0.008, ry + (0.015 if rname == "TopRail" else -0.015), shelf_mid), (0.018, 0.012, shelf_len), mats['chrome'], bevel=0.002, collection=col)

    # 5e) 4 BUILT-IN WOODEN CABINETS (z = +2.40 to +5.00, 65 cm wide each, 2.02 m tall)
    cab_s, cab_e = shelf_e, HALF_D
    cab_w = (cab_e - cab_s) / 4.0  # 0.65 m
    H.add_beveled_box("Cab_Plinth", (HALF_W + 0.04, 0.035, (cab_s + cab_e) / 2), (0.04, 0.07, cab_e - cab_s), mats['baseboard'], bevel=0.002, collection=col)
    for i in range(4):
        cz = cab_s + cab_w * (i + 0.5)
        # Carcass body
        H.add_beveled_box(f"Cab_Body_{i}", (HALF_W + recess_d / 2 + 0.025, 0.07 + (unit_h - 0.07) / 2, cz), (recess_d - 0.05, unit_h - 0.07, cab_w - 0.008), mats['oak'], bevel=0.003, uv_scale=0.9, collection=col)
        # Distinct beveled door front with crisp 6mm shadow reveal between cabinets
        H.add_beveled_box(f"Cab_Door_{i}", (HALF_W + 0.012, 0.07 + (unit_h - 0.07) / 2, cz), (0.024, unit_h - 0.08, cab_w - 0.014), mats['oak'], bevel=0.004, uv_scale=0.9, collection=col)
        # Brushed stainless steel bow handle (U-shaped tube!)
        hz = cz - cab_w * 0.36
        h_pts = [
            (HALF_W, 0.98, hz),
            (HALF_W - 0.036, 0.98, hz),
            (HALF_W - 0.036, 1.14, hz),
            (HALF_W, 1.14, hz),
        ]
        H.add_tube_path(f"Cab_Handle_{i}", h_pts, 0.007, mats['chrome'], fillet_radius=0.012, collection=col)

    H.export_collection_glb(col, "room_wall_right.glb")
    return col


def build_sliding_board_frame(mats):
    """Reusable detailed sliding board frame (104 x 120 cm) centered at origin facing +Z (Three.js),
    so Three.js can place 4 copies along the rails, slide them, flip them, or remove them!
    """
    col = H.ensure_collection("sliding_board_frame")
    build_whiteboard_frame(col, "SlideBoard", (0, 0, 0), 1.04, 1.20, '+Z', mats, with_markers=False)
    # Top & bottom steel sliding rollers/gliders
    for sx in (-0.38, 0.38):
        H.add_beveled_box(f"SlideRollerTop_{sx:.2f}", (sx, 0.615, -0.012), (0.06, 0.026, 0.032), mats['dark_metal'], bevel=0.003, collection=col)
        H.add_beveled_box(f"SlideRollerBot_{sx:.2f}", (sx, -0.615, -0.012), (0.06, 0.026, 0.032), mats['dark_metal'], bevel=0.003, collection=col)
    H.export_collection_glb(col, "sliding_board_frame.glb")
    # Hide sliding_board_frame in preview scene since it sits at origin (0,0,0)
    col.hide_viewport = True
    col.hide_render = True
    return col


def setup_preview_lighting():
    scene = bpy.context.scene
    # Warm sunlit world
    world = bpy.data.worlds.new("ClassroomWorld")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs['Color'].default_value = (0.78, 0.85, 0.95, 1.0)
    bg.inputs['Strength'].default_value = 0.7

    light_col = H.ensure_collection("_PreviewLights")
    # Warm sun shining through the 9 left windows (+X direction)
    sun_data = bpy.data.lights.new("WarmSun", type='SUN')
    sun_data.energy = 3.8
    sun_data.color = (1.0, 0.93, 0.82)
    sun_obj = bpy.data.objects.new("WarmSun", sun_data)
    sun_obj.rotation_euler = Euler((math.radians(52), math.radians(-18), math.radians(-68)), 'XYZ')
    light_col.objects.link(sun_obj)

    # Soft ceiling fill light
    area_data = bpy.data.lights.new("CeilingFill", type='AREA')
    area_data.energy = 160.0
    area_data.size = 5.0
    area_data.color = (1.0, 0.97, 0.92)
    area_obj = bpy.data.objects.new("CeilingFill", area_data)
    area_obj.location = H.t2b(0, 3.0, 0)
    light_col.objects.link(area_obj)


def main():
    H.clear_scene()
    mats = create_room_materials()
    build_floor(mats)
    build_front_wall(mats)
    build_beamer(mats)
    build_back_wall(mats)
    build_left_wall(mats)
    build_right_wall(mats)
    build_sliding_board_frame(mats)
    setup_preview_lighting()
    bpy.ops.wm.save_as_mainfile(filepath=r"f:\Antigravity\Klassenraum\blender_scripts\classroom_room.blend")
    print("ROOM_BUILD_COMPLETE")


if __name__ == "__main__":
    main()
