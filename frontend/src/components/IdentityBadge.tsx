import type { TrackStatus } from "../types/api";

export function StatusPill({ status }: { status: TrackStatus | string }) {
  const styles: Record<string, string> = {
    Active: "bg-emerald-500/15 text-emerald-300 border-emerald-400/35",
    "Re-identified": "bg-cyan-500/15 text-cyan-300 border-cyan-400/40",
    Lost: "bg-rose-500/15 text-rose-300 border-rose-400/35",
    Uncertain: "bg-amber-500/15 text-amber-300 border-amber-400/35",
    completed: "bg-emerald-500/15 text-emerald-300 border-emerald-400/35",
    processing: "bg-blue-500/15 text-blue-300 border-blue-400/35",
    uploaded: "bg-slate-500/15 text-slate-300 border-slate-400/30",
    stopped: "bg-amber-500/15 text-amber-300 border-amber-400/35",
    failed: "bg-rose-500/15 text-rose-300 border-rose-400/35",
  };
  const cls = styles[status] ?? "bg-slate-700/40 text-slate-300 border-slate-600";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${cls}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {status}
    </span>
  );
}

export function CombinedIdentityBadge({
  category,
  letterLabel,
  trackNumber,
  colorName,
  colorHex,
}: {
  category: string;
  letterLabel: string;
  trackNumber: number;
  colorName: string;
  colorHex: string;
}) {
  const formattedId = String(trackNumber).padStart(2, "0");
  return (
    <div className="inline-flex items-center gap-2 rounded-xl border border-sky-400/20 bg-[#081022] px-2.5 py-1.5">
      <span
        className="h-3.5 w-3.5 shrink-0 rounded-full ring-2 ring-white/20"
        style={{ backgroundColor: colorHex }}
        title={`Assigned Color: ${colorName}`}
      />
      <span className="text-xs font-semibold text-slate-100">
        {category} {letterLabel}
      </span>
      <span className="font-mono text-xs text-cyan-300">ID {formattedId}</span>
      <span className="rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
        {colorName}
      </span>
    </div>
  );
}
