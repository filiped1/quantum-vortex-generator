"""Quantum Vortex Generator — FastAPI backend.

Receives geometry parameters, generates an OpenSCAD script, compiles it to a
3D-printable STL with the local OpenSCAD CLI, and streams the STL back.
"""

import os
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
    build_propeller_script,
    build_scad_script,
)

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
SCAD_FILE = OUTPUT_DIR / "vortex_output.scad"
STL_FILE = OUTPUT_DIR / "vortex_output.stl"

OPENSCAD_TIMEOUT_SECONDS = 280  # riblet meshes are denser; nginx allows 300

# OpenSCAD renders are CPU-bound and write to fixed output paths, so requests
# are serialized to keep concurrent regenerations from clobbering each other.
_render_lock = threading.Lock()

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
    mode: Literal["cone", "propeller", "bio_vortex"] = "cone"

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

    # -- bio_vortex mode --
    tubercle_amplitude: float = Field(default=3, ge=0, le=10)
    tubercle_frequency: float = Field(default=6, ge=0, le=14)
    winglet_intensity: float = Field(default=25, ge=0, le=60)
    # printability-native extras (available in both prop modes, 0 = off)
    vent_channel_diameter: float = Field(default=0, ge=0, le=6)
    riblet_depth: float = Field(default=0, ge=0, le=1)
    riblet_count: float = Field(default=0, ge=0, le=16)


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
            **mount_kwargs,
        )
        filename = "cleaver_propeller.stl"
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
