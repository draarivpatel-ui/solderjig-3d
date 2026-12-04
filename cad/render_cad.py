#!/usr/bin/env python3
"""Blender CAD render builder for SolderGrip 3D.

The output is a CAD render only. It is not physical print evidence.
"""

import math
import os

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CAD_DIR = os.path.join(ROOT, "cad")
PART_DIR = os.path.join(CAD_DIR, "render_parts")
DOCS_DIR = os.path.join(ROOT, "docs")


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def material(name, color, roughness=0.42, metallic=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, alpha)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, alpha)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.surface_render_method = "DITHERED"
    return mat


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def import_part(filename, name, mat):
    before = set(bpy.context.scene.objects)
    bpy.ops.wm.stl_import(filepath=os.path.join(PART_DIR, filename))
    imported = [obj for obj in bpy.context.scene.objects if obj not in before]
    if len(imported) != 1:
        raise RuntimeError("expected one object for " + filename)
    obj = imported[0]
    obj.name = name
    assign(obj, mat)
    return obj


def cube(name, location, dimensions, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel:
        mod = obj.modifiers.new("small edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return obj


def cylinder_between(name, start, end, radius, mat):
    a = Vector(start)
    b = Vector(end)
    direction = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=direction.length, location=(a + b) * 0.5)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    assign(obj, mat)
    return obj


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    look_at(obj, target)
    return obj


def uniform_scale_matrix(obj):
    scale = (obj.scale.x + obj.scale.y + obj.scale.z) / 3.0
    return Matrix.Scale(scale, 4)


def place_lever(obj, angle_deg, pivot_x):
    rot = Matrix.Rotation(math.radians(angle_deg), 4, "Z") @ Matrix.Rotation(math.pi, 4, "Y")
    obj.matrix_world = Matrix.Translation(Vector((pivot_x, 32.0, 31.5))) @ rot @ uniform_scale_matrix(obj)


def configure():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = os.path.join(DOCS_DIR, "render_hero_cad.png")
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 1.1
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.035, 0.055, 0.085, 1.0)
    bg.inputs["Strength"].default_value = 0.45


def main():
    os.makedirs(DOCS_DIR, exist_ok=True)
    clear_scene()
    configure()

    rail_mat = material("anodized blue rail", (0.08, 0.34, 0.72), 0.34, 0.15)
    jaw_mat = material("warm orange jaw", (0.95, 0.36, 0.08), 0.38, 0.05)
    lever_mat = material("amber cam lever", (1.0, 0.62, 0.16), 0.34, 0.08)
    pcb_mat = material("translucent green PCB", (0.02, 0.52, 0.24), 0.42, 0.0, 0.82)
    wire_mat = material("tinned wire", (0.72, 0.76, 0.80), 0.24, 0.72)
    bench_mat = material("bench surface", (0.055, 0.075, 0.10), 0.72, 0.0)
    groove_mat = material("wire copper", (0.95, 0.42, 0.10), 0.30, 0.45)

    rail = import_part("rail_base.stl", "SolderGrip rail base", rail_mat)
    left = import_part("left_jaw.stl", "left sliding jaw carriage", jaw_mat)
    right = import_part("right_jaw.stl", "right sliding jaw carriage", jaw_mat)
    lever_left = import_part("cam_lever.stl", "left cam lever", lever_mat)
    lever_right = import_part("cam_lever.stl", "right cam lever", lever_mat)

    left.location.x += 60.0
    right.location.x += 120.0
    place_lever(lever_left, 90.0, 49.0)
    place_lever(lever_right, -90.0, 131.0)

    cube("60 mm PCB shown for scale", (90.0, 32.0, 34.5), (60.0, 1.6, 39.0), pcb_mat, 0.35)
    cube("dark workbench", (90.0, 32.0, -2.7), (230.0, 118.0, 3.0), bench_mat, 1.8)

    for channel in ((9.0, 0.52), (15.0, 0.41), (21.0, 0.33), (27.0, 0.27), (33.0, 0.22)):
        x, radius = channel
        cylinder_between("wire in tinning channel", (x, -1.5, 8.05), (x, 23.0, 8.05), radius, wire_mat)
        cylinder_between("wire exposed copper end", (x, -3.0, 8.05), (x, -1.5, 8.05), radius * 0.72, groove_mat)

    area_light("large warm key", (15.0, -110.0, 230.0), (90.0, 32.0, 10.0), 105000.0, 150.0, (1.0, 0.82, 0.66))
    area_light("cool fill", (245.0, 40.0, 170.0), (90.0, 32.0, 10.0), 82000.0, 130.0, (0.58, 0.74, 1.0))
    area_light("rear rim", (80.0, 190.0, 185.0), (90.0, 32.0, 12.0), 90000.0, 120.0, (0.75, 0.86, 1.0))

    cam_data = bpy.data.cameras.new("hero camera")
    cam = bpy.data.objects.new("hero camera", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (242.0, -178.0, 176.0)
    cam_data.lens = 58.0
    cam_data.clip_start = 1.0
    cam_data.clip_end = 2000.0
    look_at(cam, (90.0, 32.0, 12.0))
    bpy.context.scene.camera = cam

    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)
    print("wrote " + bpy.context.scene.render.filepath)


if __name__ == "__main__":
    main()
