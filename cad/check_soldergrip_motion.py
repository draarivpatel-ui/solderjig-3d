#!/usr/bin/env python3
"""Independent swept-motion and print-feature probe for SolderGrip."""

import json

import numpy as np

import generate_soldergrip as gen


def horizontal_downface_scan(solid):
    vertices, faces = gen.mesh_arrays(solid, "print-orientation downface probe")
    min_z = min(float(vertices[int(index)][2]) for face in faces for index in face)
    unsupported_area = 0.0
    unsupported_triangles = 0
    for face in faces:
        triangle = vertices[np.array(face, dtype=int)]
        normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
        length = float(np.linalg.norm(normal))
        if length == 0.0:
            continue
        normal = normal / length
        mean_z = float(np.mean(triangle[:, 2]))
        if normal[2] < -0.999999 and mean_z > min_z + 0.000001:
            unsupported_area += length / 2.0
            unsupported_triangles += 1
    return {
        "unsupported_horizontal_downface_area_mm2": round(unsupported_area, 9),
        "unsupported_horizontal_downface_triangles": unsupported_triangles,
    }


def probe_volume(solid, size, lower):
    box = gen.box_at(size, lower)
    return gen.intersection_volume(solid, box), box.volume()


def geometric_feature_probes(right_jaw, left_jaw, lever):
    beam_y_lower = gen.RAIL_CENTER_Y - gen.PCB_CHANNEL_WIDTH / 2.0 - gen.FLEX_BEAM_THICKNESS
    beam_y_upper = gen.RAIL_CENTER_Y + gen.PCB_CHANNEL_WIDTH / 2.0
    probes = {}
    for side, jaw in (("right", right_jaw), ("left", left_jaw)):
        measurement_jaw = jaw if side == "right" else jaw.mirror((1.0, 0.0, 0.0))
        lower_beam_overlap, lower_beam_volume = probe_volume(measurement_jaw, (5.6, gen.FLEX_BEAM_THICKNESS, 6.0), (1.3, beam_y_lower, 16.0))
        upper_beam_overlap, upper_beam_volume = probe_volume(measurement_jaw, (5.6, gen.FLEX_BEAM_THICKNESS, 6.0), (1.3, beam_y_upper, 16.0))
        lower_relief_overlap, _ = probe_volume(measurement_jaw, (5.6, gen.FLEX_RELIEF_WIDTH, 6.0), (1.3, beam_y_lower - gen.FLEX_RELIEF_WIDTH, 16.0))
        upper_relief_overlap, _ = probe_volume(measurement_jaw, (5.6, gen.FLEX_RELIEF_WIDTH, 6.0), (1.3, beam_y_upper + gen.FLEX_BEAM_THICKNESS, 16.0))
        lower_pad_overlap, lower_pad_volume = probe_volume(measurement_jaw, (3.8, 1.4, 7.0), (1.0, gen.RAIL_CENTER_Y - gen.PCB_CHANNEL_WIDTH / 2.0, 16.0))
        upper_pad_overlap, upper_pad_volume = probe_volume(measurement_jaw, (3.8, 1.4, 7.0), (1.0, gen.RAIL_CENTER_Y + gen.PCB_PAD_GAP_RELAXED / 2.0, 16.0))
        center_gap_overlap, _ = probe_volume(measurement_jaw, (3.8, gen.PCB_PAD_GAP_RELAXED, 7.0), (1.0, gen.RAIL_CENTER_Y - gen.PCB_PAD_GAP_RELAXED / 2.0, 16.0))
        probes[side] = {
            "lower_flex_beam_fill_ratio": round(lower_beam_overlap / lower_beam_volume, 9),
            "upper_flex_beam_fill_ratio": round(upper_beam_overlap / upper_beam_volume, 9),
            "lower_relief_void_overlap_mm3": round(lower_relief_overlap, 9),
            "upper_relief_void_overlap_mm3": round(upper_relief_overlap, 9),
            "lower_pad_fill_ratio": round(lower_pad_overlap / lower_pad_volume, 9),
            "upper_pad_fill_ratio": round(upper_pad_overlap / upper_pad_volume, 9),
            "center_gap_overlap_mm3": round(center_gap_overlap, 9),
        }

    vertices, _ = gen.mesh_arrays(lever, "depth-stop tooth measurement")
    top_vertices = [vertex for vertex in vertices if float(vertex[2]) > gen.TOOTH_PRINT_TOP_Z - 0.000001]
    tooth_x_extent = max(float(vertex[0]) for vertex in top_vertices) - min(float(vertex[0]) for vertex in top_vertices)
    tooth_y_extent = max(float(vertex[1]) for vertex in top_vertices) - min(float(vertex[1]) for vertex in top_vertices)
    tooth_height = max(float(vertex[2]) for vertex in top_vertices) - gen.LEVER_THICKNESS
    probes["depth_stop_tooth_mesh"] = {
        "top_vertex_count": len(top_vertices),
        "tangential_width_mm": round(tooth_x_extent, 6),
        "radial_length_mm": round(tooth_y_extent, 6),
        "height_above_plate_mm": round(tooth_height, 6),
    }
    return probes


def end_stop_probe(lever, width, depth):
    left_inner, right_inner = gen.inner_faces_for_pcb_width(width)
    right_lever = gen.place_lever_in_use(lever, 90.0, right_inner + gen.PIVOT_X)
    left_lever = gen.place_lever_in_use(lever, -90.0, left_inner - gen.PIVOT_X)
    z_size = gen.JAW_HEAD_TOP_Z - gen.GRIP_BOTTOM_Z
    y_lower = gen.RAIL_CENTER_Y - gen.PCB_NOMINAL_THICKNESS / 2.0
    right_probe = gen.box_at(
        (depth + 0.5, gen.PCB_NOMINAL_THICKNESS, z_size),
        (right_inner - 0.5, y_lower, gen.GRIP_BOTTOM_Z),
    )
    left_probe = gen.box_at(
        (depth + 0.5, gen.PCB_NOMINAL_THICKNESS, z_size),
        (left_inner - depth, y_lower, gen.GRIP_BOTTOM_Z),
    )
    return {
        "right_overlap_mm3": round(gen.intersection_volume(right_lever, right_probe), 9),
        "left_overlap_mm3": round(gen.intersection_volume(left_lever, left_probe), 9),
    }


def sweep_motion_audit(rail, right_jaw, left_jaw, lever):
    result = {}
    positions = 0
    pair_maxima = {
        "right_lever_vs_right_jaw": 0.0,
        "left_lever_vs_left_jaw": 0.0,
        "right_lever_vs_left_jaw": 0.0,
        "left_lever_vs_right_jaw": 0.0,
        "right_lever_vs_rail": 0.0,
        "left_lever_vs_rail": 0.0,
        "right_lever_vs_left_lever": 0.0,
    }
    for width in (gen.MIN_PCB_WIDTH, gen.NOMINAL_PCB_WIDTH, gen.MAX_PCB_WIDTH):
        left_inner, right_inner = gen.inner_faces_for_pcb_width(width)
        positioned_left = left_jaw.translate((left_inner, 0.0, 0.0))
        positioned_right = right_jaw.translate((right_inner, 0.0, 0.0))
        width_result = {}
        for step in range(91):
            right_angle = 180.0 - step
            left_angle = -float(step)
            right_lever = gen.place_lever_in_use(lever, right_angle, right_inner + gen.PIVOT_X)
            left_lever = gen.place_lever_in_use(lever, left_angle, left_inner - gen.PIVOT_X)
            values = {
                "right_lever_vs_right_jaw": gen.intersection_volume(right_lever, positioned_right),
                "left_lever_vs_left_jaw": gen.intersection_volume(left_lever, positioned_left),
                "right_lever_vs_left_jaw": gen.intersection_volume(right_lever, positioned_left),
                "left_lever_vs_right_jaw": gen.intersection_volume(left_lever, positioned_right),
                "right_lever_vs_rail": gen.intersection_volume(right_lever, rail),
                "left_lever_vs_rail": gen.intersection_volume(left_lever, rail),
                "right_lever_vs_left_lever": gen.intersection_volume(right_lever, left_lever),
            }
            positions += 1
            for pair, volume in values.items():
                pair_maxima[pair] = max(pair_maxima[pair], volume)
                width_result[pair] = max(width_result.get(pair, 0.0), volume)
        result[str(int(width)) + "mm"] = {key: round(value, 9) for key, value in width_result.items()}
    return {
        "angle_step_degrees": 1.0,
        "positions_per_width": 91,
        "positions_total": positions,
        "pair_maxima_mm3": {key: round(value, 9) for key, value in pair_maxima.items()},
        "by_width": result,
    }


def main():
    rail = gen.build_rail()
    right_jaw = gen.build_right_jaw()
    left_jaw = gen.build_left_jaw()
    lever = gen.build_cam_lever()
    downfaces = {
        "rail": horizontal_downface_scan(rail),
        "right_jaw": horizontal_downface_scan(right_jaw),
        "left_jaw": horizontal_downface_scan(left_jaw),
        "cam_lever": horizontal_downface_scan(lever),
    }
    stop_at_documented_depth = end_stop_probe(lever, gen.NOMINAL_PCB_WIDTH, gen.PCB_EDGE_INSERTION_DEPTH)
    stop_at_penetration_depth = end_stop_probe(lever, gen.NOMINAL_PCB_WIDTH, gen.PCB_EDGE_INSERTION_DEPTH + 0.01)
    result = {
        "motion_sweep": sweep_motion_audit(rail, right_jaw, left_jaw, lever),
        "depth_stop_contact_probe": {
            "documented_depth_mm": gen.PCB_EDGE_INSERTION_DEPTH,
            "at_documented_depth": stop_at_documented_depth,
            "at_plus_0p01mm": stop_at_penetration_depth,
        },
        "geometric_feature_probes": geometric_feature_probes(right_jaw, left_jaw, lever),
        "minimum_feature_dimensions_mm": {
            "flex_beam_thickness": gen.FLEX_BEAM_THICKNESS,
            "flex_relief_width": gen.FLEX_RELIEF_WIDTH,
            "pad_protrusion_into_channel": round((gen.PCB_CHANNEL_WIDTH - gen.PCB_PAD_GAP_RELAXED) / 2.0, 6),
            "tooth_tangential_width": round(2.0 * gen.TOOTH_HALF_WIDTH, 6),
            "tooth_radial_length": round(gen.TOOTH_OUTER_RADIUS - gen.TOOTH_INNER_RADIUS, 6),
            "minimum_wire_groove_opening_width": round(2.0 * min(channel["half_width"] for channel in gen.WIRE_CHANNELS), 6),
        },
        "horizontal_downfaces": downfaces,
    }
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
