import type { Analysis, Sheet } from "./types";
import { BAND_STYLE } from "./ui";

interface Props {
  sheet: Sheet;
  baseSheet: Sheet;
  setSheet: (s: Sheet) => void;
  analysis: Analysis | null;
  prevScore: number | null;
}

const LABELS: Record<string, string> = {
  "standards.discount_pct.standard": "Standard discount off list (%)",
  "standards.discount_pct.minor_band": "Minor band above standard (points)",
  "standards.discount_pct.red": "Critical above (%)",
  "standards.advance_pct.standard": "Standard advance with order (%)",
  "standards.advance_pct.critical_below": "Critical below (%)",
  "standards.retention_pct.max": "Maximum retention (%)",
  "standards.net_days.max": "Maximum payment term (days)",
  "standards.net_days.critical_above": "Critical above (days)",
  "standards.deemed_acceptance_required": "Require deemed-acceptance clause",
  "standards.warranty.commissioning_months": "Warranty from commissioning (months)",
  "standards.warranty.shipment_months": "Warranty from shipment (months)",
  "standards.warranty.critical_multiple": "Critical at this multiple of standard",
  "standards.warranty.allow_labor": "Allow labor in warranty",
  "standards.warranty.allow_wear_parts": "Allow wear parts in warranty",
  "standards.warranty.allow_screws_barrels_dies": "Allow screws, barrels, dies in warranty",
  "standards.warranty.output_guarantee_needs_tolerance": "Output guarantee needs a tolerance",
  "standards.ld_cap_pct.max": "Maximum liquidated damages cap (%)",
  "standards.liability_cap_pct.max": "Maximum liability cap (% of contract)",
  "standards.consequential_damages_must_be_excluded": "Consequential damages must be excluded",
  "standards.price_validity_days.max": "Maximum price validity (days)",
  "standards.incoterms_allowed": "Allowed Incoterms (comma separated)",
  "scoring.severity_points.minor": "Points: minor",
  "scoring.severity_points.major": "Points: major",
  "scoring.severity_points.critical": "Points: critical",
  "scoring.exposure_bonus_max": "Dollar-exposure bonus, max points",
  "scoring.exposure_scale_usd": "Dollar-exposure scale ($)",
  "scoring.floor_for_major_or_critical": "Minimum score with a major or critical deviation",
  "scoring.green_max": "Green up to",
  "scoring.amber_max": "Amber up to",
};

type Leaf = { path: string[]; value: unknown };

function leaves(obj: unknown, path: string[] = []): Leaf[] {
  if (obj && typeof obj === "object" && !Array.isArray(obj)) {
    return Object.entries(obj as Record<string, unknown>).flatMap(([k, v]) => leaves(v, [...path, k]));
  }
  return [{ path, value: obj }];
}

function getIn(o: Sheet, path: string[]) { return path.reduce((a, k) => a?.[k], o); }
function setIn(o: Sheet, path: string[], v: unknown): Sheet {
  const c = structuredClone(o);
  let t = c;
  path.slice(0, -1).forEach((k) => (t = t[k]));
  t[path[path.length - 1]] = v;
  return c;
}

export default function TermsTab({ sheet, baseSheet, setSheet, analysis, prevScore }: Props) {
  const groups: { title: string; keys: string[] }[] = [
    { title: "Standard terms", keys: ["standards"] },
    { title: "Scoring", keys: ["scoring"] },
  ];
  const all = leaves({ standards: sheet.standards, scoring: { ...sheet.scoring, category_cap: undefined } })
    .filter((l) => LABELS[l.path.join(".")]);
  const st = analysis && BAND_STYLE[analysis.band];

  return (
    <div className="max-w-5xl mx-auto py-6 px-4 grid md:grid-cols-[1fr_16rem] gap-6">
      <div className="space-y-6">
        <div>
          <h2 className="text-xl font-semibold">{sheet.label}</h2>
          <p className="text-sm text-slate-500">The business owns these rules. Change a value and the quote re-scores straight away. Nothing here needs a prompt change.</p>
        </div>
        {groups.map((g) => (
          <div key={g.title} className="bg-white rounded-xl ring-1 ring-slate-200 divide-y divide-slate-100">
            <div className="px-5 py-3 font-medium">{g.title}</div>
            {all.filter((l) => l.path[0] === g.keys[0]).map((l) => {
              const key = l.path.join(".");
              const orig = getIn(baseSheet, l.path);
              const changed = JSON.stringify(orig) !== JSON.stringify(l.value);
              return (
                <label key={key} className="px-5 py-2.5 flex items-center gap-4 text-sm">
                  <span className="flex-1 text-slate-700">{LABELS[key]}</span>
                  {typeof l.value === "boolean" ? (
                    <input type="checkbox" checked={l.value} onChange={(e) => setSheet(setIn(sheet, l.path, e.target.checked))} />
                  ) : Array.isArray(l.value) ? (
                    <input className="w-48 rounded-md border border-slate-300 px-2 py-1 text-right" value={(l.value as string[]).join(", ")}
                      onChange={(e) => setSheet(setIn(sheet, l.path, e.target.value.split(",").map((s) => s.trim().toUpperCase()).filter(Boolean)))} />
                  ) : (
                    <input type="number" className="w-28 rounded-md border border-slate-300 px-2 py-1 text-right" value={l.value as number}
                      onChange={(e) => setSheet(setIn(sheet, l.path, e.target.value === "" ? 0 : Number(e.target.value)))} />
                  )}
                  <span className="w-12 text-xs text-amber-600">{changed ? "edited" : ""}</span>
                </label>
              );
            })}
          </div>
        ))}
        <button onClick={() => setSheet(structuredClone(baseSheet))} className="text-sm underline">Reset to the original {sheet.business_unit} sheet</button>
      </div>
      <aside className="md:sticky md:top-20 self-start">
        {analysis && st && (
          <div className={`rounded-xl ring-1 ${st.ring} ${st.bg} p-5`}>
            <div className="text-xs uppercase tracking-wide text-slate-500">Live score</div>
            <div className={`text-4xl font-semibold ${st.text}`}>{analysis.score}</div>
            <div className={`${st.text} font-medium`}>{st.label} · {analysis.band_approver}</div>
            {prevScore != null && prevScore !== analysis.score && (
              <div className="text-sm text-slate-600 mt-2">was {prevScore} with the original sheet</div>
            )}
            <div className="text-sm text-slate-600 mt-3">{analysis.deviations.length} deviation{analysis.deviations.length === 1 ? "" : "s"}</div>
          </div>
        )}
      </aside>
    </div>
  );
}
