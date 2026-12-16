import os
import math
import numpy as np
import bpy

TEX_DIR = r"f:\Antigravity\Klassenraum\public\assets\textures"
os.makedirs(TEX_DIR, exist_ok=True)


def save_rgba_png(name, rgba_float):
    """Save (H, W, 4) float32 [0..1] array to PNG via Blender image API."""
    h, w, _ = rgba_float.shape
    path = os.path.join(TEX_DIR, f"{name}.png")
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    # Blender images are bottom-to-top
    flat = np.clip(np.flipud(rgba_float), 0.0, 1.0).astype(np.float32).ravel()
    img.pixels.foreach_set(flat)
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return path


def save_gray_png(name, gray_float):
    h, w = gray_float.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., 0] = gray_float
    rgba[..., 1] = gray_float
    rgba[..., 2] = gray_float
    return save_rgba_png(name, rgba)


def height_to_normal(height, strength=2.0):
    """Compute tileable tangent-space normal map from (H, W) heightmap."""
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    rgba = np.ones((height.shape[0], height.shape[1], 4), dtype=np.float32)
    rgba[..., 0] = (nx / length) * 0.5 + 0.5
    rgba[..., 1] = (ny / length) * 0.5 + 0.5
    rgba[..., 2] = (nz / length) * 0.5 + 0.5
    return rgba


def tileable_fbm(w, h, scales=(4, 8, 16, 32), weights=(0.5, 0.25, 0.15, 0.10), seed=42):
    """Fast tileable value noise FBM using periodic bilinear interpolation."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), dtype=np.float32)
    ys = np.linspace(0, 1, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, 1, w, endpoint=False, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    total_w = 0.0
    for sc, wt in zip(scales, weights):
        grid = rng.random((sc, sc), dtype=np.float32)
        gx = xx * sc
        gy = yy * sc
        x0 = np.floor(gx).astype(np.int32) % sc
        y0 = np.floor(gy).astype(np.int32) % sc
        x1 = (x0 + 1) % sc
        y1 = (y0 + 1) % sc
        tx = gx - np.floor(gx)
        ty = gy - np.floor(gy)
        # Smoothstep
        sx = tx * tx * (3.0 - 2.0 * tx)
        sy = ty * ty * (3.0 - 2.0 * ty)
        c00 = grid[y0, x0]
        c10 = grid[y0, x1]
        c01 = grid[y1, x0]
        c11 = grid[y1, x1]
        v = (c00 * (1 - sx) + c10 * sx) * (1 - sy) + (c01 * (1 - sx) + c11 * sx) * sy
        out += v * wt
        total_w += wt
    return out / (total_w + 1e-8)


def gen_floor_terrazzo(size=512):
    """German school speckled linoleum/terrazzo floor with subtle scuff wear."""
    rng = np.random.default_rng(101)
    base_n = tileable_fbm(size, size, (4, 8, 24, 64), (0.35, 0.25, 0.25, 0.15), seed=101)
    col = np.ones((size, size, 4), dtype=np.float32)
    # Warm light grey-beige linoleum base
    col[..., 0] = 0.77 + (base_n - 0.5) * 0.06
    col[..., 1] = 0.76 + (base_n - 0.5) * 0.06
    col[..., 2] = 0.73 + (base_n - 0.5) * 0.06

    # Speckles (terrazzo/linoleum chips)
    speck_colors = [
        (0.55, 0.55, 0.53),
        (0.88, 0.87, 0.84),
        (0.45, 0.47, 0.49),
        (0.68, 0.65, 0.60),
        (0.35, 0.37, 0.40),
    ]
    rough = np.full((size, size), 0.44, dtype=np.float32) + (base_n - 0.5) * 0.12
    height = base_n * 0.15
    for _ in range(4200):
        cx = int(rng.integers(0, size))
        cy = int(rng.integers(0, size))
        rx = int(rng.integers(1, 4))
        ry = int(rng.integers(1, 4))
        sc = speck_colors[int(rng.integers(0, len(speck_colors)))]
        ys_idx = np.arange(cy - ry, cy + ry + 1) % size
        xs_idx = np.arange(cx - rx, cx + rx + 1) % size
        yy, xx = np.meshgrid(ys_idx, xs_idx, indexing='ij')
        col[yy, xx, 0] = col[yy, xx, 0] * 0.35 + sc[0] * 0.65
        col[yy, xx, 1] = col[yy, xx, 1] * 0.35 + sc[1] * 0.65
        col[yy, xx, 2] = col[yy, xx, 2] * 0.35 + sc[2] * 0.65
        rough[yy, xx] = np.clip(rough[yy, xx] + rng.uniform(-0.08, 0.06), 0.25, 0.75)

    # Subtle classroom wear/scuff tracks
    scuff = tileable_fbm(size, size, (6, 18, 48), (0.4, 0.35, 0.25), seed=109)
    rough = np.clip(rough + (scuff - 0.5) * 0.18, 0.28, 0.72)

    save_rgba_png("floor_terrazzo_albedo", col)
    save_gray_png("floor_terrazzo_rough", rough)
    save_rgba_png("floor_terrazzo_normal", height_to_normal(height, 1.2))


def gen_brick_wall(size=512):
    """Warm German school interior red-terracotta brick wall with mortar & patina."""
    rng = np.random.default_rng(202)
    rows = 12
    cols = 6
    row_h = size / rows
    col_w = size / cols
    mortar_px = 4.5

    ys = np.arange(size, dtype=np.float32)
    xs = np.arange(size, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    row_id = np.floor(yy / row_h).astype(np.int32)
    y_in_row = yy - row_id * row_h

    x_shifted = (xx + (row_id % 2) * (col_w * 0.5)) % size
    col_id = np.floor(x_shifted / col_w).astype(np.int32)
    x_in_col = x_shifted - col_id * col_w

    # Irregular brick edge wobble
    wobble = (tileable_fbm(size, size, (16, 32), (0.6, 0.4), seed=205) - 0.5) * 2.2
    in_mortar_y = (y_in_row + wobble < mortar_px) | (y_in_row + wobble > row_h - mortar_px * 0.4)
    in_mortar_x = (x_in_col + wobble < mortar_px) | (x_in_col + wobble > col_w - mortar_px * 0.4)
    mortar_mask = in_mortar_y | in_mortar_x

    # Per-brick color variation
    brick_rand_r = rng.uniform(-0.07, 0.08, (rows + 1, cols + 1))
    brick_rand_g = rng.uniform(-0.04, 0.05, (rows + 1, cols + 1))
    brick_rand_b = rng.uniform(-0.03, 0.04, (rows + 1, cols + 1))
    brick_val = rng.uniform(0.86, 1.12, (rows + 1, cols + 1))

    br = brick_rand_r[row_id % rows, col_id % cols]
    bg = brick_rand_g[row_id % rows, col_id % cols]
    bb = brick_rand_b[row_id % rows, col_id % cols]
    bv = brick_val[row_id % rows, col_id % cols]

    grain = tileable_fbm(size, size, (8, 24, 64, 128), (0.3, 0.3, 0.25, 0.15), seed=210)
    fine = tileable_fbm(size, size, (32, 96), (0.5, 0.5), seed=215)

    col = np.ones((size, size, 4), dtype=np.float32)
    # Warm earthy red-orange school brick
    col[..., 0] = (0.63 + br) * bv + (grain - 0.5) * 0.10
    col[..., 1] = (0.31 + bg) * bv + (grain - 0.5) * 0.07
    col[..., 2] = (0.21 + bb) * bv + (grain - 0.5) * 0.05

    # Warm light grey-sand mortar
    m_r = 0.74 + (fine - 0.5) * 0.08
    m_g = 0.71 + (fine - 0.5) * 0.08
    m_b = 0.66 + (fine - 0.5) * 0.08
    col[mortar_mask, 0] = m_r[mortar_mask]
    col[mortar_mask, 1] = m_g[mortar_mask]
    col[mortar_mask, 2] = m_b[mortar_mask]

    # Heightmap: bricks raised, mortar recessed, surface grain
    height = np.where(mortar_mask, 0.15 + fine * 0.15, 0.78 + grain * 0.22)
    # Smooth brick edges slightly for realistic bevel in normal map
    height = 0.5 * height + 0.125 * (
        np.roll(height, 1, 0) + np.roll(height, -1, 0) +
        np.roll(height, 1, 1) + np.roll(height, -1, 1)
    )
    rough = np.where(mortar_mask, 0.94, np.clip(0.80 + (grain - 0.5) * 0.16, 0.65, 0.95))

    save_rgba_png("brick_wall_albedo", col)
    save_gray_png("brick_wall_rough", rough)
    save_rgba_png("brick_wall_normal", height_to_normal(height, 4.5))


def gen_wood(name, base_rgb, dark_rgb, size=512, seed=303, base_rough=0.48):
    """Realistic tileable warm oak / birch wood grain texture."""
    ys = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, 1, size, endpoint=False, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    n1 = tileable_fbm(size, size, (4, 8, 16), (0.5, 0.3, 0.2), seed=seed)
    n2 = tileable_fbm(size, size, (16, 48, 96), (0.4, 0.35, 0.25), seed=seed + 17)
    # Fine vertical fibers (stretched along Y)
    fibers = tileable_fbm(size, size, (64, 128), (0.5, 0.5), seed=seed + 31)
    # Blur fibers vertically to create wood streaks
    streak = (fibers + np.roll(fibers, 2, 0) + np.roll(fibers, -2, 0) + np.roll(fibers, 4, 0)) * 0.25

    # Growth rings along X with organic wave
    rings = np.sin((xx * 14.0 + n1 * 3.8) * math.pi * 2.0) * 0.5 + 0.5
    rings = rings ** 1.6
    t = np.clip(rings * 0.55 + streak * 0.30 + n2 * 0.15, 0.0, 1.0)

    col = np.ones((size, size, 4), dtype=np.float32)
    for c in range(3):
        col[..., c] = dark_rgb[c] * (1.0 - t) + base_rgb[c] * t

    # Subtle satin varnish roughness variation
    rough = np.clip(base_rough + (1.0 - t) * 0.14 + (n2 - 0.5) * 0.08, 0.25, 0.85)
    height = t * 0.5 + streak * 0.5

    save_rgba_png(f"{name}_albedo", col)
    save_gray_png(f"{name}_rough", rough)
    save_rgba_png(f"{name}_normal", height_to_normal(height, 1.3))


def gen_stone_sill(size=512):
    """Polished grey granite/terrazzo windowsill stone."""
    rng = np.random.default_rng(404)
    n1 = tileable_fbm(size, size, (6, 16, 48, 128), (0.3, 0.3, 0.25, 0.15), seed=404)
    col = np.ones((size, size, 4), dtype=np.float32)
    col[..., 0] = 0.58 + (n1 - 0.5) * 0.14
    col[..., 1] = 0.59 + (n1 - 0.5) * 0.14
    col[..., 2] = 0.60 + (n1 - 0.5) * 0.14

    for _ in range(5000):
        cx = int(rng.integers(0, size))
        cy = int(rng.integers(0, size))
        r = int(rng.integers(1, 3))
        v = rng.choice([0.32, 0.44, 0.72, 0.84])
        ys_i = np.arange(cy - r, cy + r + 1) % size
        xs_i = np.arange(cx - r, cx + r + 1) % size
        yy, xx = np.meshgrid(ys_i, xs_i, indexing='ij')
        col[yy, xx, 0] = v
        col[yy, xx, 1] = v + 0.005
        col[yy, xx, 2] = v + 0.01

    rough = np.clip(0.34 + (n1 - 0.5) * 0.14, 0.20, 0.55)
    save_rgba_png("stone_sill_albedo", col)
    save_gray_png("stone_sill_rough", rough)
    save_rgba_png("stone_sill_normal", height_to_normal(n1, 1.0))


def gen_plaster_wall(size=512):
    """Warm matte school wall plaster with gentle organic texture."""
    n1 = tileable_fbm(size, size, (4, 16, 64, 128), (0.25, 0.25, 0.25, 0.25), seed=505)
    col = np.ones((size, size, 4), dtype=np.float32)
    col[..., 0] = 0.935 + (n1 - 0.5) * 0.025
    col[..., 1] = 0.928 + (n1 - 0.5) * 0.025
    col[..., 2] = 0.912 + (n1 - 0.5) * 0.025
    rough = np.clip(0.86 + (n1 - 0.5) * 0.08, 0.76, 0.96)
    save_rgba_png("plaster_wall_albedo", col)
    save_gray_png("plaster_wall_rough", rough)
    save_rgba_png("plaster_wall_normal", height_to_normal(n1, 0.9))


def gen_acoustic_perf(size=512):
    """Pure white gypsum/plaster perforated acoustic panel matching real classroom round-hole pattern."""
    n1 = tileable_fbm(size, size, (8, 32), (0.5, 0.5), seed=606)
    col = np.ones((size, size, 4), dtype=np.float32)
    # Crisp clean white gypsum board surface
    col[..., 0] = 0.96 + (n1 - 0.5) * 0.015
    col[..., 1] = 0.96 + (n1 - 0.5) * 0.015
    col[..., 2] = 0.955 + (n1 - 0.5) * 0.015

    # Bold, clearly visible regular grid of circular acoustic perforations (like Knauf/Rigips Lochplatte)
    step = 32
    ys = (np.arange(size) % step) - step * 0.5
    xs = (np.arange(size) % step) - step * 0.5
    xx, yy = np.meshgrid(xs, ys)
    dist = np.sqrt(xx * xx + yy * yy)

    hole_r = 7.6
    bevel_r = 9.2
    hole = dist < hole_r
    bevel = (dist >= hole_r) & (dist < bevel_r)

    # Dark acoustic fleece backing visible inside each round hole, with subtle depth shading
    depth_grad = np.clip((yy + hole_r) / (2.0 * hole_r), 0.0, 1.0)
    col[hole, 0] = 0.14 + depth_grad[hole] * 0.10
    col[hole, 1] = 0.14 + depth_grad[hole] * 0.10
    col[hole, 2] = 0.15 + depth_grad[hole] * 0.10
    # Slight recessed bevel shadow on upper inner rim of each hole
    col[bevel, :3] *= (0.86 + 0.10 * np.clip((yy[bevel] + bevel_r) / (2.0 * bevel_r), 0.0, 1.0))[:, None]

    height = np.where(hole, 0.0, np.where(bevel, 0.65, 1.0))
    rough = np.where(hole, 0.96, 0.84)
    save_rgba_png("acoustic_perf_albedo", col)
    save_gray_png("acoustic_perf_rough", rough)
    save_rgba_png("acoustic_perf_normal", height_to_normal(height, 4.0))


def gen_fabric_weave(size=256):
    """Neutral bright woven fabric texture (tinted cleanly by Principled BSDF Base Color)."""
    ys = np.arange(size, dtype=np.float32)
    xs = np.arange(size, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    n1 = tileable_fbm(size, size, (8, 32), (0.5, 0.5), seed=707)

    warp = np.sin(xx * math.pi * 2.0 / 6.0) * 0.5 + 0.5
    weft = np.sin(yy * math.pi * 2.0 / 6.0) * 0.5 + 0.5
    checker = ((np.floor(xx / 3.0) + np.floor(yy / 3.0)) % 2).astype(np.float32)
    weave = warp * checker + weft * (1.0 - checker)

    height = weave * 0.65 + n1 * 0.35
    col = np.ones((size, size, 4), dtype=np.float32)
    # Keep bright neutral around 0.88-1.0 so color tinting stays faithful
    v = 0.88 + height * 0.12
    col[..., 0] = v
    col[..., 1] = v
    col[..., 2] = v
    rough = np.clip(0.84 + (1.0 - weave) * 0.12, 0.72, 0.98)

    save_rgba_png("fabric_weave_albedo", col)
    save_gray_png("fabric_weave_rough", rough)
    save_rgba_png("fabric_weave_normal", height_to_normal(height, 2.2))


def gen_brushed_metal(size=256):
    """Brushed aluminum/steel streaks."""
    n = tileable_fbm(size, size, (32, 64, 128), (0.3, 0.4, 0.3), seed=808)
    # Stretch horizontally for brush lines
    brushed = (n + np.roll(n, 2, 1) + np.roll(n, -2, 1) + np.roll(n, 5, 1) + np.roll(n, -5, 1)) / 5.0
    col = np.ones((size, size, 4), dtype=np.float32)
    v = 0.76 + (brushed - 0.5) * 0.08
    col[..., 0] = v
    col[..., 1] = v + 0.008
    col[..., 2] = v + 0.018
    rough = np.clip(0.32 + (brushed - 0.5) * 0.16, 0.18, 0.50)
    save_rgba_png("brushed_metal_albedo", col)
    save_gray_png("brushed_metal_rough", rough)
    save_rgba_png("brushed_metal_normal", height_to_normal(brushed, 0.8))


def gen_tile_ceramic(size=256):
    """Clean glazed white-grey ceramic tiles for sink backsplash."""
    grid = 64
    ys = np.arange(size) % grid
    xs = np.arange(size) % grid
    xx, yy = np.meshgrid(xs, ys)
    grout = (xx < 2) | (yy < 2)
    n = tileable_fbm(size, size, (8, 24), (0.5, 0.5), seed=909)
    col = np.ones((size, size, 4), dtype=np.float32)
    col[..., 0] = 0.92 + (n - 0.5) * 0.02
    col[..., 1] = 0.93 + (n - 0.5) * 0.02
    col[..., 2] = 0.94 + (n - 0.5) * 0.02
    col[grout, :3] = 0.72
    rough = np.where(grout, 0.88, 0.22)
    height = np.where(grout, 0.2, 0.95)
    save_rgba_png("tile_ceramic_albedo", col)
    save_gray_png("tile_ceramic_rough", rough)
    save_rgba_png("tile_ceramic_normal", height_to_normal(height, 2.2))


def gen_pinboard_felt(size=256):
    """Rich green classroom pinboard felt/cork texture."""
    n = tileable_fbm(size, size, (16, 48, 128), (0.3, 0.4, 0.3), seed=950)
    col = np.ones((size, size, 4), dtype=np.float32)
    col[..., 0] = 0.16 + (n - 0.5) * 0.05
    col[..., 1] = 0.40 + (n - 0.5) * 0.08
    col[..., 2] = 0.23 + (n - 0.5) * 0.05
    rough = np.clip(0.88 + (n - 0.5) * 0.1, 0.78, 0.98)
    save_rgba_png("pinboard_felt_albedo", col)
    save_gray_png("pinboard_felt_rough", rough)
    save_rgba_png("pinboard_felt_normal", height_to_normal(n, 1.8))


def gen_exit_sign():
    """Crisp ISO 7010 green emergency exit sign."""
    w, h = 256, 128
    col = np.ones((h, w, 4), dtype=np.float32)
    # ISO safety green
    col[..., 0] = 0.05
    col[..., 1] = 0.45
    col[..., 2] = 0.24
    # White border
    col[:8, :, :3] = 0.96
    col[-8:, :, :3] = 0.96
    col[:, :8, :3] = 0.96
    col[:, -8:, :3] = 0.96
    # Door rectangle on left
    col[22:106, 26:96, :3] = 0.96
    # Running figure silhouette in green inside door
    # Head
    yy, xx = np.ogrid[:h, :w]
    head = (xx - 66)**2 + (yy - 40)**2 < 9**2
    col[head, 0] = 0.05; col[head, 1] = 0.45; col[head, 2] = 0.24
    # Torso & limbs (clean geometric pictogram)
    col[50:78, 56:70, 0] = 0.05; col[50:78, 56:70, 1] = 0.45; col[50:78, 56:70, 2] = 0.24
    col[56:64, 42:82, 0] = 0.05; col[56:64, 42:82, 1] = 0.45; col[56:64, 42:82, 2] = 0.24
    col[76:98, 46:56, 0] = 0.05; col[76:98, 46:56, 1] = 0.45; col[76:98, 46:56, 2] = 0.24
    col[76:96, 68:80, 0] = 0.05; col[76:96, 68:80, 1] = 0.45; col[76:96, 68:80, 2] = 0.24
    # White right arrow on right half
    col[56:72, 125:205, :3] = 0.96
    for dx in range(36):
        y0 = 64 - (36 - dx)
        y1 = 64 + (36 - dx)
        col[max(16, y0):min(h - 16, y1), 195 + dx:196 + dx, :3] = 0.96

    save_rgba_png("exit_sign_albedo", col)


if __name__ == "__main__":
    gen_floor_terrazzo(512)
    gen_brick_wall(512)
    gen_wood("wood_oak_warm", (0.76, 0.56, 0.34), (0.52, 0.35, 0.19), size=512, seed=303, base_rough=0.45)
    gen_wood("wood_window", (0.80, 0.60, 0.37), (0.58, 0.39, 0.21), size=512, seed=333, base_rough=0.42)
    gen_wood("desk_top_light", (0.91, 0.90, 0.87), (0.84, 0.83, 0.80), size=512, seed=366, base_rough=0.42)
    gen_stone_sill(512)
    gen_plaster_wall(512)
    gen_acoustic_perf(512)
    gen_fabric_weave(256)
    gen_brushed_metal(256)
    gen_tile_ceramic(256)
    gen_pinboard_felt(256)
    gen_exit_sign()
    print("ALL_TEXTURES_GENERATED_OK")
