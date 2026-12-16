import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

TEX_DIR = r"f:\Antigravity\Klassenraum\public\assets\textures"
MODEL_DIR = r"f:\Antigravity\Klassenraum\public\assets\models"
os.makedirs(MODEL_DIR, exist_ok=True)


def t2b(tx, ty, tz):
    """Convert Three.js (X right, Y up, Z towards viewer) -> Blender (X right, Y forward, Z up)."""
    return Vector((float(tx), float(-tz), float(ty)))


def size_t2b(sx, sy, sz):
    """Convert Three.js box extents (sx, sy, sz) -> Blender box extents (bx, by, bz)."""
    return (float(sx), float(sz), float(sy))


def clear_scene():
    """Safely clear all objects, collections, and unused data blocks without resetting addons."""
    scene = bpy.context.scene
    # Remove all objects
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    # Remove all child collections
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    # Clean unused datablocks
    for block_list in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.images):
        for b in list(block_list):
            if b.users == 0:
                block_list.remove(b)
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        col = bpy.data.collections[name]
    else:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def _load_image(filename, non_color=False):
    path = os.path.join(TEX_DIR, filename)
    if not os.path.exists(path):
        return None
    for img in bpy.data.images:
        if os.path.normpath(img.filepath) == os.path.normpath(path):
            if non_color:
                try:
                    img.colorspace_settings.name = 'Non-Color'
                except Exception:
                    pass
            return img
    img = bpy.data.images.load(path)
    if non_color:
        try:
            img.colorspace_settings.name = 'Non-Color'
        except Exception:
            pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def make_pbr_material(
    name,
    base_color=(0.8, 0.8, 0.8, 1.0),
    tex_prefix=None,
    roughness=0.5,
    metallic=0.0,
    uv_scale=(1.0, 1.0),
    normal_strength=0.65,
    alpha=1.0,
    emission=None,
    emission_strength=0.0,
    tint_albedo=False,
    reuse=True,
):
    """Create a glTF-compatible Principled BSDF material using image textures where provided."""
    if reuse and name in bpy.data.materials:
        return bpy.data.materials[name]

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = base_color
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Alpha' in bsdf.inputs:
        bsdf.inputs['Alpha'].default_value = alpha
    if alpha < 0.999 and hasattr(mat, 'blend_method'):
        try:
            mat.blend_method = 'BLEND'
        except Exception:
            pass

    if emission is not None and 'Emission Color' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = emission
        bsdf.inputs['Emission Strength'].default_value = emission_strength

    # Optional UV mapping node
    mapping = None
    if tex_prefix is not None:
        tex_coord = nodes.new('ShaderNodeTexCoord')
        mapping = nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = (uv_scale[0], uv_scale[1], 1.0)
        links.new(tex_coord.outputs['UV'], mapping.inputs['Vector'])

        alb_img = _load_image(f"{tex_prefix}_albedo.png", non_color=False)
        if alb_img:
            tex_alb = nodes.new('ShaderNodeTexImage')
            tex_alb.image = alb_img
            links.new(mapping.outputs['Vector'], tex_alb.inputs['Vector'])
            if tint_albedo:
                # For colorable fabrics/plastics in glTF, keep Base Color factor directly in Principled BSDF
                # Mix Multiply in Blender translates to baseColorTexture * baseColorFactor in glTF!
                mix = nodes.new('ShaderNodeMix')
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs['Factor'].default_value = 1.0
                mix.inputs['B'].default_value = base_color
                links.new(tex_alb.outputs['Color'], mix.inputs['A'])
                links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])
            else:
                links.new(tex_alb.outputs['Color'], bsdf.inputs['Base Color'])

        rough_img = _load_image(f"{tex_prefix}_rough.png", non_color=True)
        if rough_img:
            tex_r = nodes.new('ShaderNodeTexImage')
            tex_r.image = rough_img
            links.new(mapping.outputs['Vector'], tex_r.inputs['Vector'])
            links.new(tex_r.outputs['Color'], bsdf.inputs['Roughness'])

        norm_img = _load_image(f"{tex_prefix}_normal.png", non_color=True)
        if norm_img:
            tex_n = nodes.new('ShaderNodeTexImage')
            tex_n.image = norm_img
            links.new(mapping.outputs['Vector'], tex_n.inputs['Vector'])
            nmap = nodes.new('ShaderNodeNormalMap')
            nmap.inputs['Strength'].default_value = normal_strength
            links.new(tex_n.outputs['Color'], nmap.inputs['Color'])
            links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])

    return mat


def box_uv_project(obj, scale=1.0):
    """Apply clean real-world box UV projection (1 UV unit = 1/scale meters) via bmesh."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay and ax >= az:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(mesh)
    bm.free()


def set_smooth_with_bevel_normals(obj):
    mesh = obj.data
    for poly in mesh.polygons:
        poly.use_smooth = True


def create_mesh_object(name, bm, mat=None, collection=None, uv_scale=1.0, smooth=False):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    if collection is not None:
        collection.objects.link(obj)
    else:
        bpy.context.scene.collection.objects.link(obj)
    box_uv_project(obj, scale=uv_scale)
    if smooth:
        set_smooth_with_bevel_normals(obj)
    return obj


def add_beveled_box(name, center_t, size_t, mat, bevel=0.004, segments=2, uv_scale=1.0, collection=None, rot_euler_b=None, smooth=False):
    """Create a beveled box centered at Three.js coords center_t with Three.js sizes size_t."""
    bm = bmesh.new()
    bsize = size_t2b(*size_t)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((bsize[0], bsize[1], bsize[2], 1.0)))
    if bevel > 0.0:
        max_b = min(bsize) * 0.42
        b = min(bevel, max_b)
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=b,
            segments=segments,
            affect='EDGES',
            clamp_overlap=True,
        )
    obj = create_mesh_object(name, bm, mat=mat, collection=collection, uv_scale=uv_scale, smooth=smooth)
    obj.location = t2b(*center_t)
    if rot_euler_b is not None:
        obj.rotation_euler = Euler(rot_euler_b, 'XYZ')
    return obj


def add_cyl(name, center_t, r1, r2, length, axis='Y', mat=None, segs=24, bevel=0.0, uv_scale=1.0, collection=None, smooth=True):
    """Create cylinder/cone centered at Three.js center_t along Three.js axis ('X', 'Y', or 'Z')."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=length,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if len(e.link_faces) == 2 and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.3]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=min(bevel, r1 * 0.3, length * 0.2), segments=2, affect='EDGES', clamp_overlap=True)

    # Default Blender cone axis is Blender Z (= Three.js Y)
    if axis == 'X':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
    elif axis == 'Z':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X'))

    obj = create_mesh_object(name, bm, mat=mat, collection=collection, uv_scale=uv_scale, smooth=smooth)
    obj.location = t2b(*center_t)
    return obj


def add_tube_path(name, points_t, radius, mat, resolution=12, bevel_res=6, cyclic=False, collection=None, fillet_radius=0.0):
    """Create a smooth rounded steel tube along a list of Three.js (tx, ty, tz) points."""
    pts = [t2b(*p) for p in points_t]
    # Optional corner rounding via subdivision of corner points
    if fillet_radius > 0.0 and len(pts) >= 3:
        new_pts = []
        n = len(pts)
        for i in range(n):
            if (i == 0 or i == n - 1) and not cyclic:
                new_pts.append(pts[i])
                continue
            p_prev = pts[(i - 1) % n]
            p_curr = pts[i]
            p_next = pts[(i + 1) % n]
            v1 = p_prev - p_curr
            v2 = p_next - p_curr
            l1, l2 = v1.length, v2.length
            if l1 < 1e-5 or l2 < 1e-5:
                new_pts.append(p_curr)
                continue
            d = min(fillet_radius, l1 * 0.4, l2 * 0.4)
            pa = p_curr + v1.normalized() * d
            pb = p_curr + v2.normalized() * d
            # Quadratic bezier fillet samples
            for s in range(5):
                t = s / 4.0
                pt = (1 - t) ** 2 * pa + 2 * (1 - t) * t * p_curr + t ** 2 * pb
                new_pts.append(pt)
        pts = new_pts

    curve_data = bpy.data.curves.new(name=name + "_curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = bevel_res
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spline.points[i].co = (p.x, p.y, p.z, 1.0)
    spline.use_cyclic_u = cyclic

    curve_obj = bpy.data.objects.new(name, curve_data)
    if collection is not None:
        collection.objects.link(curve_obj)
    else:
        bpy.context.scene.collection.objects.link(curve_obj)

    # Convert curve to mesh so glTF exports clean geometry with UVs
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = curve_obj.evaluated_get(depsgraph)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.name = name + "_mesh"
    mesh_obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        mesh_obj.data.materials.append(mat)
    if collection is not None:
        collection.objects.link(mesh_obj)
    else:
        bpy.context.scene.collection.objects.link(mesh_obj)

    bpy.data.objects.remove(curve_obj, do_unlink=True)
    bpy.data.curves.remove(curve_data, do_unlink=True)
    box_uv_project(mesh_obj, scale=2.0)
    set_smooth_with_bevel_normals(mesh_obj)
    return mesh_obj


def add_uv_plane(name, center_t, width, height, normal_axis_t='+Z', mat=None, collection=None):
    """Create a 1x1 UV-mapped plane (e.g., for exit signs or screens)."""
    bm = bmesh.new()
    hw, hh = width / 2.0, height / 2.0
    if normal_axis_t == '+Z':
        # Facing Three.js +Z (= Blender -Y)
        verts = [
            bm.verts.new((-hw, 0, -hh)),
            bm.verts.new((hw, 0, -hh)),
            bm.verts.new((hw, 0, hh)),
            bm.verts.new((-hw, 0, hh)),
        ]
    elif normal_axis_t == '-Z':
        # Facing Three.js -Z (= Blender +Y)
        verts = [
            bm.verts.new((hw, 0, -hh)),
            bm.verts.new((-hw, 0, -hh)),
            bm.verts.new((-hw, 0, hh)),
            bm.verts.new((hw, 0, hh)),
        ]
    elif normal_axis_t == '-X':
        # Facing Three.js -X (= Blender -X)
        verts = [
            bm.verts.new((0, -hw, -hh)),
            bm.verts.new((0, hw, -hh)),
            bm.verts.new((0, hw, hh)),
            bm.verts.new((0, -hw, hh)),
        ]
    else:
        verts = [
            bm.verts.new((-hw, -hh, 0)),
            bm.verts.new((hw, -hh, 0)),
            bm.verts.new((hw, hh, 0)),
            bm.verts.new((-hw, hh, 0)),
        ]
    face = bm.faces.new(verts)
    uv_layer = bm.loops.layers.uv.verify()
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    if collection is not None:
        collection.objects.link(obj)
    else:
        bpy.context.scene.collection.objects.link(obj)
    obj.location = t2b(*center_t)
    return obj


def export_collection_glb(col, filename):
    """Export all mesh objects in collection `col` as a self-contained .glb file."""
    out_path = os.path.join(MODEL_DIR, filename)
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in col.all_objects if o.type == 'MESH']
    if not objs:
        print(f"WARNING: collection {col.name} has no meshes!")
        return out_path
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

    bpy.ops.export_scene.gltf(
        filepath=out_path,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='WEBP',
        export_image_quality=82,
    )
    size_kb = os.path.getsize(out_path) / 1024.0
    print(f"Exported {filename} ({len(objs)} meshes, {size_kb:.1f} KB)")
    return out_path
