"""Claude-powered design assistant for the dashboard chat panel.

One endpoint: POST /api/assistant. The frontend sends the chat history plus
the current mode/parameters; Claude answers and, when the user asks for a
design change, calls the set_parameters tool. Changes are merged into the
current parameter set and validated through the same Pydantic schema the
sliders use, so the assistant can never produce values the engine would
reject (or that would upset the CGAL kernel).
"""

import json
import os
from pathlib import Path
from typing import Optional

import anthropic
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ValidationError

# Local development reads backend/.env; in Docker the variables come from
# the compose environment instead. setdefault keeps real env vars winning.
_env_file = Path(__file__).resolve().parent / ".env"
if _env_file.is_file():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _key, _val = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _val.strip())

router = APIRouter()

MODEL = "claude-opus-4-8"
MAX_TOOL_ROUNDS = 5
MAX_HISTORY = 20

SYSTEM = """\
You are the design assistant built into the Quantum Vortex Generator — a web
dashboard that generates 3D-printable models through a parametric OpenSCAD
engine. Two modes exist:

- "cone": a vortex nose cone (superelliptic body, log-spiral fins) with a
  circle-to-square loft at the base, a square rod socket, and a straight
  shaft hole.
- "propeller": a KKK-style two-blade surface-piercing cleaver propeller,
  modelled after a real 6-inch KKK prop the user owns. Blades have a sharp
  leading edge, a straight blunt "chop" trailing edge, progressive rake and
  trailing-edge cupping, an elliptical rounded tip, and a tunable belly on
  the leading edge.
- "bio_vortex": experimental biomimetic implosion propeller built on the
  cleaver base, adding: Fibonacci twist (pitch expands along the span via
  phi/e saturation), humpback-whale leading-edge tubercles
  (tubercle_amplitude mm, tubercle_frequency waves), Nautilus winglet tips
  (winglet_intensity deg — outer 10% bends aft/inward to trap the tip
  vortex), and a Schauberger hyperbolic suction hub constricting toward
  the tail. All cleaver parameters also apply in this mode.
- "box": a parametric snap-fit enclosure — a rounded-rect box plus a
  separate lid with a skirt that inserts into the box and four small
  hemispherical bumps/dimples that click together to retain it. Unrelated
  to the propeller/cone modes (no shared parameters).
- "cup_holder": a gimballed stroller cup holder — three parts (cup, middle
  ring, outer bracket) forming a passive 2-axis gimbal (like a ship's
  compass, NOT a spinning gyroscope) so the cup hangs level regardless of
  stroller tilt. The outer bracket has a slide-in mount matching the
  Inglesina Aptica XT's bottle-holder tab, measured off the real hardware.
  Unrelated to the other modes (no shared parameters).

You change the design ONLY by calling the set_parameters tool. Pass only the
fields you want to change; everything else stays as-is. The server merges
your changes into the current state and validates them — if validation fails
you receive the error and should correct the values and call the tool again.

Propeller parameter guide (defaults = the user's reference KKK prop):
- diameter (mm, default 152 = 6 inches), pitch (mm of axial advance per
  revolution, ref 150). Helix angle at the root is steep (~68 deg).
- blade_count 2-6. 2 = max speed (the reference), 3 = better grip/smoother.
  The leading-edge belly is automatically scaled down at 4+ blades so
  adjacent blades cannot intersect.
- rake_angle (deg, backward Z-tilt of blades, ref 20).
- cupping_intensity 0-1: trailing-edge cup for bite/lift (ref 0.4).
- le_bulge (mm, ref 15, HARD MAX 25): depth of the convex belly on the
  leading edge, peaking around 1/3 span. This is the signature KKK look —
  more bulge = more blade area that grabs water. Values above 25 are
  rejected because the mesh kernel fails.
- hub_motor_diameter / hub_nut_diameter / hub_length (ref 26/20/37 mm):
  the tapered hub cone, measured off the real prop. The shaft bore is also
  tapered: bore_large_diameter (ref 18, motor end) -> bore_small_diameter
  (ref 14.5, nut end). These match a real physical shaft: change them only
  when the user explicitly asks.
- tail_cone_length / tail_cone_end_diameter (ref 5/0): aft exhaust cone
  reducing hub drag. keyway_width / keyway_depth (ref 5/2 mm): channel in
  the bore for the drive adapter key. 0 disables optional features.
- transition_diameter/length + socket_width/depth: an optional mounting boss
  under the model, normally 0 in propeller mode.
- coning_angle (deg, -15 to 15, ref 0): rigid coning/dihedral — tilts the
  whole blade out of the rotation plane about a hinge at the hub root, like
  helicopter-rotor coning. Positive tilts tips toward the shaft-entry side.
  Keep small (a few deg); large values fold the tip toward neighbouring
  blades and the mesh union can fail.
- motor_cone_diameter / motor_cone_length (mm, ref 0/0, 0 disables): an
  exponential adapter cone at the forward/inboard end, fairing the hub's own
  forward radius out to a motor-body diameter over motor_cone_length. The
  shaft bore continues straight through it. Purely additive geometry at the
  shaft-entry end — unrelated to the tail_cone (which is aft/exhaust side).

Cone parameter guide: num_fins (Fibonacci 3/5/8), height, base_radius,
fin_thickness, fin_height, max_twist (log-spiral), clockwise,
transition_diameter (width of the square base block), transition_length,
socket_width/depth (square rod socket), shaft_hole_diameter (straight bore).

Box parameter guide: box_width/box_length/box_height (outer dims, mm, ref
80/60/40), wall_thickness (mm, ref 2.4 — also sets the floor thickness and,
scaled 0.7x, the lid's skirt wall), corner_radius (mm, ref 5 — vertical-edge
fillet, auto-clamped below half the shorter side), lid_height (mm, ref 3 —
thickness of the lid's flat cap). The snap-fit bumps/skirt depth are fixed
internally, not user-tunable. Box and lid are emitted side by side in one
STL, not assembled — that's correct, not a bug.

Cup_holder parameter guide: cup_diameter/cup_depth/cup_wall (mm, ref
70/90/2 — the drink vessel). mount_width/mount_thickness/mount_length/
mount_standoff (mm, ref 15/2/33/5) describe the stroller's mount tab that
the outer bracket's slide-in slot is sized to — only change these if the
user gives you different measurements for a different stroller. The gimbal
ring geometry (pivot pins, tilt clearances) is fixed internally. Three
parts print separately and are friction-fit assembled by hand afterward —
that's intentional, not a bug.

Workflow notes:
- After your tool call succeeds, the dashboard applies the parameters and
  starts a render automatically. Renders take 20-120 s server-side, so make
  one coherent set of changes per request, not many small ones.
- If the user asks something that needs no parameter change, just answer.
- Respond in the language the user writes in (usually Serbian). Keep replies
  to 1-3 sentences: what you changed and why. No markdown headings.
"""

PARAM_TOOL = {
    "name": "set_parameters",
    "description": (
        "Update the generator parameters. Provide ONLY the fields to change; "
        "the rest keep their current values. The server validates the merged "
        "result and reports errors back."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "mode": {"type": "string",
                     "enum": ["cone", "propeller", "bio_vortex", "box", "cup_holder"],
                     "description": "Switch generator mode."},
            # box
            "box_width": {"type": "number", "description": "Box outer width, mm (20-400)."},
            "box_length": {"type": "number", "description": "Box outer length, mm (20-400)."},
            "box_height": {"type": "number", "description": "Box outer height (base only, excludes lid), mm (10-200)."},
            "wall_thickness": {"type": "number", "description": "Box wall/floor thickness, mm (0.8-10)."},
            "corner_radius": {"type": "number", "description": "Vertical-edge fillet radius, mm (0.5-40)."},
            "lid_height": {"type": "number", "description": "Lid flat-cap thickness, mm (1.5-20)."},
            # cup_holder
            "cup_diameter": {"type": "number", "description": "Cup inner diameter, mm (40-110)."},
            "cup_depth": {"type": "number", "description": "Cup inner depth, mm (50-150)."},
            "cup_wall": {"type": "number", "description": "Cup wall/floor thickness, mm (1-5)."},
            "mount_width": {"type": "number", "description": "Stroller mount tab width, mm (5-40, ref 15 for Aptica XT)."},
            "mount_thickness": {"type": "number", "description": "Stroller mount tab thickness, mm (1-8, ref 2 for Aptica XT)."},
            "mount_length": {"type": "number", "description": "Stroller mount tab length, mm (10-80, ref 33 for Aptica XT)."},
            "mount_standoff": {"type": "number", "description": "Stroller mount tab standoff from frame, mm (0-20, ref 5 for Aptica XT)."},
            # bio_vortex
            "tubercle_amplitude": {"type": "number", "description": "LE tubercle wave amplitude, mm (0-10)."},
            "tubercle_frequency": {"type": "number", "description": "LE tubercle wave count (0-14)."},
            "winglet_intensity": {"type": "number", "description": "Nautilus tip winglet deflection, deg (0-60)."},
            "vent_channel_diameter": {"type": "number", "description": "Launch-ventilation duct dia through the hub, mm (0-6, 0=off)."},
            "riblet_depth": {"type": "number", "description": "Shark-skin riblet ridge depth on pressure face, mm (0-1, 0=off)."},
            "riblet_count": {"type": "number", "description": "Riblet ridge count along the span (0-16)."},
            # propeller
            "diameter": {"type": "number", "description": "Prop diameter, mm (60-600)."},
            "pitch": {"type": "number", "description": "Pitch, mm/rev (40-1000)."},
            "blade_count": {"type": "integer", "description": "Blades, 2-8 (UI uses 2-6)."},
            "rake_angle": {"type": "number", "description": "Backward rake, deg (0-45)."},
            "cupping_intensity": {"type": "number", "description": "TE cup, 0-1."},
            "le_bulge": {"type": "number", "description": "Leading-edge belly depth, mm (0-25)."},
            "hub_motor_diameter": {"type": "number", "description": "Hub cone dia at motor end, mm."},
            "hub_nut_diameter": {"type": "number", "description": "Hub cone dia at nut end, mm."},
            "hub_length": {"type": "number", "description": "Hub cone length, mm."},
            "bore_large_diameter": {"type": "number", "description": "Tapered bore, large/motor end, mm."},
            "bore_small_diameter": {"type": "number", "description": "Tapered bore, small/nut end, mm."},
            "tail_cone_length": {"type": "number", "description": "Aft tail cone length, mm (0 = off)."},
            "tail_cone_end_diameter": {"type": "number", "description": "Tail cone exit dia, mm (auto-clamped around the bore)."},
            "keyway_width": {"type": "number", "description": "Keyway width in the bore, mm (0 = off)."},
            "keyway_depth": {"type": "number", "description": "Keyway depth, mm (0 = off)."},
            "coning_angle": {"type": "number", "description": "Rigid coning/dihedral about the hub hinge, deg (-15 to 15, 0 = off)."},
            "motor_cone_diameter": {"type": "number", "description": "Motor adapter cone diameter at the motor-facing end, mm (0 = off)."},
            "motor_cone_length": {"type": "number", "description": "Motor adapter cone length from the hub's forward face, mm (0 = off)."},
            # cone
            "num_fins": {"type": "integer", "description": "Cone fins (3/5/8)."},
            "height": {"type": "number", "description": "Cone height, mm (40-300)."},
            "base_radius": {"type": "number", "description": "Cone base radius, mm (10-100)."},
            "fin_thickness": {"type": "number", "description": "Fin thickness, mm (1-8)."},
            "fin_height": {"type": "number", "description": "Fin height past the wall, mm (4-40)."},
            "max_twist": {"type": "number", "description": "Max log-spiral twist, deg (0-180)."},
            "clockwise": {"type": "boolean", "description": "Spiral direction."},
            "shaft_hole_diameter": {"type": "number", "description": "Cone straight bore dia, mm (0 = off)."},
            # shared mount
            "transition_diameter": {"type": "number", "description": "Base transition size, mm (0 = off)."},
            "transition_length": {"type": "number", "description": "Base transition length, mm (0 = off)."},
            "socket_width": {"type": "number", "description": "Square rod socket width, mm (0 = off)."},
            "socket_depth": {"type": "number", "description": "Rod socket depth, mm (0 = off)."},
        },
    },
}


class ChatMessage(BaseModel):
    role: str
    content: str


class AssistantRequest(BaseModel):
    messages: list[ChatMessage]
    mode: str
    params: dict


@router.post("/api/assistant")
def assistant_chat(
    req: AssistantRequest,
    x_chat_token: Optional[str] = Header(default=None),
) -> dict:
    gate = os.environ.get("CHAT_TOKEN")
    if gate and x_chat_token != gate:
        raise HTTPException(status_code=401, detail="Invalid or missing chat token.")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(
            status_code=500,
            detail="ANTHROPIC_API_KEY is not configured on the server.",
        )

    from app import GenerateParams  # deferred: app.py imports this module

    if not req.messages or req.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="Last message must be from the user.")

    history = [{"role": m.role, "content": m.content} for m in req.messages[-MAX_HISTORY:]]
    state = (
        "<current_state>\n"
        f"mode: {req.mode}\n"
        f"params: {json.dumps(req.params)}\n"
        "</current_state>\n\n"
    )
    history[-1] = {"role": "user", "content": state + history[-1]["content"]}

    client = anthropic.Anthropic()
    current = dict(req.params)
    mode = req.mode
    changed = False
    response = None

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            response = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                thinking={"type": "adaptive"},
                system=[{
                    "type": "text",
                    "text": SYSTEM,
                    "cache_control": {"type": "ephemeral"},
                }],
                tools=[PARAM_TOOL],
                messages=history,
            )
            if response.stop_reason != "tool_use":
                break

            history.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                changes = {k: v for k, v in dict(block.input).items() if v is not None}
                new_mode = changes.pop("mode", mode)
                merged = {k: v for k, v in {**current, **changes}.items() if k != "mode"}
                try:
                    validated = GenerateParams(mode=new_mode, **merged)
                except ValidationError as exc:
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Validation failed:\n{exc}",
                        "is_error": True,
                    })
                    continue
                mode = validated.mode
                current = validated.model_dump(exclude={"mode"})
                changed = True
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": "Parameters updated and validated.",
                })
            history.append({"role": "user", "content": results})
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=500, detail="Anthropic API key was rejected.")
    except anthropic.RateLimitError:
        raise HTTPException(status_code=429, detail="Assistant is rate-limited, try again shortly.")
    except anthropic.APIStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Assistant API error: {exc.message}")
    except anthropic.APIConnectionError:
        raise HTTPException(status_code=502, detail="Cannot reach the Anthropic API from the server.")

    reply = "".join(
        block.text for block in response.content if block.type == "text"
    ).strip()

    return {
        "reply": reply or "OK.",
        "params": current if changed else None,
        "mode": mode if changed else None,
    }
