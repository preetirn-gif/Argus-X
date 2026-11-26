import type { TrackHistoryPoint } from "../types/api";

interface Props {
  history: TrackHistoryPoint[];
  colorHex: string;
  frameWidth: number;
  frameHeight: number;
  predictedBbox?: number[] | null;
}

export function TrajectoryViewer({
  history,
  colorHex,
  frameWidth,
  frameHeight,
  predictedBbox,
}: Props) {
  const w = Math.max(frameWidth || 1280, 320);
  const h = Math.max(frameHeight || 720, 240);

  const pathD = history
    .map((pt, idx) => `${idx === 0 ? "M" : "L"} ${pt.center_x.toFixed(1)} ${pt.center_y.toFixed(1)}`)
    .join(" ");

  const first = history[0];
  const last = history[history.length - 1];

  let predCenter: [number, number] | null = null;
  if (predictedBbox && predictedBbox.length === 4) {
    predCenter = [
      (predictedBbox[0] + predictedBbox[2]) * 0.5,
      (predictedBbox[1] + predictedBbox[3]) * 0.5,
    ];
  }

  return (
    <div className="relative overflow-hidden rounded-xl border border-sky-400/20 bg-[#050914] p-3">
      <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
        <span>
          Spatial Trajectory ({w}x{h})
        </span>
        <div className="flex items-center gap-3 font-mono text-[11px]">
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-emerald-400" /> Start
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: colorHex }} /> Latest
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-amber-400" /> Kalman Pred
          </span>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${w} ${h}`}
        className="h-56 w-full rounded-lg border border-slate-800/90 bg-[#070d1c]"
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          <pattern id="argusGrid" width={w / 10} height={h / 6} patternUnits="userSpaceOnUse">
            <path
              d={`M ${w / 10} 0 L 0 0 0 ${h / 6}`}
              fill="none"
              stroke="rgba(56,189,248,0.08)"
              strokeWidth="1.5"
            />
          </pattern>
        </defs>
        <rect width={w} height={h} fill="url(#argusGrid)" />

        {history.length >= 2 && (
          <path
            d={pathD}
            fill="none"
            stroke={colorHex}
            strokeWidth={Math.max(3, w * 0.004)}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeOpacity={0.9}
          />
        )}

        {history.map(
          (pt, idx) =>
            idx % Math.max(1, Math.floor(history.length / 24)) === 0 && (
              <circle
                key={`${pt.frame_index}-${idx}`}
                cx={pt.center_x}
                cy={pt.center_y}
                r={Math.max(3, w * 0.004)}
                fill={pt.is_predicted ? "#fbbf24" : colorHex}
                fillOpacity={pt.is_predicted ? 0.75 : 0.55}
              />
            )
        )}

        {first && (
          <circle
            cx={first.center_x}
            cy={first.center_y}
            r={Math.max(6, w * 0.008)}
            fill="#10b981"
            stroke="#060b16"
            strokeWidth={2}
          />
        )}

        {last && (
          <>
            <rect
              x={last.bbox[0]}
              y={last.bbox[1]}
              width={Math.max(4, last.bbox[2] - last.bbox[0])}
              height={Math.max(4, last.bbox[3] - last.bbox[1])}
              fill={colorHex}
              fillOpacity={0.14}
              stroke={colorHex}
              strokeWidth={Math.max(2, w * 0.003)}
            />
            <circle
              cx={last.center_x}
              cy={last.center_y}
              r={Math.max(6, w * 0.008)}
              fill={colorHex}
              stroke="#ffffff"
              strokeWidth={2}
            />
            {predCenter && (
              <>
                <line
                  x1={last.center_x}
                  y1={last.center_y}
                  x2={predCenter[0]}
                  y2={predCenter[1]}
                  stroke="#fbbf24"
                  strokeWidth={Math.max(2.5, w * 0.0035)}
                  strokeDasharray="8 6"
                />
                <circle
                  cx={predCenter[0]}
                  cy={predCenter[1]}
                  r={Math.max(5, w * 0.007)}
                  fill="#fbbf24"
                />
              </>
            )}
          </>
        )}
      </svg>
    </div>
  );
}
