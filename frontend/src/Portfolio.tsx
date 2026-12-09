import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { PItem, PRow, PTotals } from "./types";
import { BAND_STYLE, Chip, usd } from "./ui";

interface Props {
  bu: string;
  setBu: (b: string) => void;
  onOpen: (item: PItem) => void;
  guard: (e: unknown) => void;
}

export default function Portfolio({ bu, setBu, onOpen, guard }: Props) {
  const [items, setItems] = useState<PItem[]>([]);
  const [rows, setRows] = useState<PRow[]>([]);
  const [totals, setTotals] = useState<PTotals | null>(null);
  const [busy, setBusy] = useState(false);
  const [manual, setManual] = useState(45);
  const [tool, setTool] = useState(5);
  const input = useRef<HTMLInputElement>(null);
  const first = useRef(true);

  const apply = (r: { items?: PItem[]; rows: PRow[]; totals: PTotals }) => {
    if (r.items) setItems(r.items);
    setRows(r.rows); setTotals(r.totals);
  };
  const run = (p: Promise<{ items?: PItem[]; rows: PRow[]; totals: PTotals }>) => {
    setBusy(true);
    p.then(apply).catch(guard).finally(() => setBusy(false));
  };

  // Re-score the same batch when the business unit changes (rules only, no model call).
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (items.length) run(api.portfolioScore(items, bu));
  }, [bu]); // eslint-disable-line

  const download = async () => {
    const blob = await api.portfolioExport(rows, bu);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "quote_checks_fabric.zip";
    a.click();
  };

  const hours = totals ? (totals.checked * Math.max(manual - tool, 0)) / 60 : 0;
  return (
    <div className="max-w-6xl mx-auto py-6 px-4 space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <div className="mr-auto">
          <h2 className="text-2xl font-semibold">Portfolio: what a batch of quotes shows</h2>
          <p className="text-slate-500 text-sm mt-1">Check many quotes at once and see the totals: bad terms caught before they went out, margin and cash at stake, and review time saved.</p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          Terms sheet
          {["DSBU", "MAI", "ETG"].map((b) => (
            <button key={b} onClick={() => setBu(b)} className={`px-2.5 py-1 rounded-md border ${bu === b ? "bg-slate-900 text-white border-slate-900" : "bg-white border-slate-300"}`}>{b}</button>
          ))}
        </div>
      </div>

      <div className="flex gap-3">
        <button disabled={busy} onClick={() => run(api.portfolioSample(bu))} className="rounded-lg bg-slate-900 text-white px-4 py-2 text-sm font-medium disabled:opacity-40">Check the 16 sample quotes</button>
        <button disabled={busy} onClick={() => input.current?.click()} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium disabled:opacity-40">Upload up to 10 quotes (live)</button>
        <input ref={input} type="file" multiple accept=".pdf,.docx,.txt,.eml" className="hidden"
          onChange={(e) => { const f = Array.from(e.target.files ?? []).slice(0, 10); if (f.length) run(api.portfolioUpload(f, bu)); e.target.value = ""; }} />
        {busy && <div className="self-center text-sm text-slate-500">Working... uploads read each quote with Claude, about 25 seconds.</div>}
        {totals && <button onClick={download} className="ml-auto rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium">Export for Fabric (CSV + Parquet)</button>}
      </div>

      {totals && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <Tile label="Quotes checked" value={String(totals.checked)} />
            <Tile label="Auto-approved" value={String(totals.auto_approved)} sub="no deviations worth a human" />
            <Tile label="Needed an approver" value={String(totals.need_approval)} sub={`${totals.red} in red`} />
            <Tile label="Margin given away, caught" value={usd(totals.margin_given_away)} sub="discount beyond standard" />
            <Tile label="Cash up front: shortfall caught" value={usd(totals.advance_shortfall)} sub="advance below standard" />
            <Tile label="Review time saved" value={`${hours.toFixed(1)} h`} sub="see the assumption below" />
          </div>
          <div className="text-xs text-slate-500 flex flex-wrap items-center gap-2">
            Assumption, to be baselined with your owners after the NDA: a manual review takes
            <input type="number" value={manual} onChange={(e) => setManual(Number(e.target.value))} className="w-16 rounded border border-slate-300 px-1 py-0.5 text-right" />
            minutes, with the tool
            <input type="number" value={tool} onChange={(e) => setTool(Number(e.target.value))} className="w-16 rounded border border-slate-300 px-1 py-0.5 text-right" /> minutes.
            The sample quotes are invented, so these totals show how the view works, not Davis-Standard results.
          </div>

          <div className="bg-white rounded-xl ring-1 ring-slate-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="px-4 py-2">Quote</th><th className="px-4 py-2">Result</th><th className="px-4 py-2">Deviations</th>
                  <th className="px-4 py-2 text-right">Margin given away</th><th className="px-4 py-2 text-right">Cash shortfall</th><th className="px-4 py-2">Approval</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((r) => {
                  const st = BAND_STYLE[r.band];
                  return (
                    <tr key={r.id} className="hover:bg-slate-50 cursor-pointer" onClick={() => { const it = items.find((i) => i.id === r.id); if (it) onOpen(it); }}>
                      <td className="px-4 py-2 font-medium">{r.label}</td>
                      <td className="px-4 py-2"><Chip className={`${st.bg} ${st.text} ${st.ring}`}>{st.label} {r.score}</Chip></td>
                      <td className="px-4 py-2">{r.deviation_count}</td>
                      <td className="px-4 py-2 text-right">{r.margin_given_away ? usd(r.margin_given_away) : "-"}</td>
                      <td className="px-4 py-2 text-right">{r.advance_shortfall ? usd(r.advance_shortfall) : "-"}</td>
                      <td className="px-4 py-2">{r.approver}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function Tile({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-white rounded-xl ring-1 ring-slate-200 p-4">
      <div className="text-2xl font-semibold">{value}</div>
      <div className="text-sm text-slate-700">{label}</div>
      {sub && <div className="text-xs text-slate-400">{sub}</div>}
    </div>
  );
}
