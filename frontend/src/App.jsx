import { useCallback, useEffect, useRef, useState } from "react";
import ControlSidebar from "./components/ControlSidebar.jsx";
import Viewport from "./components/Viewport.jsx";
import LoadingOverlay from "./components/LoadingOverlay.jsx";
import ChatPanel from "./components/ChatPanel.jsx";
import { generateVortex, getVortexMarkers, stlTriangleCount } from "./lib/api.js";

const DEFAULT_PARAMS = {
  cone: {
    num_fins: 5,
    height: 120,
    base_radius: 40,
    fin_thickness: 2.5,
    fin_height: 14,
    max_twist: 45,
    clockwise: false,
    transition_diameter: 30,
    transition_length: 15,
    socket_width: 8,
    socket_depth: 20,
    shaft_hole_diameter: 5,
  },
  // Reference KKK-style two-blade surface-piercing prop.
  propeller: {
    diameter: 152,
    pitch: 150,
    blade_count: 2,
    rake_angle: 20,
    cupping_intensity: 0.4,
    le_bulge: 15,
    hub_motor_diameter: 26,
    hub_nut_diameter: 20,
    hub_length: 37,
    transition_diameter: 0,
    transition_length: 0,
    socket_width: 0,
    socket_depth: 0,
    bore_large_diameter: 18,
    bore_small_diameter: 14.5,
    tail_cone_length: 5,
    tail_cone_end_diameter: 0,
    keyway_width: 5,
    keyway_depth: 2,
    coning_angle: 0,
    motor_cone_diameter: 0,
    motor_cone_length: 0,
  },
  // Biomimetic implosion propeller: Cleaver base + Fibonacci twist,
  // LE tubercles, Nautilus winglets, Schauberger hyperbolic hub.
  bio_vortex: {
    diameter: 152,
    pitch: 150,
    blade_count: 2,
    rake_angle: 20,
    cupping_intensity: 0.4,
    le_bulge: 15,
    hub_motor_diameter: 26,
    hub_nut_diameter: 20,
    hub_length: 37,
    transition_diameter: 0,
    transition_length: 0,
    socket_width: 0,
    socket_depth: 0,
    bore_large_diameter: 18,
    bore_small_diameter: 14.5,
    tail_cone_length: 0,
    tail_cone_end_diameter: 0,
    keyway_width: 5,
    keyway_depth: 2,
    coning_angle: 0,
    motor_cone_diameter: 0,
    motor_cone_length: 0,
    tubercle_amplitude: 3,
    tubercle_frequency: 6,
    winglet_intensity: 25,
    vent_channel_diameter: 3,
    riblet_depth: 0.35,
    riblet_count: 12,
  },
  // Parametric snap-fit enclosure: box + lid with click-together bumps.
  box: {
    box_width: 80,
    box_length: 60,
    box_height: 40,
    wall_thickness: 2.4,
    corner_radius: 5,
    lid_height: 3,
  },
  // Gimballed stroller cup holder — mount tab sized to the Inglesina
  // Aptica XT's feeding-bottle-holder slot (measured off the real part).
  cup_holder: {
    cup_diameter: 70,
    cup_depth: 90,
    cup_wall: 2,
    mount_width: 15,
    mount_thickness: 2,
    mount_length: 33,
    mount_standoff: 5,
    mount_flip: false,
  },
};

const STL_FILENAMES = {
  cone: "quantum_vortex.stl",
  propeller: "cleaver_propeller.stl",
  bio_vortex: "bio_vortex.stl",
  box: "snap_fit_box.stl",
  cup_holder: "gimbal_cup_holder.stl",
};

export default function App() {
  const [mode, setMode] = useState("cone");
  const [paramsByMode, setParamsByMode] = useState(DEFAULT_PARAMS);
  const params = paramsByMode[mode];
  const setParams = (next) =>
    setParamsByMode((previous) => ({ ...previous, [mode]: next }));
  const [stlBuffer, setStlBuffer] = useState(null);
  const [blobUrl, setBlobUrl] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [vortexMarkers, setVortexMarkers] = useState([]);
  const [showVortexOverlay, setShowVortexOverlay] = useState(false);
  const didAutoGenerate = useRef(false);

  const generate = useCallback(async (requestParams) => {
    setIsLoading(true);
    setError(null);
    try {
      const [blob, markers] = await Promise.all([
        generateVortex(requestParams),
        requestParams.mode === "bio_vortex"
          ? getVortexMarkers(requestParams)
          : Promise.resolve([]),
      ]);
      const buffer = await blob.arrayBuffer();
      setStlBuffer(buffer);
      setVortexMarkers(markers);
      setBlobUrl((previous) => {
        if (previous) URL.revokeObjectURL(previous);
        return URL.createObjectURL(blob);
      });
    } catch (err) {
      setError(
        err instanceof TypeError
          ? "Cannot reach the generator API — is the backend server running?"
          : err.message
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Compile the default model once on startup.
  useEffect(() => {
    if (didAutoGenerate.current) return;
    didAutoGenerate.current = true;
    generate({ mode: "cone", ...DEFAULT_PARAMS.cone });
  }, [generate]);

  // The assistant returns a full validated parameter dict; keep only the
  // keys this mode's UI knows, apply them, and render immediately.
  const applyAssistant = (newMode, returned) => {
    const picked = {};
    for (const key of Object.keys(DEFAULT_PARAMS[newMode])) {
      if (key in returned) picked[key] = returned[key];
    }
    setMode(newMode);
    setParamsByMode((previous) => ({ ...previous, [newMode]: picked }));
    generate({ mode: newMode, ...picked });
  };

  const download = () => {
    if (!blobUrl) return;
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = STL_FILENAMES[mode];
    link.click();
  };

  const triangles = stlTriangleCount(stlBuffer);
  const fileKb = stlBuffer ? (stlBuffer.byteLength / 1024).toFixed(0) : null;

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--line)] bg-[var(--panel)] px-5">
        <div className="flex items-baseline gap-3">
          <h1 className="font-[family-name:var(--font-display)] text-[15px] font-bold uppercase tracking-[0.3em] text-[var(--ink-bright)]">
            Quantum<span className="text-[var(--accent)]">‖</span>Vortex
          </h1>
          <span className="text-[10px] uppercase tracking-[0.2em] text-[var(--ink-dim)]">
            parametric generator
          </span>
        </div>
        <div className="flex items-center gap-5 text-[10px] uppercase tracking-[0.15em]">
          <span className="hidden text-[var(--ink-dim)] sm:inline">
            φ 1.6180 · e 2.7183 · π 3.1416
          </span>
          <span className="flex items-center gap-1.5">
            <span
              className={`led h-1.5 w-1.5 rounded-full ${
                error
                  ? "bg-[var(--danger)] text-[var(--danger)]"
                  : "bg-[var(--accent)] text-[var(--accent)]"
              } ${isLoading ? "blink" : ""}`}
            />
            <span className="text-[var(--ink)]">
              {isLoading ? "compiling" : error ? "fault" : "nominal"}
            </span>
          </span>
        </div>
      </header>

      <main className="relative flex min-h-0 flex-1">
        <ControlSidebar
          mode={mode}
          onModeChange={setMode}
          params={params}
          onChange={setParams}
          onGenerate={() => generate({ mode, ...params })}
          onDownload={download}
          isLoading={isLoading}
          hasModel={Boolean(blobUrl)}
          showVortexOverlay={showVortexOverlay}
          onToggleVortexOverlay={setShowVortexOverlay}
        />

        <section className="viewport-backdrop relative min-w-0 flex-1">
          <Viewport
            stlBuffer={stlBuffer}
            vortexMarkers={vortexMarkers}
            showVortexOverlay={showVortexOverlay}
          />
          <div className="viewport-vignette pointer-events-none absolute inset-0" />

          {error && (
            <div className="absolute left-1/2 top-5 z-30 max-w-[80%] -translate-x-1/2 border border-[var(--danger)]/50 bg-[rgba(40,12,10,0.9)] px-4 py-2.5 text-[11px] text-[var(--danger)]">
              <span className="mr-2 font-bold uppercase tracking-[0.2em]">Fault</span>
              {error}
            </div>
          )}

          {stlBuffer && (
            <div className="pointer-events-none absolute bottom-4 left-5 z-10 space-y-0.5 text-[10px] uppercase tracking-[0.15em] text-[var(--ink-dim)]">
              <p>mesh · {triangles.toLocaleString()} facets</p>
              <p>binary stl · {fileKb} kb</p>
              <p className="text-[var(--ink)]">drag to orbit · scroll to zoom · right-drag to pan</p>
            </div>
          )}

          {isLoading && <LoadingOverlay />}

          <ChatPanel
            mode={mode}
            params={params}
            onApply={applyAssistant}
            isLoading={isLoading}
          />
        </section>
      </main>
    </div>
  );
}
