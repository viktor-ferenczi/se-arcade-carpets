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
        pixels = (
            np.fromfile(
                MOD / "Textures/ArcadeCarpets" / (name + "_cm.dds"),
                dtype=np.uint8,
                count=512 * 512 * 4,
                offset=128,
            )
            .astype("float32")
            .reshape(-1, 4)
        )
        pixels = (pixels / 255) ** 2.2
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
    xyz, uv, materials = mesh(MOD / "Models/ArcadeCarpets" / (name + ".mwm"))
    data = bpy.data.meshes.new(name)
    points = xyz.reshape(-1, 3)[:, [0, 2, 1]] * [0.4, -0.4, 0.4]
    data.from_pydata(
        points.tolist(), [], [list(range(j, j + 4)) for j in range(0, 24, 4)]
    )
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


for name, x in [("Bowling", -1.62), ("Laser", 1.62)]:
    place(name, "Block", "2x3", x - 0.5, 0.65, 0.5)
    place(name, "Block", "1x3", x + 1, 0.65, 0.5, 2)
    place(name, "HalfBlock", "1x3", x, -1.35, 0.5, 1)
    place(name, "Panel", "1x3", x, -2.35, 0.5, 1)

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
bpy.ops.object.camera_add(location=(1.4, -10, 8))
camera = bpy.context.object
camera.rotation_euler = (
    (Vector((0, -0.33, 0.48)) - camera.location).to_track_quat("-Z", "Y").to_euler()
)
camera.data.type = "ORTHO"
camera.data.ortho_scale = 8.15
scene.camera = camera
scene.render.filepath = str(MOD.parent / "docs/floors.png")
bpy.ops.render.render(write_still=True)
