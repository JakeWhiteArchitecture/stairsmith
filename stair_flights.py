"""
Stair Preview Engine — flight builder functions.

_preview_straight, _preview_single_winder, _preview_double_winder.
"""

import math

from stair_constants import (
    STRINGER_THICKNESS, STRINGER_HEIGHT, STRINGER_PITCH_OFFSET, STRINGER_DROP,
    WALL_STRINGER_EXTENSION, _box_mesh,
)
from stair_balustrade import (
    _stringer_flight_y, _stringer_flight_x,
    _stringer_landing_y, _stringer_landing_x,
    _stringer_flight_y_notched, _stringer_flight_x_notched,
    _handrail_flight_y, _handrail_flight_x,
    _handrail_landing_y, _handrail_landing_x,
    _baserail_flight_y, _baserail_flight_x,
    _baserail_landing_y, _baserail_landing_x,
    _spindles_flight_y, _spindles_flight_x,
    _spindles_landing_y, _spindles_landing_x,
)
from stair_winder_geometry import (
    compute_winder_geometry,
    _winder_profiles_from_construction,
    _winder_riser_meshes,
)


def _preview_straight(p):
    import math
    meshes = []
    width = p["stair_width"] - STRINGER_THICKNESS
    going = p["going"]
    rise = p["rise"]
    tread_t = p["tread_thickness"]
    riser_t = p["riser_thickness"]
    nosing = p["nosing"]
    num_treads = p["num_treads"]
    num_risers = p["num_risers_val"]

    for i in range(num_treads):
        tread_y = i * going - nosing
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 1 Tread {i+1}", ifc_type="tread",
        ))

    riser_h = rise - tread_t
    for i in range(num_risers):
        riser_y = i * going
        riser_z = i * rise
        if riser_t > 0:
            meshes.append(_box_mesh(
                width / 2, riser_y + riser_t / 2, riser_z + riser_h / 2,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 1 Riser {i+1}", ifc_type="riser",
            ))

    # --- Landing threshold strip ---
    ftf = num_risers * rise
    threshold_d = p["threshold_depth"]
    threshold_y = num_treads * going - nosing            # front (nosing overhang)
    threshold_back = num_treads * going - nosing + threshold_d
    meshes.append(_box_mesh(
        width / 2, threshold_y + threshold_d / 2, ftf - tread_t + tread_t / 2,
        width, threshold_d, tread_t, "#c8a87c",
        name="Threshold", ifc_type="threshold",
    ))

    # --- Stringers and balustrade ---
    nzs = rise * nosing / going
    ns = p["newel_size"]
    hp = ns / 2.0
    y0 = 0.0
    y1 = num_treads * going + riser_t / 2       # at riser centre line
    y1_nf = num_treads * going                  # at riser front (flight) face
    y1_rr = num_treads * going + riser_t        # at riser rear (threshold) face
    z0 = rise + nzs
    z1 = (num_treads + 1) * rise + nzs + riser_t * rise / (2 * going)
    z1_nf = (num_treads + 1) * rise + nzs
    z1_rr = z1_nf + riser_t * rise / going      # pitch line at riser rear face

    hr_kw = {"hr_width": p["handrail_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"]}
    br_kw = {"br_width": p["baserail_width"], "br_height": p["baserail_height"]}
    sp_kw = {"spindle_size": p["spindle_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"], "br_height": p["baserail_height"]}

    NEWEL_CAP = 150.0
    hr_rise_val = p["handrail_rise"]
    bottom_post_y = -nosing
    top_post_y = threshold_y

    for side_idx, (x_pos, condition) in enumerate([(0.0, p["left_condition"]), (width, p["right_condition"])]):
        side = "Left" if side_idx == 0 else "Right"
        if condition == "balustrade":
            bot_face_y = bottom_post_y + hp
            top_face_y = top_post_y - hp
            dy = y1 - y0
            # For balustrade, stringer terminates at rear face of bottom post (no extension)
            _slope = (z1 - z0) / (y1 - y0) if abs(y1 - y0) > 1e-9 else 0
            y0_stringer = bot_face_y
            if abs(y1 - y0) > 1e-9:
                t_stringer = (bot_face_y - y0) / (y1 - y0)
                z0_stringer = z0 + t_stringer * (z1 - z0)
            else:
                z0_stringer = z0
            # Clip handrail/baserail/spindle start at bottom post face
            y0_c, z0_c = y0, z0
            if abs(dy) > 1e-9 and bot_face_y > y0:
                t_c = min(1.0, (bot_face_y - y0) / dy)
                y0_c = y0 + t_c * dy
                z0_c = z0 + t_c * (z1 - z0)
            # Clip end at top post face
            y1_c, z1_c = y1, z1
            if abs(dy) > 1e-9 and top_face_y < y1:
                t_c = max(0.0, (top_face_y - y0) / dy)
                y1_c = y0 + t_c * dy
                z1_c = z0 + t_c * (z1 - z0)
            meshes.append(_stringer_flight_y(x_pos, y0_stringer, z0_stringer, y1_c, z1_c,
                                             name=f"{side} Stringer F1", clip_z_min=0))
            # Handrail clip (using non-flushed endpoint)
            dy_nf = y1_nf - y0
            y1_hr, z1_hr = y1_nf, z1_nf
            if abs(dy_nf) > 1e-9 and top_face_y < y1_nf:
                t_c = max(0.0, (top_face_y - y0) / dy_nf)
                y1_hr = y0 + t_c * dy_nf
                z1_hr = z0 + t_c * (z1_nf - z0)
            meshes.append(_handrail_flight_y(x_pos, y0_c, z0_c, y1_hr, z1_hr,
                                             name=f"{side} Handrail F1", **hr_kw))
            meshes.append(_baserail_flight_y(x_pos, y0_c, z0_c, y1_c, z1_c,
                                             name=f"{side} Baserail F1", **br_kw))
            if abs(dy_nf) > 1e-9:
                t_sp0 = (bot_face_y - y0) / dy_nf
                t_sp1 = (top_face_y - y0) / dy_nf
                sp_z0 = z0 + t_sp0 * (z1_nf - z0)
                sp_z1 = z0 + t_sp1 * (z1_nf - z0)
                meshes.extend(_spindles_flight_y(x_pos, bot_face_y, sp_z0, top_face_y, sp_z1,
                                                 name_prefix=f"{side} Spindle F1", **sp_kw))
            # Newel posts
            hr_bot = rise + nzs + hr_rise_val
            bot_h = hr_bot + NEWEL_CAP
            meshes.append(_box_mesh(x_pos, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355",
                                    name=f"{side} Bottom Post", ifc_type="newel"))
            # Top newel extends FROM cutting plane (150mm below stringer bottom) UPWARD
            # Stringer bottom = pitch_line - 250mm
            # Newel bottom = pitch_line - 400mm (150mm below stringer bottom)
            # Newel top = pitch_line + handrail_rise + NEWEL_CAP
            pitch_line = ftf + nzs
            newel_bottom = pitch_line - 400.0
            newel_top = pitch_line + hr_rise_val + NEWEL_CAP
            top_h = newel_top - newel_bottom
            top_z_center = (newel_bottom + newel_top) / 2
            meshes.append(_box_mesh(x_pos, top_post_y, top_z_center, ns, ns, top_h, "#8B7355",
                                    name=f"{side} Top Post", ifc_type="newel"))
        else:
            # Wall condition: notched stringer with base extension (no newel to terminate to)
            _slope = (z1 - z0) / (y1 - y0) if abs(y1 - y0) > 1e-9 else 0
            y0_w = y0 - WALL_STRINGER_EXTENSION
            z0_w = z0 - WALL_STRINGER_EXTENSION * _slope
            meshes.append(_stringer_flight_y_notched(x_pos, y0_w, z0_w, y1_rr, z1_rr, ftf, threshold_back, tread_t,
                                                     name=f"{side} Stringer F1", clip_z_min=0))

    return meshes




def _preview_single_winder(p):
    import math
    meshes = []
    width = p["stair_width"] - STRINGER_THICKNESS
    going = p["going"]
    rise = p["rise"]
    tread_t = p["tread_thickness"]
    riser_t = p["riser_thickness"]
    nosing = p["nosing"]
    num_treads = p["num_treads"]
    winders = p["turn1_winders"]
    turn_dir = p["turn1_direction"]
    turn1_enabled = p.get("turn1_enabled", True)

    # Balustrade keyword dicts
    hr_kw = {"hr_width": p["handrail_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"]}
    br_kw = {"br_width": p["baserail_width"], "br_height": p["baserail_height"]}
    sp_kw = {"spindle_size": p["spindle_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"], "br_height": p["baserail_height"]}

    # Map left/right conditions to inner/outer based on turn direction
    # Left turn: left (x=0) = inner, right (x=width) = outer
    # Right turn: left (x=0) = outer, right (x=width) = inner
    if p["turn1_direction"] == "left":
        render_inner = p["left_condition"] == "balustrade"
        render_outer = p["right_condition"] == "balustrade"
    else:
        render_inner = p["right_condition"] == "balustrade"
        render_outer = p["left_condition"] == "balustrade"

    actual_winders = winders if turn1_enabled else 0
    # Flight counts are real treads: a flat landing takes one tread level itself.
    straight_treads = num_treads - actual_winders - (1 if actual_winders == 0 else 0)
    # Use custom flight distribution if provided and valid
    f1_ov, f2_ov = p.get("flight1_steps", -1), p.get("flight2_steps", -1)
    if f1_ov >= 0 and f2_ov >= 0 and f1_ov + f2_ov == straight_treads:
        flight1_treads = f1_ov
        flight2_treads = f2_ov
    else:
        flight1_treads = straight_treads // 2
        flight2_treads = straight_treads - flight1_treads

    # Step 3: Calculate offset and half-post
    ns = p["newel_size"]
    hp = ns / 2.0
    wg = compute_winder_geometry(ns, width)
    offset = wg["offset"]
    wx = p["winder_x"]  # distance from internal corner along post face
    wy = p["winder_y"]  # going from X endpoint toward flight

    # Flight shift: X+Y measured from internal corner (at hp above post centre)
    flight1_shift_y = (hp - wx - wy + nosing) if actual_winders > 0 else 0.0
    bottom_post_y = flight1_shift_y - nosing

    # Flight 1 treads
    for i in range(flight1_treads):
        tread_y = i * going - nosing + flight1_shift_y
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 1 Tread {i+1}", ifc_type="tread",
        ))

    # Flight 1 risers
    riser_h = rise - tread_t
    for i in range(flight1_treads + 1):
        if riser_t > 0:
            meshes.append(_box_mesh(
                width / 2, i * going + riser_t / 2 + flight1_shift_y, i * rise + riser_h / 2,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 1 Riser {i+1}", ifc_type="riser",
            ))

    # Winder treads — construction-based profiles
    winder_start_riser = flight1_treads + 1
    corner_y = flight1_treads * going
    corner_x = 0 if turn_dir == "left" else width

    # Landing position — shifted forward by nosing when flat landing replaces winders
    # This ensures the landing overhangs the last flight 1 riser correctly
    landing_y = corner_y - nosing if actual_winders == 0 else corner_y

    for i in range(actual_winders):
        winder_z = (winder_start_riser + i) * rise - tread_t
        profile = _winder_profiles_from_construction(
            corner_x, corner_y, p["newel_size"], width,
            turn_dir, i, actual_winders,
            riser_extension=riser_t + nosing,
            flight_extension=wx + wy - 2 * hp,
            winder_x=wx)
        meshes.append({
            "type": "winder_polygon",
            "profile": [[pt[0], pt[1]] for pt in profile],
            "z": winder_z,
            "thickness": tread_t,
            "color": "#d4a574",
            "name": f"Turn1 Winder {i+1}",
            "ifc_type": "winder_tread",
        })

    # Winder risers (between consecutive winder treads)
    meshes.extend(_winder_riser_meshes(
        corner_x, corner_y, ns, width, turn_dir,
        actual_winders, winder_start_riser, rise, tread_t, riser_t,
        nosing=nosing, winder_x=wx, name_prefix="Turn1 Winder Riser"))

    # Landing tread when winders are off
    if actual_winders == 0:
        landing_z = winder_start_riser * rise - tread_t
        # Landing extends asymmetrically to reach back face of flight 2's first riser
        # Extends by nosing + riser_t on the wall side only
        hp = ns / 2
        landing_w = width + nosing + riser_t
        if turn_dir == "right":
            landing_cx = (width + nosing + riser_t) / 2
        else:  # left turn
            landing_cx = (width - nosing - riser_t) / 2
        landing_depth = width + nosing
        landing_cy = landing_y + landing_depth / 2
        meshes.append(_box_mesh(
            landing_cx,
            landing_cy,
            landing_z + tread_t / 2,
            landing_w, landing_depth, tread_t, "#c8a87c",
            name="Landing", ifc_type="landing",
        ))

    # Flight 2 Y center position — matches landing center when flat landing is used
    flight2_y_center = landing_y + (width + nosing) / 2 if actual_winders == 0 else landing_y + width / 2

    # Flight 2 treads (perpendicular, offset by X+Y from internal corner)
    flight2_start_riser = winder_start_riser + actual_winders
    # When winders are off, the landing consumes 1 rise — shift flight 2 up
    if actual_winders == 0:
        flight2_start_riser += 1
    winder_offset = (wx + wy - hp) if actual_winders > 0 else 0.0
    flight2_shift = winder_offset + nosing + riser_t / 2
    for i in range(flight2_treads):
        tread_z = (flight2_start_riser + i) * rise - tread_t
        if turn_dir == "left":
            tread_x = -(i * going) - going / 2 + nosing / 2 - flight2_shift
        else:
            tread_x = width + i * going + going / 2 - nosing / 2 + flight2_shift
        meshes.append(_box_mesh(
            tread_x, flight2_y_center, tread_z + tread_t / 2,
            going + nosing + riser_t, width, tread_t, "#c8a87c",
            name=f"Flight 2 Tread {i+1}", ifc_type="tread",
        ))

    # Flight 2 risers (perpendicular — thin in X, spanning width in Y)
    if riser_t > 0:
        for i in range(flight2_treads + 1):
            riser_z = (flight2_start_riser + i - 1) * rise + riser_h / 2
            if turn_dir == "left":
                riser_x = -(i * going) - winder_offset - nosing - riser_t / 2
            else:
                riser_x = width + i * going + winder_offset + nosing + riser_t / 2
            meshes.append(_box_mesh(
                riser_x, flight2_y_center, riser_z,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 2 Riser {i+1}", ifc_type="riser",
            ))

    # --- Landing threshold strip ---
    ftf = (num_treads + 1) * rise
    threshold_d = p["threshold_depth"]
    # Front edge overhangs the top riser's walking face by the nosing, like a tread.
    if turn_dir == "left":
        thresh_front = -(flight2_treads * going) - winder_offset
        thresh_back = thresh_front - threshold_d
    else:
        thresh_front = width + flight2_treads * going + winder_offset
        thresh_back = thresh_front + threshold_d
    meshes.append(_box_mesh(
        (thresh_front + thresh_back) / 2, flight2_y_center, ftf - tread_t / 2,
        threshold_d, width, tread_t, "#c8a87c",
        name="Threshold", ifc_type="threshold",
    ))

    # --- Balustrade helpers ---
    c_ns = max(ns, 100.0) if (flight1_treads == 0 or flight2_treads == 0) else ns
    c_hp = c_ns / 2.0
    top_post_x = thresh_front

    # --- Stringers (only for flat landings) ---
    if actual_winders == 0:
        # Flight 1: runs along +Y. Inner side = corner_x (0 for left, width for right),
        # outer side = width - corner_x.
        inner_x = corner_x  # 0 for left, width for right
        outer_x = width - corner_x  # width for left, 0 for right
        f1_y0 = flight1_shift_y  # first riser Y
        f1_y1 = flight1_treads * going + flight1_shift_y  # last riser Y
        nzs = rise * nosing / going  # nosing z-shift: pitch line offset at nosing vs riser
        f1_z0 = rise + nzs
        f1_z1 = (flight1_treads + 1) * rise + nzs

        landing_z_base = winder_start_riser * rise
        land_top = landing_z_base + STRINGER_DROP
        # Extend outer flight 1 along pitch until top edge meets landing stringer top
        z_ext = land_top - STRINGER_PITCH_OFFSET
        dy = f1_y1 - f1_y0
        dz = f1_z1 - f1_z0
        f1_y1_ext = f1_y1 + (z_ext - f1_z1) * dy / dz if abs(dz) > 1e-9 else f1_y1

        # Flight 2 coordinates + outer extension
        inner_y = landing_y
        outer_y = landing_y + width
        if turn_dir == "left":
            f2_x0 = -winder_offset - nosing - riser_t / 2
            f2_x1 = -(flight2_treads * going) - winder_offset - nosing - riser_t / 2
        else:
            f2_x0 = width + winder_offset + nosing + riser_t / 2
            f2_x1 = width + flight2_treads * going + winder_offset + nosing + riser_t / 2
        f2_z0 = flight2_start_riser * rise + nzs
        f2_z1 = (flight2_start_riser + flight2_treads) * rise + nzs
        z_ext2 = land_top - STRINGER_PITCH_OFFSET
        dx2 = f2_x1 - f2_x0
        dz2 = f2_z1 - f2_z0
        f2_x0_ext = f2_x0 + (z_ext2 - f2_z0) * dx2 / dz2 if abs(dz2) > 1e-9 else f2_x0

        # Flight 1 stringers
        bot_face_y = bottom_post_y + hp
        dy1 = f1_y1 - f1_y0
        if flight1_treads > 0:
            # Calculate trimmed top position at pitch-change newel face
            pc_face_y = f1_y1 - hp
            if abs(dy1) > 1e-9:
                t_top = (pc_face_y - f1_y0) / dy1
                f1_y1_trim = pc_face_y
                f1_z1_trim = f1_z0 + t_top * (f1_z1 - f1_z0)
            else:
                f1_y1_trim = f1_y1
                f1_z1_trim = f1_z1

            if render_inner:
                f1_y0_c, f1_z0_c = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_c = f1_y0 + t_c * dy1
                    f1_z0_c = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer = f1_z0
                meshes.append(_stringer_flight_y(inner_x, f1_y0_stringer, f1_z0_stringer, f1_y1_trim, f1_z1_trim, clip_z_min=0))
                meshes.append(_handrail_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **hr_kw))
                meshes.append(_baserail_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **br_kw))
                meshes.extend(_spindles_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(inner_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))
            if render_outer:
                # Outer flight 1: clipped at outer bottom/pitch-change newel faces
                f1_y0_oc, f1_z0_oc = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_oc = f1_y0 + t_c * dy1
                    f1_z0_oc = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer_outer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer_outer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer_outer = f1_z0
                meshes.append(_stringer_flight_y(outer_x, f1_y0_stringer_outer, f1_z0_stringer_outer, f1_y1_trim, f1_z1_trim, clip_z_min=0))
                meshes.append(_handrail_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **hr_kw))
                meshes.append(_baserail_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **br_kw))
                # Spindles: from bottom post face to pitch-change newel face
                meshes.extend(_spindles_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(outer_x, f1_y0_w, f1_z0_w, f1_y1_ext, z_ext, clip_z_min=0))

        # Landing flat stringers — outer endpoints linked to flight stringer extensions
        st2 = STRINGER_THICKNESS / 2
        # Outer corner newel position
        outer_corner_y = landing_y + width
        # Landing stringer endpoints: use newel face when balustrade present, extended position otherwise
        if turn_dir == "left":
            f2_landing_x_end = f2_x0 + hp if render_outer else f2_x0_ext
        else:
            f2_landing_x_start = f2_x0 - hp if render_outer else f2_x0_ext
        # Y-direction landing stringer masters the X stringer: extends through the full X
        # stringer thickness to its rear edge (+st2 past the X stringer centre).
        # Handrail/baserail/spindles still terminate at the newel post face (hp).
        f1_landing_y_start = (f1_y1 + hp) if render_outer else f1_y1_ext
        f1_landing_y_end = outer_corner_y + st2
        # In wall condition, drop landing stringers to align top edge with flight stringers
        landing_z_stringer = landing_z_base if render_outer else (landing_z_base - STRINGER_PITCH_OFFSET)
        if turn_dir == "left":
            meshes.append(_stringer_landing_x(landing_y, f2_x0, inner_x, landing_z_base))
            # Outer landing stringers - Y runs newel-to-newel, X stops flush with Y stringer face
            meshes.append(_stringer_landing_y(outer_x, f1_landing_y_start, f1_landing_y_end, landing_z_stringer))
            meshes.append(_stringer_landing_x(outer_corner_y, f2_landing_x_end, outer_x - st2, landing_z_stringer))
            if render_outer:
                # Add handrails and baserails for landing when balustrade is present
                # Run from newel post face to newel post face to eliminate gaps
                meshes.append(_handrail_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **hr_kw))
                meshes.append(_handrail_landing_x(landing_y + width, f2_x0 + hp, outer_x - hp, landing_z_base, **hr_kw))
                meshes.append(_baserail_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **br_kw))
                meshes.append(_baserail_landing_x(landing_y + width, f2_x0 + hp, outer_x - hp, landing_z_base, **br_kw))
                # Add spindles for landing
                meshes.extend(_spindles_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **sp_kw))
                meshes.extend(_spindles_landing_x(landing_y + width, f2_x0 + hp, outer_x - hp, landing_z_base, **sp_kw))
        else:
            meshes.append(_stringer_landing_x(landing_y, inner_x, f2_x0, landing_z_base))
            # Outer landing stringers - Y runs newel-to-newel, X stops flush with Y stringer face
            meshes.append(_stringer_landing_y(outer_x, f1_landing_y_start, f1_landing_y_end, landing_z_stringer))
            meshes.append(_stringer_landing_x(outer_corner_y, outer_x + st2, f2_landing_x_start, landing_z_stringer))
            if render_outer:
                # Add handrails and baserails for landing when balustrade is present
                # Run from newel post face to newel post face to eliminate gaps
                meshes.append(_handrail_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **hr_kw))
                meshes.append(_handrail_landing_x(landing_y + width, outer_x + hp, f2_x0 - hp, landing_z_base, **hr_kw))
                meshes.append(_baserail_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **br_kw))
                meshes.append(_baserail_landing_x(landing_y + width, outer_x + hp, f2_x0 - hp, landing_z_base, **br_kw))
                # Add spindles for landing
                meshes.extend(_spindles_landing_y(outer_x, f1_y1 + hp, landing_y + width - hp, landing_z_base, **sp_kw))
                meshes.extend(_spindles_landing_x(landing_y + width, outer_x + hp, f2_x0 - hp, landing_z_base, **sp_kw))

        # Flight 2 stringers (notched for threshold, flush with riser back)
        if flight2_treads > 0:
            z_fl = riser_t * rise / (2 * going)
            f2_x1_fl = f2_x1 + (-riser_t / 2 if turn_dir == "left" else riser_t / 2)
            f2_z1_fl = f2_z1 + z_fl
            if turn_dir == "left":
                top_face_x = top_post_x + hp
                c_face_x = corner_x - c_hp
            else:
                top_face_x = top_post_x - hp
                c_face_x = corner_x + c_hp
            if render_inner:
                # Extend/trim start to corner newel face
                dx_h = f2_x1 - f2_x0
                if abs(dx_h) > 1e-9:
                    t_c0 = min(1.0, (c_face_x - f2_x0) / dx_h)
                    f2_x0_ic = f2_x0 + t_c0 * dx_h
                    f2_z0_ic = f2_z0 + t_c0 * (f2_z1 - f2_z0)
                else:
                    f2_x0_ic, f2_z0_ic = f2_x0, f2_z0
                # Trim end at top post face (stringer line)
                dx_s = f2_x1_fl - f2_x0
                f2_x1_c, f2_z1_c = f2_x1_fl, f2_z1_fl
                if abs(dx_s) > 1e-9:
                    t_c = max(0.0, min(1.0, (top_face_x - f2_x0) / dx_s))
                    f2_x1_c = f2_x0 + t_c * dx_s
                    f2_z1_c = f2_z0 + t_c * (f2_z1_fl - f2_z0)
                meshes.append(_stringer_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c))
                # Trim end at top post face (handrail line)
                f2_x1_hr, f2_z1_hr = f2_x1, f2_z1
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (top_face_x - f2_x0) / dx_h))
                    f2_x1_hr = f2_x0 + t_c * dx_h
                    f2_z1_hr = f2_z0 + t_c * (f2_z1 - f2_z0)
                meshes.append(_handrail_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_hr, f2_z1_hr, **hr_kw))
                meshes.append(_baserail_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c, **br_kw))
                meshes.extend(_spindles_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c, **sp_kw))
            else:
                meshes.append(_stringer_flight_x_notched(inner_y, f2_x0, f2_z0, f2_x1_fl, f2_z1_fl, ftf, thresh_back, tread_t))
            if render_outer:
                # Outer flight 2: clipped at pitch-change newel face and top post face
                if turn_dir == "left":
                    out_top_face_x = top_post_x - hp  # top newel +X face (flight approaches from +X)
                    pc2_face_x = f2_x0 - hp  # pitch-change newel +X face
                else:
                    out_top_face_x = top_post_x + hp  # top newel -X face
                    pc2_face_x = f2_x0 + hp  # pitch-change newel -X face
                dx_h = f2_x1 - f2_x0
                f2_x1_oc, f2_z1_oc = f2_x1, f2_z1
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (out_top_face_x - f2_x0) / dx_h))
                    f2_x1_oc = f2_x0 + t_c * dx_h
                    f2_z1_oc = f2_z0 + t_c * (f2_z1 - f2_z0)
                f2_x0_oc, f2_z0_oc = f2_x0, f2_z0
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (pc2_face_x - f2_x0) / dx_h))
                    f2_x0_oc = f2_x0 + t_c * dx_h
                    f2_z0_oc = f2_z0 + t_c * (f2_z1 - f2_z0)
                meshes.append(_stringer_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc))
                meshes.append(_handrail_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **hr_kw))
                meshes.append(_baserail_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **br_kw))
                meshes.extend(_spindles_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **sp_kw))
            else:
                meshes.append(_stringer_flight_x_notched(outer_y, f2_x0_ext, z_ext2, f2_x1_fl, f2_z1_fl, ftf, thresh_back, tread_t))

    # --- Pitched stringers for winder flights ---
    if actual_winders > 0:
        inner_x = corner_x
        outer_x = width - corner_x
        nzs = rise * nosing / going

        # Flight 1
        f1_y0 = flight1_shift_y
        f1_y1 = flight1_treads * going + flight1_shift_y
        f1_z0 = rise + nzs
        f1_z1 = (flight1_treads + 1) * rise + nzs
        bot_face_y = bottom_post_y + hp
        dy1 = f1_y1 - f1_y0
        if flight1_treads > 0:
            if render_inner:
                f1_y0_c, f1_z0_c = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_c = f1_y0 + t_c * dy1
                    f1_z0_c = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer = f1_z0
                # Trim top end at corner newel -Y face
                c_face_y_f1 = corner_y - c_hp
                if abs(dy1) > 1e-9:
                    t_top = max(0.0, min(1.0, (c_face_y_f1 - f1_y0) / dy1))
                    f1_y1_ic = f1_y0 + t_top * dy1
                    f1_z1_ic = f1_z0 + t_top * (f1_z1 - f1_z0)
                else:
                    f1_y1_ic, f1_z1_ic = f1_y1, f1_z1
                meshes.append(_stringer_flight_y(inner_x, f1_y0_stringer, f1_z0_stringer, f1_y1_ic, f1_z1_ic, clip_z_min=0))
                meshes.append(_handrail_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **hr_kw))
                meshes.append(_baserail_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **br_kw))
                meshes.extend(_spindles_flight_y(inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(inner_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))

        # Flight 2 coordinates
        inner_y = landing_y
        outer_y = landing_y + width
        if turn_dir == "left":
            f2_x0 = -winder_offset - nosing - riser_t / 2
            f2_x1 = -(flight2_treads * going) - winder_offset - nosing - riser_t / 2
        else:
            f2_x0 = width + winder_offset + nosing + riser_t / 2
            f2_x1 = width + flight2_treads * going + winder_offset + nosing + riser_t / 2
        f2_z0 = flight2_start_riser * rise + nzs
        f2_z1 = (flight2_start_riser + flight2_treads) * rise + nzs
        z_fl = riser_t * rise / (2 * going)
        f2_x1_fl = f2_x1 + (-riser_t / 2 if turn_dir == "left" else riser_t / 2)
        f2_z1_fl = f2_z1 + z_fl

        # Winder outer stringer geometry (needed by both outer paths)
        outer_corner_y = landing_y + width
        wy_len = abs(outer_corner_y - f1_y1)
        wx_len = abs(outer_x - f2_x0)
        total_path = wy_len + wx_len
        z_winder = f2_z0 - f1_z1
        z_corner = f1_z1 + z_winder * wy_len / total_path if total_path > 1e-9 else f1_z1

        if turn_dir == "left":
            top_face_x = top_post_x + hp
            c_face_x = corner_x - c_hp
        else:
            top_face_x = top_post_x - hp
            c_face_x = corner_x + c_hp

        if flight2_treads > 0:
            if render_inner:
                # Extend/trim start to corner newel face
                dx_h = f2_x1 - f2_x0
                if abs(dx_h) > 1e-9:
                    t_c0 = min(1.0, (c_face_x - f2_x0) / dx_h)
                    f2_x0_ic = f2_x0 + t_c0 * dx_h
                    f2_z0_ic = f2_z0 + t_c0 * (f2_z1 - f2_z0)
                else:
                    f2_x0_ic, f2_z0_ic = f2_x0, f2_z0
                # Trim end at top post face (stringer line)
                dx_s = f2_x1_fl - f2_x0
                f2_x1_c, f2_z1_c = f2_x1_fl, f2_z1_fl
                if abs(dx_s) > 1e-9:
                    t_c = max(0.0, min(1.0, (top_face_x - f2_x0) / dx_s))
                    f2_x1_c = f2_x0 + t_c * dx_s
                    f2_z1_c = f2_z0 + t_c * (f2_z1_fl - f2_z0)
                meshes.append(_stringer_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c))
                # Trim end at top post face (handrail line)
                f2_x1_hr, f2_z1_hr = f2_x1, f2_z1
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (top_face_x - f2_x0) / dx_h))
                    f2_x1_hr = f2_x0 + t_c * dx_h
                    f2_z1_hr = f2_z0 + t_c * (f2_z1 - f2_z0)
                meshes.append(_handrail_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_hr, f2_z1_hr, **hr_kw))
                meshes.append(_baserail_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c, **br_kw))
                meshes.extend(_spindles_flight_x(inner_y, f2_x0_ic, f2_z0_ic, f2_x1_c, f2_z1_c, **sp_kw))
            else:
                meshes.append(_stringer_flight_x_notched(inner_y, f2_x0, f2_z0, f2_x1_fl, f2_z1_fl, ftf, thresh_back, tread_t))

        if render_outer:
            if flight1_treads > 0:
                # Outer flight 1: clipped at bottom and pitch-change newel faces
                f1_y0_oc, f1_z0_oc = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_oc = f1_y0 + t_c * dy1
                    f1_z0_oc = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer_outer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer_outer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer_outer = f1_z0
                meshes.append(_stringer_flight_y(outer_x, f1_y0_stringer_outer, f1_z0_stringer_outer, f1_y1, f1_z1, clip_z_min=0))
                meshes.append(_handrail_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **hr_kw))
                meshes.append(_baserail_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **br_kw))
                meshes.extend(_spindles_flight_y(outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **sp_kw))
            # Winder Y-piece: handrail/baserail/spindles from pitch-change newel to outer corner newel
            # Terminate Y-piece flush with front face of X-piece stringer (upper masters lower)
            st2 = STRINGER_THICKNESS / 2
            dy_w = outer_corner_y - f1_y1
            y_ext = outer_corner_y - st2
            z_y_ext = z_corner - st2 * (z_corner - f1_z1) / dy_w if abs(dy_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_y(outer_x, f1_y1, f1_z1, y_ext, z_y_ext,
                                             clip_z_min=0 if flight1_treads == 0 else None))
            pc1_face_y_end = f1_y1 + hp  # +Y face of pitch-change newel
            oc_face_y = outer_corner_y - hp  # -Y face of outer corner newel
            if abs(dy_w) > 1e-9:
                t_oc_y = (oc_face_y - f1_y1) / dy_w
                z_oc_y = f1_z1 + t_oc_y * (z_corner - f1_z1)
            else:
                z_oc_y = z_corner
            meshes.append(_handrail_flight_y(outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **hr_kw))
            meshes.append(_baserail_flight_y(outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **br_kw))
            meshes.extend(_spindles_flight_y(outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **sp_kw))
            # Winder X-piece: handrail/baserail/spindles from outer corner newel to pitch-change newel
            # X-piece extends to Y-piece outer face so upper flight masters at corner
            x_ext = (outer_x + st2) if turn_dir == "left" else (outer_x - st2)
            dx_w = f2_x0 - outer_x
            z_x_ext = z_corner + (x_ext - outer_x) * (f2_z0 - z_corner) / dx_w if abs(dx_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y, x_ext, z_x_ext, f2_x0, f2_z0))
            if turn_dir == "left":
                oc_face_x = outer_x - hp  # -X face
                pc2_face_x = f2_x0 + hp  # +X face of pitch-change newel at f2_x0
            else:
                oc_face_x = outer_x + hp  # +X face
                pc2_face_x = f2_x0 - hp  # -X face
            if abs(dx_w) > 1e-9:
                t_oc_x = (oc_face_x - outer_x) / dx_w
                z_oc_x = z_corner + t_oc_x * (f2_z0 - z_corner)
                t_pc_x = (pc2_face_x - outer_x) / dx_w
                z_pc_x = z_corner + t_pc_x * (f2_z0 - z_corner)
            else:
                z_oc_x, z_pc_x = z_corner, f2_z0
            meshes.append(_handrail_flight_x(outer_corner_y, oc_face_x, z_oc_x, pc2_face_x, z_pc_x, **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y, oc_face_x, z_oc_x, pc2_face_x, z_pc_x, **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y, oc_face_x, z_oc_x, pc2_face_x, z_pc_x, **sp_kw))
            # Outer flight 2: from pitch-change newel to top post
            if flight2_treads > 0:
                if turn_dir == "left":
                    out_top_face_x = top_post_x - hp
                    pc2_start_x = f2_x0 - hp
                else:
                    out_top_face_x = top_post_x + hp
                    pc2_start_x = f2_x0 + hp
                dx_h = f2_x1 - f2_x0
                f2_x1_oc, f2_z1_oc = f2_x1, f2_z1
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (out_top_face_x - f2_x0) / dx_h))
                    f2_x1_oc = f2_x0 + t_c * dx_h
                    f2_z1_oc = f2_z0 + t_c * (f2_z1 - f2_z0)
                f2_x0_oc, f2_z0_oc = f2_x0, f2_z0
                if abs(dx_h) > 1e-9:
                    t_c = max(0.0, min(1.0, (pc2_start_x - f2_x0) / dx_h))
                    f2_x0_oc = f2_x0 + t_c * dx_h
                    f2_z0_oc = f2_z0 + t_c * (f2_z1 - f2_z0)
                meshes.append(_stringer_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc))
                meshes.append(_handrail_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **hr_kw))
                meshes.append(_baserail_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **br_kw))
                meshes.extend(_spindles_flight_x(outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **sp_kw))
        else:
            # Extend winder corner stringers: upper flight masters lower
            st2 = STRINGER_THICKNESS / 2
            dy_w = outer_corner_y - f1_y1
            y_ext = outer_corner_y - st2
            z_y_ext = z_corner - st2 * (z_corner - f1_z1) / dy_w if abs(dy_w) > 1e-9 else z_corner
            if flight1_treads > 0:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(outer_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))
                meshes.append(_stringer_flight_y(outer_x, f1_y1, f1_z1, y_ext, z_y_ext))
            else:
                # Merge wall extension into winder Y-piece
                yp_slope = (z_corner - f1_z1) / (outer_corner_y - f1_y1) if abs(outer_corner_y - f1_y1) > 1e-9 else 0
                yp_y_start = f1_y1 - WALL_STRINGER_EXTENSION
                yp_z_start = f1_z1 - WALL_STRINGER_EXTENSION * yp_slope
                meshes.append(_stringer_flight_y(outer_x, yp_y_start, yp_z_start, y_ext, z_y_ext, clip_z_min=0))
            x_ext = (outer_x + st2) if turn_dir == "left" else (outer_x - st2)
            dx_w = f2_x0 - outer_x
            z_x_ext = z_corner + (x_ext - outer_x) * (f2_z0 - z_corner) / dx_w if abs(dx_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y, x_ext, z_x_ext, f2_x0, f2_z0))
            if flight2_treads > 0:
                meshes.append(_stringer_flight_x_notched(outer_y, f2_x0, f2_z0, f2_x1_fl, f2_z1_fl, ftf, thresh_back, tread_t))

    # --- Newel posts (top = 150mm above highest abutting handrail) ---
    NEWEL_CAP = 150.0
    hr_rise = p["handrail_rise"]
    nzs_hr = rise * nosing / going
    inner_x = corner_x
    outer_x = width - corner_x
    outer_y_pos = landing_y + width

    # Inner newel posts
    if render_inner:
        if flight1_treads > 0:
            hr_bot = rise + nzs_hr + hr_rise
            bot_h = hr_bot + NEWEL_CAP
            meshes.append(_box_mesh(inner_x, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355"))
        hr_c_f1 = (flight1_treads + 1) * rise + nzs_hr + hr_rise
        hr_c_f2 = flight2_start_riser * rise + nzs_hr + hr_rise
        c_h = max(hr_c_f1, hr_c_f2) + NEWEL_CAP
        meshes.append(_box_mesh(inner_x, landing_y, c_h / 2, c_ns, c_ns, c_h, "#8B7355"))
        if flight2_treads > 0:
            # Top newel extends FROM cutting plane (150mm below stringer bottom) UPWARD
            pitch_line_top = (flight2_start_riser + flight2_treads) * rise + nzs_hr
            newel_bottom = pitch_line_top - 400.0
            newel_top = pitch_line_top + hr_rise + NEWEL_CAP
            top_h = newel_top - newel_bottom
            top_z_center = (newel_bottom + newel_top) / 2
            meshes.append(_box_mesh(top_post_x, landing_y, top_z_center, ns, ns, top_h, "#8B7355"))
    else:
        # Wall condition on inner side: add stub newel at corner (no stringers)
        # Stub: 50mm below F1 stringer bottom, 50mm above F2 stringer top
        pitch_f1 = (flight1_treads + 1) * rise + nzs_hr
        pitch_f2 = flight2_start_riser * rise + nzs_hr
        f1_stringer_bottom = pitch_f1 - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
        f2_stringer_top    = pitch_f2 + STRINGER_PITCH_OFFSET
        stub_bottom = f1_stringer_bottom - 50.0
        stub_top    = f2_stringer_top    + 50.0
        stub_h = stub_top - stub_bottom
        stub_z_center = (stub_top + stub_bottom) / 2
        meshes.append(_box_mesh(inner_x, landing_y, stub_z_center, ns, ns, stub_h, "#8B7355"))
        # Note: Stub stringers removed - they were causing green artifacts

    # Outer newel posts (bottom, pitch-change at f1_y1, outer corner, pitch-change at f2_x0, top)
    if render_outer:
        nzs_w = rise * nosing / going
        if flight1_treads > 0:
            hr_bot = rise + nzs_w + hr_rise
            bot_h = hr_bot + NEWEL_CAP
            meshes.append(_box_mesh(outer_x, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355"))
        # Pitch-change newel where flight 1 meets winder/landing on outer wall
        f1_y1_val = flight1_treads * going + flight1_shift_y
        hr_pc1 = (flight1_treads + 1) * rise + nzs_w + hr_rise
        pc1_h = hr_pc1 + NEWEL_CAP
        meshes.append(_box_mesh(outer_x, f1_y1_val, pc1_h / 2, ns, ns, pc1_h, "#8B7355"))
        # Outer corner newel (where Y-run meets X-run)
        oc_hr = max(hr_pc1, flight2_start_riser * rise + nzs_w + hr_rise)
        oc_h = oc_hr + NEWEL_CAP
        meshes.append(_box_mesh(outer_x, outer_y_pos, oc_h / 2, ns, ns, oc_h, "#8B7355"))
        # Pitch-change newel where winder/landing meets flight 2 on outer wall
        f2_x0_val = (-winder_offset - nosing - riser_t / 2) if turn_dir == "left" \
            else (width + winder_offset + nosing + riser_t / 2)
        hr_pc2 = flight2_start_riser * rise + nzs_w + hr_rise
        pc2_h = hr_pc2 + NEWEL_CAP
        meshes.append(_box_mesh(f2_x0_val, outer_y_pos, pc2_h / 2, ns, ns, pc2_h, "#8B7355"))
        # Top newel - extends FROM cutting plane (150mm below stringer bottom) UPWARD
        if flight2_treads > 0:
            pitch_line_top = (flight2_start_riser + flight2_treads) * rise + nzs_w
            newel_bottom = pitch_line_top - 400.0
            newel_top = pitch_line_top + hr_rise + NEWEL_CAP
            top_h = newel_top - newel_bottom
            top_z_center = (newel_bottom + newel_top) / 2
            meshes.append(_box_mesh(top_post_x, outer_y_pos, top_z_center, ns, ns, top_h, "#8B7355"))

    # --- Stub newels for wall conditions (single winder) ---
    # Same pattern as the double-winder: in wall condition there are no
    # full-height newels to terminate stringers against, so add short stubs
    # at each stringer termination point.
    if not render_inner or not render_outer:
        nzs_w = rise * nosing / going
        inner_y_val = landing_y

        def _add_stub_sw(x, y, z_bot, z_top, name):
            h = z_top - z_bot
            if h <= 0:
                return
            meshes.append(_box_mesh(x, y, (z_top + z_bot) / 2, ns, ns, h, "#8B7355",
                                    name=name, ifc_type="newel"))

        # Bottom of Flight 1
        if flight1_treads > 0:
            f1_pitch_bot = rise + nzs_hr
            f1_str_bot = f1_pitch_bot - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            stub_bot = max(0.0, f1_str_bot - 50.0)
            stub_top = f1_pitch_bot + STRINGER_PITCH_OFFSET + 50.0
            if not render_inner:
                _add_stub_sw(inner_x, bottom_post_y, stub_bot, stub_top,
                             "Inner Bottom Stub Newel")
            if not render_outer:
                _add_stub_sw(outer_x, bottom_post_y, stub_bot, stub_top,
                             "Outer Bottom Stub Newel")

        # Top of Flight 2 — terminates the notched stringers at the threshold
        if flight2_treads > 0:
            pitch_top = (flight2_start_riser + flight2_treads) * rise + nzs_hr
            f2_str_bot_top = pitch_top - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            stub_bot = f2_str_bot_top - 50.0
            stub_top = ftf + STRINGER_PITCH_OFFSET + 50.0
            if not render_inner:
                _add_stub_sw(top_post_x, inner_y_val, stub_bot, stub_top,
                             "Inner Top Stub Newel")
            if not render_outer:
                _add_stub_sw(top_post_x, outer_y_pos, stub_bot, stub_top,
                             "Outer Top Stub Newel")

        # Outer landing corners for flat-landing turns
        if not render_outer and actual_winders == 0:
            landing_z_val = winder_start_riser * rise
            f1_y1_val = flight1_treads * going + flight1_shift_y
            pitch_f1_top = (flight1_treads + 1) * rise + nzs_w
            f1_str_bot = pitch_f1_top - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            landing_str_top = landing_z_val + STRINGER_DROP + STRINGER_PITCH_OFFSET
            _add_stub_sw(outer_x, f1_y1_val, f1_str_bot - 50.0,
                         landing_str_top + 50.0, "Outer Corner 1 Stub Newel")
            _add_stub_sw(outer_x, outer_y_pos, f1_str_bot - 50.0,
                         landing_str_top + 50.0, "Outer Corner 1 Rear Stub Newel")

            f2_x0_val = (-winder_offset - nosing - riser_t / 2) if turn_dir == "left" \
                else (width + winder_offset + nosing + riser_t / 2)
            pitch_f2_bot = flight2_start_riser * rise + nzs_w
            f2_str_top_bot = pitch_f2_bot + STRINGER_PITCH_OFFSET
            _add_stub_sw(f2_x0_val, outer_y_pos,
                         landing_str_top - STRINGER_HEIGHT - 50.0,
                         f2_str_top_bot + 50.0, "Outer Corner 2 Stub Newel")

    return meshes




def _preview_y_shaped(p):
    """Y-shaped stair: lower flight (Flight 1, +Y) rises to a flat landing,
    then two mirrored upper flights depart — Flight 2 going -X from the left
    edge and Flight 3 going +X from the right edge. Always a flat landing;
    no winders. Three independent balustrade zones, viewed from the bottom
    tread: left_condition governs F1-left + F2-inner; right_condition governs
    F1-right + F3-inner; front_condition governs F2-outer + landing rear +
    F3-outer (the full back edge at y=outer_corner_y).

    The landing overhangs F1's top riser by the nosing depth (landing front
    edge at corner_y - nosing), matching the L-shape flat-landing treatment.
    Internal corners use stub newels in wall mode, per the L-shape pattern."""
    meshes = []
    width = p["stair_width"] - STRINGER_THICKNESS
    going = p["going"]
    rise = p["rise"]
    tread_t = p["tread_thickness"]
    riser_t = p["riser_thickness"]
    nosing = p["nosing"]
    num_treads = p["num_treads"]

    hr_kw = {"hr_width": p["handrail_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"]}
    br_kw = {"br_width": p["baserail_width"], "br_height": p["baserail_height"]}
    sp_kw = {"spindle_size": p["spindle_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"], "br_height": p["baserail_height"]}

    render_left = p["left_condition"] == "balustrade"
    render_right = p["right_condition"] == "balustrade"
    render_front = p.get("front_condition", p.get("rear_condition", "balustrade")) == "balustrade"

    # ── Flight distribution ───────────────────────────────────────────────
    straight_treads = num_treads - 1
    f1_ov, f2_ov = p.get("flight1_steps", -1), p.get("flight2_steps", -1)
    if f1_ov >= 0 and f2_ov >= 0 and f1_ov + f2_ov == straight_treads:
        flight1_treads = f1_ov
        flight2_treads = f2_ov
    else:
        flight1_treads = straight_treads // 2
        flight2_treads = straight_treads - flight1_treads
    flight2_treads = max(0, flight2_treads)
    flight1_treads = max(0, flight1_treads)

    ns = p["newel_size"]
    hp = ns / 2.0
    nzs = rise * nosing / going
    riser_h = rise - tread_t
    bottom_post_y = -nosing

    # ── Key levels and positions ──────────────────────────────────────────
    landing_riser = flight1_treads + 1
    flight2_start_riser = flight1_treads + 2
    corner_y = flight1_treads * going           # Y of F1 top riser
    landing_y = corner_y - nosing               # landing front edge (nosing overhang)
    outer_corner_y = landing_y + width          # Y of landing back edge
    landing_z = landing_riser * rise - tread_t
    landing_z_base = landing_riser * rise
    ftf = (num_treads + 1) * rise
    land_cy = landing_y + width / 2             # landing / upper flight centre Y

    # ── Flight 1 treads and risers (+Y) ───────────────────────────────────
    for i in range(flight1_treads):
        tread_y = i * going - nosing
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 1 Tread {i+1}", ifc_type="tread",
        ))
    for i in range(flight1_treads + 1):
        if riser_t > 0:
            meshes.append(_box_mesh(
                width / 2, i * going + riser_t / 2, i * rise + riser_h / 2,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 1 Riser {i+1}", ifc_type="riser",
            ))

    # ── Landing ───────────────────────────────────────────────────────────
    # Front edge at landing_y (overhangs F1 top riser by nosing).
    ext = nosing + riser_t
    meshes.append(_box_mesh(
        width / 2, land_cy, landing_z + tread_t / 2,
        width + 2 * ext, width, tread_t, "#c8a87c",
        name="Landing", ifc_type="landing",
    ))

    # ── Upper flight geometry (shared by F2 and F3) ───────────────────────
    flight2_shift = nosing + riser_t / 2
    f2_z0 = flight2_start_riser * rise + nzs
    f2_z1 = (flight2_start_riser + flight2_treads) * rise + nzs
    z_fl = riser_t * rise / (2 * going)

    f2L_x0 = -(nosing + riser_t / 2)
    f2L_x1 = -(flight2_treads * going + nosing + riser_t / 2)
    f2R_x0 = width + nosing + riser_t / 2
    f2R_x1 = width + flight2_treads * going + nosing + riser_t / 2

    # ── Flight 2 treads and risers (-X) ───────────────────────────────────
    for i in range(flight2_treads):
        tread_z = (flight2_start_riser + i) * rise - tread_t
        tread_x = -(i * going) - going / 2 + nosing / 2 - flight2_shift
        meshes.append(_box_mesh(
            tread_x, land_cy, tread_z + tread_t / 2,
            going + nosing + riser_t, width, tread_t, "#c8a87c",
            name=f"Flight 2 Tread {i+1}", ifc_type="tread",
        ))
    if riser_t > 0:
        for i in range(flight2_treads + 1):
            riser_z = (flight2_start_riser + i - 1) * rise + riser_h / 2
            riser_x = -(i * going + nosing + riser_t / 2)
            meshes.append(_box_mesh(
                riser_x, land_cy, riser_z,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 2 Riser {i+1}", ifc_type="riser",
            ))

    # ── Flight 3 treads and risers (+X, mirror of Flight 2) ───────────────
    for i in range(flight2_treads):
        tread_z = (flight2_start_riser + i) * rise - tread_t
        tread_x = width + i * going + going / 2 - nosing / 2 + flight2_shift
        meshes.append(_box_mesh(
            tread_x, land_cy, tread_z + tread_t / 2,
            going + nosing + riser_t, width, tread_t, "#c8a87c",
            name=f"Flight 3 Tread {i+1}", ifc_type="tread",
        ))
    if riser_t > 0:
        for i in range(flight2_treads + 1):
            riser_z = (flight2_start_riser + i - 1) * rise + riser_h / 2
            riser_x = width + i * going + nosing + riser_t / 2
            meshes.append(_box_mesh(
                riser_x, land_cy, riser_z,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 3 Riser {i+1}", ifc_type="riser",
            ))

    # ── Threshold strips at top of each upper flight ──────────────────────
    threshold_d = p["threshold_depth"]
    thresh_front_L = -(flight2_treads * going) + nosing
    thresh_back_L = thresh_front_L - threshold_d
    thresh_front_R = width + flight2_treads * going - nosing
    thresh_back_R = thresh_front_R + threshold_d
    meshes.append(_box_mesh(
        (thresh_front_L + thresh_back_L) / 2, land_cy, ftf - tread_t / 2,
        threshold_d, width, tread_t, "#c8a87c",
        name="Flight 2 Threshold", ifc_type="threshold",
    ))
    meshes.append(_box_mesh(
        (thresh_front_R + thresh_back_R) / 2, land_cy, ftf - tread_t / 2,
        threshold_d, width, tread_t, "#c8a87c",
        name="Flight 3 Threshold", ifc_type="threshold",
    ))

    # ── Stringer / balustrade setup ───────────────────────────────────────
    st2 = STRINGER_THICKNESS / 2
    NEWEL_CAP = 150.0
    hr_rise = p["handrail_rise"]
    land_top = landing_z_base + STRINGER_DROP
    z_ext = land_top - STRINGER_PITCH_OFFSET

    # F1 pitch-line coordinates
    f1_y0 = 0.0
    f1_y1 = flight1_treads * going
    f1_z0 = rise + nzs
    f1_z1 = (flight1_treads + 1) * rise + nzs
    dy1 = f1_y1 - f1_y0
    bot_face_y = bottom_post_y + hp

    def _clip_y(y0, z0, y1, z1, face):
        dy = y1 - y0
        if abs(dy) < 1e-9:
            return y0, z0
        t = max(0.0, min(1.0, (face - y0) / dy))
        return y0 + t * dy, z0 + t * (z1 - z0)

    def _clip_x(x0, z0, x1, z1, face):
        dx = x1 - x0
        if abs(dx) < 1e-9:
            return x0, z0
        t = max(0.0, min(1.0, (face - x0) / dx))
        return x0 + t * dx, z0 + t * (z1 - z0)

    # ── Flight 1 stringers and balustrade ─────────────────────────────────
    if flight1_treads > 0:
        # Top trim at inner corner newel face (newel is at landing_y)
        pc_face_y = landing_y + hp
        f1_y1_trim, f1_z1_trim = _clip_y(f1_y0, f1_z0, f1_y1, f1_z1, pc_face_y)
        f1_y0_c, f1_z0_c = _clip_y(f1_y0, f1_z0, f1_y1, f1_z1, bot_face_y)
        f1_y0_str, f1_z0_str = _clip_y(f1_y0, f1_z0, f1_y1, f1_z1, bot_face_y)
        slope_f1 = (f1_z1 - f1_z0) / dy1 if abs(dy1) > 1e-9 else 0
        f1_y1_ext = f1_y1 + (z_ext - f1_z1) * dy1 / (f1_z1 - f1_z0) if abs(f1_z1 - f1_z0) > 1e-9 else f1_y1

        for x_pos, render, side in ((0.0, render_left, "Left"),
                                    (width, render_right, "Right")):
            if render:
                meshes.append(_stringer_flight_y(x_pos, f1_y0_str, f1_z0_str,
                                                 f1_y1_trim, f1_z1_trim,
                                                 name=f"{side} Stringer F1", clip_z_min=0))
                meshes.append(_handrail_flight_y(x_pos, f1_y0_c, f1_z0_c,
                                                 f1_y1_trim, f1_z1_trim,
                                                 name=f"{side} Handrail F1", **hr_kw))
                meshes.append(_baserail_flight_y(x_pos, f1_y0_c, f1_z0_c,
                                                 f1_y1_trim, f1_z1_trim,
                                                 name=f"{side} Baserail F1", **br_kw))
                meshes.extend(_spindles_flight_y(x_pos, f1_y0_c, f1_z0_c,
                                                 f1_y1_trim, f1_z1_trim,
                                                 name_prefix=f"{side} Spindle F1", **sp_kw))
            else:
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * slope_f1
                meshes.append(_stringer_flight_y(x_pos, f1_y0_w, f1_z0_w,
                                                 f1_y1_ext, z_ext,
                                                 name=f"{side} Stringer F1", clip_z_min=0))

    # ── Upper flight stringers and balustrade ─────────────────────────────
    if flight2_treads > 0:
        f2L_x1_fl = f2L_x1 - riser_t / 2
        f2L_z1_fl = f2_z1 + z_fl
        f2R_x1_fl = f2R_x1 + riser_t / 2
        f2R_z1_fl = f2_z1 + z_fl

        # Newel face positions — inner corner newels are at x=0 and x=width,
        # outer corner newels are also at x=0 and x=width (on outer_corner_y).
        c_face_x_L = -hp              # inner corner newel -X face
        c_face_x_R = width + hp       # inner corner newel +X face
        top_face_x_L = thresh_front_L + hp
        top_face_x_R = thresh_front_R - hp
        # Outer corner newel faces (no separate pitch-change newels on rear edge)
        oc_face_x_L = -hp             # left outer corner newel -X face
        oc_face_x_R = width + hp      # right outer corner newel +X face

        # ══ Flight 2 (left upper, -X) ══
        # Inner side (y=landing_y): left_condition zone
        f2L_x0_ic, f2L_z0_ic = _clip_x(f2L_x0, f2_z0, f2L_x1, f2_z1, c_face_x_L)
        f2L_x1_ic, f2L_z1_ic = _clip_x(f2L_x0, f2_z0, f2L_x1_fl, f2L_z1_fl, top_face_x_L)
        f2L_x1_hr, f2L_z1_hr = _clip_x(f2L_x0, f2_z0, f2L_x1, f2_z1, top_face_x_L)
        if render_left:
            meshes.append(_stringer_flight_x(landing_y, f2L_x0_ic, f2L_z0_ic,
                                             f2L_x1_ic, f2L_z1_ic,
                                             name="Flight 2 Inner Stringer"))
            meshes.append(_handrail_flight_x(landing_y, f2L_x0_ic, f2L_z0_ic,
                                             f2L_x1_hr, f2L_z1_hr,
                                             name="Flight 2 Inner Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(landing_y, f2L_x0_ic, f2L_z0_ic,
                                             f2L_x1_ic, f2L_z1_ic,
                                             name="Flight 2 Inner Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(landing_y, f2L_x0_ic, f2L_z0_ic,
                                             f2L_x1_ic, f2L_z1_ic,
                                             name_prefix="Flight 2 Inner Spindle", **sp_kw))
        else:
            meshes.append(_stringer_flight_x_notched(landing_y, f2L_x0_ic, f2L_z0_ic,
                                                     f2L_x1_fl, f2L_z1_fl, ftf,
                                                     thresh_back_L, tread_t,
                                                     name="Flight 2 Inner Stringer"))

        # Outer side (y=outer_corner_y): rear_condition zone
        # Stringers stop at outer corner newel faces — no overlapping joints
        if render_front:
            f2L_x0_oc, f2L_z0_oc = _clip_x(f2L_x0, f2_z0, f2L_x1, f2_z1, oc_face_x_L)
            f2L_x1_oc, f2L_z1_oc = _clip_x(f2L_x0, f2_z0, f2L_x1, f2_z1, top_face_x_L - 2 * hp)
            meshes.append(_stringer_flight_x(outer_corner_y, f2L_x0_oc, f2L_z0_oc,
                                             f2L_x1_oc, f2L_z1_oc,
                                             name="Flight 2 Outer Stringer"))
            meshes.append(_handrail_flight_x(outer_corner_y, f2L_x0_oc, f2L_z0_oc,
                                             f2L_x1_oc, f2L_z1_oc,
                                             name="Flight 2 Outer Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y, f2L_x0_oc, f2L_z0_oc,
                                             f2L_x1_oc, f2L_z1_oc,
                                             name="Flight 2 Outer Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y, f2L_x0_oc, f2L_z0_oc,
                                             f2L_x1_oc, f2L_z1_oc,
                                             name_prefix="Flight 2 Outer Spindle", **sp_kw))
        else:
            # Wall mode: start at outer corner newel face on the pitch line.
            # Same pitch as balustrade mode — only the profile differs (notched).
            f2L_x0_w, f2L_z0_w = _clip_x(f2L_x0, f2_z0, f2L_x1, f2_z1, oc_face_x_L)
            meshes.append(_stringer_flight_x_notched(outer_corner_y, f2L_x0_w, f2L_z0_w,
                                                     f2L_x1_fl, f2L_z1_fl, ftf,
                                                     thresh_back_L, tread_t,
                                                     name="Flight 2 Outer Stringer"))

        # ══ Flight 3 (right upper, +X, mirror of Flight 2) ══
        # Inner side (y=landing_y): right_condition zone
        f2R_x0_ic, f2R_z0_ic = _clip_x(f2R_x0, f2_z0, f2R_x1, f2_z1, c_face_x_R)
        f2R_x1_ic, f2R_z1_ic = _clip_x(f2R_x0, f2_z0, f2R_x1_fl, f2R_z1_fl, top_face_x_R)
        f2R_x1_hr, f2R_z1_hr = _clip_x(f2R_x0, f2_z0, f2R_x1, f2_z1, top_face_x_R)
        if render_right:
            meshes.append(_stringer_flight_x(landing_y, f2R_x0_ic, f2R_z0_ic,
                                             f2R_x1_ic, f2R_z1_ic,
                                             name="Flight 3 Inner Stringer"))
            meshes.append(_handrail_flight_x(landing_y, f2R_x0_ic, f2R_z0_ic,
                                             f2R_x1_hr, f2R_z1_hr,
                                             name="Flight 3 Inner Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(landing_y, f2R_x0_ic, f2R_z0_ic,
                                             f2R_x1_ic, f2R_z1_ic,
                                             name="Flight 3 Inner Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(landing_y, f2R_x0_ic, f2R_z0_ic,
                                             f2R_x1_ic, f2R_z1_ic,
                                             name_prefix="Flight 3 Inner Spindle", **sp_kw))
        else:
            meshes.append(_stringer_flight_x_notched(landing_y, f2R_x0_ic, f2R_z0_ic,
                                                     f2R_x1_fl, f2R_z1_fl, ftf,
                                                     thresh_back_R, tread_t,
                                                     name="Flight 3 Inner Stringer"))

        # Outer side (y=outer_corner_y): rear_condition zone
        if render_front:
            f2R_x0_oc, f2R_z0_oc = _clip_x(f2R_x0, f2_z0, f2R_x1, f2_z1, oc_face_x_R)
            f2R_x1_oc, f2R_z1_oc = _clip_x(f2R_x0, f2_z0, f2R_x1, f2_z1, top_face_x_R + 2 * hp)
            meshes.append(_stringer_flight_x(outer_corner_y, f2R_x0_oc, f2R_z0_oc,
                                             f2R_x1_oc, f2R_z1_oc,
                                             name="Flight 3 Outer Stringer"))
            meshes.append(_handrail_flight_x(outer_corner_y, f2R_x0_oc, f2R_z0_oc,
                                             f2R_x1_oc, f2R_z1_oc,
                                             name="Flight 3 Outer Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y, f2R_x0_oc, f2R_z0_oc,
                                             f2R_x1_oc, f2R_z1_oc,
                                             name="Flight 3 Outer Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y, f2R_x0_oc, f2R_z0_oc,
                                             f2R_x1_oc, f2R_z1_oc,
                                             name_prefix="Flight 3 Outer Spindle", **sp_kw))
        else:
            # Wall mode: start at outer corner newel face on the pitch line.
            f2R_x0_w, f2R_z0_w = _clip_x(f2R_x0, f2_z0, f2R_x1, f2_z1, oc_face_x_R)
            meshes.append(_stringer_flight_x_notched(outer_corner_y, f2R_x0_w, f2R_z0_w,
                                                     f2R_x1_fl, f2R_z1_fl, ftf,
                                                     thresh_back_R, tread_t,
                                                     name="Flight 3 Outer Stringer"))

    # ── Landing back-edge balustrade ──────────────────────────────────────
    # Spans between outer corner newel faces. The landing rear stringer is
    # the master: it extends to the newel centres (x=0 and x=width), and the
    # F2/F3 outer stringers stop at its ends (at the newel faces).
    if render_front:
        rear_x0 = hp            # right face of left outer corner newel
        rear_x1 = width - hp    # left face of right outer corner newel
        meshes.append(_stringer_landing_x(outer_corner_y, rear_x0, rear_x1, landing_z_base,
                                          name="Landing Rear Stringer"))
        meshes.append(_handrail_landing_x(outer_corner_y, rear_x0, rear_x1, landing_z_base,
                                          name="Landing Rear Handrail", **hr_kw))
        meshes.append(_baserail_landing_x(outer_corner_y, rear_x0, rear_x1, landing_z_base,
                                          name="Landing Rear Baserail", **br_kw))
        meshes.extend(_spindles_landing_x(outer_corner_y, rear_x0, rear_x1, landing_z_base,
                                          name_prefix="Landing Rear Spindle", **sp_kw))
    else:
        # Wall mode: span full width to abut flight stringers at corner points
        rear_x0 = 0.0
        rear_x1 = float(width)
        meshes.append(_stringer_landing_x(outer_corner_y, rear_x0, rear_x1, landing_z_base,
                                          name="Landing Rear Stringer"))

    # ── Newel posts ───────────────────────────────────────────────────────
    # Bottom posts (foot of F1) — left/right zones
    if flight1_treads > 0:
        hr_bot = rise + nzs + hr_rise
        bot_h = hr_bot + NEWEL_CAP
        if render_left:
            meshes.append(_box_mesh(0, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355",
                                    name="Left Bottom Newel", ifc_type="newel"))
        if render_right:
            meshes.append(_box_mesh(width, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355",
                                    name="Right Bottom Newel", ifc_type="newel"))

    # Inner corner posts at (0, landing_y) and (width, landing_y).
    # These serve as both the F1 pitch-change newels and the F2/F3 inner
    # corner newels — one post per corner, not two.
    # Balustrade mode: full-height newel. Wall mode: stub newel (L-shape pattern).
    hr_inner = max((flight1_treads + 1) * rise, flight2_start_riser * rise) + nzs + hr_rise
    inner_h = hr_inner + NEWEL_CAP

    # Left inner corner (x=0, landing_y) — full newel in balustrade mode.
    # Wall mode: no newel; stringers abut at the corner.
    if render_left:
        meshes.append(_box_mesh(0, landing_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Left Inner Corner Newel", ifc_type="newel"))

    # Right inner corner (x=width, landing_y)
    if render_right:
        meshes.append(_box_mesh(width, landing_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Right Inner Corner Newel", ifc_type="newel"))

    # Outer corner posts at (0, outer_corner_y) and (width, outer_corner_y)
    # — front_condition zone. Full newels in balustrade mode; none in wall mode.
    oc_hr = max((flight1_treads + 1) * rise + nzs + hr_rise,
                flight2_start_riser * rise + nzs + hr_rise)
    oc_h = oc_hr + NEWEL_CAP
    if render_front:
        meshes.append(_box_mesh(0, outer_corner_y, oc_h / 2, ns, ns, oc_h, "#8B7355",
                                name="Left Outer Corner Newel", ifc_type="newel"))
        meshes.append(_box_mesh(width, outer_corner_y, oc_h / 2, ns, ns, oc_h, "#8B7355",
                                name="Right Outer Corner Newel", ifc_type="newel"))

    # Top posts at end of each upper flight
    if flight2_treads > 0:
        pitch_top = (flight2_start_riser + flight2_treads) * rise + nzs
        newel_bot = pitch_top - 400.0
        newel_top_z = pitch_top + hr_rise + NEWEL_CAP
        top_h = newel_top_z - newel_bot
        top_zc = (newel_bot + newel_top_z) / 2
        # Inner top posts — left/right zones
        if render_left:
            meshes.append(_box_mesh(thresh_front_L, landing_y, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 2 Inner Top Newel", ifc_type="newel"))
        if render_right:
            meshes.append(_box_mesh(thresh_front_R, landing_y, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 3 Inner Top Newel", ifc_type="newel"))
        # Outer top posts — rear zone
        if render_front:
            meshes.append(_box_mesh(thresh_front_L, outer_corner_y, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 2 Outer Top Newel", ifc_type="newel"))
            meshes.append(_box_mesh(thresh_front_R, outer_corner_y, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 3 Outer Top Newel", ifc_type="newel"))

    return meshes




def _preview_inverted_y(p):
    """Inverted Y-shaped stair: two lower flights (Flight 1L going +X from the
    left, Flight 1R going -X from the right) converge at a square landing,
    then a single upper flight (Flight 2) heads up in +Y from the landing's
    back edge. Always a flat landing; no winders.

    Three independent balustrade zones, viewed from the front (the lower
    flight entry side):
      left_condition  — F1L back edge (y=outer_corner_y) + F2 left edge (x=0)
      right_condition — F1R back edge (y=outer_corner_y) + F2 right edge (x=width)
      front_condition — F1L front edge + landing front edge + F1R front edge
                        (all at y=landing_y)"""
    meshes = []
    width = p["stair_width"] - STRINGER_THICKNESS
    going = p["going"]
    rise = p["rise"]
    tread_t = p["tread_thickness"]
    riser_t = p["riser_thickness"]
    nosing = p["nosing"]
    num_treads = p["num_treads"]

    hr_kw = {"hr_width": p["handrail_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"]}
    br_kw = {"br_width": p["baserail_width"], "br_height": p["baserail_height"]}
    sp_kw = {"spindle_size": p["spindle_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"], "br_height": p["baserail_height"]}

    render_left = p["left_condition"] == "balustrade"
    render_right = p["right_condition"] == "balustrade"
    render_front = p.get("front_condition", p.get("rear_condition", "balustrade")) == "balustrade"

    # ── Flight distribution ───────────────────────────────────────────────
    # F1L and F1R are mirrored alternatives (like F2/F3 in the regular Y).
    # Walking path: F1L (or F1R) + landing + F2 = num_treads.
    straight_treads = num_treads - 1
    f1_ov, f2_ov = p.get("flight1_steps", -1), p.get("flight2_steps", -1)
    if f1_ov >= 0 and f2_ov >= 0 and f1_ov + f2_ov == straight_treads:
        flight1_treads = f1_ov
        flight2_treads = f2_ov
    else:
        flight1_treads = straight_treads // 2
        flight2_treads = straight_treads - flight1_treads
    flight1_treads = max(0, flight1_treads)
    flight2_treads = max(0, flight2_treads)

    ns = p["newel_size"]
    hp = ns / 2.0
    nzs = rise * nosing / going
    riser_h = rise - tread_t

    # ── Key levels and positions ──────────────────────────────────────────
    landing_riser = flight1_treads + 1
    flight2_start_riser = flight1_treads + 2
    # Landing occupies Y from landing_y to outer_corner_y, X from 0 to width.
    # F1L/F1R approach from ±X at the same Y range as the landing.
    # F2 departs from the back edge (outer_corner_y) going +Y.
    landing_y = 0.0                          # landing front edge (reference)
    outer_corner_y = landing_y + width       # landing back edge
    land_cy = landing_y + width / 2          # landing / F1L / F1R centre Y
    landing_z = landing_riser * rise - tread_t
    landing_z_base = landing_riser * rise
    ftf = (num_treads + 1) * rise

    ext = nosing + riser_t
    st2 = STRINGER_THICKNESS / 2
    NEWEL_CAP = 150.0
    hr_rise = p["handrail_rise"]
    land_top = landing_z_base + STRINGER_DROP
    z_ext = land_top - STRINGER_PITCH_OFFSET

    # ── F1L: lower left flight, going +X towards landing at x=0 ───────────
    # Rises from z=0 at far left to z=landing_z at the landing edge.
    # Riser i centre: x = -flight1_treads*going + i*going + riser_t/2
    # Tread i front edge: x = -flight1_treads*going + i*going - nosing
    f1L_x_start = -flight1_treads * going     # front face of riser 0

    for i in range(flight1_treads):
        tread_x = f1L_x_start + i * going - nosing   # front edge
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            tread_x + tread_length / 2, land_cy, tread_z + tread_t / 2,
            tread_length, width, tread_t, "#c8a87c",
            name=f"Flight 1L Tread {i+1}", ifc_type="tread",
        ))
    for i in range(flight1_treads + 1):
        if riser_t > 0:
            riser_x = f1L_x_start + i * going + riser_t / 2
            meshes.append(_box_mesh(
                riser_x, land_cy, i * rise + riser_h / 2,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 1L Riser {i+1}", ifc_type="riser",
            ))

    # ── F1R: lower right flight, going -X towards landing at x=width ──────
    # Mirror of F1L. Riser i centre: x = width + flight1_treads*going - i*going - riser_t/2
    f1R_x_start = width + flight1_treads * going  # front face of riser 0 (at +X side)

    for i in range(flight1_treads):
        tread_x = f1R_x_start - i * going + nosing   # front edge (at +X side)
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            tread_x - tread_length / 2, land_cy, tread_z + tread_t / 2,
            tread_length, width, tread_t, "#c8a87c",
            name=f"Flight 1R Tread {i+1}", ifc_type="tread",
        ))
    for i in range(flight1_treads + 1):
        if riser_t > 0:
            riser_x = f1R_x_start - i * going - riser_t / 2
            meshes.append(_box_mesh(
                riser_x, land_cy, i * rise + riser_h / 2,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 1R Riser {i+1}", ifc_type="riser",
            ))

    # ── Landing ───────────────────────────────────────────────────────────
    meshes.append(_box_mesh(
        width / 2, land_cy, landing_z + tread_t / 2,
        width + 2 * ext, width, tread_t, "#c8a87c",
        name="Landing", ifc_type="landing",
    ))

    # ── F2: upper flight, going +Y from landing back edge ─────────────────
    # Riser i centre: y = outer_corner_y + i*going + riser_t/2
    # Tread i front edge: y = outer_corner_y + i*going - nosing
    for i in range(flight2_treads):
        tread_y = outer_corner_y + i * going - nosing
        tread_z = (flight2_start_riser + i) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 2 Tread {i+1}", ifc_type="tread",
        ))
    for i in range(flight2_treads + 1):
        if riser_t > 0:
            riser_y = outer_corner_y + i * going + riser_t / 2
            riser_z = (flight2_start_riser + i - 1) * rise + riser_h / 2
            meshes.append(_box_mesh(
                width / 2, riser_y, riser_z,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 2 Riser {i+1}", ifc_type="riser",
            ))

    # ── Threshold at top of F2 ────────────────────────────────────────────
    threshold_d = p["threshold_depth"]
    thresh_front = outer_corner_y + flight2_treads * going - nosing
    thresh_back = thresh_front + threshold_d
    meshes.append(_box_mesh(
        width / 2, (thresh_front + thresh_back) / 2, ftf - tread_t / 2,
        width, threshold_d, tread_t, "#c8a87c",
        name="Flight 2 Threshold", ifc_type="threshold",
    ))

    # ── Stringer / balustrade helpers ─────────────────────────────────────
    def _clip_x(x0, z0, x1, z1, face):
        dx = x1 - x0
        if abs(dx) < 1e-9:
            return x0, z0
        t = max(0.0, min(1.0, (face - x0) / dx))
        return x0 + t * dx, z0 + t * (z1 - z0)

    def _clip_y(y0, z0, y1, z1, face):
        dy = y1 - y0
        if abs(dy) < 1e-9:
            return y0, z0
        t = max(0.0, min(1.0, (face - y0) / dy))
        return y0 + t * dy, z0 + t * (z1 - z0)

    # ══════════════════════════════════════════════════════════════════
    # F1L stringers and balustrade (going +X, treads span Y)
    # ══════════════════════════════════════════════════════════════════
    if flight1_treads > 0:
        # Pitch line: from bottom (x=f1L_x_start, z=rise+nzs) to top (x=0, z=landing_z_base+nzs)
        f1L_x0 = f1L_x_start
        f1L_x1 = 0.0
        f1L_z0 = rise + nzs
        f1L_z1 = landing_z_base + nzs
        dx1 = f1L_x1 - f1L_x0
        slope_f1L = (f1L_z1 - f1L_z0) / dx1 if abs(dx1) > 1e-9 else 0

        # Bottom newel at far left end
        bot_post_x = f1L_x_start - nosing
        bot_face_x = bot_post_x + hp

        # Top trim at inner corner newel face (newel at x=0)
        top_face_x = 0.0 - hp

        f1L_x0_c, f1L_z0_c = _clip_x(f1L_x0, f1L_z0, f1L_x1, f1L_z1, bot_face_x)
        f1L_x1_t, f1L_z1_t = _clip_x(f1L_x0, f1L_z0, f1L_x1, f1L_z1, top_face_x)
        f1L_x0_s, f1L_z0_s = _clip_x(f1L_x0, f1L_z0, f1L_x1, f1L_z1, bot_face_x)

        # Front edge (y=landing_y): front_condition zone
        if render_front:
            meshes.append(_stringer_flight_x(landing_y, f1L_x0_s, f1L_z0_s,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Front Stringer",
                                             clip_z_min=0))
            meshes.append(_handrail_flight_x(landing_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Front Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(landing_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Front Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(landing_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name_prefix="Flight 1L Front Spindle", **sp_kw))
        else:
            f1L_x0_w = f1L_x0 - WALL_STRINGER_EXTENSION
            f1L_z0_w = f1L_z0 - WALL_STRINGER_EXTENSION * slope_f1L
            meshes.append(_stringer_flight_x(landing_y, f1L_x0_w, f1L_z0_w,
                                             f1L_x1, f1L_z1,
                                             name="Flight 1L Front Stringer",
                                             clip_z_min=0))

        # Back edge (y=outer_corner_y): left_condition zone
        if render_left:
            meshes.append(_stringer_flight_x(outer_corner_y, f1L_x0_s, f1L_z0_s,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Back Stringer",
                                             clip_z_min=0))
            meshes.append(_handrail_flight_x(outer_corner_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Back Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name="Flight 1L Back Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y, f1L_x0_c, f1L_z0_c,
                                             f1L_x1_t, f1L_z1_t,
                                             name_prefix="Flight 1L Back Spindle", **sp_kw))
        else:
            f1L_x0_w = f1L_x0 - WALL_STRINGER_EXTENSION
            f1L_z0_w = f1L_z0 - WALL_STRINGER_EXTENSION * slope_f1L
            meshes.append(_stringer_flight_x(outer_corner_y, f1L_x0_w, f1L_z0_w,
                                             f1L_x1, f1L_z1,
                                             name="Flight 1L Back Stringer",
                                             clip_z_min=0))

    # ══════════════════════════════════════════════════════════════════
    # F1R stringers and balustrade (going -X, treads span Y)
    # ══════════════════════════════════════════════════════════════════
    if flight1_treads > 0:
        f1R_x0 = f1R_x_start          # far right (bottom)
        f1R_x1 = float(width)         # landing edge (top)
        f1R_z0 = rise + nzs
        f1R_z1 = landing_z_base + nzs
        dx1 = f1R_x1 - f1R_x0          # negative (going -X)
        slope_f1R = (f1R_z1 - f1R_z0) / dx1 if abs(dx1) > 1e-9 else 0

        bot_post_x = f1R_x_start + nosing
        bot_face_x = bot_post_x - hp
        top_face_x = width + hp

        f1R_x0_c, f1R_z0_c = _clip_x(f1R_x0, f1R_z0, f1R_x1, f1R_z1, bot_face_x)
        f1R_x1_t, f1R_z1_t = _clip_x(f1R_x0, f1R_z0, f1R_x1, f1R_z1, top_face_x)
        f1R_x0_s, f1R_z0_s = _clip_x(f1R_x0, f1R_z0, f1R_x1, f1R_z1, bot_face_x)

        # Front edge (y=landing_y): front_condition zone
        if render_front:
            meshes.append(_stringer_flight_x(landing_y, f1R_x0_s, f1R_z0_s,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Front Stringer",
                                             clip_z_min=0))
            meshes.append(_handrail_flight_x(landing_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Front Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(landing_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Front Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(landing_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name_prefix="Flight 1R Front Spindle", **sp_kw))
        else:
            f1R_x0_w = f1R_x0 + WALL_STRINGER_EXTENSION
            f1R_z0_w = f1R_z0 + WALL_STRINGER_EXTENSION * slope_f1R
            meshes.append(_stringer_flight_x(landing_y, f1R_x0_w, f1R_z0_w,
                                             f1R_x1, f1R_z1,
                                             name="Flight 1R Front Stringer",
                                             clip_z_min=0))

        # Back edge (y=outer_corner_y): right_condition zone
        if render_right:
            meshes.append(_stringer_flight_x(outer_corner_y, f1R_x0_s, f1R_z0_s,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Back Stringer",
                                             clip_z_min=0))
            meshes.append(_handrail_flight_x(outer_corner_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Back Handrail", **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name="Flight 1R Back Baserail", **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y, f1R_x0_c, f1R_z0_c,
                                             f1R_x1_t, f1R_z1_t,
                                             name_prefix="Flight 1R Back Spindle", **sp_kw))
        else:
            f1R_x0_w = f1R_x0 + WALL_STRINGER_EXTENSION
            f1R_z0_w = f1R_z0 + WALL_STRINGER_EXTENSION * slope_f1R
            meshes.append(_stringer_flight_x(outer_corner_y, f1R_x0_w, f1R_z0_w,
                                             f1R_x1, f1R_z1,
                                             name="Flight 1R Back Stringer",
                                             clip_z_min=0))

    # ══════════════════════════════════════════════════════════════════
    # F2 stringers and balustrade (going +Y, treads span X)
    # ══════════════════════════════════════════════════════════════════
    if flight2_treads > 0:
        f2_y0 = outer_corner_y
        f2_y1 = outer_corner_y + flight2_treads * going
        f2_z0 = flight2_start_riser * rise + nzs
        f2_z1 = (flight2_start_riser + flight2_treads) * rise + nzs
        dy2 = f2_y1 - f2_y0
        slope_f2 = (f2_z1 - f2_z0) / dy2 if abs(dy2) > 1e-9 else 0

        # Bottom trim at inner corner newel face (newels at y=outer_corner_y)
        bot_face_y = outer_corner_y + hp
        # Top trim at top newel face
        top_post_y = thresh_front
        top_face_y = top_post_y - hp

        f2_y0_c, f2_z0_c = _clip_y(f2_y0, f2_z0, f2_y1, f2_z1, bot_face_y)
        f2_y1_t, f2_z1_t = _clip_y(f2_y0, f2_z0, f2_y1, f2_z1, top_face_y)
        f2_y0_s, f2_z0_s = _clip_y(f2_y0, f2_z0, f2_y1, f2_z1, bot_face_y)

        f2_y1_fl = f2_y1 + riser_t
        f2_z1_fl = f2_z1 + riser_t * rise / going

        # Left edge (x=0): left_condition zone
        if render_left:
            meshes.append(_stringer_flight_y(0.0, f2_y0_s, f2_z0_s,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Left Stringer"))
            meshes.append(_handrail_flight_y(0.0, f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Left Handrail", **hr_kw))
            meshes.append(_baserail_flight_y(0.0, f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Left Baserail", **br_kw))
            meshes.extend(_spindles_flight_y(0.0, f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name_prefix="Flight 2 Left Spindle", **sp_kw))
        else:
            f2_y0_w = f2_y0 - WALL_STRINGER_EXTENSION
            f2_z0_w = f2_z0 - WALL_STRINGER_EXTENSION * slope_f2
            meshes.append(_stringer_flight_y_notched(0.0, f2_y0_w, f2_z0_w,
                                                     f2_y1_fl, f2_z1_fl, ftf,
                                                     thresh_back, tread_t,
                                                     name="Flight 2 Left Stringer"))

        # Right edge (x=width): right_condition zone
        if render_right:
            meshes.append(_stringer_flight_y(float(width), f2_y0_s, f2_z0_s,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Right Stringer"))
            meshes.append(_handrail_flight_y(float(width), f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Right Handrail", **hr_kw))
            meshes.append(_baserail_flight_y(float(width), f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name="Flight 2 Right Baserail", **br_kw))
            meshes.extend(_spindles_flight_y(float(width), f2_y0_c, f2_z0_c,
                                             f2_y1_t, f2_z1_t,
                                             name_prefix="Flight 2 Right Spindle", **sp_kw))
        else:
            f2_y0_w = f2_y0 - WALL_STRINGER_EXTENSION
            f2_z0_w = f2_z0 - WALL_STRINGER_EXTENSION * slope_f2
            meshes.append(_stringer_flight_y_notched(float(width), f2_y0_w, f2_z0_w,
                                                     f2_y1_fl, f2_z1_fl, ftf,
                                                     thresh_back, tread_t,
                                                     name="Flight 2 Right Stringer"))

    # ══════════════════════════════════════════════════════════════════
    # Landing front edge (between F1L and F1R) — front_condition zone
    # ══════════════════════════════════════════════════════════════════
    # Horizontal balustrade along y=landing_y, from x=0 to x=width.
    if render_front:
        well_x0 = hp
        well_x1 = width - hp
        meshes.append(_stringer_landing_x(landing_y, well_x0, well_x1, landing_z_base,
                                          name="Landing Front Stringer"))
        meshes.append(_handrail_landing_x(landing_y, well_x0, well_x1, landing_z_base,
                                          name="Landing Front Handrail", **hr_kw))
        meshes.append(_baserail_landing_x(landing_y, well_x0, well_x1, landing_z_base,
                                          name="Landing Front Baserail", **br_kw))
        meshes.extend(_spindles_landing_x(landing_y, well_x0, well_x1, landing_z_base,
                                          name_prefix="Landing Front Spindle", **sp_kw))
    else:
        # Wall mode: span full width to abut F1L/F1R stringers at corner points
        well_x0 = 0.0
        well_x1 = float(width)
        meshes.append(_stringer_landing_x(landing_y, well_x0, well_x1, landing_z_base,
                                          name="Landing Front Stringer"))

    # ══════════════════════════════════════════════════════════════════
    # Newel posts
    # ══════════════════════════════════════════════════════════════════

    # Bottom newels at far ends of F1L and F1R
    if flight1_treads > 0:
        hr_bot = rise + nzs + hr_rise
        bot_h = hr_bot + NEWEL_CAP
        bot_post_x_L = f1L_x_start - nosing
        bot_post_x_R = f1R_x_start + nosing
        if render_front:
            meshes.append(_box_mesh(bot_post_x_L, landing_y, bot_h / 2, ns, ns, bot_h,
                                    "#8B7355", name="F1L Front Bottom Newel", ifc_type="newel"))
        if render_left:
            meshes.append(_box_mesh(bot_post_x_L, outer_corner_y, bot_h / 2, ns, ns, bot_h,
                                    "#8B7355", name="F1L Back Bottom Newel", ifc_type="newel"))
        if render_front:
            meshes.append(_box_mesh(bot_post_x_R, landing_y, bot_h / 2, ns, ns, bot_h,
                                    "#8B7355", name="F1R Front Bottom Newel", ifc_type="newel"))
        if render_right:
            meshes.append(_box_mesh(bot_post_x_R, outer_corner_y, bot_h / 2, ns, ns, bot_h,
                                    "#8B7355", name="F1R Back Bottom Newel", ifc_type="newel"))

    # Inner corner newels at (0, landing_y), (width, landing_y),
    # (0, outer_corner_y), (width, outer_corner_y)
    hr_inner = max(landing_z_base, flight2_start_riser * rise) + nzs + hr_rise
    inner_h = hr_inner + NEWEL_CAP

    # Front inner corners (at landing_y) — full newels in balustrade mode.
    # Wall mode: no newel; stringers abut at the corner.
    if render_front:
        meshes.append(_box_mesh(0.0, landing_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Left Front Inner Newel", ifc_type="newel"))
        meshes.append(_box_mesh(float(width), landing_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Right Front Inner Newel", ifc_type="newel"))

    # Back inner corners (at outer_corner_y) — full newels in balustrade mode.
    # Wall mode: no newel; stringers abut at the corner.
    if render_left:
        meshes.append(_box_mesh(0.0, outer_corner_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Left Back Inner Newel", ifc_type="newel"))
    if render_right:
        meshes.append(_box_mesh(float(width), outer_corner_y, inner_h / 2, ns, ns, inner_h, "#8B7355",
                                name="Right Back Inner Newel", ifc_type="newel"))

    # Top newels at end of F2
    if flight2_treads > 0:
        pitch_top = (flight2_start_riser + flight2_treads) * rise + nzs
        newel_bot = pitch_top - 400.0
        newel_top_z = pitch_top + hr_rise + NEWEL_CAP
        top_h = newel_top_z - newel_bot
        top_zc = (newel_bot + newel_top_z) / 2
        if render_left:
            meshes.append(_box_mesh(0.0, thresh_front, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 2 Left Top Newel", ifc_type="newel"))
        if render_right:
            meshes.append(_box_mesh(float(width), thresh_front, top_zc, ns, ns, top_h, "#8B7355",
                                    name="Flight 2 Right Top Newel", ifc_type="newel"))

    return meshes


def _preview_double_winder(p):
    import math
    meshes = []
    width = p["stair_width"] - STRINGER_THICKNESS
    going = p["going"]
    rise = p["rise"]
    tread_t = p["tread_thickness"]
    riser_t = p["riser_thickness"]
    nosing = p["nosing"]
    num_treads = p["num_treads"]
    winders1 = p["turn1_winders"]
    winders2 = p["turn2_winders"]
    turn1_dir = p["turn1_direction"]
    turn2_dir = p["turn2_direction"]
    turn1_enabled = p.get("turn1_enabled", True)
    turn2_enabled = p.get("turn2_enabled", True)

    # Half-landing (U-shape): flight 2 collapses into a single flat
    # half-landing spanning both flights; both corners become flat landings
    # at the same level and the separation is driven by centre-newel-to-
    # centre-newel rather than a middle flight length.
    half_landing = p.get("half_landing", False)
    if half_landing:
        turn1_enabled = False
        turn2_enabled = False

    # Balustrade keyword dicts (passed to handrail/baserail/spindle helpers)
    hr_kw = {"hr_width": p["handrail_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"]}
    br_kw = {"br_width": p["baserail_width"], "br_height": p["baserail_height"]}
    sp_kw = {"spindle_size": p["spindle_width"], "hr_height": p["handrail_height"],
             "hr_rise": p["handrail_rise"], "br_height": p["baserail_height"]}

    # Map left/right conditions to inner/outer based on turn1 direction
    if turn1_dir == "left":
        render_inner = p["left_condition"] == "balustrade"
        render_outer = p["right_condition"] == "balustrade"
    else:
        render_inner = p["right_condition"] == "balustrade"
        render_outer = p["left_condition"] == "balustrade"

    actual_winders1 = winders1 if turn1_enabled else 0
    actual_winders2 = winders2 if turn2_enabled else 0
    total_winders = actual_winders1 + actual_winders2
    # Flight counts are real treads: each flat landing (or the one half-landing)
    # takes one tread level itself.
    landings = 1 if half_landing else (actual_winders1 == 0) + (actual_winders2 == 0)
    straight_treads = num_treads - total_winders - landings
    # Use custom flight distribution if provided and valid
    f1_ov = p.get("flight1_steps", -1)
    f2_ov = p.get("flight2_steps", -1)
    f3_ov = p.get("flight3_steps", -1)
    if f1_ov >= 0 and f2_ov >= 0 and f3_ov >= 0 and f1_ov + f2_ov + f3_ov == straight_treads:
        flight1_treads = f1_ov
        flight2_treads = f2_ov
        flight3_treads = f3_ov
    else:
        flight1_treads = straight_treads // 3
        flight2_treads = straight_treads // 3
        flight3_treads = straight_treads - flight1_treads - flight2_treads

    if half_landing:
        # Flight 2 disappears into the half-landing (its one tread level is
        # already out of straight_treads); the rest split between flights 1
        # and 3, respecting the F1/F3 overrides when they sum right.
        flight2_treads = 0
        hl_treads = straight_treads
        if f1_ov >= 0 and f3_ov >= 0 and f1_ov + f3_ov == hl_treads:
            flight1_treads = f1_ov
            flight3_treads = f3_ov
        else:
            flight1_treads = hl_treads // 2
            flight3_treads = hl_treads - flight1_treads

    # Step 3: Calculate offset and half-post
    ns = p["newel_size"]
    hp = ns / 2.0
    wg = compute_winder_geometry(ns, width)
    offset = wg["offset"]
    wx = p["winder_x"]
    wy = p["winder_y"]
    wx2 = p["winder_x2"]
    wy2 = p["winder_y2"]

    riser_idx = 0
    flight1_shift_y = (hp - wx - wy + nosing) if actual_winders1 > 0 else 0.0

    # Flight 1 (offset by X+Y from internal corner)
    for i in range(flight1_treads):
        tread_y = i * going - nosing + flight1_shift_y
        tread_z = (i + 1) * rise - tread_t
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 1 Tread {i+1}", ifc_type="tread",
        ))

    riser_h = rise - tread_t
    for i in range(flight1_treads + 1):
        if riser_t > 0:
            # No offset needed - landing will be positioned to overhang naturally
            landing_riser_offset = 0.0
            meshes.append(_box_mesh(
                width / 2, i * going + riser_t / 2 + flight1_shift_y + landing_riser_offset, i * rise + riser_h / 2,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 1 Riser {i+1}", ifc_type="riser",
            ))

    riser_idx = flight1_treads + 1

    # Turn 1 winders — construction-based profiles
    corner1_y = flight1_treads * going
    corner1_x = 0 if turn1_dir == "left" else width

    # Landing 1 position — shifted forward by nosing when flat landing replaces winders
    # This ensures the landing overhangs the last flight 1 riser correctly
    landing1_y = corner1_y - nosing if actual_winders1 == 0 else corner1_y

    turn1_winder_start = riser_idx
    for i in range(actual_winders1):
        winder_z = (riser_idx + i) * rise - tread_t
        profile = _winder_profiles_from_construction(
            corner1_x, corner1_y, ns, width,
            turn1_dir, i, actual_winders1,
            riser_extension=riser_t + nosing,
            flight_extension=wx + wy - 2 * hp,
            winder_x=wx)
        meshes.append({
            "type": "winder_polygon",
            "profile": [[pt[0], pt[1]] for pt in profile],
            "z": winder_z,
            "thickness": tread_t,
            "color": "#d4a574",
            "name": f"Turn1 Winder {i+1}",
            "ifc_type": "winder_tread",
        })

    # Turn 1 winder risers
    meshes.extend(_winder_riser_meshes(
        corner1_x, corner1_y, ns, width, turn1_dir,
        actual_winders1, turn1_winder_start, rise, tread_t, riser_t,
        nosing=nosing, winder_x=wx, name_prefix="Turn1 Winder Riser"))

    # Newel post at turn 1 — placed at end with handrail-based height

    # Bottom newel post (foot of staircase, centred on first tread nosing line)
    bottom_post_y = flight1_shift_y - nosing

    # Turn 1 landing tread when winders are off
    if actual_winders1 == 0:
        landing1_z = turn1_winder_start * rise - tread_t
        # Landing extends asymmetrically to reach back face of flight 2's first riser
        # Extends by nosing + riser_t on the wall side only
        hp = ns / 2
        landing1_w = width + nosing + riser_t
        if turn1_dir == "right":
            landing1_cx = (width + nosing + riser_t) / 2
        else:  # left turn
            landing1_cx = (width - nosing - riser_t) / 2
        landing1_depth = width + nosing
        landing1_cy = landing1_y + landing1_depth / 2
        # In half-landing mode the two landings + well become one slab, emitted
        # once after landing 2 is sized.
        if not half_landing:
            meshes.append(_box_mesh(
                landing1_cx,
                landing1_cy,
                landing1_z + tread_t / 2,
                landing1_w, landing1_depth, tread_t, "#c8a87c",
                name="Landing 1", ifc_type="landing",
            ))

    riser_idx += actual_winders1
    # When turn 1 winders are off, the landing consumes 1 rise — shift flight 2 up
    if actual_winders1 == 0:
        riser_idx += 1
    flight2_riser_start = riser_idx

    # Flight 2 Y center position — matches landing center when flat landing is used
    flight2_y_center = landing1_y + (width + nosing) / 2 if actual_winders1 == 0 else landing1_y + width / 2

    # Flight 2 (perpendicular, offset by X+Y from internal corner)
    winder_offset1 = (wx + wy - hp) if actual_winders1 > 0 else 0.0
    flight2_shift = winder_offset1 + nosing + riser_t / 2
    for i in range(flight2_treads):
        tread_z = (riser_idx + i) * rise - tread_t
        if turn1_dir == "left":
            tread_x = -(i * going) - going / 2 + nosing / 2 - flight2_shift
        else:
            tread_x = width + i * going + going / 2 - nosing / 2 + flight2_shift
        meshes.append(_box_mesh(
            tread_x, flight2_y_center, tread_z + tread_t / 2,
            going + nosing + riser_t, width, tread_t, "#c8a87c",
            name=f"Flight 2 Tread {i+1}", ifc_type="tread",
        ))

    # Flight 2 risers (none in half-landing mode — flight 2 is the landing,
    # so range(flight2_treads + 1) would emit one stray riser at the well)
    if riser_t > 0 and not half_landing:
        for i in range(flight2_treads + 1):
            riser_z = (flight2_riser_start + i - 1) * rise + riser_h / 2
            if turn1_dir == "left":
                riser_x = -(i * going) - winder_offset1 - nosing - riser_t / 2
            else:
                riser_x = width + i * going + winder_offset1 + nosing + riser_t / 2
            meshes.append(_box_mesh(
                riser_x, flight2_y_center, riser_z,
                riser_t, width, riser_h, "#e8dcc8",
                name=f"Flight 2 Riser {i+1}", ifc_type="riser",
            ))

    riser_idx += flight2_treads

    # Turn 2 winders — corner2 links flight 2 top riser (offset1) to turn 2 entry (offset2)
    winder_offset2 = (wx2 + wy2 - hp) if actual_winders2 > 0 else 0.0
    if turn1_dir == "left":
        corner2_x = -(flight2_treads * going) - winder_offset1 - winder_offset2
    else:
        corner2_x = width + flight2_treads * going + winder_offset1 + winder_offset2
    if half_landing:
        # Drive the flight separation from the centre-newel-to-centre-newel
        # dimension: corner 2 sits D across from corner 1 (across the well).
        D = p["newel_to_newel"]
        corner2_x = corner1_x - D if turn1_dir == "left" else corner1_x + D
    # Corner 2 Y position matches landing1_y to maintain alignment when corner 1 is a flat landing
    corner2_y = landing1_y

    # Turn 2 rotation: flight 2 approaches along -X (left) or +X (right)
    turn2_rotation = 90 if turn1_dir == "left" else -90

    if half_landing:
        # Single half-landing: the second landing sits at the SAME level as the
        # first (no climb between the two turns).
        riser_idx = turn1_winder_start

    turn2_winder_start = riser_idx
    for i in range(actual_winders2):
        winder_z = (riser_idx + i) * rise - tread_t
        profile = _winder_profiles_from_construction(
            corner2_x, corner2_y, ns, width,
            turn2_dir, i, actual_winders2,
            rotation=turn2_rotation,
            riser_extension=riser_t + nosing,
            flight_extension=wx2 + wy2 - 2 * hp,
            winder_x=wx2)
        meshes.append({
            "type": "winder_polygon",
            "profile": [[pt[0], pt[1]] for pt in profile],
            "z": winder_z,
            "thickness": tread_t,
            "color": "#d4a574",
            "name": f"Turn2 Winder {i+1}",
            "ifc_type": "winder_tread",
        })

    # Turn 2 winder risers
    meshes.extend(_winder_riser_meshes(
        corner2_x, corner2_y, ns, width, turn2_dir,
        actual_winders2, turn2_winder_start, rise, tread_t, riser_t,
        nosing=nosing, rotation=turn2_rotation, winder_x=wx2,
        name_prefix="Turn2 Winder Riser"))

    # Newel post at turn 2 — placed at end with handrail-based height

    riser_idx += actual_winders2
    # When turn 2 winders are off, the landing consumes 1 rise — shift flight 3 up
    if actual_winders2 == 0:
        riser_idx += 1
    flight3_riser_start = riser_idx

    if turn1_dir == "left" and turn2_dir == "left":
        flight3_start_x = corner2_x - width
        flight3_start_y = corner2_y
    elif turn1_dir == "right" and turn2_dir == "right":
        flight3_start_x = corner2_x
        flight3_start_y = corner2_y
    elif turn1_dir == "left" and turn2_dir == "right":
        flight3_start_x = corner2_x
        flight3_start_y = corner2_y + width
    else:
        flight3_start_x = corner2_x - width
        flight3_start_y = corner2_y + width

    # Turn 2 landing tread when winders are off
    if actual_winders2 == 0:
        landing2_z = turn2_winder_start * rise - tread_t
        hp = ns / 2
        # Landing extends asymmetrically to reach back face of flight 3's first riser
        # Extends by nosing + riser_t on the wall side only (in -Y direction for flight 3)
        landing2_cx = flight3_start_x + width / 2
        landing2_depth = width + 2 * nosing + riser_t
        landing2_cy = corner2_y + (width - riser_t) / 2
        if not half_landing:
            meshes.append(_box_mesh(
                landing2_cx,
                landing2_cy,
                landing2_z + tread_t / 2,
                width, landing2_depth, tread_t, "#c8a87c",
                name="Landing 2", ifc_type="landing",
            ))

        if half_landing:
            # One half-landing slab (a single extruded polygon) whose front
            # edge staggers to meet three junctions across its width:
            #  - flight 1 side: overhangs flight 1's last riser to form a
            #    nosing — scales with the nosing parameter via landing1_y
            #    (= corner1_y - nosing)
            #  - well (between the inner newels): on the newel line, so the
            #    well trimmer stringer cuts it like any other landing
            #  - flight 2 side: on the back face of flight 2's first riser
            slab_x0 = min(landing1_cx - landing1_w / 2, landing2_cx - width / 2)
            slab_x1 = max(landing1_cx + landing1_w / 2, landing2_cx + width / 2)
            slab_y1 = max(landing1_cy + landing1_depth / 2, landing2_cy + landing2_depth / 2)
            y_f1 = landing1_y
            y_well = landing1_y
            # flight-2 side reaches the REAR (back) face of flight 2's first
            # riser, so the slab runs right under that riser (not to its middle).
            y_f2 = landing1_y - nosing - riser_t
            w_lo, w_hi = min(corner1_x, corner2_x), max(corner1_x, corner2_x)
            if corner1_x > corner2_x:
                f1 = (corner1_x, slab_x1, y_f1); f2 = (slab_x0, corner2_x, y_f2)
            else:
                f1 = (slab_x0, corner1_x, y_f1); f2 = (corner2_x, slab_x1, y_f2)
            well = (w_lo, w_hi, y_well)
            # Walk the front edge right -> left as one staggered polygon.
            regions = sorted([f1, well, f2], key=lambda r: -r[1])
            front = []
            for (rx0, rx1, ry) in regions:
                front.append([rx1, ry]); front.append([rx0, ry])
            raw = [[slab_x1, slab_y1]] + front + [[slab_x0, slab_y1]]
            poly = []
            for pt in raw:                     # drop consecutive duplicate vertices
                if not poly or abs(poly[-1][0] - pt[0]) > 1e-6 or abs(poly[-1][1] - pt[1]) > 1e-6:
                    poly.append(pt)
            meshes.append({
                "type": "winder_polygon", "profile": poly,
                "z": landing2_z, "thickness": tread_t, "color": "#c8a87c",
                "name": "Half Landing", "ifc_type": "landing",
            })

            # Well-edge trimmer between the two inner newels: a horizontal
            # stringer guarding the stairwell void, at the same level as the
            # rear (opposing) landing stringer, with handrail / baserail /
            # spindles spanning newel-to-newel.
            wl_lo = min(corner1_x, corner2_x)
            wl_hi = max(corner1_x, corner2_x)
            # Centre the trimmer stringer and its balustrade on the two inner
            # newel posts (which sit on the landing1_y line), so the whole
            # central section is symmetric about the posts.
            wl_y = landing1_y
            # Stringers/rails reference the riser-line level (turn2_winder_start
            # * rise), not the slab-base level landing2_z holds at this point
            # in the function (landing2_z == that level - tread_t here; it is
            # reassigned to the riser-line level later, which is what the
            # other landing stringers use) — add tread_t back so this trimmer
            # sits level with the rest of the landing balustrade.
            wl_z = landing2_z + tread_t
            meshes.append(_stringer_landing_x(
                wl_y, wl_lo, wl_hi, wl_z, name="Half Landing Well Stringer"))
            # The well is on the inner (newel) side — its rail infill follows
            # the same Left/Right Side condition as every other inner-side
            # member (flight 1 / flight 3 inner rails, corner newel height).
            # In wall mode there is no handrail/baserail/spindles here, only
            # the stringer and the (already shortened) stub newels.
            if render_inner:
                meshes.append(_handrail_landing_x(wl_y, wl_lo + hp, wl_hi - hp, wl_z, **hr_kw))
                meshes.append(_baserail_landing_x(wl_y, wl_lo + hp, wl_hi - hp, wl_z, **br_kw))
                meshes.extend(_spindles_landing_x(wl_y, wl_lo + hp, wl_hi - hp, wl_z, **sp_kw))

    # Flight 3 shift — nosing centred on post when winders off
    if actual_winders2 > 0:
        flight3_shift_y = -(winder_offset2 + riser_t)
    else:
        flight3_shift_y = -(flight3_start_y - corner2_y) - riser_t

    for i in range(flight3_treads):
        tread_z = (riser_idx + i) * rise - tread_t
        tread_y = flight3_start_y - (i + 1) * going - nosing + flight3_shift_y
        tread_length = going + nosing + riser_t
        meshes.append(_box_mesh(
            flight3_start_x + width / 2, tread_y + tread_length / 2, tread_z + tread_t / 2,
            width, tread_length, tread_t, "#c8a87c",
            name=f"Flight 3 Tread {i+1}", ifc_type="tread",
        ))

    # Flight 3 risers (going in -Y direction)
    if riser_t > 0:
        for i in range(flight3_treads + 1):
            riser_z = (flight3_riser_start + i - 1) * rise + riser_h / 2
            riser_y = flight3_start_y - i * going - nosing + riser_t / 2 + flight3_shift_y
            meshes.append(_box_mesh(
                flight3_start_x + width / 2, riser_y, riser_z,
                width, riser_t, riser_h, "#e8dcc8",
                name=f"Flight 3 Riser {i+1}", ifc_type="riser",
            ))

    # --- Landing threshold strip (flight 3 top) ---
    ftf = (num_treads + 1) * rise
    threshold_d = p["threshold_depth"]
    # Top riser spans [thresh_riser_y - nosing, thresh_riser_y - nosing + riser_t];
    # the threshold overhangs its walking (+Y) face by the nosing, like a tread.
    thresh_riser_y = flight3_start_y - flight3_treads * going + flight3_shift_y
    thresh_front_y = thresh_riser_y + riser_t
    thresh_back_y = thresh_front_y - threshold_d
    meshes.append(_box_mesh(
        flight3_start_x + width / 2,
        (thresh_front_y + thresh_back_y) / 2,
        ftf - tread_t / 2,
        width, threshold_d, tread_t, "#c8a87c",
        name="Threshold", ifc_type="threshold",
    ))

    # Top newel post y position (centred on threshold nosing line)
    top_post_y = thresh_front_y

    # Corner / end post half-sizes (auto-enlarged to 100mm when absorbing
    # a 0-tread flight's newel)
    c1_ns = max(ns, 100.0) if flight1_treads == 0 else ns
    c2_ns = max(ns, 100.0) if flight3_treads == 0 else ns
    c1_hp = c1_ns / 2.0
    c2_hp = c2_ns / 2.0

    # --- Stringers (only for flat landings) ---
    if actual_winders1 == 0 or actual_winders2 == 0:
        # Stringer X positions: inner (newel side) and outer (wall side)
        # Flight 1 inner = corner1_x, outer = width - corner1_x
        f1_inner_x = corner1_x          # 0 for left, width for right
        f1_outer_x = width - corner1_x  # width for left, 0 for right
        f2_x_last_ext = None  # set below if flight 2 outer extends to landing 2
        nzs = rise * nosing / going  # nosing z-shift: pitch line offset at nosing vs riser

        if actual_winders1 == 0:
            # === Flight 1 coordinates ===
            f1_y0 = flight1_shift_y
            f1_y1 = flight1_treads * going + flight1_shift_y
            f1_z0 = rise + nzs
            f1_z1 = (flight1_treads + 1) * rise + nzs

            landing1_z = turn1_winder_start * rise
            land1_top = landing1_z + STRINGER_DROP
            # Flight 1 outer extension along pitch
            z_ext1 = land1_top - STRINGER_PITCH_OFFSET
            dy1 = f1_y1 - f1_y0
            dz1 = f1_z1 - f1_z0
            f1_y1_ext = f1_y1 + (z_ext1 - f1_z1) * dy1 / dz1 if abs(dz1) > 1e-9 else f1_y1

            # === Flight 2 coordinates + extensions (computed before landing stringers) ===
            f2_inner_y = landing1_y
            f2_outer_y = landing1_y + width
            if turn1_dir == "left":
                f2_x_first = -winder_offset1 - nosing - riser_t / 2
                f2_x_last = -(flight2_treads * going) - winder_offset1 - nosing - riser_t / 2
            else:
                f2_x_first = width + winder_offset1 + nosing + riser_t / 2
                f2_x_last = width + flight2_treads * going + winder_offset1 + nosing + riser_t / 2
            f2_z_first = flight2_riser_start * rise + nzs
            f2_z_last = (flight2_riser_start + flight2_treads) * rise + nzs
            # Save unclipped positions for balustrade newel face calculations
            f2_x_last_unclipped = f2_x_last
            f2_z_last_unclipped = f2_z_last
            # Clip far end at corner2 post centre if turn 2 also has a landing
            if actual_winders2 == 0 and flight2_treads > 0:
                dx = f2_x_last - f2_x_first
                if abs(dx) > 1e-9:
                    t_clip = (corner2_x - f2_x_first) / dx
                    t_clip = max(0.0, min(1.0, t_clip))
                    f2_x_last = f2_x_first + t_clip * dx
                    f2_z_last = f2_z_first + t_clip * (f2_z_last - f2_z_first)
            # Flight 2 outer extensions
            f2_dx = f2_x_last - f2_x_first
            f2_dz = f2_z_last - f2_z_first
            f2_x_first_ext, f2_z_first_ext = f2_x_first, f2_z_first
            f2_x_last_ext_v, f2_z_last_ext = f2_x_last, f2_z_last
            if abs(f2_dz) > 1e-9:
                z_ext_s = land1_top - STRINGER_PITCH_OFFSET
                f2_x_first_ext = f2_x_first + (z_ext_s - f2_z_first) * f2_dx / f2_dz
                f2_z_first_ext = z_ext_s
            if actual_winders2 == 0 and abs(f2_dz) > 1e-9:
                land2_top_pre = turn2_winder_start * rise + STRINGER_DROP
                z_ext_e = land2_top_pre - STRINGER_PITCH_OFFSET
                f2_x_last_ext_v = f2_x_last + (z_ext_e - f2_z_last) * f2_dx / f2_dz
                f2_z_last_ext = z_ext_e
            f2_x_last_ext = f2_x_last_ext_v  # share with turn 2 section

            # === Flight 1 stringers ===
            bot_face_y = bottom_post_y + hp
            dy1 = f1_y1 - f1_y0
            # Calculate trimmed top position at pitch-change newel face
            pc_face_y_f1 = f1_y1 - hp
            if abs(dy1) > 1e-9:
                t_top = (pc_face_y_f1 - f1_y0) / dy1
                f1_y1_trim = pc_face_y_f1
                f1_z1_trim = f1_z0 + t_top * (f1_z1 - f1_z0)
            else:
                f1_y1_trim = f1_y1
                f1_z1_trim = f1_z1

            if render_inner:
                f1_y0_c, f1_z0_c = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_c = f1_y0 + t_c * dy1
                    f1_z0_c = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer = f1_z0
                meshes.append(_stringer_flight_y(f1_inner_x, f1_y0_stringer, f1_z0_stringer, f1_y1_trim, f1_z1_trim, clip_z_min=0))
                meshes.append(_handrail_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **hr_kw))
                meshes.append(_baserail_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **br_kw))
                meshes.extend(_spindles_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_trim, f1_z1_trim, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(f1_inner_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))
            if render_outer:
                f1_y0_oc, f1_z0_oc = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_oc = f1_y0 + t_c * dy1
                    f1_z0_oc = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer_outer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer_outer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer_outer = f1_z0
                meshes.append(_stringer_flight_y(f1_outer_x, f1_y0_stringer_outer, f1_z0_stringer_outer, f1_y1_trim, f1_z1_trim, clip_z_min=0))
                meshes.append(_handrail_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **hr_kw))
                meshes.append(_baserail_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **br_kw))
                # Spindles: from bottom post face to pitch-change newel face
                meshes.extend(_spindles_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1_trim, f1_z1_trim, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(f1_outer_x, f1_y0_w, f1_z0_w, f1_y1_ext, z_ext1, clip_z_min=0))

            # === Turn 1 landing stringers — outer endpoints linked to extensions ===
            st2 = STRINGER_THICKNESS / 2
            # Outer corner newel position
            outer1_corner_y = landing1_y + width
            # Landing stringer endpoints: use newel face when balustrade present, extended position otherwise
            if turn1_dir == "left":
                f2_landing_x_end = f2_x_first + hp if render_outer else f2_x_first_ext
            else:
                f2_landing_x_start = f2_x_first - hp if render_outer else f2_x_first_ext
            # Y-direction landing stringer masters the X stringer: extends through the full X
            # stringer thickness to its rear edge (+st2 past the X stringer centre).
            # Handrail/baserail/spindles still terminate at the newel post face (hp).
            f1_landing_y_start = (f1_y1 + hp) if render_outer else f1_y1_ext
            f1_landing_y_end = outer1_corner_y + st2
            if half_landing:
                # The continuous rear stringer masters this corner instead —
                # the side stringer butts against its near face rather than
                # running through to its far face.
                f1_landing_y_end = outer1_corner_y - st2
            # In wall condition, drop landing stringers to align top edge with flight stringers
            landing1_z_stringer = landing1_z if render_outer else (landing1_z - STRINGER_PITCH_OFFSET)
            if turn1_dir == "left":
                # The flight-2-side front landing stringer is a stray stub with no
                # flight 2 to serve; the well balustrade guards that edge instead.
                if not half_landing:
                    meshes.append(_stringer_landing_x(landing1_y, f2_x_first, f1_inner_x, landing1_z))
                # Outer landing stringers - Y runs newel-to-newel, X stops flush with Y stringer face
                meshes.append(_stringer_landing_y(f1_outer_x, f1_landing_y_start, f1_landing_y_end, landing1_z_stringer))
                meshes.append(_stringer_landing_x(outer1_corner_y, f2_landing_x_end, f1_outer_x - st2, landing1_z_stringer))
                if render_outer:
                    # Add handrails and baserails for landing when balustrade is present
                    # Run from newel post face to newel post face to eliminate gaps
                    meshes.append(_handrail_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **hr_kw))
                    meshes.append(_handrail_landing_x(landing1_y + width, f2_x_first + hp, f1_outer_x - hp, landing1_z, **hr_kw))
                    meshes.append(_baserail_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **br_kw))
                    meshes.append(_baserail_landing_x(landing1_y + width, f2_x_first + hp, f1_outer_x - hp, landing1_z, **br_kw))
                    # Add spindles for landing
                    meshes.extend(_spindles_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **sp_kw))
                    meshes.extend(_spindles_landing_x(landing1_y + width, f2_x_first + hp, f1_outer_x - hp, landing1_z, **sp_kw))
            else:
                if not half_landing:
                    meshes.append(_stringer_landing_x(landing1_y, f1_inner_x, f2_x_first, landing1_z))
                # Outer landing stringers - Y runs newel-to-newel, X stops flush with Y stringer face
                meshes.append(_stringer_landing_y(f1_outer_x, f1_landing_y_start, f1_landing_y_end, landing1_z_stringer))
                meshes.append(_stringer_landing_x(outer1_corner_y, f1_outer_x + st2, f2_landing_x_start, landing1_z_stringer))
                if render_outer:
                    # Add handrails and baserails for landing when balustrade is present
                    # Run from newel post face to newel post face to eliminate gaps
                    meshes.append(_handrail_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **hr_kw))
                    meshes.append(_handrail_landing_x(landing1_y + width, f1_outer_x + hp, f2_x_first - hp, landing1_z, **hr_kw))
                    meshes.append(_baserail_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **br_kw))
                    meshes.append(_baserail_landing_x(landing1_y + width, f1_outer_x + hp, f2_x_first - hp, landing1_z, **br_kw))
                    # Add spindles for landing
                    meshes.extend(_spindles_landing_y(f1_outer_x, f1_y1 + hp, landing1_y + width - hp, landing1_z, **sp_kw))
                    meshes.extend(_spindles_landing_x(landing1_y + width, f1_outer_x + hp, f2_x_first - hp, landing1_z, **sp_kw))

            # === Flight 2 stringers — trim inner to corner newel faces ===
            f2_dx = f2_x_last - f2_x_first
            if render_inner:
                if abs(f2_dx) > 1e-9:
                    if turn1_dir == "left":
                        c1_face_x = corner1_x - c1_hp
                        c2_face_x = corner2_x + c2_hp
                    else:
                        c1_face_x = corner1_x + c1_hp
                        c2_face_x = corner2_x - c2_hp
                    t0 = (c1_face_x - f2_x_first) / f2_dx
                    t1 = (c2_face_x - f2_x_first) / f2_dx
                    f2_ic_z0 = f2_z_first + t0 * (f2_z_last - f2_z_first)
                    f2_ic_z1 = f2_z_first + t1 * (f2_z_last - f2_z_first)
                    meshes.append(_stringer_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1))
                    meshes.append(_handrail_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **hr_kw))
                    meshes.append(_baserail_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **br_kw))
                    meshes.extend(_spindles_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **sp_kw))
                else:
                    meshes.append(_stringer_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last))
                    meshes.append(_handrail_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **hr_kw))
                    meshes.append(_baserail_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **br_kw))
                    meshes.extend(_spindles_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **sp_kw))
            else:
                meshes.append(_stringer_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last))
            if render_outer:
                # Outer flight 2: clipped at pitch-change newel faces
                if turn1_dir == "left":
                    pc1_face_x = f2_x_first + hp  # +X face of pitch-change newel at f2 start
                    # Use unclipped position for flat landing to extend to actual newel face
                    pc2_face_x = f2_x_last - hp if actual_winders2 > 0 else f2_x_last_unclipped - hp  # face toward f2
                else:
                    pc1_face_x = f2_x_first - hp
                    # Use unclipped position for flat landing to extend to actual newel face
                    pc2_face_x = f2_x_last + hp if actual_winders2 > 0 else f2_x_last_unclipped + hp
                f2_x0_oc, f2_z0_oc = f2_x_first, f2_z_first
                # Use unclipped position for flat landing at turn 2
                f2_x1_oc = f2_x_last_unclipped if actual_winders2 == 0 else f2_x_last
                f2_z1_oc = f2_z_last_unclipped if actual_winders2 == 0 else f2_z_last
                if abs(f2_dx) > 1e-9:
                    # For flat landing at turn 2, calculate using unclipped positions for both ends
                    if actual_winders2 == 0:
                        dx_full = f2_x_last_unclipped - f2_x_first
                        dz_full = f2_z_last_unclipped - f2_z_first
                        if abs(dx_full) > 1e-9:
                            t_c0 = (pc1_face_x - f2_x_first) / dx_full
                            f2_x0_oc = f2_x_first + t_c0 * dx_full
                            f2_z0_oc = f2_z_first + t_c0 * dz_full
                            t_c2 = (pc2_face_x - f2_x_first) / dx_full
                            f2_x1_oc = f2_x_first + t_c2 * dx_full
                            f2_z1_oc = f2_z_first + t_c2 * dz_full
                    else:
                        t_c = max(0.0, min(1.0, (pc1_face_x - f2_x_first) / f2_dx))
                        f2_x0_oc = f2_x_first + t_c * f2_dx
                        f2_z0_oc = f2_z_first + t_c * (f2_z_last - f2_z_first)
                        t_c2 = max(0.0, min(1.0, (pc2_face_x - f2_x_first) / f2_dx))
                        f2_x1_oc = f2_x_first + t_c2 * f2_dx
                        f2_z1_oc = f2_z_first + t_c2 * (f2_z_last - f2_z_first)
                meshes.append(_stringer_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc))
                meshes.append(_handrail_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **hr_kw))
                meshes.append(_baserail_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **br_kw))
                meshes.extend(_spindles_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **sp_kw))
            else:
                meshes.append(_stringer_flight_x(f2_outer_y, f2_x_first_ext, f2_z_first_ext,
                                                 f2_x_last_ext_v, f2_z_last_ext))

        if actual_winders2 == 0:
            # When turn 1 uses winders, f2 variables haven't been set yet — compute them
            if actual_winders1 > 0:
                nzs = rise * nosing / going
                if turn1_dir == "left":
                    f2_x_first = -winder_offset1 - nosing - riser_t / 2
                    f2_x_last = -(flight2_treads * going) - winder_offset1 - nosing - riser_t / 2
                else:
                    f2_x_first = width + winder_offset1 + nosing + riser_t / 2
                    f2_x_last = width + flight2_treads * going + winder_offset1 + nosing + riser_t / 2
                f2_z_first = flight2_riser_start * rise + nzs
                f2_z_last = (flight2_riser_start + flight2_treads) * rise + nzs
                f2_x_last_unclipped = f2_x_last
                f2_z_last_unclipped = f2_z_last
                # Clip far end at corner2 post centre
                if flight2_treads > 0:
                    dx = f2_x_last - f2_x_first
                    if abs(dx) > 1e-9:
                        t_clip = max(0.0, min(1.0, (corner2_x - f2_x_first) / dx))
                        f2_x_last = f2_x_first + t_clip * dx
                        f2_z_last = f2_z_first + t_clip * (f2_z_last - f2_z_first)
                f2_inner_y = landing1_y
                f2_outer_y = landing1_y + width
                f1_outer_x = width - corner1_x
                f2_x_last_ext = None

            landing2_z = turn2_winder_start * rise
            land2_top = landing2_z + STRINGER_DROP

            # Flight 3: outer = wall side, inner = newel side
            # f3_wall_x is the outer (wall) edge — inner/outer are swapped vs flight 1
            if turn1_dir == turn2_dir:
                f3_outer_x = flight3_start_x + corner1_x        # wall side
                f3_inner_x = flight3_start_x + width - corner1_x  # newel side
            else:
                f3_outer_x = flight3_start_x + width - corner1_x  # wall side
                f3_inner_x = flight3_start_x + corner1_x          # newel side

            # Flight 3 coordinates + clipping + outer extension
            f3_y_first = flight3_start_y - nosing + riser_t / 2 + flight3_shift_y
            f3_y_first_unclipped = f3_y_first  # Save for newel post face calculations
            f3_y_last = flight3_start_y - flight3_treads * going - nosing + riser_t / 2 + flight3_shift_y
            f3_z_first = flight3_riser_start * rise + nzs
            f3_z_last = (flight3_riser_start + flight3_treads) * rise + nzs
            # Clip near end at corner2 post centre Y
            if flight3_treads > 0:
                dy = f3_y_last - f3_y_first
                if abs(dy) > 1e-9:
                    t_clip = (corner2_y - f3_y_first) / dy
                    t_clip = max(0.0, min(1.0, t_clip))
                    f3_y_first = f3_y_first + t_clip * dy if t_clip > 0 else f3_y_first
                    f3_z_first = f3_z_first + t_clip * (f3_z_last - f3_z_first) if t_clip > 0 else f3_z_first
            # Flight 3 outer extension along pitch
            f3_y_first_ext, f3_z_first_ext = f3_y_first, f3_z_first
            f3_dy = f3_y_last - f3_y_first
            f3_dz = f3_z_last - f3_z_first
            if abs(f3_dz) > 1e-9:
                z_ext3 = land2_top - STRINGER_PITCH_OFFSET
                f3_y_first_ext = f3_y_first + (z_ext3 - f3_z_first) * f3_dy / f3_dz
                f3_z_first_ext = z_ext3

            # === Turn 2 landing stringers — outer endpoints linked to extensions ===
            st2 = STRINGER_THICKNESS / 2
            # Outer corner newel position
            outer2_corner_y = corner2_y + width
            # Y-direction landing stringer masters the X stringer: extends through the full X
            # stringer thickness to its rear edge (+st2 past the X stringer centre).
            f3_landing_y_start = outer2_corner_y + st2
            if half_landing:
                # The continuous rear stringer masters this corner instead —
                # the side stringer butts against its near face rather than
                # running through to its far face.
                f3_landing_y_start = outer2_corner_y - st2
            f3_landing_y_end = f3_y_first_unclipped + hp if render_outer else f3_y_first_ext
            # In wall condition, drop landing stringers to align top edge with flight stringers
            landing2_z_stringer = landing2_z if render_outer else (landing2_z - STRINGER_PITCH_OFFSET)
            # Outer landing stringers - Y runs newel-to-newel, X stops flush with Y stringer face
            meshes.append(_stringer_landing_y(f3_outer_x, f3_landing_y_start, f3_landing_y_end, landing2_z_stringer))
            x_inner_end = f2_x_last_ext if f2_x_last_ext is not None else corner2_x
            if f3_outer_x < x_inner_end:
                # X stringer approaching from right, stop at right face of Y stringer
                meshes.append(_stringer_landing_x(outer2_corner_y, x_inner_end, f3_outer_x + st2, landing2_z_stringer))
                if render_outer:
                    # Run from newel post face to newel post face to eliminate gaps
                    meshes.append(_handrail_landing_x(outer2_corner_y, f2_x_last - hp, f3_outer_x + hp, landing2_z, **hr_kw))
                    meshes.append(_baserail_landing_x(outer2_corner_y, f2_x_last - hp, f3_outer_x + hp, landing2_z, **br_kw))
                    meshes.extend(_spindles_landing_x(outer2_corner_y, f2_x_last - hp, f3_outer_x + hp, landing2_z, **sp_kw))
            else:
                # X stringer approaching from left, stop at left face of Y stringer
                meshes.append(_stringer_landing_x(outer2_corner_y, x_inner_end, f3_outer_x - st2, landing2_z_stringer))
                if render_outer:
                    # Run from newel post face to newel post face to eliminate gaps
                    meshes.append(_handrail_landing_x(outer2_corner_y, f2_x_last + hp, f3_outer_x - hp, landing2_z, **hr_kw))
                    meshes.append(_baserail_landing_x(outer2_corner_y, f2_x_last + hp, f3_outer_x - hp, landing2_z, **br_kw))
                    meshes.extend(_spindles_landing_x(outer2_corner_y, f2_x_last + hp, f3_outer_x - hp, landing2_z, **sp_kw))
            if render_outer:
                # Add Y-direction landing handrail, baserail, and spindles
                # Run from newel post face to newel post face to eliminate gaps
                meshes.append(_handrail_landing_y(f3_outer_x, corner2_y + width - hp, f3_y_first_unclipped + hp, landing2_z, **hr_kw))
                meshes.append(_baserail_landing_y(f3_outer_x, corner2_y + width - hp, f3_y_first_unclipped + hp, landing2_z, **br_kw))
                meshes.extend(_spindles_landing_y(f3_outer_x, corner2_y + width - hp, f3_y_first_unclipped + hp, landing2_z, **sp_kw))

            # === Flight 3 stringers (notched for threshold, flush with riser back) ===
            z_fl = riser_t * rise / (2 * going)
            f3_y_last_fl = f3_y_last - riser_t / 2
            f3_z_last_fl = f3_z_last + z_fl
            top_face_y = top_post_y + hp
            dy3h = f3_y_last - f3_y_first
            if render_inner:
                dy3s = f3_y_last_fl - f3_y_first
                f3_y_end_c, f3_z_end_c = f3_y_last_fl, f3_z_last_fl
                if abs(dy3s) > 1e-9 and top_face_y > f3_y_last_fl:
                    t_c = max(0.0, min(1.0, (top_face_y - f3_y_first) / dy3s))
                    f3_y_end_c = f3_y_first + t_c * dy3s
                    f3_z_end_c = f3_z_first + t_c * (f3_z_last_fl - f3_z_first)
                f3_y_hr_c, f3_z_hr_c = f3_y_last, f3_z_last
                if abs(dy3h) > 1e-9 and top_face_y > f3_y_last:
                    t_c = max(0.0, min(1.0, (top_face_y - f3_y_first) / dy3h))
                    f3_y_hr_c = f3_y_first + t_c * dy3h
                    f3_z_hr_c = f3_z_first + t_c * (f3_z_last - f3_z_first)
                # Trim start at corner2 newel face
                c2_face_f3 = (corner2_y + c2_hp) if f3_y_first_unclipped > corner2_y else (corner2_y - c2_hp)
                dy3_full = f3_y_last - f3_y_first
                if abs(dy3_full) > 1e-9:
                    t_c2f = (c2_face_f3 - f3_y_first) / dy3_full
                    f3_z_c2 = f3_z_first + t_c2f * (f3_z_last - f3_z_first)
                else:
                    f3_z_c2 = f3_z_first
                if abs(dy3s) > 1e-9:
                    t_c2fs = (c2_face_f3 - f3_y_first) / dy3s
                    f3_z_c2s = f3_z_first + t_c2fs * (f3_z_last_fl - f3_z_first)
                else:
                    f3_z_c2s = f3_z_first
                meshes.append(_stringer_flight_y(f3_inner_x, c2_face_f3, f3_z_c2s,
                                                 f3_y_end_c, f3_z_end_c))
                meshes.append(_handrail_flight_y(f3_inner_x, c2_face_f3, f3_z_c2,
                                                 f3_y_hr_c, f3_z_hr_c, **hr_kw))
                meshes.append(_baserail_flight_y(f3_inner_x, c2_face_f3, f3_z_c2s,
                                                 f3_y_end_c, f3_z_end_c, **br_kw))
                meshes.extend(_spindles_flight_y(f3_inner_x, c2_face_f3, f3_z_c2,
                                                 f3_y_hr_c, f3_z_hr_c, **sp_kw))
            else:
                meshes.append(_stringer_flight_y_notched(f3_inner_x, f3_y_first, f3_z_first,
                                                         f3_y_last_fl, f3_z_last_fl, ftf, thresh_back_y, tread_t))
            if render_outer:
                # Outer flight 3: from pitch-change newel face to top newel face
                pc_face_f3 = f3_y_first - hp  # -Y face (toward flight)
                top_face_y_out = top_post_y + hp  # +Y face (toward flight)
                f3_y0_oc, f3_z0_oc = f3_y_first, f3_z_first
                f3_y1_oc, f3_z1_oc = f3_y_last, f3_z_last
                if abs(dy3h) > 1e-9:
                    t_c0 = max(0.0, min(1.0, (pc_face_f3 - f3_y_first) / dy3h))
                    f3_y0_oc = f3_y_first + t_c0 * dy3h
                    f3_z0_oc = f3_z_first + t_c0 * (f3_z_last - f3_z_first)
                    t_c1 = max(0.0, min(1.0, (top_face_y_out - f3_y_first) / dy3h))
                    f3_y1_oc = f3_y_first + t_c1 * dy3h
                    f3_z1_oc = f3_z_first + t_c1 * (f3_z_last - f3_z_first)
                meshes.append(_stringer_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc))
                meshes.append(_handrail_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **hr_kw))
                meshes.append(_baserail_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **br_kw))
                meshes.extend(_spindles_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **sp_kw))
            else:
                meshes.append(_stringer_flight_y_notched(f3_outer_x, f3_y_first_ext, f3_z_first_ext,
                                                         f3_y_last_fl, f3_z_last_fl, ftf, thresh_back_y, tread_t))

    # --- Pitched stringers for winder flights ---
    if actual_winders1 > 0:
        nzs = rise * nosing / going
        f1_inner_x = corner1_x
        f1_outer_x = width - corner1_x

        # Flight 1 stringers
        f1_y0 = flight1_shift_y
        f1_y1 = flight1_treads * going + flight1_shift_y
        f1_z0 = rise + nzs
        f1_z1 = (flight1_treads + 1) * rise + nzs
        bot_face_y = bottom_post_y + hp
        dy1 = f1_y1 - f1_y0
        if flight1_treads > 0:
            if render_inner:
                f1_y0_c, f1_z0_c = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_c = f1_y0 + t_c * dy1
                    f1_z0_c = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer = f1_z0
                # Trim top end at corner1 newel -Y face
                c1_face_y_f1 = corner1_y - c1_hp
                if abs(dy1) > 1e-9:
                    t_top = max(0.0, min(1.0, (c1_face_y_f1 - f1_y0) / dy1))
                    f1_y1_ic = f1_y0 + t_top * dy1
                    f1_z1_ic = f1_z0 + t_top * (f1_z1 - f1_z0)
                else:
                    f1_y1_ic, f1_z1_ic = f1_y1, f1_z1
                meshes.append(_stringer_flight_y(f1_inner_x, f1_y0_stringer, f1_z0_stringer, f1_y1_ic, f1_z1_ic, clip_z_min=0))
                meshes.append(_handrail_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **hr_kw))
                meshes.append(_baserail_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **br_kw))
                meshes.extend(_spindles_flight_y(f1_inner_x, f1_y0_c, f1_z0_c, f1_y1_ic, f1_z1_ic, **sp_kw))
            else:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(f1_inner_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))

        # Turn 1 winder outer stringer geometry
        outer_corner_y1 = landing1_y + width
        f2_inner_y = landing1_y
        f2_outer_y = landing1_y + width
        if turn1_dir == "left":
            f2_x_first = -winder_offset1 - nosing - riser_t / 2
            f2_x_last = -(flight2_treads * going) - winder_offset1 - nosing - riser_t / 2
        else:
            f2_x_first = width + winder_offset1 + nosing + riser_t / 2
            f2_x_last = width + flight2_treads * going + winder_offset1 + nosing + riser_t / 2
        f2_z_first = flight2_riser_start * rise + nzs
        f2_z_last = (flight2_riser_start + flight2_treads) * rise + nzs
        wy_len = abs(outer_corner_y1 - f1_y1)
        wx_len = abs(f1_outer_x - f2_x_first)
        total_path = wy_len + wx_len
        z_winder = f2_z_first - f1_z1
        z_corner = f1_z1 + z_winder * wy_len / total_path if total_path > 1e-9 else f1_z1

        if render_outer:
            if flight1_treads > 0:
                # Outer flight 1: clipped at bottom and pitch-change newel faces
                f1_y0_oc, f1_z0_oc = f1_y0, f1_z0
                if abs(dy1) > 1e-9 and bot_face_y > f1_y0:
                    t_c = min(1.0, (bot_face_y - f1_y0) / dy1)
                    f1_y0_oc = f1_y0 + t_c * dy1
                    f1_z0_oc = f1_z0 + t_c * (f1_z1 - f1_z0)
                # Stringer terminates at rear face of bottom post (no extension for balustrade)
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_stringer_outer = bot_face_y
                if abs(f1_y1 - f1_y0) > 1e-9:
                    t_stringer = (bot_face_y - f1_y0) / (f1_y1 - f1_y0)
                    f1_z0_stringer_outer = f1_z0 + t_stringer * (f1_z1 - f1_z0)
                else:
                    f1_z0_stringer_outer = f1_z0
                meshes.append(_stringer_flight_y(f1_outer_x, f1_y0_stringer_outer, f1_z0_stringer_outer, f1_y1, f1_z1, clip_z_min=0))
                meshes.append(_handrail_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **hr_kw))
                meshes.append(_baserail_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **br_kw))
                meshes.extend(_spindles_flight_y(f1_outer_x, f1_y0_oc, f1_z0_oc, f1_y1, f1_z1, **sp_kw))
            # Winder Y-piece: handrail/baserail/spindles from pitch-change newel to outer corner newel
            # Terminate Y-piece flush with front face of X-piece stringer (X-piece masters)
            st2 = STRINGER_THICKNESS / 2
            dy_w = outer_corner_y1 - f1_y1
            y_ext = outer_corner_y1 - st2
            z_y_ext = z_corner - st2 * (z_corner - f1_z1) / dy_w if abs(dy_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_y(f1_outer_x, f1_y1, f1_z1, y_ext, z_y_ext,
                                             clip_z_min=0 if flight1_treads == 0 else None))
            pc1_face_y_end = f1_y1 + hp
            oc_face_y = outer_corner_y1 - hp
            if abs(dy_w) > 1e-9:
                t_oc_y = (oc_face_y - f1_y1) / dy_w
                z_oc_y = f1_z1 + t_oc_y * (z_corner - f1_z1)
            else:
                z_oc_y = z_corner
            meshes.append(_handrail_flight_y(f1_outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **hr_kw))
            meshes.append(_baserail_flight_y(f1_outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **br_kw))
            meshes.extend(_spindles_flight_y(f1_outer_x, pc1_face_y_end, f1_z1, oc_face_y, z_oc_y, **sp_kw))
            # Winder X-piece: handrail/baserail/spindles from outer corner newel to pitch-change newel
            # X-piece extends to Y-piece outer face so upper flight masters at corner
            dx_w = f2_x_first - f1_outer_x
            x_ext = (f1_outer_x + st2) if turn1_dir == "left" else (f1_outer_x - st2)
            z_x_ext = z_corner + (x_ext - f1_outer_x) * (f2_z_first - z_corner) / dx_w if abs(dx_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y1, x_ext, z_x_ext, f2_x_first, f2_z_first))
            if turn1_dir == "left":
                oc_face_x = f1_outer_x - hp
                pc2_face_x = f2_x_first + hp
            else:
                oc_face_x = f1_outer_x + hp
                pc2_face_x = f2_x_first - hp
            if abs(dx_w) > 1e-9:
                t_oc = (oc_face_x - f1_outer_x) / dx_w
                z_oc = z_corner + t_oc * (f2_z_first - z_corner)
                t_pc = (pc2_face_x - f1_outer_x) / dx_w
                z_pc = z_corner + t_pc * (f2_z_first - z_corner)
            else:
                z_oc, z_pc = z_corner, f2_z_first
            meshes.append(_handrail_flight_x(outer_corner_y1, oc_face_x, z_oc, pc2_face_x, z_pc, **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y1, oc_face_x, z_oc, pc2_face_x, z_pc, **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y1, oc_face_x, z_oc, pc2_face_x, z_pc, **sp_kw))
            # Outer flight 2: from pitch-change newel to next pitch-change/top newel
            f2_dx = f2_x_last - f2_x_first
            if turn1_dir == "left":
                pc2_start_x = f2_x_first - hp
                pc2_end_x = f2_x_last + hp if actual_winders2 > 0 else f2_x_last + hp
            else:
                pc2_start_x = f2_x_first + hp
                pc2_end_x = f2_x_last - hp if actual_winders2 > 0 else f2_x_last - hp
            f2_x0_oc, f2_z0_oc = f2_x_first, f2_z_first
            f2_x1_oc, f2_z1_oc = f2_x_last, f2_z_last
            if abs(f2_dx) > 1e-9:
                t_c = max(0.0, min(1.0, (pc2_start_x - f2_x_first) / f2_dx))
                f2_x0_oc = f2_x_first + t_c * f2_dx
                f2_z0_oc = f2_z_first + t_c * (f2_z_last - f2_z_first)
                t_c2 = max(0.0, min(1.0, (pc2_end_x - f2_x_first) / f2_dx))
                f2_x1_oc = f2_x_first + t_c2 * f2_dx
                f2_z1_oc = f2_z_first + t_c2 * (f2_z_last - f2_z_first)
            meshes.append(_stringer_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc))
            meshes.append(_handrail_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **hr_kw))
            meshes.append(_baserail_flight_x(f2_outer_y, f2_x0_oc, f2_z0_oc, f2_x1_oc, f2_z1_oc, **br_kw))
            if abs(f2_dx) > 1e-9:
                meshes.extend(_spindles_flight_x(f2_outer_y, pc2_start_x, f2_z0_oc, pc2_end_x, f2_z1_oc, **sp_kw))
        else:
            # Extend winder corner stringers: upper flight masters lower
            st2 = STRINGER_THICKNESS / 2
            dy_w = outer_corner_y1 - f1_y1
            y_ext = outer_corner_y1 - st2
            z_y_ext = z_corner - st2 * (z_corner - f1_z1) / dy_w if abs(dy_w) > 1e-9 else z_corner
            if flight1_treads > 0:
                _slope = (f1_z1 - f1_z0) / (f1_y1 - f1_y0) if abs(f1_y1 - f1_y0) > 1e-9 else 0
                f1_y0_w = f1_y0 - WALL_STRINGER_EXTENSION
                f1_z0_w = f1_z0 - WALL_STRINGER_EXTENSION * _slope
                meshes.append(_stringer_flight_y(f1_outer_x, f1_y0_w, f1_z0_w, f1_y1, f1_z1, clip_z_min=0))
                meshes.append(_stringer_flight_y(f1_outer_x, f1_y1, f1_z1, y_ext, z_y_ext))
            else:
                # Merge wall extension into winder Y-piece
                yp_slope = (z_corner - f1_z1) / (outer_corner_y1 - f1_y1) if abs(outer_corner_y1 - f1_y1) > 1e-9 else 0
                yp_y_start = f1_y1 - WALL_STRINGER_EXTENSION
                yp_z_start = f1_z1 - WALL_STRINGER_EXTENSION * yp_slope
                meshes.append(_stringer_flight_y(f1_outer_x, yp_y_start, yp_z_start, y_ext, z_y_ext, clip_z_min=0))
            dx_w = f2_x_first - f1_outer_x
            x_ext = (f1_outer_x + st2) if turn1_dir == "left" else (f1_outer_x - st2)
            z_x_ext = z_corner + (x_ext - f1_outer_x) * (f2_z_first - z_corner) / dx_w if abs(dx_w) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y1, x_ext, z_x_ext, f2_x_first, f2_z_first))
            meshes.append(_stringer_flight_x(f2_outer_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last))

        # Flight 2 inner stringers — trim to corner newel faces
        if render_inner:
            f2_dx = f2_x_last - f2_x_first
            if abs(f2_dx) > 1e-9:
                if turn1_dir == "left":
                    c1_face_x = corner1_x - c1_hp
                    c2_face_x = corner2_x + c2_hp
                else:
                    c1_face_x = corner1_x + c1_hp
                    c2_face_x = corner2_x - c2_hp
                t0 = (c1_face_x - f2_x_first) / f2_dx
                t1 = (c2_face_x - f2_x_first) / f2_dx
                f2_ic_z0 = f2_z_first + t0 * (f2_z_last - f2_z_first)
                f2_ic_z1 = f2_z_first + t1 * (f2_z_last - f2_z_first)
                meshes.append(_stringer_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1))
                meshes.append(_handrail_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **hr_kw))
                meshes.append(_baserail_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **br_kw))
                meshes.extend(_spindles_flight_x(f2_inner_y, c1_face_x, f2_ic_z0, c2_face_x, f2_ic_z1, **sp_kw))
            else:
                meshes.append(_stringer_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last))
                meshes.append(_handrail_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **hr_kw))
                meshes.append(_baserail_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **br_kw))
                meshes.extend(_spindles_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last, **sp_kw))
        else:
            meshes.append(_stringer_flight_x(f2_inner_y, f2_x_first, f2_z_first, f2_x_last, f2_z_last))

    if actual_winders2 > 0:
        nzs = rise * nosing / going
        # Flight 3 X positions
        if turn1_dir == turn2_dir:
            f3_outer_x = flight3_start_x + corner1_x
            f3_inner_x = flight3_start_x + width - corner1_x
        else:
            f3_outer_x = flight3_start_x + width - corner1_x
            f3_inner_x = flight3_start_x + corner1_x

        # Flight 3 coordinates
        f3_y_first = flight3_start_y - nosing + riser_t / 2 + flight3_shift_y
        f3_y_last = flight3_start_y - flight3_treads * going - nosing + riser_t / 2 + flight3_shift_y
        f3_z_first = flight3_riser_start * rise + nzs
        f3_z_last = (flight3_riser_start + flight3_treads) * rise + nzs
        z_fl = riser_t * rise / (2 * going)
        f3_y_last_fl = f3_y_last - riser_t / 2
        f3_z_last_fl = f3_z_last + z_fl
        top_face_y = top_post_y + hp
        dy3h = f3_y_last - f3_y_first

        if flight3_treads > 0:
            if render_inner:
                dy3s = f3_y_last_fl - f3_y_first
                f3_y_end_c, f3_z_end_c = f3_y_last_fl, f3_z_last_fl
                if abs(dy3s) > 1e-9 and top_face_y > f3_y_last_fl:
                    t_c = max(0.0, min(1.0, (top_face_y - f3_y_first) / dy3s))
                    f3_y_end_c = f3_y_first + t_c * dy3s
                    f3_z_end_c = f3_z_first + t_c * (f3_z_last_fl - f3_z_first)
                f3_y_hr_c, f3_z_hr_c = f3_y_last, f3_z_last
                if abs(dy3h) > 1e-9 and top_face_y > f3_y_last:
                    t_c = max(0.0, min(1.0, (top_face_y - f3_y_first) / dy3h))
                    f3_y_hr_c = f3_y_first + t_c * dy3h
                    f3_z_hr_c = f3_z_first + t_c * (f3_z_last - f3_z_first)
                # Trim start at corner2 newel face
                c2_face_f3 = (corner2_y + c2_hp) if f3_y_first > corner2_y else (corner2_y - c2_hp)
                dy3_full = f3_y_last - f3_y_first
                if abs(dy3_full) > 1e-9:
                    t_c2f = (c2_face_f3 - f3_y_first) / dy3_full
                    f3_z_c2 = f3_z_first + t_c2f * (f3_z_last - f3_z_first)
                else:
                    f3_z_c2 = f3_z_first
                if abs(dy3s) > 1e-9:
                    t_c2fs = (c2_face_f3 - f3_y_first) / dy3s
                    f3_z_c2s = f3_z_first + t_c2fs * (f3_z_last_fl - f3_z_first)
                else:
                    f3_z_c2s = f3_z_first
                meshes.append(_stringer_flight_y(f3_inner_x, c2_face_f3, f3_z_c2s,
                                                 f3_y_end_c, f3_z_end_c))
                meshes.append(_handrail_flight_y(f3_inner_x, c2_face_f3, f3_z_c2,
                                                 f3_y_hr_c, f3_z_hr_c, **hr_kw))
                meshes.append(_baserail_flight_y(f3_inner_x, c2_face_f3, f3_z_c2s,
                                                 f3_y_end_c, f3_z_end_c, **br_kw))
                meshes.extend(_spindles_flight_y(f3_inner_x, c2_face_f3, f3_z_c2,
                                                 f3_y_hr_c, f3_z_hr_c, **sp_kw))
            else:
                meshes.append(_stringer_flight_y_notched(f3_inner_x, f3_y_first, f3_z_first,
                                                         f3_y_last_fl, f3_z_last_fl, ftf, thresh_back_y, tread_t))

        # Turn 2 winder outer stringer geometry
        if turn1_dir == "left":
            f2_x_end = -(flight2_treads * going) - winder_offset1 - nosing - riser_t / 2
        else:
            f2_x_end = width + flight2_treads * going + winder_offset1 + nosing + riser_t / 2
        f2_z_end = (flight2_riser_start + flight2_treads) * rise + nzs
        outer_corner_y2 = corner2_y + width
        wx_len = abs(f3_outer_x - f2_x_end)
        wy_len = abs(outer_corner_y2 - f3_y_first)
        total_path = wx_len + wy_len
        z_winder = f3_z_first - f2_z_end
        z_corner = f2_z_end + z_winder * wx_len / total_path if total_path > 1e-9 else f2_z_end

        if render_outer:
            # Winder X-piece with balustrade (from pitch-change newel at f2 end to outer corner)
            # Extend stringer past corner by STRINGER_THICKNESS/2 to fill gap
            st2 = STRINGER_THICKNESS / 2
            dx_w2 = f3_outer_x - f2_x_end
            x_ext2 = f3_outer_x + (-st2 if dx_w2 > 0 else st2) if abs(dx_w2) > 1e-9 else f3_outer_x
            z_x_ext2 = z_corner - st2 * (z_corner - f2_z_end) / abs(dx_w2) if abs(dx_w2) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y2, f2_x_end, f2_z_end, x_ext2, z_x_ext2))
            if turn1_dir == "left":
                pc_f2end_face_x = f2_x_end - hp  # -X face toward X-piece
                oc2_face_x = f3_outer_x + hp  # +X face of outer corner newel
            else:
                pc_f2end_face_x = f2_x_end + hp
                oc2_face_x = f3_outer_x - hp
            if abs(dx_w2) > 1e-9:
                t_pc2 = (pc_f2end_face_x - f2_x_end) / dx_w2
                z_pc2 = f2_z_end + t_pc2 * (z_corner - f2_z_end)
                t_oc2 = (oc2_face_x - f2_x_end) / dx_w2
                z_oc2 = f2_z_end + t_oc2 * (z_corner - f2_z_end)
            else:
                z_pc2, z_oc2 = f2_z_end, z_corner
            meshes.append(_handrail_flight_x(outer_corner_y2, pc_f2end_face_x, z_pc2, oc2_face_x, z_oc2, **hr_kw))
            meshes.append(_baserail_flight_x(outer_corner_y2, pc_f2end_face_x, z_pc2, oc2_face_x, z_oc2, **br_kw))
            meshes.extend(_spindles_flight_x(outer_corner_y2, pc_f2end_face_x, z_pc2, oc2_face_x, z_oc2, **sp_kw))
            # Winder Y-piece with balustrade (from outer corner to pitch-change newel at f3 start)
            # Extend stringer past corner by STRINGER_THICKNESS/2 to fill gap
            dy_w2 = f3_y_first - outer_corner_y2
            y_ext2 = outer_corner_y2 + st2
            z_y_ext2 = z_x_ext2  # match X-piece end height so top surfaces align at corner
            meshes.append(_stringer_flight_y(f3_outer_x, y_ext2, z_y_ext2, f3_y_first, f3_z_first))
            oc2_face_y = outer_corner_y2 - hp  # -Y face of outer corner newel
            pc_f3_face_y = f3_y_first + hp  # +Y face of pitch-change newel
            if abs(dy_w2) > 1e-9:
                t_pc3 = (pc_f3_face_y - outer_corner_y2) / dy_w2
                z_pc3 = z_corner + t_pc3 * (f3_z_first - z_corner)
            else:
                z_pc3 = f3_z_first
            meshes.append(_handrail_flight_y(f3_outer_x, oc2_face_y, z_corner, pc_f3_face_y, z_pc3, **hr_kw))
            meshes.append(_baserail_flight_y(f3_outer_x, oc2_face_y, z_corner, pc_f3_face_y, z_pc3, **br_kw))
            meshes.extend(_spindles_flight_y(f3_outer_x, oc2_face_y, z_corner, pc_f3_face_y, z_pc3, **sp_kw))
            if flight3_treads > 0:
                # Outer flight 3: from pitch-change newel face to top newel face
                pc_face_f3 = f3_y_first - hp
                top_face_y_out = top_post_y + hp
                f3_y0_oc, f3_z0_oc = f3_y_first, f3_z_first
                f3_y1_oc, f3_z1_oc = f3_y_last, f3_z_last
                if abs(dy3h) > 1e-9:
                    t_c0 = max(0.0, min(1.0, (pc_face_f3 - f3_y_first) / dy3h))
                    f3_y0_oc = f3_y_first + t_c0 * dy3h
                    f3_z0_oc = f3_z_first + t_c0 * (f3_z_last - f3_z_first)
                    t_c1 = max(0.0, min(1.0, (top_face_y_out - f3_y_first) / dy3h))
                    f3_y1_oc = f3_y_first + t_c1 * dy3h
                    f3_z1_oc = f3_z_first + t_c1 * (f3_z_last - f3_z_first)
                meshes.append(_stringer_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc))
                meshes.append(_handrail_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **hr_kw))
                meshes.append(_baserail_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **br_kw))
                meshes.extend(_spindles_flight_y(f3_outer_x, f3_y0_oc, f3_z0_oc, f3_y1_oc, f3_z1_oc, **sp_kw))
        else:
            # Extend winder corner stringers by STRINGER_THICKNESS/2 to fill gap
            st2 = STRINGER_THICKNESS / 2
            dx_w2 = f3_outer_x - f2_x_end
            x_ext2 = f3_outer_x + (-st2 if dx_w2 > 0 else st2) if abs(dx_w2) > 1e-9 else f3_outer_x
            z_x_ext2 = z_corner - st2 * (z_corner - f2_z_end) / abs(dx_w2) if abs(dx_w2) > 1e-9 else z_corner
            meshes.append(_stringer_flight_x(outer_corner_y2, f2_x_end, f2_z_end, x_ext2, z_x_ext2))
            dy_w2 = f3_y_first - outer_corner_y2
            y_ext2 = outer_corner_y2 + st2
            z_y_ext2 = z_x_ext2  # match X-piece end height so top surfaces align at corner
            if flight3_treads == 0:
                # Merge Y-piece with threshold notch into one stringer
                meshes.append(_stringer_flight_y_notched(f3_outer_x, y_ext2, z_y_ext2,
                                                         f3_y_last_fl, f3_z_last_fl, ftf, thresh_back_y, tread_t))
            else:
                meshes.append(_stringer_flight_y(f3_outer_x, y_ext2, z_y_ext2, f3_y_first, f3_z_first))
                meshes.append(_stringer_flight_y_notched(f3_outer_x, f3_y_first, f3_z_first,
                                                         f3_y_last_fl, f3_z_last_fl, ftf, thresh_back_y, tread_t))

    # --- Newel posts (top = 150mm above highest abutting handrail) ---
    NEWEL_CAP = 150.0
    hr_rise = p["handrail_rise"]
    nzs_hr = rise * nosing / going

    # Inner newel posts
    if render_inner:
        if flight1_treads > 0:
            hr_bot = rise + nzs_hr + hr_rise
            bot_h = hr_bot + NEWEL_CAP
            meshes.append(_box_mesh(corner1_x, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355"))
        hr_c1_f1 = (flight1_treads + 1) * rise + nzs_hr + hr_rise
        hr_c1_f2 = flight2_riser_start * rise + nzs_hr + hr_rise
        c1_h = max(hr_c1_f1, hr_c1_f2) + NEWEL_CAP
        meshes.append(_box_mesh(corner1_x, landing1_y, c1_h / 2, c1_ns, c1_ns, c1_h, "#8B7355"))
        hr_c2_f2 = (flight2_riser_start + flight2_treads) * rise + nzs_hr + hr_rise
        hr_c2_f3 = flight3_riser_start * rise + nzs_hr + hr_rise
        c2_h = max(hr_c2_f2, hr_c2_f3) + NEWEL_CAP
        meshes.append(_box_mesh(corner2_x, corner2_y, c2_h / 2, c2_ns, c2_ns, c2_h, "#8B7355"))
        if flight3_treads > 0:
            # Top newel extends FROM cutting plane (150mm below stringer bottom) UPWARD
            pitch_line_top = (flight3_riser_start + flight3_treads) * rise + nzs_hr
            newel_bottom = pitch_line_top - 400.0
            newel_top = pitch_line_top + hr_rise + NEWEL_CAP
            top_h = newel_top - newel_bottom
            top_z_center = (newel_bottom + newel_top) / 2
            meshes.append(_box_mesh(corner2_x, top_post_y, top_z_center, ns, ns, top_h, "#8B7355"))
    else:
        # Wall condition on inner side: add stub newels at corners (no stringers)
        # Corner 1: 50mm below F1 stringer bottom, 50mm above F2 stringer top
        pitch_c1_f1 = (flight1_treads + 1) * rise + nzs_hr
        pitch_c1_f2 = flight2_riser_start * rise + nzs_hr
        f1_stringer_bottom_c1 = pitch_c1_f1 - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
        f2_stringer_top_c1    = pitch_c1_f2 + STRINGER_PITCH_OFFSET
        stub_bottom_c1 = f1_stringer_bottom_c1 - 50.0
        stub_top_c1    = f2_stringer_top_c1    + 50.0
        stub_h_c1 = stub_top_c1 - stub_bottom_c1
        stub_z_center_c1 = (stub_top_c1 + stub_bottom_c1) / 2
        meshes.append(_box_mesh(corner1_x, landing1_y, stub_z_center_c1, ns, ns, stub_h_c1, "#8B7355"))
        # Corner 2: 50mm below F2 stringer bottom, 50mm above F3 stringer top
        pitch_c2_f2 = (flight2_riser_start + flight2_treads) * rise + nzs_hr
        pitch_c2_f3 = flight3_riser_start * rise + nzs_hr
        f2_stringer_bottom_c2 = pitch_c2_f2 - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
        f3_stringer_top_c2    = pitch_c2_f3 + STRINGER_PITCH_OFFSET
        stub_bottom_c2 = f2_stringer_bottom_c2 - 50.0
        stub_top_c2    = f3_stringer_top_c2    + 50.0
        if half_landing:
            # Flight 2 doesn't exist here (0 treads), so pitch_c2_f2 collapses
            # to the flat landing level and gives corner 2's stub almost no
            # downward reach. Anchor its bottom the same way corner 1's is
            # (against flight 1's real stringer pitch) so both well stubs
            # extend down to the same level.
            stub_bottom_c2 = stub_bottom_c1
        stub_h_c2 = stub_top_c2 - stub_bottom_c2
        stub_z_center_c2 = (stub_top_c2 + stub_bottom_c2) / 2
        meshes.append(_box_mesh(corner2_x, corner2_y, stub_z_center_c2, ns, ns, stub_h_c2, "#8B7355"))
        # Note: Stub stringers removed - they were causing green artifacts

    # Outer newel posts
    if render_outer:
        nzs_w = rise * nosing / going
        outer_x = width - corner1_x
        outer_y_pos = landing1_y + width
        if turn1_dir == turn2_dir:
            f3_outer_x_val = flight3_start_x + corner1_x
        else:
            f3_outer_x_val = flight3_start_x + width - corner1_x
        if turn1_dir == "left":
            f2_x0_val = -winder_offset1 - nosing - riser_t / 2
            f2_x_end_val = -(flight2_treads * going) - winder_offset1 - nosing - riser_t / 2
        else:
            f2_x0_val = width + winder_offset1 + nosing + riser_t / 2
            f2_x_end_val = width + flight2_treads * going + winder_offset1 + nosing + riser_t / 2
        f1_y1_val = flight1_treads * going + flight1_shift_y
        f3_y_first_val = flight3_start_y - nosing + riser_t / 2 + flight3_shift_y

        # Bottom newel
        if flight1_treads > 0:
            hr_bot = rise + nzs_w + hr_rise
            bot_h = hr_bot + NEWEL_CAP
            meshes.append(_box_mesh(outer_x, bottom_post_y, bot_h / 2, ns, ns, bot_h, "#8B7355"))

        # Turn 1 pitch-change at flight 1 end
        hr_pc1 = (flight1_treads + 1) * rise + nzs_w + hr_rise
        pc1_h = hr_pc1 + NEWEL_CAP
        meshes.append(_box_mesh(outer_x, f1_y1_val, pc1_h / 2, ns, ns, pc1_h, "#8B7355"))

        if actual_winders1 > 0:
            # Outer corner 1 - match stub newel pattern (no hr_rise, just pitch line)
            oc1_pitch = max((flight1_treads + 1) * rise + nzs_w,
                           flight2_riser_start * rise + nzs_w)
            oc1_h = oc1_pitch + STRINGER_PITCH_OFFSET + hr_rise + NEWEL_CAP - 350.0
            meshes.append(_box_mesh(outer_x, outer_y_pos, oc1_h / 2, ns, ns, oc1_h, "#8B7355"))
            # Pitch-change at flight 2 start
            hr_pc_f2s = flight2_riser_start * rise + nzs_w + hr_rise
            pc_f2s_h = hr_pc_f2s + NEWEL_CAP
            meshes.append(_box_mesh(f2_x0_val, outer_y_pos, pc_f2s_h / 2, ns, ns, pc_f2s_h, "#8B7355"))
        else:
            # Flat landing at turn 1 - match height of pitch-change newel (pc1)
            oc1_h = pc1_h  # Same height as pitch-change newel at flight 1 end
            meshes.append(_box_mesh(outer_x, outer_y_pos, oc1_h / 2, ns, ns, oc1_h, "#8B7355"))
            hr_pc_f2s = flight2_riser_start * rise + nzs_w + hr_rise
            pc_f2s_h = hr_pc_f2s + NEWEL_CAP
            # No flight 2 in half-landing mode: skip its rear pitch-change post.
            if not half_landing:
                meshes.append(_box_mesh(f2_x0_val, outer_y_pos, pc_f2s_h / 2, ns, ns, pc_f2s_h, "#8B7355"))

        if actual_winders2 > 0:
            # Pitch-change at flight 2 end
            hr_pc_f2e = (flight2_riser_start + flight2_treads) * rise + nzs_w + hr_rise
            pc_f2e_h = hr_pc_f2e + NEWEL_CAP
            outer_corner_y2_val = corner2_y + width
            meshes.append(_box_mesh(f2_x_end_val, outer_corner_y2_val, pc_f2e_h / 2, ns, ns, pc_f2e_h, "#8B7355"))
            # Outer corner 2 - match stub newel pattern
            oc2_pitch = max((flight2_riser_start + flight2_treads) * rise + nzs_w,
                           flight3_riser_start * rise + nzs_w)
            oc2_h = oc2_pitch + STRINGER_PITCH_OFFSET + hr_rise + NEWEL_CAP - 350.0
            meshes.append(_box_mesh(f3_outer_x_val, outer_corner_y2_val, oc2_h / 2, ns, ns, oc2_h, "#8B7355"))
            # Pitch-change at flight 3 start
            hr_pc_f3s = flight3_riser_start * rise + nzs_w + hr_rise
            pc_f3s_h = hr_pc_f3s + NEWEL_CAP
            meshes.append(_box_mesh(f3_outer_x_val, f3_y_first_val, pc_f3s_h / 2, ns, ns, pc_f3s_h, "#8B7355"))
        else:
            # Flat landing at turn 2 - match height of pitch-change newel (pc_t2a)
            outer_corner_y2_val = corner2_y + width
            hr_pc_t2a = (flight2_riser_start + flight2_treads) * rise + nzs_w + hr_rise
            pc_t2a_h = hr_pc_t2a + NEWEL_CAP
            # No flight 2 in half-landing mode: skip its rear pitch-change post.
            if not half_landing:
                meshes.append(_box_mesh(f2_x_end_val, outer_corner_y2_val, pc_t2a_h / 2, ns, ns, pc_t2a_h, "#8B7355"))
            # Outer corner 2 - same height as pitch-change newel at flight 2 end
            oc2_h = pc_t2a_h  # Match height of pc_t2a
            meshes.append(_box_mesh(f3_outer_x_val, outer_corner_y2_val, oc2_h / 2, ns, ns, oc2_h, "#8B7355"))
            # Pitch-change at flight 3 start
            hr_pc_t2b = flight3_riser_start * rise + nzs_w + hr_rise
            pc_t2b_h = hr_pc_t2b + NEWEL_CAP
            meshes.append(_box_mesh(f3_outer_x_val, f3_y_first_val, pc_t2b_h / 2, ns, ns, pc_t2b_h, "#8B7355"))

        # Top newel - extends FROM cutting plane (150mm below stringer bottom) UPWARD
        if flight3_treads > 0:
            pitch_line_top = (flight3_riser_start + flight3_treads) * rise + nzs_w
            newel_bottom = pitch_line_top - 400.0
            newel_top = pitch_line_top + hr_rise + NEWEL_CAP
            top_h = newel_top - newel_bottom
            top_z_center = (newel_bottom + newel_top) / 2
            meshes.append(_box_mesh(f3_outer_x_val, top_post_y, top_z_center, ns, ns, top_h, "#8B7355"))

    # --- Stub newels for wall conditions ---
    # In wall condition there are no full-height newels to terminate the
    # stringers against, so the boards end in mid-air. Add short stub newels
    # at every stringer termination point, following the same pattern as the
    # inner-corner stubs above: 50mm below the lower stringer bottom to 50mm
    # above the upper stringer top (or finished floor level at the top end).
    if not render_inner or not render_outer:
        nzs_w = rise * nosing / going
        if turn1_dir == turn2_dir:
            f3_outer_x_wall = flight3_start_x + corner1_x
            f3_inner_x_wall = flight3_start_x + width - corner1_x
        else:
            f3_outer_x_wall = flight3_start_x + width - corner1_x
            f3_inner_x_wall = flight3_start_x + corner1_x
        outer_x_wall = width - corner1_x

        def _add_stub(x, y, z_bot, z_top, name):
            h = z_top - z_bot
            if h <= 0:
                return
            meshes.append(_box_mesh(x, y, (z_top + z_bot) / 2, ns, ns, h, "#8B7355",
                                    name=name, ifc_type="newel"))

        # Bottom of Flight 1 — stub from 50mm below ground-level stringer
        # bottom up to 50mm above the first pitch line.
        if flight1_treads > 0:
            f1_pitch_bot = rise + nzs_hr
            f1_str_bot = f1_pitch_bot - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            stub_bot = max(0.0, f1_str_bot - 50.0)
            stub_top = f1_pitch_bot + STRINGER_PITCH_OFFSET + 50.0
            if not render_inner:
                _add_stub(corner1_x, bottom_post_y, stub_bot, stub_top,
                          "Inner Bottom Stub Newel")
            if not render_outer:
                _add_stub(outer_x_wall, bottom_post_y, stub_bot, stub_top,
                          "Outer Bottom Stub Newel")

        # Top of Flight 3 — stub from 50mm below the top stringer bottom up
        # to 50mm above finished floor level, terminating the notched stringers.
        if flight3_treads > 0:
            pitch_top = (flight3_riser_start + flight3_treads) * rise + nzs_hr
            f3_str_bot_top = pitch_top - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            stub_bot = f3_str_bot_top - 50.0
            stub_top = ftf + STRINGER_PITCH_OFFSET + 50.0
            if not render_inner:
                _add_stub(f3_inner_x_wall, top_post_y, stub_bot, stub_top,
                          "Inner Top Stub Newel")
            if not render_outer:
                _add_stub(f3_outer_x_wall, top_post_y, stub_bot, stub_top,
                          "Outer Top Stub Newel")

        # Outer landing corners — stub newels where the outer flight stringers
        # meet the flat landing stringers. Only for flat-landing turns; winder
        # turns already have their outer corner posts from the balustrade path.
        if not render_outer and actual_winders1 == 0 and actual_winders2 == 0:
            landing1_z_val = turn1_winder_start * rise
            landing2_z_val = turn2_winder_start * rise
            f1_y1_val = flight1_treads * going + flight1_shift_y
            outer_y_wall = landing1_y + width
            outer_corner_y2_wall = corner2_y + width

            pitch_f1_top = (flight1_treads + 1) * rise + nzs_w
            f1_str_bot = pitch_f1_top - (STRINGER_HEIGHT - STRINGER_PITCH_OFFSET)
            landing1_str_top = landing1_z_val + STRINGER_DROP + STRINGER_PITCH_OFFSET
            _add_stub(outer_x_wall, f1_y1_val, f1_str_bot - 50.0,
                      landing1_str_top + 50.0, "Outer Corner 1 Stub Newel")
            if not half_landing:
                _add_stub(outer_x_wall, outer_y_wall, f1_str_bot - 50.0,
                          landing1_str_top + 50.0, "Outer Corner 1 Rear Stub Newel")

            pitch_f3_bot = flight3_riser_start * rise + nzs_w
            f3_str_top_bot = pitch_f3_bot + STRINGER_PITCH_OFFSET
            landing2_str_top = landing2_z_val + STRINGER_DROP + STRINGER_PITCH_OFFSET
            _add_stub(f3_outer_x_wall, outer_corner_y2_wall,
                      landing2_str_top - STRINGER_HEIGHT - 50.0,
                      f3_str_top_bot + 50.0, "Outer Corner 2 Stub Newel")

    if half_landing:
        # Flight 2 has no treads, so any balustrade member that ran along it
        # collapses to a zero-length stub (e.g. the flight-2 outer handrail /
        # stringer / baserail). Drop these degenerate members.
        _cleaned = []
        for m in meshes:
            if m.get("type") == "box":
                sx, sy = m["ifc_size"][0], m["ifc_size"][1]
                if min(abs(sx), abs(sy)) < 2.0:
                    continue
            elif m.get("type") == "stringer":
                xs = [pt[0] for pt in m["profile"]]
                if max(xs) - min(xs) < 2.0:
                    continue
            _cleaned.append(m)
        meshes = _cleaned

        # The rear landing balustrade is emitted per flight (two segments with
        # a gap where the removed mid post was). Replace both with one
        # continuous run from outer newel to outer newel.
        rear_y = landing1_y + width
        # f1_outer_x/f3_outer_x are the abutting side stringers' CENTRELINES,
        # and also where the corner newels sit. The rail/spindles still
        # terminate at the newel post faces (corner_lo/corner_hi), but the
        # STRINGER BOARD extends half a thickness further out on each end,
        # so it reaches the true outer edge of the abutting side stringer
        # instead of stopping midway through it.
        corner_lo, corner_hi = min(f1_outer_x, f3_outer_x), max(f1_outer_x, f3_outer_x)
        ox_lo = corner_lo - STRINGER_THICKNESS / 2
        ox_hi = corner_hi + STRINGER_THICKNESS / 2

        def _is_rear(m):
            t = m.get("type")
            if t == "stringer":
                return m.get("axis") == "y" and abs(m.get("y", 1e9) - (rear_y - STRINGER_THICKNESS / 2)) < 25
            if t == "box" and m.get("ifc_type") in ("handrail", "baserail", "spindle"):
                c, s = m["ifc_center"], m["ifc_size"]
                if abs(c[1] - rear_y) > 40:
                    return False
                if m["ifc_type"] == "spindle":
                    # keep the corner side-spindles (which sit at an outer newel)
                    return corner_lo + 80 < c[0] < corner_hi - 80
                return s[0] > s[1]      # X-running rail, not a side (Y) rail
            return False

        meshes = [m for m in meshes if not _is_rear(m)]
        # In wall condition (no outer balustrade), the stringer top drops to
        # align with the flight stringers either side of it — same convention
        # every other landing stringer in this file follows.
        rear_z_stringer = landing2_z if render_outer else (landing2_z - STRINGER_PITCH_OFFSET)
        meshes.append(_stringer_landing_x(rear_y, ox_lo, ox_hi, rear_z_stringer,
                                          name="Half Landing Rear Stringer"))
        if render_outer:
            meshes.append(_handrail_landing_x(rear_y, corner_lo + hp, corner_hi - hp, landing2_z, **hr_kw))
            meshes.append(_baserail_landing_x(rear_y, corner_lo + hp, corner_hi - hp, landing2_z, **br_kw))
            meshes.extend(_spindles_landing_x(rear_y, corner_lo + hp, corner_hi - hp, landing2_z, **sp_kw))

    return meshes




