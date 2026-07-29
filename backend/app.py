"""Quantum Vortex Generator — FastAPI backend.

Receives geometry parameters, generates an OpenSCAD script, compiles it to a
3D-printable STL with the local OpenSCAD CLI, and streams the STL back.
"""

import math
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from assistant import router as assistant_router
from scad_generator import (
    build_bio_vortex_script,
    build_box_script,
    build_cup_holder_script,
    build_propeller_script,
    build_scad_script,
    build_vortex_probe_script,
    tubercle_trough_stations,
)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
SCAD_FILE = OUTPUT_DIR / "vortex_output.scad"
STL_FILE = OUTPUT_DIR / "vortex_output.stl"
PROBE_SCAD_FILE = OUTPUT_DIR / "vortex_probe.scad"
PROBE_STL_FILE = OUTPUT_DIR / "vortex_probe.stl"
ECHO_RE = re.compile(r'ECHO: "PT", (\d+), \[([^\]]+)\]')

OPENSCAD_TIMEOUT_SECONDS = 280  # riblet meshes are denser; nginx allows 300

# OpenSCAD renders are CPU-bound and write to fixed output paths, so requests
# are serialized to keep concurrent regenerations from clobbering each other.
_render_lock = threading.Lock()
# Vortex-marker probes are echo()-only (no CGAL) and finish in well under a
# second — a separate lock keeps them from queuing behind a slow multi-minute
# STL render on the same _render_lock (they write to their own file paths, so
# there's no collision risk sharing the lock with /api/generate; the only
# reason for a lock at all is serializing concurrent probe requests against
# each other).
_probe_lock = threading.Lock()

app = FastAPI(title="Quantum Vortex Generator API")
app.include_router(assistant_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class GenerateParams(BaseModel):
    mode: Literal["cone", "propeller", "bio_vortex", "box", "cup_holder"] = "cone"

    # -- cone mode --
    num_fins: int = Field(default=5, ge=1, le=64)
    height: float = Field(default=120, gt=0, le=1000)
    base_radius: float = Field(default=40, gt=0, le=500)
    fin_thickness: float = Field(default=2.5, gt=0, le=50)
    fin_height: float = Field(default=14, gt=0, le=200)
    max_twist: float = Field(default=45, ge=0, le=720)
    clockwise: bool = False

    # -- propeller mode --
    diameter: float = Field(default=152, gt=0, le=600)
    pitch: float = Field(default=150, gt=0, le=1000)
    blade_count: int = Field(default=2, ge=2, le=8)
    rake_angle: float = Field(default=20, ge=0, le=45)
    cupping_intensity: float = Field(default=0.4, ge=0, le=1)
    # extra chord thrown onto the leading edge at the belly, mm
    # (capped at 25: beyond that the near-root sections distort enough that
    # the CGAL kernel rejects the blade union)
    le_bulge: float = Field(default=15, ge=0, le=25)
    # hub cone, absolute mm (measured off the original KKK 6" prop)
    hub_motor_diameter: float = Field(default=26, ge=5, le=120)
    hub_nut_diameter: float = Field(default=20, ge=5, le=120)
    hub_length: float = Field(default=37, ge=10, le=200)

    # -- mount / attachment (both modes; 0 disables the feature) --
    transition_diameter: float = Field(default=0, ge=0, le=500)
    transition_length: float = Field(default=0, ge=0, le=200)
    socket_width: float = Field(default=0, ge=0, le=100)
    socket_depth: float = Field(default=0, ge=0, le=300)
    # straight through-bore (cone mode only)
    shaft_hole_diameter: float = Field(default=5, ge=0, le=100)
    # tapered shaft bore (propeller mode only): large inboard, small at the nut
    bore_large_diameter: float = Field(default=18, ge=0, le=100)
    bore_small_diameter: float = Field(default=14.5, ge=0, le=100)
    # aft exhaust/tail cone (propeller mode only); 0 length disables
    tail_cone_length: float = Field(default=5, ge=0, le=100)
    tail_cone_end_diameter: float = Field(default=0, ge=0, le=100)
    # keyway channel in the tapered bore for the drive adapter key
    keyway_width: float = Field(default=5, ge=0, le=20)
    keyway_depth: float = Field(default=2, ge=0, le=8)
    # rigid coning/dihedral about the hub hinge (both prop modes); bounded
    # tight — large angles fold the tip back toward neighbouring blades
    coning_angle: float = Field(default=0, ge=-15, le=15)
    # motor adapter cone at the forward/inboard end, exponential taper from
    # the hub's own forward radius to a motor-body diameter (both prop
    # modes); 0 length disables
    motor_cone_diameter: float = Field(default=0, ge=0, le=150)
    motor_cone_length: float = Field(default=0, ge=0, le=150)

    # -- bio_vortex mode --
    tubercle_amplitude: float = Field(default=3, ge=0, le=10)
    tubercle_frequency: float = Field(default=6, ge=0, le=14)
    winglet_intensity: float = Field(default=25, ge=0, le=60)
    # printability-native extras (available in both prop modes, 0 = off)
    vent_channel_diameter: float = Field(default=0, ge=0, le=6)
    riblet_depth: float = Field(default=0, ge=0, le=1)
    riblet_count: float = Field(default=0, ge=0, le=16)

    # -- box mode: parametric snap-fit enclosure --
    box_width: float = Field(default=80, ge=20, le=400)
    box_length: float = Field(default=60, ge=20, le=400)
    box_height: float = Field(default=40, ge=10, le=200)
    wall_thickness: float = Field(default=2.4, ge=0.8, le=10)
    corner_radius: float = Field(default=5, ge=0.5, le=40)
    lid_height: float = Field(default=3, ge=1.5, le=20)

    # -- cup_holder mode: gimballed stroller cup holder --
    cup_diameter: float = Field(default=70, ge=40, le=110)
    cup_depth: float = Field(default=90, ge=50, le=150)
    cup_wall: float = Field(default=2, ge=1, le=5)
    # Inglesina Aptica XT "D1" mount tab, measured off the real hardware
    mount_width: float = Field(default=15, ge=5, le=40)
    mount_thickness: float = Field(default=2, ge=1, le=8)
    mount_length: float = Field(default=33, ge=10, le=80)
    mount_standoff: float = Field(default=5, ge=0, le=20)
    # live toggle for which radial end holds the stem vs the front wall —
    # exposed because getting this right from a text description alone
    # has proven unreliable; the user can just try both in the viewer
    mount_flip: bool = False


def find_openscad() -> str:
    """Resolve the OpenSCAD executable from PATH, env var, or known installs."""
    env_path = os.environ.get("OPENSCAD_PATH")
    if env_path and Path(env_path).is_file():
        return env_path

    on_path = shutil.which("openscad")
    if on_path:
        return on_path

    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "OpenSCAD" / "openscad.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "OpenSCAD" / "openscad.exe",
        Path("/usr/bin/openscad"),
        Path("/usr/local/bin/openscad"),
        Path("/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    raise HTTPException(
        status_code=500,
        detail=(
            "OpenSCAD executable not found. Install OpenSCAD, add it to PATH, "
            "or set the OPENSCAD_PATH environment variable."
        ),
    )


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/generate")
def generate(params: GenerateParams) -> FileResponse:
    openscad = find_openscad()
    mount_kwargs = dict(
        transition_diameter=params.transition_diameter,
        transition_length=params.transition_length,
        socket_width=params.socket_width,
        socket_depth=params.socket_depth,
    )
    if params.mode == "bio_vortex":
        script = build_bio_vortex_script(
            tubercle_amplitude=params.tubercle_amplitude,
            tubercle_frequency=params.tubercle_frequency,
            winglet_intensity=params.winglet_intensity,
            diameter=params.diameter,
            pitch=params.pitch,
            blade_count=params.blade_count,
            rake_angle=params.rake_angle,
            cupping_intensity=params.cupping_intensity,
            le_bulge=params.le_bulge,
            hub_motor_diameter=params.hub_motor_diameter,
            hub_nut_diameter=params.hub_nut_diameter,
            hub_length=params.hub_length,
            bore_large_diameter=params.bore_large_diameter,
            bore_small_diameter=params.bore_small_diameter,
            tail_cone_length=params.tail_cone_length,
            tail_cone_end_diameter=params.tail_cone_end_diameter,
            keyway_width=params.keyway_width,
            keyway_depth=params.keyway_depth,
            vent_channel_diameter=params.vent_channel_diameter,
            riblet_depth=params.riblet_depth,
            riblet_count=params.riblet_count,
            coning_angle=params.coning_angle,
            motor_cone_diameter=params.motor_cone_diameter,
            motor_cone_length=params.motor_cone_length,
            **mount_kwargs,
        )
        filename = "bio_vortex.stl"
    elif params.mode == "propeller":
        script = build_propeller_script(
            diameter=params.diameter,
            pitch=params.pitch,
            blade_count=params.blade_count,
            rake_angle=params.rake_angle,
            cupping_intensity=params.cupping_intensity,
            le_bulge=params.le_bulge,
            hub_motor_diameter=params.hub_motor_diameter,
            hub_nut_diameter=params.hub_nut_diameter,
            hub_length=params.hub_length,
            bore_large_diameter=params.bore_large_diameter,
            bore_small_diameter=params.bore_small_diameter,
            tail_cone_length=params.tail_cone_length,
            tail_cone_end_diameter=params.tail_cone_end_diameter,
            keyway_width=params.keyway_width,
            keyway_depth=params.keyway_depth,
            vent_channel_diameter=params.vent_channel_diameter,
            riblet_depth=params.riblet_depth,
            riblet_count=params.riblet_count,
            coning_angle=params.coning_angle,
            motor_cone_diameter=params.motor_cone_diameter,
            motor_cone_length=params.motor_cone_length,
            **mount_kwargs,
        )
        filename = "cleaver_propeller.stl"
    elif params.mode == "box":
        script = build_box_script(
            box_width=params.box_width,
            box_length=params.box_length,
            box_height=params.box_height,
            wall_thickness=params.wall_thickness,
            corner_radius=params.corner_radius,
            lid_height=params.lid_height,
        )
        filename = "snap_fit_box.stl"
    elif params.mode == "cup_holder":
        script = build_cup_holder_script(
            cup_diameter=params.cup_diameter,
            cup_depth=params.cup_depth,
            cup_wall=params.cup_wall,
            mount_width=params.mount_width,
            mount_thickness=params.mount_thickness,
            mount_length=params.mount_length,
            mount_standoff=params.mount_standoff,
            mount_flip=params.mount_flip,
        )
        filename = "gimbal_cup_holder.stl"
    else:
        script = build_scad_script(
            num_fins=params.num_fins,
            height=params.height,
            base_radius=params.base_radius,
            fin_thickness=params.fin_thickness,
            fin_height=params.fin_height,
            max_twist=params.max_twist,
            clockwise=params.clockwise,
            shaft_hole_diameter=params.shaft_hole_diameter,
            **mount_kwargs,
        )
        filename = "quantum_vortex.stl"

    with _render_lock:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        SCAD_FILE.write_text(script, encoding="utf-8")

        try:
            result = subprocess.run(
                # binstl keeps the payload ~5x smaller than the ASCII default
                [openscad, "-o", str(STL_FILE), "--export-format", "binstl",
                 str(SCAD_FILE)],
                capture_output=True,
                text=True,
                timeout=OPENSCAD_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(
                status_code=504,
                detail="OpenSCAD rendering timed out. Try smaller parameters.",
            )

        if result.returncode != 0 or not STL_FILE.is_file():
            raise HTTPException(
                status_code=500,
                detail=f"OpenSCAD compilation failed: {result.stderr.strip()}",
            )

    return FileResponse(
        path=STL_FILE,
        media_type="model/stl",
        filename=filename,
    )


def _rotate_z(point: list, degrees: float) -> list:
    x, y, z = point
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [x * c - y * s, x * s + y * c, z]


def _normalize(vec: list) -> list:
    length = math.sqrt(sum(c * c for c in vec)) or 1.0
    return [c / length for c in vec]


@app.post("/api/vortex_markers")
def vortex_markers(params: GenerateParams) -> dict:
    """Schematic marker positions for the counter-rotating streamwise vortex
    pairs shed by each leading-edge tubercle trough (Fish & Battle 1995 /
    Miklosovic 2004 mechanism) — illustrative overlay data for the viewport,
    NOT a CFD simulation. Positions come from echo()-probing the exact same
    blade_pt() used for the real render (see build_vortex_probe_script), so
    they can never drift from the actual geometry.
    """
    if params.mode != "bio_vortex" or params.tubercle_amplitude <= 0:
        return {"markers": []}

    stations = tubercle_trough_stations(params.tubercle_frequency)
    if not stations:
        return {"markers": []}

    openscad = find_openscad()
    script = build_bio_vortex_script(
        tubercle_amplitude=params.tubercle_amplitude,
        tubercle_frequency=params.tubercle_frequency,
        winglet_intensity=params.winglet_intensity,
        diameter=params.diameter,
        pitch=params.pitch,
        blade_count=params.blade_count,
        rake_angle=params.rake_angle,
        cupping_intensity=params.cupping_intensity,
        le_bulge=params.le_bulge,
        hub_motor_diameter=params.hub_motor_diameter,
        hub_nut_diameter=params.hub_nut_diameter,
        hub_length=params.hub_length,
        bore_large_diameter=params.bore_large_diameter,
        bore_small_diameter=params.bore_small_diameter,
        tail_cone_length=params.tail_cone_length,
        tail_cone_end_diameter=params.tail_cone_end_diameter,
        keyway_width=params.keyway_width,
        keyway_depth=params.keyway_depth,
        vent_channel_diameter=params.vent_channel_diameter,
        riblet_depth=params.riblet_depth,
        riblet_count=params.riblet_count,
        coning_angle=params.coning_angle,
        motor_cone_diameter=params.motor_cone_diameter,
        motor_cone_length=params.motor_cone_length,
        transition_diameter=params.transition_diameter,
        transition_length=params.transition_length,
        socket_width=params.socket_width,
        socket_depth=params.socket_depth,
    )
    probe_script = build_vortex_probe_script(script, stations)

    with _probe_lock:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        PROBE_SCAD_FILE.write_text(probe_script, encoding="utf-8")
        try:
            result = subprocess.run(
                [openscad, "-o", str(PROBE_STL_FILE), str(PROBE_SCAD_FILE)],
                capture_output=True, text=True, timeout=15,
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(
                status_code=504,
                detail="Vortex marker probe timed out.",
            )

    points: dict[int, list] = {}
    for match in ECHO_RE.finditer(result.stdout + result.stderr):
        i = int(match.group(1))
        points[i] = [float(v) for v in match.group(2).split(",")]
    if len(points) != 4 * len(stations):
        raise HTTPException(
            status_code=500,
            detail="Vortex probe compile produced incomplete output.",
        )

    markers = []
    for k in range(params.blade_count):
        blade_angle = k * 360 / params.blade_count
        for i in range(len(stations)):
            le = _rotate_z(points[4 * i], blade_angle)
            toward_te = _rotate_z(points[4 * i + 1], blade_angle)
            spanwise = _rotate_z(points[4 * i + 2], blade_angle)
            opposite_face = _rotate_z(points[4 * i + 3], blade_angle)
            chord_dir = _normalize([b - a for a, b in zip(le, toward_te)])
            span_dir = _normalize([b - a for a, b in zip(le, spanwise)])
            # Vector between the two LE faces approximates the local
            # outward surface normal — needed so the frontend can float the
            # glyph off the blade surface instead of along/inside it.
            normal_dir = _normalize([b - a for a, b in zip(opposite_face, le)])
            markers.append({
                "position": le,
                "chordDir": chord_dir,
                "spanDir": span_dir,
                "normalDir": normal_dir,
            })
    return {"markers": markers}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
