/** Labelled range slider with a live mono readout. */
export default function SliderField({ label, unit, value, min, max, step, onChange }) {
  const fill = ((value - min) / (max - min)) * 100;
  return (
    <label className="block">
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-[10px] font-medium uppercase tracking-[0.18em] text-[var(--ink-dim)]">
          {label}
        </span>
        <span className="text-[12px] font-semibold text-[var(--ink-bright)]">
          {value}
          <span className="ml-1 text-[10px] font-normal text-[var(--accent)]">{unit}</span>
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ "--fill": `${fill}%` }}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}
