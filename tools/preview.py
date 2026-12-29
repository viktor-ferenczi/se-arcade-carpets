"""Render two mixed-size floors from the shipped meshes and dye maps in Blender."""

import sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import mesh, MOD

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 6
scene.cycles.use_denoising = True
scene.render.resolution_x = 1440
scene.render.resolution_y = 960
scene.view_settings.view_transform = "Standard"
scene.world = bpy.data.worlds.new("Studio")
scene.world.color = (0.24, 0.28, 0.35)


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.82
    if name == "Armor":
        shader.inputs["Base Color"].default_value = (0.105, 0.161, 0.24, 1)
        shader.inputs["Metallic"].default_value = 0.55
    else:
        path = MOD / "Textures/ArcadeCarpets" / (name + "_cm.dds")
        source = bpy.data.images.load(str(path))
        pixels = np.empty(len(source.pixels), "float32")
        source.pixels.foreach_get(pixels)
        # Blender reads DDS bottom-up. The mesh UVs use the stored row order.
        pixels = pixels.reshape(512, 512, 4)[::-1].reshape(-1, 4) ** 2.2
        pixels[:, 3] = 1
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.new(name, 512, 512, float_buffer=True)
        tex.image.pixels.foreach_set(pixels.ravel())
        for socket in ("Base Color", "Emission Color"):
            m.node_tree.links.new(tex.outputs["Color"], shader.inputs[socket])
        shader.inputs["Emission Strength"].default_value = 0.36
        shader.inputs["Specular IOR Level"].default_value = 0.04
    return m


mats = {name: material(name) for name in ("Armor", "Laser", "Bowling")}


def place(print_name, kind, size, x, y, z, rotation=0):
    name = f"ArcadeCarpets{print_name}{kind}{size}Large"
    triangles = kind in ("Stairs", "Slope", "RoundPanel", "SidePanel", "SlopedPanel")
    xyz, uv, materials = mesh(MOD / "Models/ArcadeCarpets" / (name + ".mwm"), triangles)
    data = bpy.data.meshes.new(name)
    points = xyz.reshape(-1, 3)[:, [0, 2, 1]] * [0.4, -0.4, 0.4]
    width = xyz.shape[1]
    faces = np.arange(len(points)).reshape(-1, width)
    if triangles:
        faces = faces[:, ::-1]
    data.from_pydata(points.tolist(), [], faces.tolist())
    layer = data.uv_layers.new()
    for loop in data.loops:
        layer.data[loop.index].uv = uv.reshape(-1, 2)[loop.vertex_index]
    data.materials.append(mats[print_name])
    data.materials.append(mats["Armor"])
    for p in data.polygons:
        p.material_index = int(materials[p.index] == "ArcadeCarpetsArmor")
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = (x, y, z)
    obj.rotation_euler.z = rotation * np.pi / 2


detail = "--details" in sys.argv
if detail:
    for side, name in enumerate(("Bowling", "Laser")):
        start = side * 3.4 - 2.7
        for i in range(3):
            place(
                name,
                "Stairs" if side == 0 else "Slope",
                f"1x{i+1}",
                start + i,
                1 - i * 0.5,
                0.5,
            )
    for i, (kind, profile) in enumerate(
        [
            ("RoundPanel", "Curve"),
            ("RoundPanel", "Corner"),
            ("RoundPanel", "Inside"),
            ("SlopedPanel", "Diagonal"),
            ("SidePanel", "SlopedSide"),
            ("SidePanel", "Quarter"),
        ]
    ):
        place(
            "Bowling" if i < 3 else "Laser",
            kind,
            profile,
            (i - 2.5) * 1.17,
            -3.05,
            0.5,
            2 if i in (0, 1, 3) else 3 if i == 4 else 0,
        )
else:
    for name, x in [("Bowling", -1.62), ("Laser", 1.62)]:
        place(name, "Block", "3x3", x, 0.65, 0.5)
        for i in (-1, 0, 1):
            place(name, "HalfBlock", "1x1", x + i, -1.35, 0.5, i + 1)
            place(name, "Panel", "1x1", x + i, -2.35, 0.5, 1 - i)

bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.005))
floor = material("Armor")
floor.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
    0.015,
    0.022,
    0.038,
    1,
)
bpy.context.object.data.materials.append(floor)
bpy.ops.object.light_add(type="AREA", location=(-3, -3, 8))
light = bpy.context.object
light.data.energy = 900
light.data.shape = "DISK"
light.data.size = 6
bpy.ops.object.camera_add(location=(-3.8, -10, 8.5) if detail else (1.4, -10, 8))
camera = bpy.context.object
camera.rotation_euler = (
    (Vector((0, -0.7 if detail else -0.33, 0.48)) - camera.location)
    .to_track_quat("-Z", "Y")
    .to_euler()
)
camera.data.type = "ORTHO"
camera.data.ortho_scale = 10.0 if detail else 8.15
scene.camera = camera
scene.render.filepath = str(
    MOD.parent / ("docs/shapes.png" if detail else "docs/floors.png")
)
bpy.ops.render.render(write_still=True)
