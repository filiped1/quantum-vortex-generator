# Quantum Vortex Generator

A local web platform for generating parametric, 3D-printable geometry.
A React + Three.js dashboard drives a FastAPI backend that writes OpenSCAD
scripts and compiles them to binary STL with the OpenSCAD CLI.

Two generator modes are available from the dashboard:

- **Vortex Cone** — the original logarithmic pre-cone (nose cone + helical fins).
- **Cleaver Propeller** — a surface-piercing propeller with wedge-section
  blades: sharp leading edge, blunt square-chopped trailing edge for
  ventilation control, progressive backward rake, progressive trailing-edge
  cupping, and a parametric root fillet into the hub. Blades are emitted as
  single `polyhedron()` meshes built from vertex rings along the radius (no
  `linear_extrude`/`hull` stacks), keeping CGAL render times low.

## The math (Vortex Cone)

The cone geometry is governed by three constants:

| Constant | Role |
| --- | --- |
| **π** | Radial distribution of the fins around the axis: `k · (2π / num_fins)` |
| **φ** (golden ratio) | Superellipse exponent shaping the nose-cone curvature: `(r/R)^φ + (z/H)^φ = 1` |
| **e** | Non-linear log-spiral fin twist, accelerating from top to base: `angle = direction · max_twist · ln(1 + (z/H)(e − 1))` |

The propeller maps wedge blade sections onto helical surfaces: the pitch
angle at radius r is `β(r) = atan(pitch / 2πr)`, rake shifts each section by
`−(r − r_root)·tan(rake_angle)`, and cupping deflects the trailing third of
the chord by an angle that grows with both radius and `cupping_intensity`.

## Prerequisites

- **Python 3.10+**
- **Node.js 18+**
- **OpenSCAD** ([openscad.org](https://openscad.org/downloads.html)) — the backend
  looks for it on `PATH`, then in the default Windows/macOS/Linux install
  locations. You can also point to it explicitly with the `OPENSCAD_PATH`
  environment variable.

## Setup (one time)

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
cd ..

# Frontend
cd frontend
npm install
cd ..

# Root helper (concurrently)
npm install
```

On macOS/Linux use `.venv/bin/pip` instead of `.venv\Scripts\pip`.

## Running

### One command (both servers)

```powershell
npm run dev
```

This starts the FastAPI backend on <http://localhost:8000> and the Vite dev
server on <http://localhost:5173> concurrently. Open <http://localhost:5173>.

> The root `dev:backend` script uses the Windows venv path. On macOS/Linux,
> run the servers in two terminals as shown below.

### Two terminals (manual)

```powershell
# Terminal 1 — backend
cd backend
.venv\Scripts\python -m uvicorn app:app --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

## Usage

1. The dashboard compiles the default model on startup (OpenSCAD CGAL renders
   take roughly 20–60 s depending on hardware — watch the compile overlay).
2. Pick a mode with the **Vortex Cone / Cleaver Prop** tabs. Each mode keeps
   its own parameter set:
   - *Vortex Cone*: fins (Fibonacci: 3 / 5 / 8), height, base radius, fin
     thickness, fin height, max twist, spiral direction.
   - *Cleaver Prop*: blade count (2–6), diameter, pitch, rake angle, cupping
     intensity.
3. Press **Generate** to recompile, orbit/zoom/pan the model in the viewport,
   and use **Download STL** to save `quantum_vortex.stl` /
   `cleaver_propeller.stl` for slicing.

## API

`POST /api/generate` — JSON body (all fields optional; `mode` defaults to
`"cone"`, so pre-existing clients keep working unchanged):

```json
{
  "mode": "cone",
  "num_fins": 5,
  "height": 120,
  "base_radius": 40,
  "fin_thickness": 2.5,
  "fin_height": 14,
  "max_twist": 45,
  "clockwise": false
}
```

```json
{
  "mode": "propeller",
  "diameter": 152,
  "pitch": 150,
  "blade_count": 2,
  "rake_angle": 20,
  "cupping_intensity": 0.4,
  "le_bulge": 15,
  "hub_motor_diameter": 26,
  "hub_nut_diameter": 20,
  "hub_length": 37,
  "tail_cone_length": 5,
  "tail_cone_end_diameter": 0
}
```

These propeller defaults are the tuned reference two-blade KKK-style
surface-piercing prop; `le_bulge` (mm) throws extra blade area onto the
leading edge, peaking near 80% span, without moving the straight trailing
chop line.

The hub cone is specified in absolute millimetres, measured off an original
KKK 6-inch propeller: Ø26 at the motor end tapering to Ø20 at the screw/nut
end over 37 mm, with the blade root spanning the full cone length.

Both modes also accept the base-mount fields (defaults shown; set a value to
`0` to disable that feature): a transition under the model (in cone mode a
Fusion-360-style circle-to-square loft from the cone wall down to a square
of side `transition_diameter`; in propeller mode a cylindrical boss) and a
square socket for a drive-rod insert cut into its bottom face. The central
bore differs per mode: the cone takes a straight `shaft_hole_diameter`
through-hole, while the propeller takes a tapered shaft bore like a real
surface-piercing hub — `bore_large_diameter` at the forward/inboard end
(top, where the shaft enters) narrowing to `bore_small_diameter` at the
aft/nut end (bottom, the direction the blades rake toward). A keyway
channel for the drive-adapter key (`keyway_width` × `keyway_depth`,
default 5 × 2 mm, constant depth along the taper) is cut into the bore
wall so the printed prop cannot slip on the shaft; set either to 0 to
disable. The hub barrel
itself is conical KKK-style, wide forward and tapering aft, and always
wraps the bore with a minimum wall even on small diameters. An aft
exhaust/tail cone (`tail_cone_length`, `tail_cone_end_diameter`, defaults
19/19 mm) continues the hub taper past the blades to ease water off the
hub; its exit is clamped to keep a wall around the bore's small end.

```json
{
  "transition_diameter": 0,
  "transition_length": 0,
  "socket_width": 0,
  "socket_depth": 0,
  "shaft_hole_diameter": 5,
  "bore_large_diameter": 18,
  "bore_small_diameter": 14.5
}
```

API defaults keep the transition/socket disabled (the reference propeller
mounts on its tapered bore alone); the dashboard's cone mode still fills in
its own transition-loft and socket values (30 / 15 / 8 / 20 mm).

Returns the compiled binary STL (`model/stl`). Generated artifacts live in
`backend/output/` (`vortex_output.scad`, `vortex_output.stl`).

## AI design assistant

The dashboard has a chat panel (bottom-right "AI asistent" button) backed by
Claude (`claude-opus-4-8`) through `POST /api/assistant`. The assistant
changes the design only through a `set_parameters` tool whose output is
merged into the current state and validated by the same Pydantic schema as
the sliders, then the dashboard re-renders automatically.

Configuration (environment variables on the backend):

- `ANTHROPIC_API_KEY` — required. Locally it is read from `backend/.env`
  (gitignored, excluded from the deploy zip); in Docker it comes from a
  `.env` file next to `docker-compose.yml`.
- `CHAT_TOKEN` — optional shared secret. When set, the endpoint requires an
  `X-Chat-Token` header; the chat panel asks for the token once and stores
  it in localStorage. Set this on any public deployment, otherwise anyone
  who finds the site can spend your API credits.

## Deploying with Docker (VPS)

The repo ships production images: the backend on `python:3.11-slim` with the
Debian `openscad` CLI package, and a multi-stage frontend (Node build →
Nginx). Nginx serves the static bundle and reverse-proxies `/api/*` to the
backend container, so nothing is hardcoded to `localhost:8000` in production.

On a Linux server with Docker Engine + the compose plugin installed:

```bash
# 1. Get the code onto the server (git clone or rsync/scp), then:
cd quantum-vortex-generator

# 2. Build and start both containers
docker compose up --build -d

# 3. Watch logs / verify
docker compose logs -f
curl http://localhost/api/health        # → {"status":"ok"}
```

Open `http://<server-ip>/` in a browser. The frontend listens on port 80;
the backend is internal-only (reachable just through the Nginx proxy on the
compose network). To stop: `docker compose down`.

Notes:

- OpenSCAD CGAL compiles are CPU-bound — on a small VPS expect roughly
  30–120 s per generate. The Nginx proxy timeout is set to 300 s to match.
- To expose the raw API too, uncomment the `ports` block on the `backend`
  service in `docker-compose.yml`.
- For HTTPS, put your usual TLS terminator (Caddy, Traefik, certbot-managed
  Nginx) in front of port 80.

## Project layout

```
quantum-vortex-generator/
├── backend/
│   ├── app.py              # FastAPI server + OpenSCAD CLI invocation
│   ├── scad_generator.py   # OpenSCAD builders: vortex cone + cleaver propeller
│   ├── requirements.txt
│   └── Dockerfile          # python:3.11-slim + apt openscad
├── frontend/
│   ├── src/
│   │   ├── App.jsx                    # Dashboard shell + state
│   │   ├── lib/api.js                 # Backend client (VITE_API_BASE aware)
│   │   └── components/
│   │       ├── ControlSidebar.jsx     # Parameter panel
│   │       ├── SliderField.jsx        # Range control
│   │       ├── Viewport.jsx           # Three.js scene + STL loading
│   │       └── LoadingOverlay.jsx     # Compile overlay
│   ├── Dockerfile          # Multi-stage: Node build → Nginx
│   └── nginx.conf          # Static serving + /api reverse proxy
├── docker-compose.yml      # backend (internal) + frontend (port 80)
└── package.json            # `npm run dev` starts both servers
```
