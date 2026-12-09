import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { Sample } from "./types";

interface Props {
  bu: string;
  setBu: (bu: string) => void;
  onAnalyze: (req: { file?: File; text?: string; sample_id?: string; live: boolean }) => Promise<void>;
  busy: boolean;
  error: string | null;
}

const BUS = [
  { id: "DSBU", label: "DSBU", sub: "Terms sheet (invented)" },
  { id: "MAI", label: "MAI", sub: "Terms sheet (invented)" },
  { id: "ETG", label: "ETG", sub: "Terms sheet (invented)" },
];

export default function Intake({ bu, setBu, onAnalyze, busy, error }: Props) {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [text, setText] = useState("");
  const [live, setLive] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { api.samples().then(setSamples).catch(() => {}); }, []);

  const drop = (e: React.DragEvent) => {
    e.preventDefault();
    setDrag(false);
    const f = e.dataTransfer.files[0];
    if (f) onAnalyze({ file: f, live });
  };

  return (
    <div className="max-w-4xl mx-auto py-8 px-4 space-y-8">
      <div>
        <h2 className="text-2xl font-semibold">Check a quote against standard terms</h2>
        <p className="text-slate-500 mt-1">Upload a quote or contract. You will see deviations, dollar impact, a risk score, who has to approve, and redlines ready to send.</p>
      </div>

      <section>
        <h3 className="text-sm font-medium text-slate-700 mb-2">Terms sheet</h3>
        <div className="flex gap-3">
          {BUS.map((b) => (
            <button key={b.id} onClick={() => setBu(b.id)}
              className={`flex-1 rounded-lg border px-4 py-3 text-left ${bu === b.id ? "border-slate-900 bg-white ring-1 ring-slate-900" : "border-slate-200 bg-white hover:border-slate-400"}`}>
              <div className="font-medium">{b.label}</div>
              <div className="text-xs text-slate-500">{b.sub}</div>
            </button>
          ))}
        </div>
        <p className="text-xs text-slate-400 mt-2">Each business unit can have its own standards. These sheets are invented for the demo.</p>
      </section>

      <section onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={drop}
        className={`rounded-xl border-2 border-dashed p-10 text-center cursor-pointer bg-white ${drag ? "border-slate-900" : "border-slate-300"}`}
        onClick={() => input.current?.click()}>
        <input ref={input} type="file" accept=".pdf,.docx,.txt,.eml" className="hidden"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) onAnalyze({ file: f, live }); }} />
        <div className="text-lg font-medium">Drop a quote or contract here</div>
        <div className="text-sm text-slate-500 mt-1">PDF, Word or text. Or click to choose a file.</div>
      </section>

      <section>
        <h3 className="text-sm font-medium text-slate-700 mb-2">Or paste an email or quote text</h3>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={5} placeholder="Paste the text here..."
          className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-slate-400" />
        <button disabled={busy || !text.trim()} onClick={() => onAnalyze({ text, live })}
          className="mt-2 rounded-lg bg-slate-900 text-white px-4 py-2 text-sm font-medium disabled:opacity-40">Check pasted text</button>
      </section>

      <section>
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-medium text-slate-700">Try a sample</h3>
          <label className="text-xs text-slate-500 flex items-center gap-2">
            <input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} />
            Run live extraction (slower) instead of the saved result
          </label>
        </div>
        <div className="grid sm:grid-cols-2 gap-3">
          {samples.map((s) => (
            <button key={s.id} disabled={busy} onClick={() => onAnalyze({ sample_id: s.id, live })}
              className="text-left rounded-lg border border-slate-200 bg-white p-4 hover:border-slate-900 disabled:opacity-50">
              <div className="font-medium">{s.label}</div>
              <div className="text-xs text-slate-500 mt-1">{s.description}</div>
            </button>
          ))}
        </div>
      </section>

      {error && <div className="rounded-lg bg-red-50 text-red-800 ring-1 ring-red-200 p-3 text-sm">{error}</div>}
    </div>
  );
}
