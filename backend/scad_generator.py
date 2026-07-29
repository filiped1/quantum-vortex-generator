"""OpenSCAD script generation for the Quantum Vortex Generator.

Two generators live here, one per mode:

VORTEX_CONE — a nose-cone body with helical fins, governed by three
mathematical constants:

  * PI  — radial distribution of the fins around the axis.
  * PHI — the golden ratio, used as the superellipse exponent that shapes the
          elliptical/parabolic curvature of the nose-cone body.
  * e   — base of the natural logarithm, driving the non-linear log-spiral
          fin twist:  angle = direction * max_twist * ln(1 + (z/H) * (e - 1))

CLEAVER_PROPELLER — a surface-piercing propeller: wedge-section blades with
a sharp leading edge and a blunt square-chopped trailing edge (ventilation
control), progressive backward rake, progressive trailing-edge cupping, and
a parametric root fillet blending each blade into the hub.

Both emit each fin/blade as a single polyhedron built from vertex rings
(rings along Z for the cone fins, rings along the radius for the propeller
blades) rather than hull/extrude stacks, keeping CGAL rendering fast on
OpenSCAD 2021.01.
"""

from textwrap import dedent


def build_scad_script(
    num_fins: int,
    height: float,
    base_radius: float,
    fin_thickness: float,
    fin_height: float,
    max_twist: float,
    clockwise: bool,
    transition_diameter: float,
    transition_length: float,
    socket_width: float,
    socket_depth: float,
    shaft_hole_diameter: float,
) -> str:
    direction = -1 if clockwise else 1
    return dedent(f"""\
        // ============================================================
        //  Quantum Vortex Generator — auto-generated OpenSCAD script
        // ============================================================

        // ---- Parameters (injected by the backend) ----
        num_fins      = {num_fins};
        height        = {height};
        base_radius   = {base_radius};
        fin_thickness = {fin_thickness};
        fin_height    = {fin_height};
        max_twist     = {max_twist};
        direction     = {direction};   // 1 = counter-clockwise, -1 = clockwise

        // ---- Mount / attachment parameters ----
        transition_diameter = {transition_diameter};   // side width of the loft's bottom square
        transition_length   = {transition_length};
        socket_width        = {socket_width};
        socket_depth        = {socket_depth};
        shaft_hole_diameter = {shaft_hole_diameter};

        // ---- Mathematical constants ----
        PHI = (1 + sqrt(5)) / 2;   // golden ratio — nose-cone curvature exponent
        E   = exp(1);              // base of natural logarithm — spiral pacing
        // PI is built into OpenSCAD and drives the radial fin distribution.

        // ---- Resolution ----
        $fn         = 64;   // radial facets of the body
        BODY_SLICES = 48;   // vertical samples of the nose-cone profile
        FIN_SLICES  = 36;   // vertical vertex rings of each spiral fin

        // How deep the fin root sinks into the body wall. Keeping the
        // overlap shallow (instead of running fins through the axis) keeps
        // the CGAL union cheap.
        FIN_EMBED = min(2, base_radius / 10);

        // Superelliptic nose-cone radius at height z (golden-ratio exponent):
        //   (r / R)^PHI + (z / H)^PHI = 1
        function body_r(z) =
            base_radius * pow(max(0, 1 - pow(z / height, PHI)), 1 / PHI);

        // Log-spiral twist angle, accelerating from top to base:
        //   angle(z) = direction * max_twist * ln(1 + (z / H) * (e - 1))
        function twist_angle(z) =
            direction * max_twist * ln(1 + (z / height) * (E - 1));

        // ---- Nose-cone body (surface of revolution) ----
        module body() {{
            rotate_extrude()
                polygon(concat(
                    [[0, 0]],
                    [for (i = [0 : BODY_SLICES - 1])
                        [body_r(i * height / BODY_SLICES),
                         i * height / BODY_SLICES]],
                    [[0, height]]
                ));
        }}

        // Rotate a 2D point p by angle a (degrees) and lift it to height z.
        function lift(p, a, z) =
            [p[0] * cos(a) - p[1] * sin(a),
             p[0] * sin(a) + p[1] * cos(a),
             z];

        // Rectangular fin cross-section at height z, counter-clockwise when
        // viewed from +Z, rotated by the log-spiral twist angle. The section
        // runs from just inside the body wall to fin_height past it.
        function fin_ring(z) =
            let (a = twist_angle(z),
                 t = fin_thickness / 2,
                 inner = max(0, body_r(z) - FIN_EMBED),
                 outer = body_r(z) + fin_height)
            [lift([inner, -t], a, z),
             lift([outer, -t], a, z),
             lift([outer,  t], a, z),
             lift([inner,  t], a, z)];

        // One fin as a single twisted-prism polyhedron: FIN_SLICES + 1 vertex
        // rings joined by triangulated side walls (the twist makes quads
        // nonplanar), capped top and bottom.
        module fin() {{
            points = [for (i = [0 : FIN_SLICES], p = fin_ring(i * height / FIN_SLICES)) p];
            top = 4 * FIN_SLICES;
            faces = concat(
                [[0, 1, 2], [0, 2, 3]],                      // bottom cap
                [for (i = [0 : FIN_SLICES - 1], j = [0 : 3],
                      tri = [[4 * (i + 1) + j,
                              4 * (i + 1) + (j + 1) % 4,
                              4 * i       + (j + 1) % 4],
                             [4 * (i + 1) + j,
                              4 * i       + (j + 1) % 4,
                              4 * i       + j]])
                    tri],                                    // side walls
                [[top + 3, top + 2, top + 1], [top + 3, top + 1, top]]
            );
            polyhedron(points = points, faces = faces, convexity = 10);
        }}

        // ---- Mount geometry ----
        // The transition is a circle-to-square loft (Fusion 360 style, two
        // profiles joined by straight rulings): the top profile is a circle
        // sitting on the cone wall MOUNT_OVERLAP above the base (so the
        // union shares real volume), the bottom profile is a square of side
        // transition_diameter. Emitted as one polyhedron: two vertex rings
        // sampled at the same angles, interpolated per angle.
        MOUNT_OVERLAP = 1;
        total_height  = height + transition_length;
        mount_base_z  = -transition_length;   // bottom face of the loft
        LOFT_RES      = 96;   // angular samples (multiple of 8 so the square
                              // corners at 45/135/225/315 deg land exactly)

        // Polar radius of a square of half-width w at angle a.
        function square_r(w, a) = w / max(abs(cos(a)), abs(sin(a)));

        // Loft ring at height z, blending circle (f = 0) to square (f = 1).
        // The circle hugs the cone wall just above the base, scaled a hair
        // inward so the overlap region stays strictly inside the body.
        function loft_ring(z, f) =
            let (rc = body_r(MOUNT_OVERLAP) * 0.999,
                 ws = transition_diameter / 2)
            [for (i = [0 : LOFT_RES - 1])
                let (a = i * 360 / LOFT_RES,
                     r = (1 - f) * rc + f * square_r(ws, a))
                [r * cos(a), r * sin(a), z]];

        // Circle-to-square lofted transition as a single polyhedron:
        // bottom square ring, top circle ring, triangulated ruled side
        // wall, caps fanned from center points.
        module loft_transition() {{
            R = LOFT_RES;
            points = concat(
                loft_ring(mount_base_z, 1),    // 0 .. R-1: bottom square
                loft_ring(MOUNT_OVERLAP, 0),   // R .. 2R-1: top circle
                [[0, 0, mount_base_z], [0, 0, MOUNT_OVERLAP]]  // cap centers
            );
            CB = 2 * R;      // bottom center
            CT = 2 * R + 1;  // top center
            faces = concat(
                [for (j = [0 : R - 1]) [CB, j, (j + 1) % R]],
                [for (j = [0 : R - 1], tri = [[R + j, R + (j + 1) % R, (j + 1) % R],
                                              [R + j, (j + 1) % R, j]]) tri],
                [for (j = [0 : R - 1]) [CT, R + (j + 1) % R, R + j]]
            );
            polyhedron(points = points, faces = faces, convexity = 10);
        }}

        // ---- Assembly: fins distributed radially with PI, lofted
        //      circle-to-square transition below, rod socket + central
        //      shaft bore subtracted ----
        difference() {{
            union() {{
                body();
                for (k = [0 : num_fins - 1])
                    rotate([0, 0, k * (2 * PI / num_fins) * (180 / PI)])
                        fin();
                if (transition_diameter > 0 && transition_length > 0)
                    loft_transition();
            }}
            if (socket_width > 0 && socket_depth > 0)
                translate([0, 0, mount_base_z])
                    cube([socket_width, socket_width, socket_depth * 2],
                         center = true);
            if (shaft_hole_diameter > 0)
                cylinder(d = shaft_hole_diameter, h = total_height * 2,
                         center = true, $fn = 60);
        }}
        """)


def build_bio_vortex_script(
    tubercle_amplitude: float,
    tubercle_frequency: float,
    winglet_intensity: float,
    **prop_kwargs,
) -> str:
    """BIO_VORTEX: biomimetic implosion propeller.

    Inherits the proven Cleaver base (hub fit, tapered bore, keyway, root
    wrap, fillet) by transforming its generated script — the Cleaver path
    itself stays untouched. Four bio features are grafted in:

      1. Fibonacci twist — pitch expands along the span via a golden-ratio
         saturation curve (phi, e), accelerating flow span-wise.
      2. Leading-edge tubercles — sinusoidal LE perturbation (humpback
         whale effect) for stall delay / cavitation control.
      3. Nautilus winglets — outer 10% of the span bends aft and inward
         on a log-spiral-like progression, trapping the tip vortex.
      4. Schauberger hub — hyperbolic suction profile constricting toward
         the tail, clamped so blade roots stay buried and the bore keeps
         a wall (no root self-intersection inside the hub).

    Every transform asserts its anchor exists exactly once, so template
    drift fails loudly instead of silently producing stale geometry.
    """
    src = build_propeller_script(**prop_kwargs)

    def swap(old: str, new: str) -> None:
        nonlocal src
        assert src.count(old) == 1, f"bio anchor missing/ambiguous: {old[:60]!r}"
        src = src.replace(old, new)

    swap(
        "//  Cleaver Propeller — auto-generated OpenSCAD script",
        "//  BIO_VORTEX — biomimetic implosion propeller (auto-generated)",
    )

    # NOTE: the template is emitted through dedent(), so anchors below are
    # written at the DEDENTED indentation (template indent minus 8 spaces).
    swap(
        "// ---- Derived dimensions ----",
        f"""// ---- BIO_VORTEX parameters ----
PHI = (1 + sqrt(5)) / 2;   // golden ratio — pitch progression
E   = exp(1);              // Euler's constant — saturation pacing
tubercle_amplitude = {tubercle_amplitude};
tubercle_frequency = {tubercle_frequency};
winglet_intensity  = {winglet_intensity};

// ---- Derived dimensions ----""",
    )

    swap(
        """function beta_eff(s) =
    beta(station_r(s))
    - (beta_root - be_root) * (1 - smooth01(s / UNWIND_SPAN));""",
        """// Fibonacci twist: local pitch expands along the span as a
// golden-ratio saturation of an exponential in s — the implosion
// progression (pitch_at(0) = pitch, saturating at pitch * PHI).
function pitch_at(s) = pitch * (1 + (PHI - 1) * (1 - exp(-E * s)));
function beta_bio(s) = atan(pitch_at(s) / (2 * PI * station_r(s)));
function beta_eff(s) =
    beta_bio(s)
    - (beta_root - be_root) * (1 - smooth01(s / UNWIND_SPAN));""",
    )

    swap(
        "BLADE_RINGS = max(30, 6 * riblet_count);   // ring count: tip arc",
        "BLADE_RINGS = max(44, 6 * riblet_count);   // rings: tubercles too",
    )

    swap(
        """         bump  = le_extra(s) * (1 - u),
         // Coning (third rotation generator, about the tangential
         // axis): rigid rotation of the station about the hub hinge
         // at r = hub_inner, in the (radial, axial) plane. theta
         // (the azimuthal wrap) is unaffected — the rotation moves
         // the point within its own radial half-plane only.
         d      = r - hub_inner,
         r_cone = hub_inner + d * cos(coning_angle),
         z_cone = zpos + d * sin(coning_angle))
    [r_cone * cos(theta), r_cone * sin(theta) - bump, z_cone];""",
        """         // Humpback tubercles: sinusoidal LE perturbation along
         // the span, gated off the root so the hub joint stays clean.
         tub   = tubercle_amplitude
                 * sin(360 * tubercle_frequency * s)
                 * smooth01((s - 0.08) / 0.10),
         bump  = (le_extra(s) + tub) * (1 - u),
         // Nautilus winglet: over the outer 10% of the span the tip
         // bends aft (-Z) and inward (-r) on a log-spiral-like
         // progression, biased toward the TE corner — a passive
         // tip-vortex trap.
         wf    = s <= 0.9 ? 0 : pow((s - 0.9) / 0.1, 1.8),
         wa    = winglet_intensity * wf,
         wlen  = 0.12 * R * (0.3 + 0.7 * u),
         rw    = r - (1 - cos(wa)) * wlen,
         zw    = zpos - sin(wa) * wlen,
         // Coning, applied after the winglet bend so it tilts the
         // whole (already-winglet-bent) blade about the hub hinge.
         d      = rw - hub_inner,
         r_cone = hub_inner + d * cos(coning_angle),
         z_cone = zw + d * sin(coning_angle))
    [r_cone * cos(theta), r_cone * sin(theta) - bump, z_cone];""",
    )

    swap(
        """function hub_wall_r(z) =
    hub_r_aft + (hub_r_fwd - hub_r_aft)
        * min(1, max(0, (z - hub_bot) / (hub_top - hub_bot)));""",
        """function hub_wall_r(z) = hub_hyp_r(z);""",
    )

    swap(
        """module hub() {
    rotate_extrude()
        polygon([
            [0, hub_bot],
            [hub_r_aft - CHAMFER, hub_bot],
            [hub_r_aft, hub_bot + CHAMFER],
            [hub_r_fwd, hub_top - CHAMFER],
            [hub_r_fwd - CHAMFER, hub_top],
            [0, hub_top]
        ]);
}""",
        """// Schauberger implosion hub: hyperbolic suction profile that
// constricts toward the tail — the low-pressure core that pulls
// the vortex inward. The tail radius is clamped so the blade
// roots (r = hub_inner) stay buried along the whole hub and the
// bore keeps a printable wall.
hub_tail_r = max(bore_small_diameter / 2 + 1.6, hub_inner + 0.6);
function hub_hyp_r(z) =
    let (u = min(1, max(0, (hub_top - z) / (hub_top - hub_bot))))
    hub_r_fwd - (hub_r_fwd - hub_tail_r) * pow(u, 3);
HUB_STEPS = 16;
module hub() {
    rotate_extrude()
        polygon(concat(
            [[0, hub_bot]],
            [for (i = [0 : HUB_STEPS])
                [hub_hyp_r(hub_bot + i * (hub_top - hub_bot) / HUB_STEPS),
                 hub_bot + i * (hub_top - hub_bot) / HUB_STEPS]],
            [[0, hub_top]]
        ));
}""",
    )

    return src


def _belly_table(
    diameter: float,
    pitch: float,
    blade_count: int,
    le_bulge: float,
    hub_motor_diameter: float,
    hub_nut_diameter: float,
    hub_length: float,
    bore_large_diameter: float,
    bore_small_diameter: float,
) -> str:
    """Precompute the LE belly as an [s, mm] lookup table.

    The belly used to be a closed-form curve, but the total leading-edge
    line in plan view is the SUM of the base planform (chord growth), the
    root-wrap retreat (the unwound root angle blending back to the true
    helix pulls the LE inward over the inner quarter of the span) and the
    belly — hand-shaped belly curves kept producing S-waves. Here the base
    line is computed with the same math the SCAD uses, a clean convex
    target outline is drawn over it, and the belly becomes exactly the
    difference. Mirrors the SCAD constants — keep them in sync.
    """
    import math

    R = diameter / 2
    hub_r_fwd = max(hub_motor_diameter / 2, bore_large_diameter / 2 + 2.5)
    hub_r_aft = max(hub_nut_diameter / 2, bore_small_diameter / 2 + 2)
    hub_inner = (
        (bore_large_diameter / 2 + min(hub_r_aft, hub_r_fwd)) / 2
        if bore_large_diameter > 0
        else 0.6 * min(hub_r_aft, hub_r_fwd)
    )
    beta_root = math.degrees(math.atan(pitch / (2 * math.pi * hub_inner)))
    fillet_gain = 1.4
    flare_root = 1 + 0.3 * fillet_gain
    sweep_tgt = min(360 / blade_count - 12, 170)
    axial_fill = hub_length - 6
    be_root = min(
        beta_root,
        math.degrees(math.atan(axial_fill / (hub_inner * math.radians(sweep_tgt)))),
    )
    chord_root = min(
        0.6 * R,
        axial_fill / (flare_root * math.sin(math.radians(be_root))),
        math.radians(sweep_tgt) * hub_inner
        / (flare_root * math.cos(math.radians(be_root))),
    )
    fillet_span = (hub_r_fwd - hub_inner + 1.1 * hub_r_fwd) / (R - hub_inner)

    def smooth01(t: float) -> float:
        u = min(1.0, max(0.0, t))
        return u * u * (3 - 2 * u)

    def tip_round(s: float) -> float:
        if s < 0.60:
            return 1.0
        t = (s - 0.60) / 0.40
        return max(0.012, max(0.0, 1 - t ** 2.4) ** (1 / 1.7))

    def te_round(s: float) -> float:
        if s < 0.42:
            return 1.0
        t = (s - 0.42) / 0.58
        return max(0.0, 1 - t ** 2.4) ** (1 / 1.4)

    def base_pt(s: float) -> tuple:
        r = hub_inner + s * (R - hub_inner)
        bn = math.degrees(math.atan(pitch / (2 * math.pi * r)))
        be = bn - (beta_root - be_root) * (1 - smooth01(s / 0.25))
        growth = 1 + 1.7 * min(s, 0.60) ** 0.7
        le_off = chord_root * tip_round(s) * (growth - 0.45)
        te_off = 0.45 * chord_root * min(te_round(s), tip_round(s))
        fil = 1 + fillet_gain * max(0.0, (fillet_span - s) / fillet_span) ** 2
        c = (le_off + te_off) * (1 + 0.3 * (fil - 1))
        xi = -(le_off / (le_off + te_off)) * c
        theta = math.radians(-10 * s * s) + xi * math.cos(math.radians(be)) / r
        return r * math.cos(theta), -(r * math.sin(theta))

    bulge = le_bulge * min(1, 3 / blade_count)
    peak_s, root_s, root_frac = 0.33, 0.05, 0.5
    anchor = base_pt(root_s)[1] + root_frac * bulge
    peak = base_pt(peak_s)[1] + bulge

    rows = []
    steps = 40
    for i in range(steps + 1):
        s = i / steps
        if s <= root_s:
            extra = root_frac * bulge * (s / root_s)
        elif s < peak_s:
            target = anchor + (peak - anchor) * math.sin(
                math.radians(90 * (s - root_s) / (peak_s - root_s))
            )
            extra = max(0.0, target - base_pt(s)[1])
        else:
            extra = bulge * math.cos(math.radians(90 * (s - peak_s) / (1 - peak_s)))
        rows.append(f"[{s:.3f}, {extra:.3f}]")
    return ",\n            ".join(rows)


def build_propeller_script(
    diameter: float,
    pitch: float,
    blade_count: int,
    rake_angle: float,
    cupping_intensity: float,
    le_bulge: float,
    hub_motor_diameter: float,
    hub_nut_diameter: float,
    hub_length: float,
    transition_diameter: float,
    transition_length: float,
    socket_width: float,
    socket_depth: float,
    bore_large_diameter: float,
    bore_small_diameter: float,
    tail_cone_length: float,
    tail_cone_end_diameter: float,
    keyway_width: float,
    keyway_depth: float,
    vent_channel_diameter: float = 0,
    riblet_depth: float = 0,
    riblet_count: float = 0,
    coning_angle: float = 0,
    motor_cone_diameter: float = 0,
    motor_cone_length: float = 0,
) -> str:
    belly_table = _belly_table(
        diameter=diameter, pitch=pitch, blade_count=blade_count,
        le_bulge=le_bulge, hub_motor_diameter=hub_motor_diameter,
        hub_nut_diameter=hub_nut_diameter, hub_length=hub_length,
        bore_large_diameter=bore_large_diameter,
        bore_small_diameter=bore_small_diameter,
    )
    return dedent(f"""\
        // ============================================================
        //  Cleaver Propeller — auto-generated OpenSCAD script
        // ============================================================

        // ---- Parameters (injected by the backend) ----
        diameter          = {diameter};
        pitch             = {pitch};              // mm of axial advance per revolution
        blade_count       = {blade_count};
        rake_angle        = {rake_angle};         // deg of progressive backward rake
        cupping_intensity = {cupping_intensity};  // 0..1 trailing-edge cup strength
        le_bulge          = {le_bulge};           // mm of extra chord thrown onto
                                                  // the leading edge at the belly

        // Hub cone, absolute mm (measured off the original KKK 6" prop):
        // wide at the motor end, narrow at the screw/nut end.
        hub_motor_diameter = {hub_motor_diameter};
        hub_nut_diameter   = {hub_nut_diameter};
        hub_length         = {hub_length};

        // ---- Mount / attachment parameters ----
        transition_diameter = {transition_diameter};
        transition_length   = {transition_length};
        socket_width        = {socket_width};
        socket_depth        = {socket_depth};
        // Tapered shaft bore, as on a real surface-piercing hub: large on
        // the inboard (drive) side, small on the outboard (nut) side.
        bore_large_diameter = {bore_large_diameter};
        bore_small_diameter = {bore_small_diameter};
        // Aft exhaust/tail cone continuing the hub taper past the blades,
        // easing the water off the hub to cut hub drag. 0 length disables.
        tail_cone_length       = {tail_cone_length};
        tail_cone_end_diameter = {tail_cone_end_diameter};
        // Keyway channel cut into the tapered bore wall for the drive
        // adapter key (stops the prop slipping on the shaft). Constant
        // depth along the taper. 0 disables.
        keyway_width = {keyway_width};
        keyway_depth = {keyway_depth};
        // Printability-native extras (0 disables): launch-ventilation
        // ducts through the hub, and shark-skin riblet ridges on the
        // pressure face (chordwise ridges repeating along the span).
        vent_channel_diameter = {vent_channel_diameter};
        riblet_depth = {riblet_depth};
        riblet_count = {riblet_count};
        // Coning: rigid rotation of the whole blade about the tangential
        // axis at the hub hinge (r = hub_inner), tilting it out of the
        // rotation plane like helicopter-rotor coning/dihedral. Deg,
        // positive = tips flex toward the shaft-entry (top) side.
        coning_angle = {coning_angle};
        // Motor adapter cone at the forward/inboard end: exponential taper
        // from the hub's own forward radius out to a motor-body diameter
        // over motor_cone_length, mm. 0 length disables.
        motor_cone_diameter = {motor_cone_diameter};
        motor_cone_length   = {motor_cone_length};

        // ---- Derived dimensions ----
        // Hub radii come straight from the measured cone, clamped so the
        // barrel always wraps the tapered bore with a real wall.
        R          = diameter / 2;
        hub_r_fwd  = max(hub_motor_diameter / 2, bore_large_diameter / 2 + 2.5);
        hub_r_aft  = max(hub_nut_diameter / 2,   bore_small_diameter / 2 + 2);
        hub_r      = hub_r_fwd;   // reference radius for fillet sizing
        // Blade roots sit between the bore and the narrow (nut) end of the
        // cone so they stay buried along the entire hub length.
        hub_inner  = bore_large_diameter > 0
            ? (bore_large_diameter / 2 + min(hub_r_aft, hub_r_fwd)) / 2
            : 0.6 * min(hub_r_aft, hub_r_fwd);
        beta_root  = atan(pitch / (2 * PI * hub_inner));
        // KKK root wrap: the root band should sweep almost the whole
        // blade-to-blade spacing around the hub, so one blade's LE root
        // ends up (nearly) in line with the neighbour's TE. A section
        // following the raw pitch angle can't do that inside the hub
        // length, so the root pitch angle is UNWOUND (be_root < beta_root)
        // — added chord then runs circumferentially instead of axially,
        // hugging the hub like the real prop's faired root.
        // Strong root fairing: thickens and widens the blade root so it
        // melts into the hub — the structural fillet that keeps a printed
        // blade from snapping off at the hub. (Defined here, before use.)
        FILLET_GAIN = 1.4;
        FLARE_ROOT  = 1 + 0.3 * FILLET_GAIN;   // root chord flare from the fillet
        sweep_tgt  = min(360 / blade_count - 12, 170);   // deg around the hub
        axial_fill = hub_length - 6;          // root band fits the hub with the
                                              // rim standing proud above it
        be_root    = min(beta_root,
                         atan(axial_fill
                              / (hub_inner * sweep_tgt * PI / 180)));
        // Chord bounded by: sanity, filling the hub axially, and never
        // sweeping past the target spacing (binds when be_root clamps).
        chord_root = min(min(0.6 * R,
                             axial_fill / (FLARE_ROOT * sin(be_root))),
                         (sweep_tgt * PI / 180) * hub_inner
                             / (FLARE_ROOT * cos(be_root)));

        // Blend the unwound root angle back to the true helix angle over
        // the inner quarter of the span.
        UNWIND_SPAN = 0.25;
        FILLET_R    = 0.5 * hub_r_fwd;   // root fillet arc radius (~6.5 mm)
        function smooth01(t) = let (u = min(1, max(0, t))) u * u * (3 - 2 * u);
        function beta_eff(s) =
            beta(station_r(s))
            - (beta_root - be_root) * (1 - smooth01(s / UNWIND_SPAN));

        // ---- Resolution ----
        $fn         = 64;   // radial facets of the hub
        BLADE_RINGS = max(30, 6 * riblet_count);   // ring count: tip arc
                            // smoothness, or riblet sampling when enabled
        CHORD_STEPS = 10;   // chordwise samples per surface
        M           = 2 * (CHORD_STEPS + 1);   // points per vertex ring

        // ---- Cleaver planform constants ----
        // KKK-style planform: the leading edge is thrown outward (more than
        // half the chord rides ahead of the blade axis), skew is mild, and
        // the chord grows strongly along the span — a wide, full blade with
        // a near-straight proud LE instead of one raked back and inward.
        SKEW_MAX      = 10;    // deg of backward skew at the tip
        CUP_MAX_ANGLE = 12;    // deg of TE deflection at cupping_intensity = 1
        LE_SHARP      = 0.06;  // leading-edge thickness fraction (sharp edge)
        TIP_CHORD_K   = 1.7;   // chord growth toward the tip
        CHORD_PIVOT   = 0.55;  // root chord fraction ahead of the blade axis
                               // (0.60 made near-root sections wrap past the
                               // hub silhouette — a beak-like spike in plan)
        TE_EASE_AT    = 0.42;  // span fraction where the chop line starts its
                               // own long ease into the tip (earlier than the
                               // LE-side arc, so its corner melts away too)
        // Chord growth factor, front-loaded (0.7-power) because near the
        // root the steep helix angle squashes plan-view protrusion by
        // cos(beta) — the blade must fill out early to read as thrown
        // outward like the real KKK.
        function growth(s) = 1 + TIP_CHORD_K * pow(s, 0.7);
        TIP_ROUND_AT  = 0.60;  // span fraction where the tip rounding starts
        TIP_ENTRY_EXP = 2.4;   // > 2: curvature is ZERO at the arc onset, so
                               // the straight LE/chop lines flow into the tip
                               // arc with no visible kink (a C2 join — the
                               // "corners" were the curvature jump, not the
                               // slope)
        TIP_END_EXP   = 1.7;   // wrap exponent at the very tip (vertical
                               // tangent — the end turns fully around)
        TIP_MIN       = 0.012; // residual chord at the very tip (avoids a
                               // degenerate zero-width vertex ring; ~1 mm
                               // nub so the end reads round, not chopped)

        // Parametric root fillet: sections flare as they approach the hub,
        // and the flare zone reaches fillet_radius past the hub surface so
        // the blade blends seamlessly into the barrel.
        fillet_radius = 1.1 * hub_r;   // wide fairing zone: fills the hollow
                                       // between the hub and the LE belly
        FILLET_SPAN   = (hub_r - hub_inner + fillet_radius) / (R - hub_inner);

        // Radius of blade station s in [0, 1] (root -> tip).
        function station_r(s) = hub_inner + s * (R - hub_inner);

        // Helical pitch angle at radius r:  beta = atan(P / (2*PI*r))
        function beta(r) = atan(pitch / (2 * PI * r));

        // Tip rounding: 1 across most of the span, then a long arc that
        // enters with zero curvature (t^2.4 term) and wraps the very end
        // with a vertical tangent (1/1.7 exponent) — no corner at either
        // end of the arc.
        function tip_round(s) =
            s < TIP_ROUND_AT ? 1 :
            max(TIP_MIN,
                pow(max(0, 1 - pow((s - TIP_ROUND_AT) / (1 - TIP_ROUND_AT),
                                   TIP_ENTRY_EXP)),
                    1 / TIP_END_EXP));

        // Cleaver chord widens along the span (front-loaded so the blade
        // fills out early), then rounds off at the tip.
        function chord(s) = chord_root * growth(s) * tip_round(s);

        // LE belly: user-tunable extra chord grafted purely onto the
        // leading side. Like the real KKK, the belly sits on the INNER
        // half of the leading line — swelling out right off the hub (0.85
        // power: full-bodied immediately, no hollow against the hub),
        // peaking near 29% span, easing off toward the tip. Zero exactly
        // at the root (wrap cap untouched); normalized by the curve's own
        // peak (0.1705) so the slider value is the belly's max depth.
        // The belly displaces the LE RADIALLY (see blade_pt), not by
        // lengthening the section chord: at root helix angles the LE sits
        // ~80 deg around its cylinder, so extra chord just wraps further
        // around the hub instead of moving forward in plan — that wrap was
        // both the hub hollow and the saturating slider. A radial bump at
        // the wrapped LE points almost exactly forward in plan, mm for mm.
        // Convex (sine-arc) spanwise distribution, EASED near the hub: the
        // root approach now belongs to the root wrap + fillet, so the belly
        // develops gradually from ~15% span and carries its fullness at
        // mid-span instead of jutting straight out of the hub. Scaled down
        // beyond 3 blades: with tight blade spacing the widened bellies of
        // adjacent blades intersect near the root and CGAL rejects the
        // union.
        // Belly lookup table, precomputed by the backend: the base LE line
        // (planform + root-wrap retreat) is evaluated in Python with the
        // same math as this file, a single convex target outline is drawn
        // over it (thrown out 50% of the slider at the root exit, peak at
        // 1/3 span, cosine decay to the tip), and each entry is exactly
        // the difference — so the FINAL line is one clean convex arc with
        // no S-waves, and the whole approach scales with le_bulge. The
        // blade-count gate is baked into the values.
        BELLY_TABLE = [
            {belly_table}
        ];
        function le_extra(s) = lookup(s, BELLY_TABLE);

        // The chop line's own tip easing: straight until TE_EASE_AT, then
        // the same zero-curvature-entry arc as the LE side.
        function te_round(s) =
            s < TE_EASE_AT ? 1 :
            pow(max(0, 1 - pow((s - TE_EASE_AT) / (1 - TE_EASE_AT),
                               TIP_ENTRY_EXP)),
                1 / 1.4);

        // Edge offsets from the blade axis, composed explicitly per side:
        // the trailing offset eases early and long; the leading offset
        // carries all the growth plus the belly. The growth factor is
        // FROZEN once the tip arc starts — otherwise it keeps inflating
        // the LE while the arc deflates it, and the whole descent piles
        // up in the last millimetres of span as a forward spike.
        function growth_eff(s) = growth(min(s, TIP_ROUND_AT));
        function te_off(s) =
            (1 - CHORD_PIVOT) * chord_root * min(te_round(s), tip_round(s));
        // The belly is applied in blade_pt as a straight plan-forward
        // shift of the leading region — not through the section chord
        // (wraps around the hub) and not radially (slides along the LE's
        // own ray, leaving it straight). le_off carries only the base
        // planform.
        function le_off(s) =
            chord_root * tip_round(s) * (growth_eff(s) - (1 - CHORD_PIVOT));
        function chord_tot(s) = le_off(s) + te_off(s);
        function pivot_tot(s) = le_off(s) / chord_tot(s);

        // Section max thickness, thinning toward the tip and following the
        // rounding so the tip stays slender instead of chopped.
        function t_max(s) =
            0.16 * chord_root * (1 - 0.5 * s) * (0.25 + 0.75 * tip_round(s));

        // Ring spacing along the span: cosine-biased so stations cluster
        // at BOTH ends — the tip (rounded outline) and the root (fillet
        // bell changes fast just off the hub).
        function ring_s(q) = 0.5 - 0.5 * cos(180 * q);

        // Root fillet flare factor: > 1 near the hub, 1 past the fillet zone.
        function fillet(s) =
            1 + FILLET_GAIN * pow(max(0, (FILLET_SPAN - s) / FILLET_SPAN), 2);

        // Progressive backward rake: Z shift as a function of radius r.
        function z_rake(r) = -(r - hub_inner) * tan(rake_angle);

        // Progressive skew: blade sweeps back against rotation toward the tip.
        function skew(s) = -SKEW_MAX * s * s;

        // Printability floor: no part of the blade goes thinner than this
        // (FDM cannot print the mathematically sharp leading edge).
        MIN_TH = 1.2;

        // Wedge thickness profile along the chord (u: 0 = LE, 1 = TE):
        // leading edge as sharp as printable (floored at MIN_TH), growing
        // to full thickness at the blunt TE. Where the whole section is
        // thinner than the floor (outer tip), it holds MIN_TH flat.
        function te_th(s) = max(t_max(s), MIN_TH);
        function le_th(s) = max(LE_SHARP * t_max(s), MIN_TH);
        function thick(s, u) =
            (le_th(s) + (te_th(s) - le_th(s)) * u) * fillet(s);

        // Cupping: trailing-edge deflection whose angle grows with radius,
        // with the displacement concentrated on the last third of the chord.
        function cup(s, u) =
            tan(cupping_intensity * CUP_MAX_ANGLE * s) * chord(s) * pow(u, 3);

        // Map section coordinates (chordwise u, face side +-1) at station s
        // onto the helical surface at radius r, then to cartesian XYZ. The
        // chord is wrapped around the cylinder of radius r so root sections
        // hug the hub instead of chopping through it.
        // True geometric root fillet: within FILLET_R of the hub wall the
        // blade faces bell outward along a quarter-circle arc, meeting the
        // hub tangentially — the concave blend that welds the blade to the
        // barrel (and the structural reinforcement for printing). d <= 0
        // (buried in the hub) keeps the full bell so the surface stays
        // continuous.
        function hub_wall_r(z) =
            hub_r_aft + (hub_r_fwd - hub_r_aft)
                * min(1, max(0, (z - hub_bot) / (hub_top - hub_bot)));
        function fillet_bell(d) =
            d >= FILLET_R ? 0 :
            d <= 0 ? FILLET_R :
            FILLET_R - sqrt(FILLET_R * FILLET_R
                            - (FILLET_R - d) * (FILLET_R - d));

        function blade_pt(s, u, side) =
            let (r     = station_r(s),
                 b     = beta_eff(s),
                 c     = chord_tot(s) * (1 + 0.3 * (fillet(s) - 1)),
                 xi    = (u - pivot_tot(s)) * c,
                 z0    = -xi * sin(b) + z_rake(r),
                 // Chordwise weighting keeps the fillet strong on the
                 // blade faces while leaving the leading edge defined —
                 // an unweighted bell fattened the LE to ~13 mm at the
                 // hub root. The vertical fade kills the bell over the
                 // last ~8 mm below the hub rim, so the swung sections
                 // cannot spill across the top of the hub.
                 vfade = let (t = (hub_top - 2 - z0) / 8,
                              tc = min(1, max(0, t))) tc * tc * (3 - 2 * tc),
                 bell  = fillet_bell(r - hub_wall_r(z0))
                         * (0.2 + 0.8 * min(1, u / 0.4)) * vfade,
                 // Shark-skin riblets: ridges on the PRESSURE face only,
                 // running chordwise (along the flow) and repeating along
                 // the span; gated off the root fairing and the tip arc.
                 rib   = side < 0 && riblet_depth > 0
                     ? riblet_depth
                       * (0.5 - 0.5 * cos(360 * riblet_count * s))
                       * smooth01((s - 0.10) / 0.08)
                       * smooth01((0.92 - s) / 0.08)
                     : 0,
                 eta   = side * (thick(s, u) / 2 + rib) - cup(s, u),
                 // The bell acts purely circumferentially (around the hub)
                 // so the fillet cannot push the root past the hub's rim.
                 tang  = xi * cos(b) + eta * sin(b) + side * bell,
                 zpos  = -xi * sin(b) + eta * cos(b) + z_rake(r),
                 theta = skew(s) + (tang / r) * 180 / PI,
                 // LE belly: shift the leading region straight forward in
                 // the plan (-Y of the blade frame) — mm for mm, immune to
                 // the helix-angle projection and the hub wrap that defeated
                 // chord-, radial- and theta-based bellies. Full at the LE,
                 // linear fade to zero at the TE keeps the chop line put
                 // and the surface fold-free.
                 bump  = le_extra(s) * (1 - u),
                 // Coning (third rotation generator, about the tangential
                 // axis): rigid rotation of the station about the hub hinge
                 // at r = hub_inner, in the (radial, axial) plane. theta
                 // (the azimuthal wrap) is unaffected — the rotation moves
                 // the point within its own radial half-plane only.
                 d      = r - hub_inner,
                 r_cone = hub_inner + d * cos(coning_angle),
                 z_cone = zpos + d * sin(coning_angle))
            [r_cone * cos(theta), r_cone * sin(theta) - bump, z_cone];

        // One closed vertex ring: suction face LE -> TE, then pressure face
        // TE -> LE. The two TE points stay a full thickness apart, producing
        // the blunt square-chopped trailing face for ventilation control.
        function blade_ring(s) =
            concat(
                [for (j = [0 : CHORD_STEPS]) blade_pt(s, j / CHORD_STEPS, 1)],
                [for (j = [CHORD_STEPS : -1 : 0]) blade_pt(s, j / CHORD_STEPS, -1)]
            );

        // One blade as a single polyhedron: BLADE_RINGS + 1 vertex rings
        // stacked along the radius, triangulated side walls, and "ladder"
        // caps at root and tip (chordwise strips that follow the cupped
        // section instead of fanning across it).
        module blade() {{
            points = [for (i = [0 : BLADE_RINGS], p = blade_ring(ring_s(i / BLADE_RINGS))) p];
            tip = M * BLADE_RINGS;
            faces = concat(
                // root cap, buried inside the hub
                [for (j = [0 : CHORD_STEPS - 1],
                      tri = [[j, j + 1, M - 2 - j],
                             [j, M - 2 - j, M - 1 - j]])
                    tri],
                // side walls, triangulated ring-to-ring
                [for (i = [0 : BLADE_RINGS - 1], j = [0 : M - 1],
                      tri = [[M * (i + 1) + j,
                              M * (i + 1) + (j + 1) % M,
                              M * i       + (j + 1) % M],
                             [M * (i + 1) + j,
                              M * i       + (j + 1) % M,
                              M * i       + j]])
                    tri],
                // rounded-tip end cap (reversed winding)
                [for (j = [0 : CHORD_STEPS - 1],
                      tri = [[tip + M - 1 - j, tip + M - 2 - j, tip + j + 1],
                             [tip + M - 1 - j, tip + j + 1, tip + j]])
                    tri]
            );
            polyhedron(points = points, faces = faces, convexity = 10);
        }}

        // ---- Hub: conical KKK-style barrel, wide at the forward/inboard
        //      end (top, motor side, where the shaft enters) tapering aft
        //      to the screw/nut end (bottom, where the blades rake to).
        //      Split around z=0 to match the root chord pivot. ----
        hub_top   = CHORD_PIVOT * hub_length + 1;
        hub_bot   = hub_top - hub_length;
        CHAMFER   = min(2, 0.18 * hub_r_aft);

        module hub() {{
            rotate_extrude()
                polygon([
                    [0, hub_bot],
                    [hub_r_aft - CHAMFER, hub_bot],
                    [hub_r_aft, hub_bot + CHAMFER],
                    [hub_r_fwd, hub_top - CHAMFER],
                    [hub_r_fwd - CHAMFER, hub_top],
                    [0, hub_top]
                ]);
        }}

        // ---- Tail cone (aft exhaust cone) ----
        // Continues the hub taper from the aft rim down to a narrow exit,
        // clamped to keep a real wall around the bore's small end.
        tail_end_z = hub_bot - tail_cone_length;
        tail_r_end = max(tail_cone_end_diameter / 2,
                         bore_small_diameter > 0 ? bore_small_diameter / 2 + 1.5 : 0);

        module tail_cone() {{
            rotate_extrude()
                polygon([
                    [0, hub_bot + 1],
                    [hub_r_aft, hub_bot + 1],   // tucked above the aft chamfer
                    [tail_r_end, tail_end_z],
                    [0, tail_end_z]
                ]);
        }}

        // ---- Motor adapter cone (forward/inboard end) ----
        // Fairs the hub's forward face out to a wider motor-body diameter
        // over motor_cone_length, mm-for-mm at the hub end (no gap/step) so
        // the union shares real volume. Profile is a GROWING exponential
        // (not the saturating form) so the derivative is SMALL at the hub
        // (u=0) — a near-vertical tangent that continues the hub's own
        // cylindrical wall with no visible kink — and LARGEST near the
        // motor end (u=1), flaring more aggressively right before the flat
        // motor-facing disk, like a bell-mouth/fillet. A saturating curve
        // does the opposite (steepest right at the hub), producing a
        // goblet/vase look instead. motor_cone_length = 0 disables.
        MOTOR_CONE_K     = 2.2;   // curvature; 0 would be linear, higher
                                  // pushes more growth toward the motor end
        MOTOR_CONE_STEPS = 16;
        function motor_cone_r(u) =
            let (f = (exp(MOTOR_CONE_K * u) - 1) / (exp(MOTOR_CONE_K) - 1))
            hub_r_fwd + (motor_cone_diameter / 2 - hub_r_fwd) * f;

        module motor_cone() {{
            rotate_extrude()
                polygon(concat(
                    [[0, hub_top]],
                    [for (i = [0 : MOTOR_CONE_STEPS])
                        [motor_cone_r(i / MOTOR_CONE_STEPS),
                         hub_top + i * motor_cone_length / MOTOR_CONE_STEPS]],
                    [[0, hub_top + motor_cone_length]]
                ));
        }}

        // ---- Mount geometry ----
        // The transition boss attaches under the hub (the model's base) and
        // sinks past the bottom chamfer so the union shares real volume.
        MOUNT_OVERLAP = 1;
        mount_base_z  = hub_bot - transition_length;   // bottom face of the boss

        // The bore must pierce whichever aft face is lowest: the mount boss
        // or the tail cone exit.
        bore_bot_z = min(mount_base_z, tail_end_z);

        // ---- Assembly: hub + blades, cylindrical transition boss below,
        //      square rod socket + tapered shaft bore subtracted. The bore
        //      is conical — LARGE at the forward/inboard end (top, shaft
        //      entry) tapering to SMALL at the aft/nut end (bottom) — and
        //      is extended past both faces at the same taper rate so the
        //      cut exits cleanly. ----
        difference() {{
            union() {{
                hub();
                for (k = [0 : blade_count - 1])
                    rotate([0, 0, k * 360 / blade_count])
                        blade();
                if (tail_cone_length > 0)
                    tail_cone();
                if (motor_cone_length > 0)
                    motor_cone();
                if (transition_diameter > 0 && transition_length > 0)
                    translate([0, 0, mount_base_z])
                        cylinder(d = transition_diameter,
                                 h = transition_length + CHAMFER + MOUNT_OVERLAP,
                                 $fn = 100);
            }}
            if (socket_width > 0 && socket_depth > 0)
                translate([0, 0, mount_base_z])
                    cube([socket_width, socket_width, socket_depth * 2],
                         center = true);
            if (bore_large_diameter > 0 && bore_small_diameter > 0)
                let (span = hub_top - bore_bot_z,
                     rate = (bore_large_diameter - bore_small_diameter) / span,
                     ext  = 1)
                translate([0, 0, bore_bot_z - ext])
                    cylinder(d1 = max(0.1, bore_small_diameter - rate * ext),
                             d2 = bore_large_diameter + rate * ext,
                             h  = span + 2 * ext, $fn = 60);
            // Shaft channel continues straight (same diameter as the bore's
            // forward end) through the motor cone, so the adapter doesn't
            // block the shaft — its OUTER profile is exponential, the bore
            // through it stays a plain cylinder.
            if (motor_cone_length > 0 && bore_large_diameter > 0)
                translate([0, 0, hub_top])
                    cylinder(d = bore_large_diameter, h = motor_cone_length + 2,
                             $fn = 60);
            // Keyway: an 8-vertex wedge prism whose outer face tracks the
            // bore taper at constant keyway_depth, so the channel is a
            // uniform 2mm (default) notch in the bore wall end to end.
            if (keyway_width > 0 && keyway_depth > 0
                && bore_large_diameter > 0 && bore_small_diameter > 0)
                let (span = hub_top - bore_bot_z,
                     rate = (bore_large_diameter - bore_small_diameter)
                            / (2 * span),
                     ext  = 1,
                     zb   = bore_bot_z - ext,
                     zt   = hub_top + ext,
                     rb   = bore_small_diameter / 2 - rate * ext + keyway_depth,
                     rt   = bore_large_diameter / 2 + rate * ext + keyway_depth,
                     w    = keyway_width / 2)
                polyhedron(
                    points = [[0, -w, zb], [rb, -w, zb], [rb, w, zb], [0, w, zb],
                              [0, -w, zt], [rt, -w, zt], [rt, w, zt], [0, w, zt]],
                    faces = [[0, 1, 2, 3], [7, 6, 5, 4], [4, 5, 1, 0],
                             [5, 6, 2, 1], [6, 7, 3, 2], [7, 4, 0, 3]],
                    convexity = 2);
            // Keyway continues straight through the motor cone's plain
            // bore extension (constant radius there, no taper) — without
            // this the channel dead-ends at hub_top and the prop can't be
            // slid on past the adapter cone onto a keyed shaft. 1mm
            // overlap with the segment above for a clean union.
            if (keyway_width > 0 && keyway_depth > 0 && motor_cone_length > 0
                && bore_large_diameter > 0)
                translate([0, 0, hub_top])
                    linear_extrude(height = motor_cone_length + 1)
                        polygon([
                            [0, -keyway_width / 2],
                            [bore_large_diameter / 2 + keyway_depth, -keyway_width / 2],
                            [bore_large_diameter / 2 + keyway_depth, keyway_width / 2],
                            [0, keyway_width / 2]
                        ]);
            // Launch-ventilation channels: one straight duct per blade,
            // inlet on the forward hub face, angled down and outward to
            // exit through the hub wall in the gap behind each blade
            // root. Printable-only geometry (cannot be cast or machined).
            // Diameter is clamped so the bore always keeps a wall.
            if (vent_channel_diameter > 0)
                let (vent_d  = min(vent_channel_diameter,
                                   hub_r_fwd - bore_large_diameter / 2 - 1.2),
                     vent_ra = (bore_large_diameter / 2 + hub_r_fwd) / 2,
                     vent_dx = hub_r_fwd + 3 - vent_ra,
                     vent_dz = -2 - (hub_top + 2),
                     vent_len = sqrt(vent_dx * vent_dx + vent_dz * vent_dz),
                     sweep_deg = chord_root * FLARE_ROOT * cos(be_root)
                                 / hub_inner * 180 / PI,
                     vent_th = 180 / blade_count - 0.05 * sweep_deg)
                for (k = [0 : blade_count - 1])
                    rotate([0, 0, k * 360 / blade_count + vent_th])
                        translate([vent_ra, 0, hub_top + 2])
                            rotate([0, atan2(vent_dx, vent_dz), 0])
                                translate([0, 0, -3])
                                    cylinder(d = vent_d, h = vent_len + 8,
                                             $fn = 24);
        }}
        """)


ASSEMBLY_MARKER = "// ---- Assembly: hub + blades"


def tubercle_trough_stations(tubercle_frequency: float) -> list:
    """Span fractions (s) of each tubercle trough, from the LE perturbation
    tub(s) = amplitude * sin(360 * freq * s) * gate(s) — troughs (local
    minima) sit at sin(...) = -1, i.e. s = (0.75 + k) / freq. Kept strictly
    inside the gated/un-winglet-affected span (0.10-0.90) so every marker
    lands on the same well-behaved geometry the tubercle feature actually
    perturbs, matching the (s > 0.08) gate and the (s <= 0.9) winglet cutoff
    in build_bio_vortex_script.
    """
    if tubercle_frequency <= 0:
        return []
    stations = []
    k = 0
    while True:
        s = (0.75 + k) / tubercle_frequency
        k += 1
        if s >= 0.90:
            break
        if s > 0.10:
            stations.append(round(s, 5))
    return stations


def build_vortex_probe_script(bio_script: str, stations: list) -> str:
    """Strip a bio_vortex script down to its parameter/function preamble
    (everything before the CSG assembly) and append echo() probes of the
    SAME blade_pt() used for the real render, at four points per trough
    station: the leading edge (u=0, suction side), a point toward the TE
    (u=0.2, giving a chordwise direction), a point one station further out
    (giving a spanwise direction), and the OPPOSITE face at the LE (u=0,
    side=-1) — the vector between the two LE faces approximates the local
    outward surface normal, needed to float the vortex glyph off the blade
    surface into open space rather than along/inside it. Evaluating blade_pt
    this way costs no CGAL time — echo() runs at parse time — so this
    compiles in well under a second and can never drift from the actual
    rendered geometry (no formula is duplicated in Python).
    """
    idx = bio_script.index(ASSEMBLY_MARKER)
    preamble = bio_script[:idx]
    probes = []
    for i, s in enumerate(stations):
        probes.append(f'echo("PT", {4 * i}, blade_pt({s}, 0, 1));')
        probes.append(f'echo("PT", {4 * i + 1}, blade_pt({s}, 0.2, 1));')
        probes.append(f'echo("PT", {4 * i + 2}, blade_pt({min(s + 0.01, 0.99)}, 0, 1));')
        probes.append(f'echo("PT", {4 * i + 3}, blade_pt({s}, 0, -1));')
    return preamble + "\n" + "\n".join(probes) + "\n"


def build_box_script(
    box_width: float,
    box_length: float,
    box_height: float,
    wall_thickness: float,
    corner_radius: float,
    lid_height: float,
) -> str:
    """PARAMETRIC SNAP-FIT BOX — a rounded-rect enclosure with a separate
    lid. The lid's skirt inserts down into the box cavity; four small
    hemispherical bumps on the box's inner wall pop into matching dimples
    on the skirt's outer wall to retain it. Box and lid are emitted as two
    disjoint bodies side by side (not assembled/nested) so both print flat
    without support and are easy to inspect separately in the viewer.
    """
    return dedent(f"""\
        // ============================================================
        //  Parametric Snap-Fit Box — auto-generated OpenSCAD script
        // ============================================================

        // ---- Parameters (injected by the backend) ----
        box_width      = {box_width};
        box_length     = {box_length};
        box_height     = {box_height};   // height of the base (excludes lid)
        wall_thickness = {wall_thickness};
        corner_radius  = {corner_radius};   // fillet radius, vertical edges
        lid_height     = {lid_height};      // thickness of the lid's flat cap

        // ---- Snap-fit geometry (fixed — not user-tunable extras) ----
        SKIRT_DEPTH     = min(8, box_height - 2);  // how far the lid's
                                                    // skirt inserts down
        SKIRT_CLEARANCE = 0.25;   // gap between skirt and inner wall, mm
        SNAP_DEPTH      = min(4, SKIRT_DEPTH - 1); // bump height, measured
                                                    // down from the rim
        BUMP_RADIUS     = 1.3;
        CORNER_FN       = 48;

        // Corner radius must stay smaller than the half-extent it rounds,
        // or the hull degenerates.
        R = min(corner_radius, min(box_width, box_length) / 2 - 0.5);

        // A rounded-rectangle prism: hull of four corner cylinders, radius
        // r, spanning half-extents (w/2 - r, l/2 - r) from center.
        module rounded_rect_prism(w, l, h, r) {{
            r_safe = max(0.05, r);
            hull() {{
                for (x = [-(w / 2 - r_safe), (w / 2 - r_safe)])
                    for (y = [-(l / 2 - r_safe), (l / 2 - r_safe)])
                        translate([x, y, 0])
                            cylinder(r = r_safe, h = h, $fn = CORNER_FN);
            }}
        }}

        // Snap bump/dimple positions: the four FLAT wall midpoints, which
        // sit at the exact +-half-extent regardless of corner rounding
        // (corner circles are inset from the extremes; the flat edge
        // between them still reaches the full half-extent at its
        // midpoint). z measured from the box floor.
        function snap_positions(half_w, half_l, z) = [
            [0, half_l, z], [0, -half_l, z],
            [half_w, 0, z], [-half_w, 0, z]
        ];

        // ---- Box body: outer rounded shell, hollowed, with inward-facing
        //      snap bumps near the rim. ----
        module box_body() {{
            inner_w = box_width - 2 * wall_thickness;
            inner_l = box_length - 2 * wall_thickness;
            inner_r = max(0.05, R - wall_thickness);
            bump_z  = box_height - SNAP_DEPTH;
            union() {{
                difference() {{
                    rounded_rect_prism(box_width, box_length, box_height, R);
                    translate([0, 0, wall_thickness])
                        rounded_rect_prism(inner_w, inner_l,
                                           box_height, inner_r);
                }}
                for (p = snap_positions(inner_w / 2, inner_l / 2, bump_z))
                    translate(p)
                        sphere(r = BUMP_RADIUS, $fn = 20);
            }}
        }}

        // ---- Lid: flat rounded-rect cap (matches the box's OUTER
        //      footprint) plus a skirt that inserts into the box cavity,
        //      with dimples cut where the box's bumps will seat. ----
        module lid() {{
            inner_w      = box_width - 2 * wall_thickness;
            inner_l      = box_length - 2 * wall_thickness;
            inner_r      = max(0.05, R - wall_thickness);
            skirt_w      = inner_w - 2 * SKIRT_CLEARANCE;
            skirt_l      = inner_l - 2 * SKIRT_CLEARANCE;
            skirt_r      = max(0.05, inner_r - SKIRT_CLEARANCE);
            skirt_wall   = max(0.8, wall_thickness * 0.7);
            // Dimple z, measured from the skirt's own bottom face (the
            // skirt spans z=[-SKIRT_DEPTH, 0] here, its tip at the bottom):
            // the bump sits SNAP_DEPTH below the rim, i.e. this far above
            // the skirt tip.
            dimple_z = -SKIRT_DEPTH + (SKIRT_DEPTH - SNAP_DEPTH);
            union() {{
                // flat cap
                rounded_rect_prism(box_width, box_length, lid_height, R);
                // skirt, hanging below the cap
                translate([0, 0, -SKIRT_DEPTH])
                    difference() {{
                        rounded_rect_prism(skirt_w, skirt_l,
                                           SKIRT_DEPTH, skirt_r);
                        translate([0, 0, -0.1])
                            rounded_rect_prism(skirt_w - 2 * skirt_wall,
                                               skirt_l - 2 * skirt_wall,
                                               SKIRT_DEPTH + 0.2,
                                               max(0.05, skirt_r - skirt_wall));
                        for (p = snap_positions(skirt_w / 2, skirt_l / 2,
                                                SKIRT_DEPTH + dimple_z))
                            translate(p)
                                sphere(r = BUMP_RADIUS + 0.15, $fn = 20);
                    }}
            }}
        }}

        // ---- Assembly: box and lid laid side by side (not nested) so
        //      both print flat with no supports and are easy to inspect
        //      separately in the viewer. ----
        box_body();
        translate([box_width + max(10, wall_thickness * 4), 0, SKIRT_DEPTH])
            lid();
        """)


def build_cup_holder_script(
    cup_diameter: float,
    cup_depth: float,
    cup_wall: float,
    mount_width: float,
    mount_thickness: float,
    mount_length: float,
    mount_standoff: float,
    mount_flip: bool = False,
) -> str:
    """GIMBALLED STROLLER CUP HOLDER — a 2-axis passive gimbal (cup pinned
    to a middle ring on one horizontal axis, middle ring pinned to an outer
    bracket on the perpendicular axis, like a ship's compass binnacle or a
    gimballed boat drink holder) so the cup hangs level regardless of the
    stroller frame's tilt. NOT a spinning-mass gyroscope — passive, gravity
    only, no motor. The outer bracket carries a vertical slide-in slot sized
    to the Inglesina Aptica XT's "feeding bottle holder" mount tab (D1),
    measured directly off the real hardware (see project notes) rather than
    guessed from the manual's un-dimensioned diagram.

    Three disjoint parts, emitted side by side for flat, support-free
    printing and assembled afterward via friction-fit pivot pins:
    cup -> middle_ring -> outer_bracket (with the mount slot).
    """
    return dedent(f"""\
        // ============================================================
        //  Gimballed Stroller Cup Holder — auto-generated OpenSCAD script
        // ============================================================

        // ---- Parameters (injected by the backend) ----
        cup_diameter    = {cup_diameter};   // inner diameter, mm
        cup_depth       = {cup_depth};      // inner depth, mm
        cup_wall        = {cup_wall};       // wall + floor thickness, mm

        // Stroller mount tab (Inglesina Aptica XT "D1"), measured directly
        // off the hardware: a flat tab standing off the frame on its own
        // 5x5mm bridge, that the original holder slides down over.
        mount_width     = {mount_width};
        mount_thickness = {mount_thickness};
        mount_length    = {mount_length};
        mount_standoff  = {mount_standoff};

        // ---- Gimbal geometry (fixed — not user-tunable extras) ----
        PIN_DIA       = 5;
        PIN_OVERLAP   = 1.5;   // pins start this far INSIDE the curved
                                // surface they sprout from — a flat pin
                                // face merely tangent to a curved wall is
                                // a zero-area touch, not a solid union,
                                // and CGAL flags it non-manifold
        HOLE_DIA      = PIN_DIA + 0.4;      // diametral clearance for a
                                             // free-spinning friction pivot
        TILT_GAP_1    = 9;    // radial clearance, cup <-> middle ring
        TILT_GAP_2    = 7;    // radial clearance, middle ring <-> bracket
        RING_WALL_1   = 3.5;
        RING_WALL_2   = 4;
        // Pins must SPAN the tilt-clearance air gap and land inside the
        // receiving ring's wall (almost all the way through it, so the
        // hole — a full through-hole — captures a solid length of pin,
        // not just the gap distance the tilt clearance would suggest).
        PIN_LENGTH_1  = TILT_GAP_1 + RING_WALL_1 - 0.3;   // cup -> middle
        PIN_LENGTH_2  = TILT_GAP_2 + RING_WALL_2 - 0.3;   // middle -> outer
        BAND_HEIGHT_1 = 24;
        BAND_HEIGHT_2 = 30;
        SLOT_CLEARANCE_W = 0.6;   // mount slot fit clearance, width
        SLOT_CLEARANCE_T = 0.4;   // mount slot fit clearance, thickness
        BRACKET_WALL     = 3;
        FN = 64;

        cup_od   = cup_diameter + 2 * cup_wall;
        // Pivot height on the cup: above mid-depth so cup + contents hang
        // with their mass mostly below the pivot (self-levelling needs a
        // low centre of gravity relative to the axis).
        pivot_z  = cup_depth * 0.62;

        // ---- Cup: simple cylindrical vessel, closed bottom, with two
        //      pivot pins (axis A, along X) near the upper third. ----
        module cup() {{
            difference() {{
                cylinder(d = cup_od, h = cup_depth, $fn = FN);
                translate([0, 0, cup_wall])
                    cylinder(d = cup_diameter, h = cup_depth, $fn = FN);
            }}
            translate([cup_od / 2 - PIN_OVERLAP, 0, pivot_z])
                rotate([0, 90, 0])
                    cylinder(d = PIN_DIA, h = PIN_LENGTH_1 + PIN_OVERLAP, $fn = 24);
            translate([-cup_od / 2 + PIN_OVERLAP, 0, pivot_z])
                rotate([0, -90, 0])
                    cylinder(d = PIN_DIA, h = PIN_LENGTH_1 + PIN_OVERLAP, $fn = 24);
        }}

        // ---- Middle ring: a band that clears the cup with tilt room,
        //      carrying HOLES on axis A (receives the cup's pins) and its
        //      own PINS on axis B — perpendicular, along Y — to engage the
        //      outer bracket. This is the Cardan-gimbal cross-coupling:
        //      each ring only pivots freely about ONE axis, and the two
        //      axes are perpendicular, giving the cup two independent
        //      tilt freedoms (like a ship's compass gimbal). ----
        module middle_ring() {{
            ring_id = cup_od + 2 * TILT_GAP_1;
            ring_od = ring_id + 2 * RING_WALL_1;
            difference() {{
                translate([0, 0, pivot_z - BAND_HEIGHT_1 / 2])
                    cylinder(d = ring_od, h = BAND_HEIGHT_1, $fn = FN);
                translate([0, 0, pivot_z - BAND_HEIGHT_1 / 2 - 0.5])
                    cylinder(d = ring_id, h = BAND_HEIGHT_1 + 1, $fn = FN);
                // holes for the cup's pins, axis A (X)
                for (side = [-1, 1])
                    translate([side * ring_od / 2, 0, pivot_z])
                        rotate([0, 90, 0])
                            cylinder(d = HOLE_DIA, h = ring_od,
                                     center = true, $fn = 24);
            }}
            // pins for the outer bracket, axis B (Y)
            for (side = [-1, 1])
                translate([0, side * (ring_od / 2 - PIN_OVERLAP), pivot_z])
                    rotate([-side * 90, 0, 0])
                        cylinder(d = PIN_DIA, h = PIN_LENGTH_2 + PIN_OVERLAP, $fn = 24);
        }}

        // ---- Outer bracket: a band that clears the middle ring, with
        //      HOLES on axis B, plus the stroller mount slot molded onto
        //      its top — a blind rectangular pocket sized to the measured
        //      D1 tab, open only at the top (the tab slides straight down
        //      into it, matching the original push-fit). A small friction
        //      rib partway down gives it a "click" instead of a bottomless
        //      slide. ----
        module outer_bracket() {{
            outer_id = (cup_od + 2 * TILT_GAP_1 + 2 * RING_WALL_1)
                       + 2 * TILT_GAP_2;
            outer_od = outer_id + 2 * RING_WALL_2;
            difference() {{
                translate([0, 0, pivot_z - BAND_HEIGHT_2 / 2])
                    cylinder(d = outer_od, h = BAND_HEIGHT_2, $fn = FN);
                translate([0, 0, pivot_z - BAND_HEIGHT_2 / 2 - 0.5])
                    cylinder(d = outer_id, h = BAND_HEIGHT_2 + 1, $fn = FN);
                for (side = [-1, 1])
                    translate([0, side * outer_od / 2, pivot_z])
                        rotate([90, 0, 0])
                            cylinder(d = HOLE_DIA, h = outer_od,
                                     center = true, $fn = 24);
            }}

            // The real mount is T-shaped in cross-section: the tab is the
            // crossbar (wide, shallow) and the 5x5mm bridge connecting it
            // to the frame is the stem (narrow, centred, deeper). A large
            // flat panel lies against the ring (its BIG face, not a thin
            // edge) — that's what keeps it structurally sound and keeps
            // the T's own depth axis (front wall / tab channel / stem)
            // pointing straight out from the ring, so the opening faces
            // outward by construction. Slide is vertical (Z), matching
            // the original Aptica mechanism (tab drops in from above);
            // width (tab width, slot_w) runs along Y (tangential); the
            // T's depth runs along X (radial) — outermost X = thin front
            // wall (the accessible opening face, facing away from the
            // ring), innermost X = stem (bridge clearance, closest to
            // the ring it connects to).
            slot_w     = mount_width + SLOT_CLEARANCE_W;
            slot_t     = mount_thickness + SLOT_CLEARANCE_T;
            stem_w     = mount_standoff + SLOT_CLEARANCE_W;
            stem_depth = max(mount_standoff, 3) + 2;
            block_w    = slot_w + 2 * BRACKET_WALL;          // Y extent
                                                              // (tangential)
            block_t    = BRACKET_WALL + slot_t + stem_depth; // X extent
                                                              // (radial,
                                                              // shallow)
            block_h    = mount_length + BRACKET_WALL;        // Z extent
                                                              // (vertical:
                                                              // bottom stop
                                                              // wall + slide)

            // The ring is a hollow annulus — its solid material sits far
            // out at radius ~outer_od/2, nowhere near the shared central
            // axis. The panel's INNER face (X=0, the stem side) sits
            // flush-ish against the ring's curved outer surface, with a
            // small overlap (MOUNT_OVERLAP) for a solid fused join across
            // real area — not just a corner touch. Offset from the
            // outer_bracket's own pivot-hole axis (Y) so it lands on
            // solid material.
            MOUNT_OVERLAP = 2;
            mount_inner_x = outer_od / 2 - MOUNT_OVERLAP;
            // MOUNT_FLIP swaps which radial end (X) holds the stem vs the
            // front wall — a live toggle instead of another guess, since
            // "which way the channel faces" has been unreliable to judge
            // from renders alone. 0 = stem nearest the ring, front wall
            // outermost (current default); 1 = mirrored.
            MOUNT_FLIP = {int(mount_flip)};
            channel_x0 = MOUNT_FLIP ? BRACKET_WALL : stem_depth;
            stem_x0    = MOUNT_FLIP ? (BRACKET_WALL + slot_t - 0.2) : -0.5;
            stem_over  = MOUNT_FLIP ? 0.5 : 0.7;
            translate([mount_inner_x, -block_w / 2, pivot_z - block_h / 2])
                difference() {{
                    cube([block_t, block_w, block_h]);
                    // T crossbar: the tab channel — runs the tab's full
                    // vertical travel, from just past a bottom stop wall
                    // out through the top opening (slightly overcut for a
                    // clean through-cut there).
                    translate([channel_x0, (block_w - slot_w) / 2,
                               BRACKET_WALL])
                        cube([slot_t, slot_w, mount_length + 1]);
                    // T stem: the bridge channel, narrower, centred in Y,
                    // same Z span as the tab channel, overlapping 0.2mm
                    // into it for a clean union of the two cuts.
                    translate([stem_x0, (block_w - stem_w) / 2, BRACKET_WALL])
                        cube([stem_depth + stem_over, stem_w, mount_length + 1]);
                    // friction rib: a shallow ridge across the channel
                    // width, partway up the slide, on the inner face of
                    // the thin front wall, that the tab must press past.
                    translate([MOUNT_FLIP ? BRACKET_WALL + 0.6
                                          : block_t - BRACKET_WALL - 0.6,
                               block_w / 2, BRACKET_WALL + mount_length * 0.6])
                        rotate([90, 0, 0])
                            cylinder(d = 2.4, h = 1.2, $fn = 16);
                }}
        }}

        // ---- Assembly: three parts laid side by side (not pinned
        //      together) — printed separately, then friction-fit assembled
        //      by hand: cup pins into middle_ring, middle_ring pins into
        //      outer_bracket. ----
        cup();
        translate([cup_od + 20, 0, 0])
            middle_ring();
        translate([cup_od + 20 + 2 * (cup_od + 2 * TILT_GAP_1 + 2 * RING_WALL_1) + 20, 0, 0])
            outer_bracket();
        """)
