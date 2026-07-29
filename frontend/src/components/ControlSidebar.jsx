import SliderField from "./SliderField.jsx";

const FIBONACCI_FINS = [3, 5, 8];
const BLADE_COUNTS = [2, 3, 4, 5, 6];

const MODES = [
  { id: "cone", label: "Cone" },
  { id: "propeller", label: "Cleaver" },
  { id: "bio_vortex", label: "Bio Vortex PROP" },
  { id: "box", label: "Box" },
  { id: "cup_holder", label: "Cup Holder" },
];

const MODE_TAGLINES = {
  cone: "π radial · φ curvature · ln(e) twist",
  propeller: "surface-piercing · rake · cupped TE",
  bio_vortex: "φ twist · tubercles · nautilus tips",
  box: "snap-fit lid · rounded corners",
  cup_holder: "2-axis gimbal · self-levelling",
};

/** Parametric snap-fit box: outer dims, wall thickness, corner fillet, and
 *  lid cap thickness. Snap-bump/skirt geometry is fixed, not exposed. */
/** Gimballed stroller cup holder: cup dimensions + the stroller mount tab
 *  dimensions (measured off the real hardware — Inglesina Aptica XT by
 *  default). Gimbal ring geometry is fixed, not exposed. */
function CupHolderControls({ params, set }) {
  return (
    <>
      <SliderField
        label="Cup diameter"
        unit="mm"
        value={params.cup_diameter}
        min={40}
        max={100}
        step={1}
        onChange={set("cup_diameter")}
      />
      <SliderField
        label="Cup depth"
        unit="mm"
        value={params.cup_depth}
        min={50}
        max={140}
        step={1}
        onChange={set("cup_depth")}
      />
      <SliderField
        label="Cup wall"
        unit="mm"
        value={params.cup_wall}
        min={1}
        max={4}
        step={0.2}
        onChange={set("cup_wall")}
      />

      <div className="border-t border-[var(--line)] pt-4">
        <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
          Stroller mount tab
        </span>
        <p className="mt-0.5 text-[10px] tracking-wide text-[var(--ink-dim)] opacity-70">
          measured off the real hardware — defaults match Inglesina Aptica XT
        </p>
      </div>
      <SliderField
        label="Tab width"
        unit="mm"
        value={params.mount_width}
        min={5}
        max={35}
        step={0.5}
        onChange={set("mount_width")}
      />
      <SliderField
        label="Tab thickness"
        unit="mm"
        value={params.mount_thickness}
        min={1}
        max={7}
        step={0.2}
        onChange={set("mount_thickness")}
      />
      <SliderField
        label="Tab length"
        unit="mm"
        value={params.mount_length}
        min={10}
        max={70}
        step={1}
        onChange={set("mount_length")}
      />
      <SliderField
        label="Tab standoff"
        unit="mm"
        value={params.mount_standoff}
        min={0}
        max={18}
        step={0.5}
        onChange={set("mount_standoff")}
      />
      <label className="flex cursor-pointer items-start gap-2.5 border-t border-[var(--line)] pt-4">
        <input
          type="checkbox"
          checked={params.mount_flip}
          onChange={(e) => set("mount_flip")(e.target.checked)}
          className="mt-0.5 h-3.5 w-3.5 cursor-pointer accent-[var(--accent)]"
        />
        <span>
          <span className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[var(--ink)]">
            Flip mount channel
          </span>
          <span className="mt-0.5 block text-[10px] leading-snug text-[var(--ink-dim)] opacity-70">
            Swaps which radial side holds the bridge stem vs. the front
            wall. Try both and see which matches your stroller.
          </span>
        </span>
      </label>
      <p className="text-[10px] leading-snug text-[var(--ink-dim)] opacity-70">
        Prints as 3 separate parts — cup, middle ring, outer bracket — that
        friction-fit assemble by hand into a 2-axis gimbal (like a ship's
        compass), not a spinning gyroscope.
      </p>
    </>
  );
}

function BoxControls({ params, set }) {
  return (
    <>
      <SliderField
        label="Width"
        unit="mm"
        value={params.box_width}
        min={20}
        max={300}
        step={1}
        onChange={set("box_width")}
      />
      <SliderField
        label="Length"
        unit="mm"
        value={params.box_length}
        min={20}
        max={300}
        step={1}
        onChange={set("box_length")}
      />
      <SliderField
        label="Height"
        unit="mm"
        value={params.box_height}
        min={10}
        max={150}
        step={1}
        onChange={set("box_height")}
      />
      <SliderField
        label="Wall thickness"
        unit="mm"
        value={params.wall_thickness}
        min={0.8}
        max={8}
        step={0.1}
        onChange={set("wall_thickness")}
      />
      <SliderField
        label="Corner radius"
        unit="mm"
        value={params.corner_radius}
        min={0.5}
        max={30}
        step={0.5}
        onChange={set("corner_radius")}
      />
      <SliderField
        label="Lid cap height"
        unit="mm"
        value={params.lid_height}
        min={1.5}
        max={15}
        step={0.5}
        onChange={set("lid_height")}
      />
      <p className="text-[10px] leading-snug text-[var(--ink-dim)] opacity-70">
        Snap-fit bumps + skirt insert are sized automatically. Box and lid
        print as two separate parts, laid side by side.
      </p>
    </>
  );
}

function ConeControls({ params, set }) {
  return (
    <>
      <label className="block">
        <div className="mb-1.5 flex items-baseline justify-between">
          <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
            Fin count
          </span>
          <span className="text-[10px] text-[var(--accent)]">fibonacci</span>
        </div>
        <select
          value={params.num_fins}
          onChange={(e) => set("num_fins")(Number(e.target.value))}
          className="w-full cursor-pointer border border-[var(--line)] bg-[var(--panel-2)] px-3 py-2 text-[12px] font-semibold text-[var(--ink-bright)] outline-none transition-colors focus:border-[var(--line-bright)]"
        >
          {FIBONACCI_FINS.map((n) => (
            <option key={n} value={n}>
              {n} fins
            </option>
          ))}
        </select>
      </label>

      <SliderField
        label="Height"
        unit="mm"
        value={params.height}
        min={40}
        max={300}
        step={1}
        onChange={set("height")}
      />
      <SliderField
        label="Base radius"
        unit="mm"
        value={params.base_radius}
        min={10}
        max={100}
        step={1}
        onChange={set("base_radius")}
      />
      <SliderField
        label="Fin thickness"
        unit="mm"
        value={params.fin_thickness}
        min={1}
        max={8}
        step={0.1}
        onChange={set("fin_thickness")}
      />
      <SliderField
        label="Fin height"
        unit="mm"
        value={params.fin_height}
        min={4}
        max={40}
        step={0.5}
        onChange={set("fin_height")}
      />
      <SliderField
        label="Max twist"
        unit="deg"
        value={params.max_twist}
        min={0}
        max={180}
        step={1}
        onChange={set("max_twist")}
      />

      <div>
        <span className="mb-1.5 block text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
          Spiral direction
        </span>
        <div className="grid grid-cols-2 border border-[var(--line)]">
          {[
            { label: "CCW ↺", clockwise: false },
            { label: "CW ↻", clockwise: true },
          ].map(({ label, clockwise }) => (
            <button
              key={label}
              type="button"
              onClick={() => set("clockwise")(clockwise)}
              className={`py-2 text-[11px] font-semibold tracking-[0.12em] transition-colors ${
                params.clockwise === clockwise
                  ? "bg-[var(--accent-deep)]/25 text-[var(--accent)]"
                  : "bg-[var(--panel-2)] text-[var(--ink-dim)] hover:text-[var(--ink)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}

function PropellerControls({ params, set }) {
  return (
    <>
      <label className="block">
        <div className="mb-1.5 flex items-baseline justify-between">
          <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
            Blade count
          </span>
          <span className="text-[10px] text-[var(--accent)]">cleaver</span>
        </div>
        <select
          value={params.blade_count}
          onChange={(e) => set("blade_count")(Number(e.target.value))}
          className="w-full cursor-pointer border border-[var(--line)] bg-[var(--panel-2)] px-3 py-2 text-[12px] font-semibold text-[var(--ink-bright)] outline-none transition-colors focus:border-[var(--line-bright)]"
        >
          {BLADE_COUNTS.map((n) => (
            <option key={n} value={n}>
              {n} blades
            </option>
          ))}
        </select>
      </label>

      <SliderField
        label="Diameter"
        unit="mm"
        value={params.diameter}
        min={60}
        max={300}
        step={1}
        onChange={set("diameter")}
      />
      <SliderField
        label="Pitch"
        unit="mm"
        value={params.pitch}
        min={40}
        max={400}
        step={5}
        onChange={set("pitch")}
      />
      <SliderField
        label="Rake angle"
        unit="deg"
        value={params.rake_angle}
        min={0}
        max={35}
        step={0.5}
        onChange={set("rake_angle")}
      />
      <SliderField
        label="LE bulge"
        unit="mm"
        value={params.le_bulge}
        min={0}
        max={25}
        step={0.5}
        onChange={set("le_bulge")}
      />
      <SliderField
        label="Hub Ø motor side"
        unit="mm"
        value={params.hub_motor_diameter}
        min={12}
        max={60}
        step={0.5}
        onChange={set("hub_motor_diameter")}
      />
      <SliderField
        label="Hub Ø nut side"
        unit="mm"
        value={params.hub_nut_diameter}
        min={10}
        max={50}
        step={0.5}
        onChange={set("hub_nut_diameter")}
      />
      <SliderField
        label="Hub length"
        unit="mm"
        value={params.hub_length}
        min={15}
        max={80}
        step={0.5}
        onChange={set("hub_length")}
      />
      <SliderField
        label="Cupping"
        unit="×"
        value={params.cupping_intensity}
        min={0}
        max={1}
        step={0.05}
        onChange={set("cupping_intensity")}
      />
      <SliderField
        label="Coning angle"
        unit="deg"
        value={params.coning_angle}
        min={-15}
        max={15}
        step={0.5}
        onChange={set("coning_angle")}
      />
      <SliderField
        label="Motor cone Ø"
        unit="mm"
        value={params.motor_cone_diameter}
        min={0}
        max={100}
        step={1}
        onChange={set("motor_cone_diameter")}
      />
      <SliderField
        label="Motor cone length"
        unit="mm"
        value={params.motor_cone_length}
        min={0}
        max={100}
        step={1}
        onChange={set("motor_cone_length")}
      />
    </>
  );
}

/** BIO_VORTEX extras: humpback tubercles on the leading edge and the
 *  Nautilus vortex-capturing winglet at the tip. */
function BioControls({ params, set, showVortexOverlay, onToggleVortexOverlay }) {
  return (
    <div className="space-y-6 border-t border-[var(--line)] pt-5">
      <div>
        <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
          Biomimetics
        </span>
        <p className="mt-0.5 text-[10px] tracking-wide text-[var(--ink-dim)] opacity-70">
          humpback LE · nautilus tip · φ/e twist
        </p>
      </div>
      <SliderField
        label="Tubercle amplitude"
        unit="mm"
        value={params.tubercle_amplitude}
        min={0}
        max={10}
        step={0.5}
        onChange={set("tubercle_amplitude")}
      />
      <SliderField
        label="Tubercle frequency"
        unit="×"
        value={params.tubercle_frequency}
        min={0}
        max={14}
        step={1}
        onChange={set("tubercle_frequency")}
      />
      <SliderField
        label="Winglet intensity"
        unit="deg"
        value={params.winglet_intensity}
        min={0}
        max={60}
        step={1}
        onChange={set("winglet_intensity")}
      />
      <SliderField
        label="Vent channel Ø"
        unit="mm"
        value={params.vent_channel_diameter}
        min={0}
        max={6}
        step={0.5}
        onChange={set("vent_channel_diameter")}
      />
      <SliderField
        label="Riblet depth"
        unit="mm"
        value={params.riblet_depth}
        min={0}
        max={1}
        step={0.05}
        onChange={set("riblet_depth")}
      />
      <SliderField
        label="Riblet count"
        unit="×"
        value={params.riblet_count}
        min={0}
        max={16}
        step={1}
        onChange={set("riblet_count")}
      />

      <label className="flex cursor-pointer items-start gap-2.5 border-t border-[var(--line)] pt-4">
        <input
          type="checkbox"
          checked={showVortexOverlay}
          onChange={(e) => onToggleVortexOverlay(e.target.checked)}
          disabled={!params.tubercle_amplitude}
          className="mt-0.5 h-3.5 w-3.5 cursor-pointer accent-[var(--accent)] disabled:cursor-not-allowed"
        />
        <span>
          <span className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-[var(--ink)]">
            Show vortex illustration
          </span>
          <span className="mt-0.5 block text-[10px] leading-snug text-[var(--ink-dim)] opacity-70">
            Schematic counter-rotating pairs at each tubercle trough (Fish &amp;
            Battle mechanism) — illustrative, not a CFD simulation.
          </span>
        </span>
      </label>
    </div>
  );
}

/** Base attachment controls shared by both modes: transition (circle-to-
 *  square loft in cone mode, cylinder boss in propeller mode), square rod
 *  socket, and central shaft bore. A value of 0 disables that feature. */
function MountControls({ mode, params, set }) {
  const isCone = mode === "cone";
  return (
    <div className="space-y-6 border-t border-[var(--line)] pt-5">
      <div>
        <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
          Base mount
        </span>
        <p className="mt-0.5 text-[10px] tracking-wide text-[var(--ink-dim)] opacity-70">
          {isCone
            ? "circle→square loft · rod socket · shaft bore"
            : "transition boss · rod socket · tapered bore"}
        </p>
      </div>
      <SliderField
        label={isCone ? "Transition width" : "Transition Ø"}
        unit="mm"
        value={params.transition_diameter}
        min={0}
        max={150}
        step={1}
        onChange={set("transition_diameter")}
      />
      <SliderField
        label="Transition length"
        unit="mm"
        value={params.transition_length}
        min={0}
        max={100}
        step={1}
        onChange={set("transition_length")}
      />
      <SliderField
        label="Socket width"
        unit="mm"
        value={params.socket_width}
        min={0}
        max={50}
        step={0.2}
        onChange={set("socket_width")}
      />
      <SliderField
        label="Socket depth"
        unit="mm"
        value={params.socket_depth}
        min={0}
        max={100}
        step={1}
        onChange={set("socket_depth")}
      />
      {isCone ? (
        <SliderField
          label="Shaft hole Ø"
          unit="mm"
          value={params.shaft_hole_diameter}
          min={0}
          max={30}
          step={0.5}
          onChange={set("shaft_hole_diameter")}
        />
      ) : (
        <>
          <SliderField
            label="Bore Ø inboard"
            unit="mm"
            value={params.bore_large_diameter}
            min={0}
            max={40}
            step={0.1}
            onChange={set("bore_large_diameter")}
          />
          <SliderField
            label="Bore Ø nut side"
            unit="mm"
            value={params.bore_small_diameter}
            min={0}
            max={40}
            step={0.1}
            onChange={set("bore_small_diameter")}
          />
          <SliderField
            label="Tail cone length"
            unit="mm"
            value={params.tail_cone_length}
            min={0}
            max={60}
            step={0.5}
            onChange={set("tail_cone_length")}
          />
          <SliderField
            label="Tail cone end Ø"
            unit="mm"
            value={params.tail_cone_end_diameter}
            min={0}
            max={40}
            step={0.5}
            onChange={set("tail_cone_end_diameter")}
          />
          <SliderField
            label="Keyway width"
            unit="mm"
            value={params.keyway_width}
            min={0}
            max={12}
            step={0.5}
            onChange={set("keyway_width")}
          />
          <SliderField
            label="Keyway depth"
            unit="mm"
            value={params.keyway_depth}
            min={0}
            max={6}
            step={0.25}
            onChange={set("keyway_depth")}
          />
        </>
      )}
    </div>
  );
}

/** Left instrument panel: mode switch, geometry parameters, generate/download. */
export default function ControlSidebar({
  mode,
  onModeChange,
  params,
  onChange,
  onGenerate,
  onDownload,
  isLoading,
  hasModel,
  showVortexOverlay,
  onToggleVortexOverlay,
}) {
  const set = (key) => (value) => onChange({ ...params, [key]: value });

  return (
    <aside className="rise-in flex w-[300px] shrink-0 flex-col border-r border-[var(--line)] bg-[var(--panel)]">
      <div className="border-b border-[var(--line)] px-5 py-4">
        <h2 className="font-[family-name:var(--font-display)] text-[13px] font-semibold uppercase tracking-[0.22em] text-[var(--ink-bright)]">
          Parameters
        </h2>
        <p className="mt-0.5 text-[10px] tracking-wide text-[var(--ink-dim)]">
          {MODE_TAGLINES[mode]}
        </p>
      </div>

      <div className="grid shrink-0 grid-cols-5 border-b border-[var(--line)]">
        {MODES.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            onClick={() => onModeChange(id)}
            disabled={isLoading}
            className={`py-2.5 text-[10px] font-semibold uppercase tracking-[0.16em] transition-colors disabled:cursor-not-allowed ${
              mode === id
                ? "bg-[var(--accent-deep)]/25 text-[var(--accent)]"
                : "bg-[var(--panel-2)] text-[var(--ink-dim)] hover:text-[var(--ink)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 space-y-6 overflow-y-auto px-5 py-5">
        {mode === "cone" && <ConeControls params={params} set={set} />}
        {mode === "box" && <BoxControls params={params} set={set} />}
        {mode === "cup_holder" && <CupHolderControls params={params} set={set} />}
        {(mode === "propeller" || mode === "bio_vortex") && (
          <PropellerControls params={params} set={set} />
        )}
        {mode === "bio_vortex" && (
          <BioControls
            params={params}
            set={set}
            showVortexOverlay={showVortexOverlay}
            onToggleVortexOverlay={onToggleVortexOverlay}
          />
        )}
        {mode !== "box" && mode !== "cup_holder" && (
          <MountControls mode={mode} params={params} set={set} />
        )}
      </div>

      <div className="space-y-2.5 border-t border-[var(--line)] px-5 py-4">
        <button
          type="button"
          onClick={onGenerate}
          disabled={isLoading}
          className="w-full border border-[var(--accent)] bg-[var(--accent-deep)]/20 py-2.5 font-[family-name:var(--font-display)] text-[12px] font-bold uppercase tracking-[0.28em] text-[var(--accent)] shadow-[0_0_18px_rgba(69,184,255,0.15)] transition-all hover:bg-[var(--accent-deep)]/40 hover:shadow-[0_0_24px_rgba(69,184,255,0.3)] disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
        >
          {isLoading ? "Compiling…" : "Generate"}
        </button>
        <button
          type="button"
          onClick={onDownload}
          disabled={!hasModel || isLoading}
          className="w-full border border-[var(--line)] bg-[var(--panel-2)] py-2.5 text-[11px] font-semibold uppercase tracking-[0.28em] text-[var(--ink)] transition-colors hover:border-[var(--line-bright)] hover:text-[var(--ink-bright)] disabled:cursor-not-allowed disabled:opacity-40"
        >
          ⭳ Download STL
        </button>
      </div>
    </aside>
  );
}
