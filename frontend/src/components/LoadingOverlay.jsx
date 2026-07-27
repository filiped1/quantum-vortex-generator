import { useEffect, useState } from "react";

/**
 * Full-viewport compile overlay: dual counter-rotating reticle rings and an
 * elapsed-time readout (OpenSCAD CGAL renders take tens of seconds).
 */
export default function LoadingOverlay() {
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => setElapsed((Date.now() - started) / 1000), 100);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="overlay-enter absolute inset-0 z-20 flex flex-col items-center justify-center gap-6 bg-[rgba(6,8,12,0.72)] backdrop-blur-[3px]">
      <div className="relative h-24 w-24">
        <div className="ring-outer absolute inset-0 rounded-full border border-[var(--line-bright)] border-t-[var(--accent)]" />
        <div className="ring-inner absolute inset-3 rounded-full border border-[var(--line)] border-b-[var(--accent)]" />
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="led h-1.5 w-1.5 rounded-full bg-[var(--accent)] text-[var(--accent)]" />
        </div>
      </div>
      <div className="flex flex-col items-center gap-1.5">
        <span className="blink text-[11px] font-semibold uppercase tracking-[0.3em] text-[var(--ink-bright)]">
          Compiling geometry
        </span>
        <span className="text-[11px] text-[var(--ink-dim)]">
          OpenSCAD · CGAL kernel · {elapsed.toFixed(1)}s
        </span>
      </div>
    </div>
  );
}
