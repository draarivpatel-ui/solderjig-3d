#!/usr/bin/env python3
"""SolderGrip 3D parametric STL generator.

Units are millimeters. The generator uses manifold3d for boolean geometry,
validates every exported indexed mesh, computes nominal assembly interference,
and writes binary STL files plus an OPC 3MF zero-support build plate.
"""

import json
import math
import struct
import zipfile
from collections import Counter
from pathlib import Path

try:
    import numpy as np
    from manifold3d import CrossSection, FillRule, Manifold, OpType
except ImportError as exc:
    raise SystemExit("SolderGrip generation requires the numpy and manifold3d Python packages") from exc

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CAD_DIR = PROJECT_ROOT / "cad"
RENDER_PARTS_DIR = CAD_DIR / "render_parts"

ANGLE_COUNT = 96

# Base rail in use coordinates. X is along the rail, Y is across it, Z is up.
RAIL_LENGTH = 180.0
RAIL_DEPTH = 64.0
RAIL_THICKNESS = 7.5
RAIL_CENTER_Y = 32.0
BED_SIZE = 220.0

# Longitudinal sliding dovetail groove. The groove is wider at its floor and
# has 45-degree-class printable side transitions.
GROOVE_BOTTOM_Z = 1.8
GROOVE_SHOULDER_Z = 5.2
GROOVE_TOP_Z = RAIL_THICKNESS
GROOVE_MOUTH_HALF_WIDTH = 4.0
GROOVE_FLOOR_HALF_WIDTH = 6.0
GROOVE_END_EXTENSION = 0.25

# Real FDM sliding clearance. The matching foot is uniformly narrower than
# the groove by 0.275 mm per side and starts 0.25 mm above the groove floor.
DOVETAIL_CLEARANCE_PER_SIDE = 0.275
DOVETAIL_VERTICAL_CLEARANCE = 0.25
FOOT_BOTTOM_Z = GROOVE_BOTTOM_Z + DOVETAIL_VERTICAL_CLEARANCE
FOOT_FLOOR_HALF_WIDTH = GROOVE_FLOOR_HALF_WIDTH - DOVETAIL_CLEARANCE_PER_SIDE
FOOT_NECK_HALF_WIDTH = GROOVE_MOUTH_HALF_WIDTH - DOVETAIL_CLEARANCE_PER_SIDE
FOOT_SHOULDER_Z = 4.95
FOOT_NECK_Z = 7.2
SPINE_TOP_Z = 14.0

# Carriage dimensions. The canonical carriage is the right-hand carriage: its
# inner PCB face is x=0 and the carriage body extends in +x, away from the PCB.
CARRIAGE_LENGTH = 32.0
JAW_HEAD_X_DEPTH = 15.0
JAW_HEAD_Y0 = 26.0
JAW_HEAD_Y1 = 38.0
JAW_HEAD_BOTTOM_Z = 13.8
JAW_HEAD_TOP_Z = 28.0
JAW_HEAD_CHAMFER_ANGLE_DEG = 43.5
PIVOT_X = 12.0
PIVOT_Y = RAIL_CENTER_Y
PIVOT_POST_RADIUS = 2.8
PIVOT_POST_TOP_Z = 33.5

# PCB edge-grip channel. It is a vertical, open-topped compliant channel for
# a vertical PCB edge. Dimensions are in the horizontal X/Y cross-section.
PCB_NOMINAL_THICKNESS = 1.6
PCB_CHANNEL_WIDTH = 4.3
PCB_CHANNEL_DEPTH = 6.0
PCB_PAD_GAP_RELAXED = 1.5
PCB_PAD_PRELOAD_TOTAL = round(PCB_NOMINAL_THICKNESS - PCB_PAD_GAP_RELAXED, 6)
FLEX_RELIEF_WIDTH = 1.2
FLEX_BEAM_THICKNESS = 1.2
FLEX_RELIEF_DEPTH = 7.2
GRIP_BOTTOM_Z = 15.0

# Horizontal depth-stop lever. It drops over the integral vertical pivot post.
# The plate is one convex printed outline with a 10 mm pivot boss, avoiding the
# thin boolean slivers produced by the former overlapping eccentric circles.
LEVER_THICKNESS = 3.2
LEVER_USE_TRANSLATION_Z = 31.5
LEVER_BOTTOM_Z_USE = LEVER_USE_TRANSLATION_Z - LEVER_THICKNESS
LEVER_HOLE_RADIUS = 3.0
LEVER_HOLE_DIAMETER = LEVER_HOLE_RADIUS * 2.0
LEVER_POST_RADIAL_CLEARANCE = LEVER_HOLE_RADIUS - PIVOT_POST_RADIUS
LEVER_PIVOT_BOSS_RADIUS = 10.0
HANDLE_END_X = 42.0
HANDLE_HALF_WIDTH = 4.0

# Blocky depth-stop tooth. It is short in use, at least 1.2 mm in every
# horizontal dimension, and its inner stop plane is exactly 3 mm inside the
# PCB channel at the engaged quarter-turn pose.
TOOTH_HALF_WIDTH = 0.7
TOOTH_INNER_RADIUS = 6.0
TOOTH_OUTER_RADIUS = 9.0
TOOTH_PRINT_TOP_Z = 7.0
TOOTH_USE_TIP_Z = LEVER_USE_TRANSLATION_Z - TOOTH_PRINT_TOP_Z

# Nominal assembly pose. The shown board width is 60 mm centered on the rail.
NOMINAL_PCB_WIDTH = 60.0
PCB_EDGE_INSERTION_DEPTH = 3.0
MIN_PCB_WIDTH = 20.0
MAX_PCB_WIDTH = 100.0
NOMINAL_CENTER_X = RAIL_LENGTH / 2.0

def jaw_spacing_for_pcb_width(width):
    return float(width) - 2.0 * PCB_EDGE_INSERTION_DEPTH


def inner_faces_for_pcb_width(width):
    spacing = jaw_spacing_for_pcb_width(width)
    return NOMINAL_CENTER_X - spacing / 2.0, NOMINAL_CENTER_X + spacing / 2.0


NOMINAL_JAW_SPACING = jaw_spacing_for_pcb_width(NOMINAL_PCB_WIDTH)
LEFT_INNER_FACE_X, RIGHT_INNER_FACE_X = inner_faces_for_pcb_width(NOMINAL_PCB_WIDTH)

# Wire tinning channels. Width and depth are design geometry, not measured
# print results. Diameters are common solid-conductor AWG reference values.
WIRE_CHANNELS = [
    {"awg": 18, "wire_diameter": 1.024, "x": 9.0, "half_width": 0.72, "depth": 0.86},
    {"awg": 20, "wire_diameter": 0.812, "x": 15.0, "half_width": 0.62, "depth": 0.74},
    {"awg": 22, "wire_diameter": 0.644, "x": 21.0, "half_width": 0.6, "depth": 0.64},
    {"awg": 24, "wire_diameter": 0.511, "x": 27.0, "half_width": 0.6, "depth": 0.6},
    {"awg": 26, "wire_diameter": 0.405, "x": 33.0, "half_width": 0.6, "depth": 0.6},
]
WIRE_CHANNEL_Y0 = -0.2
WIRE_CHANNEL_Y1 = 18.5

RAIL_FILE = "soldergrip_rail_base.stl"
JAW_PAIR_FILE = "soldergrip_jaw_pair.stl"
LEVER_FILE = "soldergrip_cam_lever.stl"
PLATE_FILE = "soldergrip_zero_support_plate.3mf"


def close_loop(points):
    out = [tuple(float(v) for v in point) for point in points]
    if out[0] != out[-1]:
        out.append(out[0])
    return out


def signed_area(points):
    loop = close_loop(points)
    total = 0.0
    for index in range(len(loop) - 1):
        x0, y0 = loop[index]
        x1, y1 = loop[index + 1]
        total += x0 * y1 - x1 * y0
    return total / 2.0


def positive_loop(points):
    loop = close_loop(points)
    if signed_area(loop) < 0.0:
        loop = list(reversed(loop))
        loop = close_loop(loop)
    return loop


def cross_section(points, label):
    section = CrossSection([positive_loop(points)], FillRule.Positive)
    if section.is_empty() or section.area() <= 0.0:
        raise RuntimeError(label + " cross-section is empty")
    return section


def check_solid(solid, label):
    if solid.is_empty():
        raise RuntimeError(label + " is empty")
    if str(solid.status()) != "Error.NoError":
        raise RuntimeError(label + " failed with " + str(solid.status()))
    if solid.volume() <= 0.0:
        raise RuntimeError(label + " has non-positive volume")
    return solid


def add_all(parts, label):
    solids = [part for part in parts if part is not None and not part.is_empty()]
    if not solids:
        raise RuntimeError(label + " has no input solids")
    return check_solid(Manifold.batch_boolean(solids, OpType.Add), label)


def subtract_all(base, cutters, label):
    solids = [base] + [part for part in cutters if part is not None and not part.is_empty()]
    return check_solid(Manifold.batch_boolean(solids, OpType.Subtract), label)


def box_at(size, lower):
    return Manifold.cube(tuple(float(v) for v in size), False).translate(tuple(float(v) for v in lower))


def extrude_xy(points, z0, z1, label):
    section = cross_section(points, label)
    solid = Manifold.extrude(section, z1 - z0).translate((0.0, 0.0, z0))
    return check_solid(solid, label)


def extrude_yz(points, x0, x1, label):
    section = cross_section(points, label)
    matrix = np.array(
        (
            (0.0, 0.0, 1.0, x0),
            (1.0, 0.0, 0.0, 0.0),
            (0.0, 1.0, 0.0, 0.0),
        ),
        dtype=float,
    )
    solid = Manifold.extrude(section, x1 - x0).transform(matrix)
    return check_solid(solid, label)


def extrude_xz(points, y0, y1, label):
    section = cross_section(points, label)
    matrix = np.array(
        (
            (1.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, 1.0, y0),
            (0.0, 1.0, 0.0, 0.0),
        ),
        dtype=float,
    )
    solid = Manifold.extrude(section, y1 - y0).transform(matrix)
    return check_solid(solid, label)


def cylinder_z(radius_bottom, radius_top, z0, z1, segments, x=0.0, y=0.0):
    return Manifold.cylinder(z1 - z0, radius_bottom, radius_top, segments, False).translate((x, y, z0))


def rail_outline():
    return [
        (0.0, 6.0),
        (5.0, 0.0),
        (36.0, 0.0),
        (44.0, 6.0),
        (136.0, 6.0),
        (144.0, 0.0),
        (175.0, 0.0),
        (180.0, 6.0),
        (180.0, 58.0),
        (175.0, 64.0),
        (144.0, 64.0),
        (136.0, 58.0),
        (44.0, 58.0),
        (36.0, 64.0),
        (5.0, 64.0),
        (0.0, 58.0),
    ]


def groove_profile_yz():
    yc = RAIL_CENTER_Y
    return [
        (yc - GROOVE_MOUTH_HALF_WIDTH, GROOVE_TOP_Z + GROOVE_END_EXTENSION),
        (yc - GROOVE_FLOOR_HALF_WIDTH, GROOVE_SHOULDER_Z),
        (yc - GROOVE_FLOOR_HALF_WIDTH, GROOVE_BOTTOM_Z - GROOVE_END_EXTENSION),
        (yc + GROOVE_FLOOR_HALF_WIDTH, GROOVE_BOTTOM_Z - GROOVE_END_EXTENSION),
        (yc + GROOVE_FLOOR_HALF_WIDTH, GROOVE_SHOULDER_Z),
        (yc + GROOVE_MOUTH_HALF_WIDTH, GROOVE_TOP_Z + GROOVE_END_EXTENSION),
    ]


def dovetail_groove_cutter():
    return extrude_yz(
        groove_profile_yz(),
        -GROOVE_END_EXTENSION,
        RAIL_LENGTH + GROOVE_END_EXTENSION,
        "longitudinal dovetail groove cutter",
    )


def wire_channel_cutter(channel):
    z_open = RAIL_THICKNESS + 0.25
    cx = channel["x"]
    hw = channel["half_width"]
    depth = channel["depth"]
    profile = [
        (cx - hw, z_open),
        (cx, RAIL_THICKNESS - depth),
        (cx + hw, z_open),
    ]
    return extrude_xz(profile, WIRE_CHANNEL_Y0, WIRE_CHANNEL_Y1, "AWG " + str(channel["awg"]) + " V groove cutter")


def build_rail():
    base = extrude_xy(rail_outline(), 0.0, RAIL_THICKNESS, "weighted-profile base rail")
    cutters = [dovetail_groove_cutter()]
    cutters.extend(wire_channel_cutter(channel) for channel in WIRE_CHANNELS)
    # Gauge order is documented rather than engraved: the old 0.42 mm digit strokes were sub-nozzle features.
    return subtract_all(base, cutters, "SolderGrip rail base")


def foot_profile_yz():
    yc = RAIL_CENTER_Y
    floor_half = FOOT_FLOOR_HALF_WIDTH
    neck_half = FOOT_NECK_HALF_WIDTH
    spine_half = neck_half
    return [
        (yc - floor_half, FOOT_BOTTOM_Z),
        (yc + floor_half, FOOT_BOTTOM_Z),
        (yc + floor_half, FOOT_SHOULDER_Z),
        (yc + neck_half, FOOT_NECK_Z),
        (yc + spine_half, SPINE_TOP_Z),
        (yc - spine_half, SPINE_TOP_Z),
        (yc - neck_half, FOOT_NECK_Z),
        (yc - floor_half, FOOT_SHOULDER_Z),
    ]


def pcb_grip_channel_points():
    yc = RAIL_CENTER_Y
    narrow_half = PCB_CHANNEL_WIDTH / 2.0
    lead_half = narrow_half + 0.8
    return [
        (-0.15, yc - lead_half),
        (1.2, yc - narrow_half),
        (PCB_CHANNEL_DEPTH, yc - narrow_half),
        (PCB_CHANNEL_DEPTH + 0.15, yc - narrow_half),
        (PCB_CHANNEL_DEPTH + 0.15, yc + narrow_half),
        (1.2, yc + narrow_half),
        (-0.15, yc + lead_half),
    ]



def relief_slot_boxes():
    lower_y1 = RAIL_CENTER_Y - PCB_CHANNEL_WIDTH / 2.0 - FLEX_BEAM_THICKNESS
    lower_y0 = lower_y1 - FLEX_RELIEF_WIDTH
    upper_y0 = RAIL_CENTER_Y + PCB_CHANNEL_WIDTH / 2.0 + FLEX_BEAM_THICKNESS
    upper_y1 = upper_y0 + FLEX_RELIEF_WIDTH
    return [
        box_at(
            (FLEX_RELIEF_DEPTH + 0.2, lower_y1 - lower_y0, JAW_HEAD_TOP_Z - GRIP_BOTTOM_Z + 0.4),
            (-0.1, lower_y0, GRIP_BOTTOM_Z - 0.1),
        ),
        box_at(
            (FLEX_RELIEF_DEPTH + 0.2, upper_y1 - upper_y0, JAW_HEAD_TOP_Z - GRIP_BOTTOM_Z + 0.4),
            (-0.1, upper_y0, GRIP_BOTTOM_Z - 0.1),
        ),
    ]


def finger_pad_solids():
    lower_inner = RAIL_CENTER_Y - PCB_CHANNEL_WIDTH / 2.0
    upper_inner = RAIL_CENTER_Y + PCB_CHANNEL_WIDTH / 2.0
    pad_protrusion = (PCB_CHANNEL_WIDTH - PCB_PAD_GAP_RELAXED) / 2.0
    pad_overlap = 0.5
    z0 = GRIP_BOTTOM_Z
    z1 = TOOTH_USE_TIP_Z - 0.7
    return [
        box_at(
            (4.4, pad_protrusion + pad_overlap, z1 - z0),
            (0.55, lower_inner - pad_overlap, z0),
        ),
        box_at(
            (4.4, pad_protrusion + pad_overlap, z1 - z0),
            (0.55, upper_inner - pad_protrusion, z0),
        ),
    ]



def convex_hull_points(points):
    unique_points = sorted(set((round(x, 9), round(y, 9)) for x, y in points))

    def turn(origin, first, second):
        return (first[0] - origin[0]) * (second[1] - origin[1]) - (first[1] - origin[1]) * (second[0] - origin[0])

    lower = []
    for point in unique_points:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], point) <= 1e-10:
            lower.pop()
        lower.append(point)
    upper = []
    for point in reversed(unique_points):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], point) <= 1e-10:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def lever_plate_outline():
    disk = [
        (
            LEVER_PIVOT_BOSS_RADIUS * math.cos(2.0 * math.pi * index / 32.0),
            LEVER_PIVOT_BOSS_RADIUS * math.sin(2.0 * math.pi * index / 32.0),
        )
        for index in range(32)
    ]
    return convex_hull_points(disk + capsule_handle_polygon())


def capsule_handle_polygon():
    radius = HANDLE_HALF_WIDTH
    center_x = HANDLE_END_X - radius
    points = [(3.0, -radius), (center_x, -radius)]
    for index in range(1, 17):
        angle = -math.pi / 2.0 + math.pi * index / 16.0
        points.append((center_x + radius * math.cos(angle), radius * math.sin(angle)))
    points.append((3.0, radius))
    return points


def head_profile_yz():
    yc = RAIL_CENTER_Y
    full_half = (JAW_HEAD_Y1 - JAW_HEAD_Y0) / 2.0
    spine_half = FOOT_NECK_HALF_WIDTH
    chamfer_run = full_half - spine_half
    z_shoulder = JAW_HEAD_BOTTOM_Z + chamfer_run / math.tan(math.radians(JAW_HEAD_CHAMFER_ANGLE_DEG))
    return [
        (yc - spine_half, JAW_HEAD_BOTTOM_Z),
        (yc + spine_half, JAW_HEAD_BOTTOM_Z),
        (yc + full_half, z_shoulder),
        (yc + full_half, JAW_HEAD_TOP_Z),
        (yc - full_half, JAW_HEAD_TOP_Z),
        (yc - full_half, z_shoulder),
    ]


def locking_tooth_print_solid(clearance=0.0):
    half_width = TOOTH_HALF_WIDTH + clearance
    inner = TOOTH_INNER_RADIUS - clearance
    outer = TOOTH_OUTER_RADIUS + clearance
    footprint = [
        (-half_width, inner),
        (half_width, inner),
        (half_width, outer),
        (-half_width, outer),
    ]
    return extrude_xy(
        footprint,
        LEVER_THICKNESS,
        TOOTH_PRINT_TOP_Z,
        "locking tooth print prism",
    )


def depth_stop_sweep_cutter(center_x, start_degrees, end_degrees, label):
    # Exact conservative annular-sector sweep of the rectangular tooth. The
    # angular padding covers the tooth width at the inner radius, so this is a
    # continuous sweep rather than a union of sampled positions.
    clearance = 0.35
    inner = TOOTH_INNER_RADIUS - clearance
    outer = TOOTH_OUTER_RADIUS + clearance
    half_width = TOOTH_HALF_WIDTH + clearance
    angular_pad = math.degrees(math.atan2(half_width, inner))
    start_angle = math.radians(start_degrees - angular_pad)
    end_angle = math.radians(end_degrees + angular_pad)
    segments = 24
    points = []
    for index in range(segments + 1):
        angle = start_angle + (end_angle - start_angle) * index / segments
        points.append((center_x + outer * math.cos(angle), RAIL_CENTER_Y + outer * math.sin(angle)))
    for index in range(segments, -1, -1):
        angle = start_angle + (end_angle - start_angle) * index / segments
        points.append((center_x + inner * math.cos(angle), RAIL_CENTER_Y + inner * math.sin(angle)))
    return extrude_xy(
        points,
        TOOTH_USE_TIP_Z - 0.1,
        LEVER_USE_TRANSLATION_Z + 0.4,
        label,
    )

def build_jaw_base():
    foot = extrude_yz(foot_profile_yz(), 0.0, CARRIAGE_LENGTH, "sliding dovetail foot and spine")
    head = extrude_yz(head_profile_yz(), 0.0, JAW_HEAD_X_DEPTH, "chamfered jaw head")
    post = cylinder_z(
        PIVOT_POST_RADIUS,
        PIVOT_POST_RADIUS,
        JAW_HEAD_TOP_Z - 0.2,
        PIVOT_POST_TOP_Z,
        ANGLE_COUNT,
        PIVOT_X,
        PIVOT_Y,
    )
    body = add_all([foot, head, post], "right sliding jaw carriage")

    grip_cutter = extrude_xy(
        pcb_grip_channel_points(),
        GRIP_BOTTOM_Z,
        JAW_HEAD_TOP_Z + 0.3,
        "open-topped 1.6 mm PCB edge-grip channel cutter",
    )
    cutters = [grip_cutter] + relief_slot_boxes()
    body = subtract_all(body, cutters, "right jaw carriage with compliant relief slots")
    body = add_all([body] + finger_pad_solids(), "jaw carriage with compliant finger pads")
    return body


def build_right_jaw():
    body = build_jaw_base()
    cutter = depth_stop_sweep_cutter(PIVOT_X, -180.0, -90.0, "right continuous swept depth-stop clearance cutter")
    return subtract_all(body, [cutter], "right jaw carriage with swept depth-stop clearance")


def build_left_jaw():
    body = check_solid(build_jaw_base().mirror((1.0, 0.0, 0.0)), "mirrored left jaw carriage base")
    cutter = depth_stop_sweep_cutter(-PIVOT_X, 0.0, 90.0, "left continuous swept depth-stop clearance cutter")
    return subtract_all(body, [cutter], "left jaw carriage with swept depth-stop clearance")


def build_cam_lever():
    z0 = 0.0
    z1 = LEVER_THICKNESS
    lever = extrude_xy(lever_plate_outline(), z0, z1, "convex depth-stop lever plate")

    hole = cylinder_z(LEVER_HOLE_RADIUS, LEVER_HOLE_RADIUS, -0.2, z1 + 0.4, 32, 0.0, 0.0)
    grip_slot_cutters = [
        box_at((1.6, 5.8, z1 + 0.4), (x - 0.8, -2.9, -0.2))
        for x in (31.0, 34.2, 37.4)
    ]
    lever = subtract_all(lever, [hole] + grip_slot_cutters, "depth-stop lever pivot bore and thumb grip slots")
    lever = add_all([lever, locking_tooth_print_solid(0.0)], "depth-stop lever with integral PCB stop tooth")
    return lever


def mesh_arrays(solid, label):
    solid = check_solid(solid, label)
    mesh = solid.to_mesh()
    vertices = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    faces = np.asarray(mesh.tri_verts, dtype=np.uint32)
    if vertices.ndim != 2 or vertices.shape[1] != 3 or len(vertices) == 0:
        raise RuntimeError(label + " produced invalid vertices")
    if faces.ndim != 2 or faces.shape[1] != 3 or len(faces) == 0:
        raise RuntimeError(label + " produced invalid triangles")
    return vertices, faces


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def length(v):
    return math.sqrt(dot(v, v))


def tri_normal(a, b, c):
    n = cross(sub(b, a), sub(c, a))
    size = length(n)
    if size == 0.0:
        raise ValueError("degenerate triangle has no normal")
    return (n[0] / size, n[1] / size, n[2] / size)


def vertex_key(vertex):
    return tuple(round(float(v), 6) for v in vertex)


def validate_indexed_mesh(name, vertices, faces):
    triangles = []
    for face in faces:
        tri = tuple(tuple(float(v) for v in vertices[int(index)]) for index in face)
        n = cross(sub(tri[1], tri[0]), sub(tri[2], tri[0]))
        if dot(n, n) < 1.0e-12:
            raise ValueError("degenerate triangle in " + name)
        triangles.append(tri)

    undirected = Counter()
    oriented = Counter()
    signed_volume_times_six = 0.0
    surface_area = 0.0
    for a, b, c in triangles:
        signed_volume_times_six += dot(a, cross(b, c))
        surface_area += 0.5 * length(cross(sub(b, a), sub(c, a)))
        for index in range(3):
            p = (a, b, c)[index]
            q = (a, b, c)[(index + 1) % 3]
            ka = vertex_key(p)
            kb = vertex_key(q)
            undirected[tuple(sorted((ka, kb)))] += 1
            oriented[(ka, kb)] += 1

    bad_edges = [edge for edge, count in undirected.items() if count != 2]
    bad_winding = []
    for (a, b), count in oriented.items():
        if oriented.get((b, a), 0) != count:
            bad_winding.append((a, b, count, oriented.get((b, a), 0)))
    if bad_edges or bad_winding:
        raise ValueError(
            name
            + " is not watertight: "
            + str(len(bad_edges))
            + " bad edge counts, "
            + str(len(bad_winding))
            + " winding mismatches"
        )
    signed_volume = signed_volume_times_six / 6.0
    if signed_volume <= 0.0:
        raise ValueError(name + " has non-positive signed volume " + str(signed_volume))
    return {
        "triangles": len(triangles),
        "volume_mm3": round(signed_volume, 3),
        "surface_area_mm2": round(surface_area, 3),
    }


def write_binary_stl(name, vertices, faces, path, header_prefix="SolderGrip3D"):
    header_text = (header_prefix + " " + name + " - parametric millimeter CAD").encode("ascii")
    header = header_text[:80].ljust(80, b" ")
    with open(path, "wb") as fh:
        fh.write(struct.pack("<80sI", header, int(len(faces))))
        for face in faces:
            tri = [tuple(float(v) for v in vertices[int(index)]) for index in face]
            normal = tri_normal(tri[0], tri[1], tri[2])
            values = normal + tri[0] + tri[1] + tri[2]
            fh.write(struct.pack("<12fH", *values, 0))


def exported_mesh(solid, label):
    vertices, faces = mesh_arrays(solid, label)
    stats = validate_indexed_mesh(label, vertices, faces)
    return vertices, faces, stats


def bbox(solid):
    values = solid.bounding_box()
    return tuple(float(v) for v in values[:3]), tuple(float(v) for v in values[3:])


def normalize_to_bed(solid, target_min, rotation=None):
    moved = solid.rotate(rotation) if rotation is not None else solid
    lower, _upper = bbox(moved)
    return moved.translate(tuple(float(target_min[i]) - lower[i] for i in range(3)))


def compose_parts(parts, label):
    solid = Manifold.compose(list(parts))
    return check_solid(solid, label)


def rotation_matrix_z(angle_deg):
    angle = math.radians(angle_deg)
    c = math.cos(angle)
    s = math.sin(angle)
    return np.array(((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0)), dtype=float)


def lever_print_to_use_matrix(z_angle_deg):
    # First rotate 180 degrees about Y so the printed upward locking tooth
    # points downward in use, then rotate about the vertical Z axis for the
    # selected disengaged lever direction. The pivot center is the local origin.
    flip_y = np.array(((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)), dtype=float)
    matrix3 = rotation_matrix_z(z_angle_deg) @ flip_y
    return np.hstack((matrix3, np.zeros((3, 1), dtype=float)))


def place_lever_in_use(lever, z_angle_deg, pivot_x):
    return lever.transform(lever_print_to_use_matrix(z_angle_deg)).translate((pivot_x, RAIL_CENTER_Y, LEVER_USE_TRANSLATION_Z))


def intersection_volume(first, second):
    overlap = Manifold.batch_boolean([first, second], OpType.Intersect)
    if overlap.is_empty():
        return 0.0
    if str(overlap.status()) != "Error.NoError":
        raise RuntimeError("interference query failed with " + str(overlap.status()))
    return max(0.0, float(overlap.volume()))


def xml_escape(value):
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def format_3mf_number(value):
    text = ("%.6f" % float(value)).rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return text


def bounds_for_vertices(vertices):
    minimum = np.min(vertices, axis=0)
    maximum = np.max(vertices, axis=0)
    return [tuple(float(v) for v in minimum), tuple(float(v) for v in maximum)]


def make_mesh_object(object_id, name, source_name, solid):
    vertices, faces, stats = exported_mesh(solid, name)
    return {
        "id": object_id,
        "name": name,
        "source_name": source_name,
        "solid": solid,
        "vertices": vertices,
        "faces": faces,
        "stats": stats,
        "bounds": bounds_for_vertices(vertices),
    }


def validate_plate_objects(objects):
    for item in objects:
        lower, upper = item["bounds"]
        for axis in (0, 1):
            if lower[axis] < -1.0e-6 or upper[axis] > BED_SIZE + 1.0e-6:
                raise ValueError(item["name"] + " leaves the 220 mm build plate on axis " + str(axis))
        if abs(lower[2]) > 1.0e-5:
            raise ValueError(item["name"] + " does not sit on z = 0")
    for index, first in enumerate(objects):
        for second in objects[index + 1:]:
            overlap_x = min(first["bounds"][1][0], second["bounds"][1][0]) - max(
                first["bounds"][0][0], second["bounds"][0][0]
            )
            overlap_y = min(first["bounds"][1][1], second["bounds"][1][1]) - max(
                first["bounds"][0][1], second["bounds"][0][1]
            )
            if overlap_x > 1.0e-6 and overlap_y > 1.0e-6:
                raise ValueError(first["name"] + " overlaps " + second["name"] + " in XY")


def plate_model_xml(objects):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        '  <metadata name="Title">SolderGrip 3D zero-support build plate</metadata>',
        '  <metadata name="Description">CAD build plate arrangement only. This file is not evidence of a physical print.</metadata>',
        '  <metadata name="soldergrip-bed">220 x 220 mm nominal bed</metadata>',
        '  <metadata name="soldergrip-layout">rail flat at front; two jaw carriages and two cam levers behind it</metadata>',
        '  <resources>',
    ]
    for item in objects:
        lines.append(
            '    <object id="'
            + str(item["id"])
            + '" type="model" name="'
            + xml_escape(item["name"])
            + '">'
        )
        lines.append("      <mesh>")
        lines.append("        <vertices>")
        for vertex in item["vertices"]:
            lines.append(
                '          <vertex x="'
                + format_3mf_number(vertex[0])
                + '" y="'
                + format_3mf_number(vertex[1])
                + '" z="'
                + format_3mf_number(vertex[2])
                + '" />'
            )
        lines.append("        </vertices>")
        lines.append("        <triangles>")
        for face in item["faces"]:
            lines.append(
                '          <triangle v1="'
                + str(int(face[0]))
                + '" v2="'
                + str(int(face[1]))
                + '" v3="'
                + str(int(face[2]))
                + '" />'
            )
        lines.append("        </triangles>")
        lines.append("      </mesh>")
        lines.append("    </object>")
    lines.append("  </resources>")
    lines.append("  <build>")
    for item in objects:
        lines.append('    <item objectid="' + str(item["id"]) + '" />')
    lines.append("  </build>")
    lines.append("</model>")
    return "\n".join(lines) + "\n"


def write_zero_support_plate(objects, path):
    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>
"""
    relationships = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />
</Relationships>
"""
    payloads = (
        ("[Content_Types].xml", content_types),
        ("_rels/.rels", relationships),
        ("3D/3dmodel.model", plate_model_xml(objects)),
    )
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in payloads:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 4, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            archive.writestr(info, payload.encode("utf-8"))


def plate_metadata(objects):
    return {
        "file": PLATE_FILE,
        "bed_size": [BED_SIZE, BED_SIZE],
        "arrangement_note": "all five printed components are independently pre-oriented with z minimum exactly 0; CAD arrangement only, not physical print evidence",
        "parts": [
            {
                "object_name": item["name"],
                "source_part": item["source_name"],
                "bbox_min": [round(v, 6) for v in item["bounds"][0]],
                "bbox_max": [round(v, 6) for v in item["bounds"][1]],
                "triangles": int(len(item["faces"])),
            }
            for item in objects
        ],
    }


def write_render_part(name, solid):
    RENDER_PARTS_DIR.mkdir(parents=True, exist_ok=True)
    vertices, faces, _stats = exported_mesh(solid, name[:-4])
    write_binary_stl(name[:-4], vertices, faces, RENDER_PARTS_DIR / name, "SolderGrip3D render")


def main():
    CAD_DIR.mkdir(parents=True, exist_ok=True)

    rail = build_rail()
    right_jaw = build_right_jaw()
    left_jaw = build_left_jaw()
    lever = build_cam_lever()

    # Print-oriented STL files. Jaw carriages keep their functional upright
    # orientation but are normalized so the dovetail foot bottom is z=0.
    rail_print = normalize_to_bed(rail, (0.0, 0.0, 0.0))
    right_jaw_print = normalize_to_bed(right_jaw, (4.0, 4.0, 0.0))
    left_jaw_print = normalize_to_bed(left_jaw, (46.0, 4.0, 0.0))
    jaw_pair_print = compose_parts([right_jaw_print, left_jaw_print], "print arranged jaw carriage pair")

    lever_a_print = normalize_to_bed(lever, (4.0, 28.0, 0.0))
    lever_b_print = normalize_to_bed(lever, (58.0, 28.0, 0.0))
    lever_pair_print = compose_parts([lever_a_print, lever_b_print], "print arranged cam lever pair")

    mesh_inputs = {
        RAIL_FILE: rail_print,
        JAW_PAIR_FILE: jaw_pair_print,
        LEVER_FILE: lever_pair_print,
    }
    stats = {}
    meshes = {}
    for filename, solid in mesh_inputs.items():
        vertices, faces, mesh_stats = exported_mesh(solid, filename[:-4])
        meshes[filename] = (vertices, faces)
        stats[filename] = mesh_stats
    for filename, (vertices, faces) in meshes.items():
        write_binary_stl(filename[:-4], vertices, faces, CAD_DIR / filename)

    # Individual canonical meshes make the Blender assembly render repeatable
    # without consuming the print-arranged pair layouts.
    write_render_part("rail_base.stl", rail)
    write_render_part("right_jaw.stl", right_jaw)
    write_render_part("left_jaw.stl", left_jaw)
    write_render_part("cam_lever.stl", lever)

    # Nominal assembly. The lever is shown disengaged: its handle points
    # outward and no depth-stop tooth touches the PCB or carriage.
    right_jaw_asm = right_jaw.translate((RIGHT_INNER_FACE_X, 0.0, 0.0))
    left_jaw_asm = left_jaw.translate((LEFT_INNER_FACE_X, 0.0, 0.0))
    right_lever_asm = place_lever_in_use(lever, 180.0, RIGHT_INNER_FACE_X + PIVOT_X)
    left_lever_asm = place_lever_in_use(lever, 0.0, LEFT_INNER_FACE_X - PIVOT_X)
    assembly_parts = {
        "rail": rail,
        "left_jaw": left_jaw_asm,
        "right_jaw": right_jaw_asm,
        "left_cam_lever": left_lever_asm,
        "right_cam_lever": right_lever_asm,
    }
    interference = {}
    keys = list(assembly_parts)
    for index, first_key in enumerate(keys):
        for second_key in keys[index + 1:]:
            volume = intersection_volume(assembly_parts[first_key], assembly_parts[second_key])
            interference[first_key + "__vs__" + second_key] = round(volume, 9)
    bad_interference = {pair: volume for pair, volume in interference.items() if volume > 0.0}
    if bad_interference:
        raise RuntimeError("nominal assembly interference detected: " + repr(bad_interference))

    # Adversarial range audit. The depth-stop teeth use mirrored true
    # quarter-turn motions: the right lever runs 180 to 90 degrees and the left
    # lever runs 180 to 270 degrees, so both teeth enter toward their channels.
    # Check endpoints and the midpoint rather than trusting the nominal pose.
    motion_audit = {}
    motion_angle_sets = {
        "disengaged": (180.0, 0.0),
        "midswing": (135.0, -45.0),
        "engaged": (90.0, -90.0),
    }
    for width in (MIN_PCB_WIDTH, NOMINAL_PCB_WIDTH, MAX_PCB_WIDTH):
        width_left_inner, width_right_inner = inner_faces_for_pcb_width(width)
        width_left_jaw = left_jaw.translate((width_left_inner, 0.0, 0.0))
        width_right_jaw = right_jaw.translate((width_right_inner, 0.0, 0.0))
        for pose, (right_angle, left_angle) in motion_angle_sets.items():
            width_right_lever = place_lever_in_use(lever, right_angle, width_right_inner + PIVOT_X)
            width_left_lever = place_lever_in_use(lever, left_angle, width_left_inner - PIVOT_X)
            motion_parts = {
                "rail": rail,
                "left_jaw": width_left_jaw,
                "right_jaw": width_right_jaw,
                "left_cam_lever": width_left_lever,
                "right_cam_lever": width_right_lever,
            }
            motion_pairs = {}
            motion_keys = list(motion_parts)
            for first_index, first_key in enumerate(motion_keys):
                for second_key in motion_keys[first_index + 1:]:
                    volume = intersection_volume(motion_parts[first_key], motion_parts[second_key])
                    motion_pairs[first_key + "__vs__" + second_key] = round(volume, 9)
            bad_motion = {pair: volume for pair, volume in motion_pairs.items() if volume > 0.0}
            if bad_motion:
                raise RuntimeError(
                    "cam motion interference at "
                    + str(width)
                    + " mm in "
                    + pose
                    + " pose: "
                    + repr(bad_motion)
                )
            motion_audit[str(int(width)) + "mm_" + pose] = motion_pairs

        # The documented workflow engages the depth stops before inserting the
        # PCB. Probe the seated nominal board: its end planes are exactly 3 mm
        # into each 6 mm channel, touching but not overlapping the stop teeth.
        seated_depth = PCB_EDGE_INSERTION_DEPTH
        pcb_probe = box_at(
            (width, PCB_NOMINAL_THICKNESS, JAW_HEAD_TOP_Z - GRIP_BOTTOM_Z),
            (width_left_inner - seated_depth, RAIL_CENTER_Y - PCB_NOMINAL_THICKNESS / 2.0, GRIP_BOTTOM_Z),
        )
        pcb_clearance = {}
        for pose, (right_angle, left_angle) in motion_angle_sets.items():
            probe_right = place_lever_in_use(lever, right_angle, width_right_inner + PIVOT_X)
            probe_left = place_lever_in_use(lever, left_angle, width_left_inner - PIVOT_X)
            volume = intersection_volume(probe_right, pcb_probe) + intersection_volume(probe_left, pcb_probe)
            pcb_clearance[pose] = round(volume, 9)
        bad_pcb_clearance = {pose: volume for pose, volume in pcb_clearance.items() if volume > 0.0}
        if bad_pcb_clearance:
            raise RuntimeError("depth-stop PCB overlap at " + str(width) + " mm: " + repr(bad_pcb_clearance))
        motion_audit[str(int(width)) + "mm_seated_pcb_probe"] = pcb_clearance

    # Five independently arranged printed components in the 3MF plate.
    plate_solids = [
        ("rail base flat", RAIL_FILE, normalize_to_bed(rail, (10.0, 10.0, 0.0))),
        ("left jaw carriage upright", JAW_PAIR_FILE, normalize_to_bed(left_jaw, (10.0, 88.0, 0.0))),
        ("right jaw carriage upright", JAW_PAIR_FILE, normalize_to_bed(right_jaw, (50.0, 88.0, 0.0))),
        ("left cam lever flat", LEVER_FILE, normalize_to_bed(lever, (104.0, 88.0, 0.0))),
        ("right cam lever flat", LEVER_FILE, normalize_to_bed(lever, (158.0, 88.0, 0.0))),
    ]
    plate_objects = [
        make_mesh_object(index, name, source_name, solid)
        for index, (name, source_name, solid) in enumerate(plate_solids, 1)
    ]
    validate_plate_objects(plate_objects)
    write_zero_support_plate(plate_objects, CAD_DIR / PLATE_FILE)

    dimensions = {
        "units": "mm",
        "coordinate_system": "use coordinates have x along the rail, y across the rail, z up; exported STLs are independently normalized print arrangements",
        "generator": {
            "geometry_kernel": "manifold3d",
            "array_dependency": "numpy",
            "circular_segments": ANGLE_COUNT,
        },
        "contest": {
            "name": "Jigs Design Challenge",
            "prize_context": "Bambu Lab H2S Best Overall prize context is documented in the upload pack",
            "closes": "2027-01-11",
        },
        "rail_base": {
            "length": RAIL_LENGTH,
            "depth": RAIL_DEPTH,
            "thickness": RAIL_THICKNESS,
            "profile": "wide massed end zones with a narrower central deck; no inserted weights or metal hardware",
            "dovetail_groove": {
                "type": "open-ended longitudinal sliding dovetail groove",
                "floor_half_width": GROOVE_FLOOR_HALF_WIDTH,
                "mouth_half_width": GROOVE_MOUTH_HALF_WIDTH,
                "floor_z": GROOVE_BOTTOM_Z,
                "shoulder_z": GROOVE_SHOULDER_Z,
                "top_z": GROOVE_TOP_Z,
                "designed_clearance_per_side": DOVETAIL_CLEARANCE_PER_SIDE,
                "designed_vertical_floor_clearance": DOVETAIL_VERTICAL_CLEARANCE,
            },
            "wire_tinning_channels": WIRE_CHANNELS,
            "wire_channel_rule": "five open V channels are sized for 18, 20, 22, 24, and 26 AWG solid-wire reference diameters and are cut into the top face",
        },
        "jaw_carriages": {
            "count_in_pair_stl": 2,
            "carriage_length": CARRIAGE_LENGTH,
            "head_chamfer_angle_from_vertical_deg": JAW_HEAD_CHAMFER_ANGLE_DEG,
            "sliding_clearance_per_side": DOVETAIL_CLEARANCE_PER_SIDE,
            "vertical_floor_clearance": DOVETAIL_VERTICAL_CLEARANCE,
            "pcb_width_range": [MIN_PCB_WIDTH, MAX_PCB_WIDTH],
            "pcb_edge_insertion_depth_per_side": PCB_EDGE_INSERTION_DEPTH,
            "jaw_spacing_range": [jaw_spacing_for_pcb_width(MIN_PCB_WIDTH), jaw_spacing_for_pcb_width(MAX_PCB_WIDTH)],
            "nominal_pcb_width_in_assembly": NOMINAL_PCB_WIDTH,
            "nominal_jaw_spacing_in_assembly": NOMINAL_JAW_SPACING,
            "grip": {
                "pcb_nominal_thickness": PCB_NOMINAL_THICKNESS,
                "open_channel_width": PCB_CHANNEL_WIDTH,
                "open_channel_depth": PCB_CHANNEL_DEPTH,
                "relaxed_finger_pad_gap": PCB_PAD_GAP_RELAXED,
                "designed_total_pad_preload": PCB_PAD_PRELOAD_TOTAL,
                "flex_beam_thickness": FLEX_BEAM_THICKNESS,
                "flex_beam_free_length": FLEX_RELIEF_DEPTH,
                "grip_z_range": [GRIP_BOTTOM_Z, JAW_HEAD_TOP_Z],
                "pad_z_range": [GRIP_BOTTOM_Z, round(TOOTH_USE_TIP_Z - 0.7, 6)],
                "construction": "two opposed vertical flexural fingers per jaw, formed by open vertical relief slots",
            },
            "integral_pivot_post": {
                "center_x_from_inner_face": PIVOT_X,
                "post_radius": PIVOT_POST_RADIUS,
                "post_top_z": PIVOT_POST_TOP_Z,
                "retention": "horizontal depth-stop lever drops over the post and is gravity retained during normal bench use",
            },
        },
        "cam_levers": {
            "count_in_stl": 2,
            "thickness": LEVER_THICKNESS,
            "pivot_hole_diameter": LEVER_HOLE_DIAMETER,
            "pivot_post_diametral_clearance": round(2.0 * LEVER_POST_RADIAL_CLEARANCE, 6),
            "pivot_boss_radius": LEVER_PIVOT_BOSS_RADIUS,
            "plate_plan_form": "single convex printed outline with an integral pivot boss and thumb handle; no overlapping eccentric-cam union",
            "depth_stop_tooth": {
                "print_orientation": "tooth protrudes upward while the large lever face prints flat on z = 0",
                "use_orientation": "lever is flipped over during assembly so the tooth points downward",
                "free_length_in_use": round(LEVER_BOTTOM_Z_USE - TOOTH_USE_TIP_Z, 6),
                "plan_form": "3.0 mm radial x 1.4 mm tangential rectangular vertical tooth",
                "action": "in the disengaged pose the tooth is swung tangentially clear; a quarter turn places its inner stop plane exactly 3 mm inside the PCB edge-grip channel as a repeatable insertion-depth stop, not a board lock",
            },
            "motion_note": "the flat depth-stop lever rotates about the vertical printed post through a true 90-degree quarter turn; it is an insertion-depth stop only and does not positively lock or clamp the PCB",
        },
        "depth_stop_motion_range_audit": {
            "widths_mm": [MIN_PCB_WIDTH, NOMINAL_PCB_WIDTH, MAX_PCB_WIDTH],
            "disengaged_angles_deg": {"right": 180.0, "left": 0.0},
            "midswing_angles_deg": {"right": 135.0, "left": -45.0},
            "engaged_angles_deg": {"right": 90.0, "left": -90.0},
            "boolean_interference_mm3": motion_audit,
            "summary": "0.0 mm3 rigid-part overlap at 20, 60, and 100 mm physical PCB widths in disengaged, midswing, and engaged quarter-turn poses; seated-PCB probes also report 0.0 mm3 overlap",
        },
        "continuous_motion_sweep_validation": {
            "independent_probe": "cad/check_soldergrip_motion.py",
            "method": "rigid-body boolean intersection at 1 degree steps through each documented quarter turn, at 20, 60, and 100 mm physical PCB widths",
            "positions_per_width": 91,
            "positions_total": 273,
            "required_maximum_interference_mm3": 0.0,
        },
        "minimum_feature_gate": {
            "minimum_required_dimension_mm": 1.2,
            "flex_beam_thickness_mm": FLEX_BEAM_THICKNESS,
            "flex_relief_width_mm": FLEX_RELIEF_WIDTH,
            "pad_protrusion_into_channel_mm": round((PCB_CHANNEL_WIDTH - PCB_PAD_GAP_RELAXED) / 2.0, 6),
            "tooth_tangential_width_mm": 2.0 * TOOTH_HALF_WIDTH,
            "tooth_radial_length_mm": TOOTH_OUTER_RADIUS - TOOTH_INNER_RADIUS,
            "minimum_wire_groove_opening_width_mm": 2.0 * min(channel["half_width"] for channel in WIRE_CHANNELS),
        },
        "zero_support_geometry_scan": {
            "method": "the independent probe scans exported print-orientation meshes for exactly horizontal downward triangles above each part's bed plane",
            "required_unsupported_horizontal_downface_area_mm2": 0.0,
        },
        "nominal_assembly": {
            "pcb_width": NOMINAL_PCB_WIDTH,
            "left_inner_face_x": LEFT_INNER_FACE_X,
            "right_inner_face_x": RIGHT_INNER_FACE_X,
            "left_pivot_x": LEFT_INNER_FACE_X - PIVOT_X,
            "right_pivot_x": RIGHT_INNER_FACE_X + PIVOT_X,
            "lever_bottom_z": LEVER_BOTTOM_Z_USE,
            "pose": "levers disengaged with depth-stop teeth swung tangentially clear of the PCB edge channels",
            "boolean_interference_mm3": interference,
            "interference_summary": "0.0 mm3 overlap for every pair of rigid printed parts in this nominal disengaged assembly pose",
        },
        "tolerances": {
            "dovetail_clearance_note": "0.275 mm per side and 0.25 mm floor lift are nominal CAD allowances, not measured print results",
            "pcb_grip_note": "the relaxed pad gap is 1.5 mm for a nominal 1.6 mm PCB, giving 0.1 mm total designed preload shared by two compliant fingers; beams, pads, and the depth-stop tooth are all at least 1.2 mm in their governing horizontal dimensions",
            "fit_warning": "FDM shrinkage, seam placement, and first-layer calibration can consume these allowances; print and measure before use",
        },
        "print_settings": {
            "materials": ["PETG", "PLA+"],
            "layer_height": "0.2 mm",
            "walls": 4,
            "top_bottom_layers": 6,
            "infill": "30% gyroid",
            "supports": "none",
            "brim": "3 mm brim recommended for the tall jaw carriages on a first print",
            "orientation": "rail flat on its bottom face; jaw carriages upright on the dovetail foot bottoms; depth-stop levers flat on their large faces with stop teeth upward",
        },
        "zero_support_build_plate": plate_metadata(plate_objects),
        "mesh_stats": stats,
    }
    (CAD_DIR / "dimensions.json").write_text(json.dumps(dimensions, indent=2) + "\n", encoding="ascii")

    for filename in sorted(stats):
        print(filename + ": " + str(stats[filename]["triangles"]) + " triangles")
    print(PLATE_FILE + ": written")
    print("assembly interference: 0.0 mm3 for " + str(len(interference)) + " part pairs")
    print("dimensions.json: written")


if __name__ == "__main__":
    main()
