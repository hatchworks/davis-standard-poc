import type { Band, Severity } from "./types";

export const usd = (n: number | null | undefined) =>
  n == null ? "-" : n >= 1_000_000 ? `$${(n / 1_000_000).toFixed(2)}M` : `$${Math.round(n / 1000).toLocaleString()}K`;

export const BAND_STYLE: Record<Band, { bg: string; text: string; ring: string; label: string; hex: string }> = {
  green: { bg: "bg-emerald-50", text: "text-emerald-800", ring: "ring-emerald-200", label: "Green", hex: "#10b981" },
  amber: { bg: "bg-amber-50", text: "text-amber-800", ring: "ring-amber-200", label: "Amber", hex: "#f59e0b" },
  red: { bg: "bg-red-50", text: "text-red-800", ring: "ring-red-200", label: "Red", hex: "#ef4444" },
};

export const SEV_STYLE: Record<Severity, string> = {
  minor: "bg-slate-100 text-slate-700 ring-slate-200",
  major: "bg-amber-100 text-amber-800 ring-amber-200",
  critical: "bg-red-100 text-red-800 ring-red-200",
};

export function Chip({ className = "", children }: { className?: string; children: React.ReactNode }) {
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>{children}</span>;
}

export function Gauge({ score, band }: { score: number; band: Band }) {
  const cx = 110, cy = 105, r = 85;
  const pt = (v: number, rad = r) => {
    const a = Math.PI * (1 - v / 100);
    return [cx + rad * Math.cos(a), cy - rad * Math.sin(a)];
  };
  const arc = (from: number, to: number, color: string) => {
    const [x1, y1] = pt(from), [x2, y2] = pt(to);
    return <path d={`M ${x1} ${y1} A ${r} ${r} 0 0 1 ${x2} ${y2}`} stroke={color} strokeWidth={16} fill="none" />;
  };
  const [nx, ny] = pt(score, r - 22);
  return (
    <svg viewBox="0 0 220 130" className="w-64">
      {arc(0, 24.5, "#a7f3d0")}{arc(24.5, 59.5, "#fde68a")}{arc(59.5, 100, "#fecaca")}
      <line x1={cx} y1={cy} x2={nx} y2={ny} stroke="#0f172a" strokeWidth={3} strokeLinecap="round" />
      <circle cx={cx} cy={cy} r={6} fill="#0f172a" />
      <text x={cx} y={cy + 24} textAnchor="middle" className="font-semibold" fontSize={22} fill={BAND_STYLE[band].hex}>{score}</text>
    </svg>
  );
}
