import type { Analysis, Concern, Deviation } from "./types";
import { BAND_STYLE, Chip, Gauge, SEV_STYLE, usd } from "./ui";

interface Props {
  analysis: Analysis;
  bu: string;
  setBu: (b: string) => void;
  source: string;
  filename: string | null;
  concerns: Concern[];
  selected: string | null;
  onSelect: (id: string) => void;
  onViewInDoc: (d: Deviation) => void;
}

export default function Review({ analysis: a, bu, setBu, source, filename, concerns, selected, onSelect, onViewInDoc }: Props) {
  const st = BAND_STYLE[a.band];
  return (
    <div className="max-w-5xl mx-auto py-6 px-4 space-y-6">
      <div className={`rounded-xl ring-1 ${st.ring} ${st.bg} p-6 flex flex-wrap gap-8 items-center`}>
        <Gauge score={a.score} band={a.band} />
        <div className="space-y-2 min-w-64">
          <div className={`text-3xl font-semibold ${st.text}`}>{st.label}: {a.score} / 100</div>
          <div className="text-slate-700"><span className="text-slate-500">Approval level:</span> <b>{a.band_approver}</b></div>
          {a.required_signoffs.length > 0 && (
            <div className="text-slate-700"><span className="text-slate-500">Required sign-offs:</span> {a.required_signoffs.map((s) => <Chip key={s} className="bg-white text-slate-700 ring-slate-300 mr-1">{s}</Chip>)}</div>
          )}
          <div className="text-xs text-slate-500">Approval is shown, not enforced, in this demo.</div>
        </div>
        <div className="ml-auto flex gap-6">
          <Stat label="Margin given away" value={usd(a.totals.margin_at_risk)} hint="discount beyond standard" />
          <Stat label="Cash up front: shortfall" value={usd(a.totals.advance_shortfall)} hint="advance below standard" />
        </div>
      </div>

      <div className="flex items-center justify-between text-sm text-slate-500">
        <div>{filename} · {source}</div>
        <div className="flex items-center gap-2">
          Terms sheet
          {["DSBU", "MAI", "ETG"].map((b) => (
            <button key={b} onClick={() => setBu(b)} className={`px-2.5 py-1 rounded-md border ${bu === b ? "bg-slate-900 text-white border-slate-900" : "bg-white border-slate-300"}`}>{b}</button>
          ))}
        </div>
      </div>

      {a.deviations.length === 0 ? (
        <div className="rounded-xl bg-white ring-1 ring-slate-200 p-8 text-center">
          <div className="text-lg font-medium text-emerald-700">No deviations from the {a.business_unit} standard terms.</div>
          <div className="text-slate-500 mt-1">This quote can go to auto-approve.</div>
        </div>
      ) : (
        <div className="space-y-3">
          {a.deviations.map((d) => (
            <div key={d.id} id={`card-${d.id}`} onClick={() => onSelect(d.id)}
              className={`rounded-xl bg-white p-5 ring-1 cursor-pointer ${selected === d.id ? "ring-2 ring-slate-900" : "ring-slate-200"}`}>
              <div className="flex flex-wrap items-center gap-2">
                <div className="font-semibold text-lg">{d.term}</div>
                <Chip className={SEV_STYLE[d.severity]}>{d.severity}</Chip>
                <Chip className="bg-slate-50 text-slate-600 ring-slate-200">{d.category}</Chip>
                <div className="ml-auto text-sm text-slate-500">Sign-off: <b className="text-slate-700">{d.function}</b></div>
              </div>
              <div className="grid sm:grid-cols-3 gap-4 mt-3 text-sm">
                <Field label="Standard" value={d.standard} />
                <Field label="Quoted" value={d.quoted} strong />
                <Field label="Where" value={d.clause_ref ? `Clause ${d.clause_ref}${d.page ? `, page ${d.page}` : ""}` : "Not found in the document"} />
              </div>
              {d.dollar_impact != null && (
                <div className="mt-3 rounded-lg bg-red-50 text-red-800 px-3 py-2 text-sm">
                  <b>{usd(d.dollar_impact)}</b> {d.impact_kind}
                </div>
              )}
              {d.source_text && <blockquote className="mt-3 border-l-4 border-slate-300 pl-3 text-sm text-slate-600 italic">{d.source_text}</blockquote>}
              {d.clause_ref && (
                <button onClick={(e) => { e.stopPropagation(); onViewInDoc(d); }} className="mt-3 text-sm text-slate-700 underline">View in document</button>
              )}
            </div>
          ))}
        </div>
      )}

      {concerns.length > 0 && (
        <div className="rounded-xl bg-violet-50 ring-1 ring-violet-200 p-5">
          <div className="font-semibold text-violet-900">Other concerns</div>
          <div className="text-xs text-violet-700 mb-2">Non-standard items the rules do not cover. A person should look at these.</div>
          <ul className="list-disc ml-5 space-y-1 text-sm text-violet-900">
            {concerns.map((c, i) => <li key={i}>{c.text}{c.clause_ref ? ` (clause ${c.clause_ref})` : ""}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="text-right">
      <div className="text-2xl font-semibold text-slate-900">{value}</div>
      <div className="text-sm text-slate-700">{label}</div>
      <div className="text-xs text-slate-500">{hint}</div>
    </div>
  );
}

function Field({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div>
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className={strong ? "font-semibold text-slate-900" : "text-slate-700"}>{value}</div>
    </div>
  );
}
