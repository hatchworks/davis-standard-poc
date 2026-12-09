import { useState } from "react";
import { api } from "./api";
import type { Analysis, Redline } from "./types";
import { Chip, SEV_STYLE } from "./ui";

interface Props {
  redlines: Redline[];
  loading: boolean;
  setRedlines: (r: Redline[]) => void;
  analysis: Analysis;
  customer: string | null;
  filename: string | null;
}

export default function Redlines({ redlines, loading, setRedlines, analysis, customer, filename }: Props) {
  const [editing, setEditing] = useState<string | null>(null);
  const [email, setEmail] = useState<{ subject: string; body: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const update = (id: string, patch: Partial<Redline>) => setRedlines(redlines.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  const payload = { result: analysis, redlines, customer, filename };
  const accepted = redlines.filter((r) => r.status === "accepted" || r.status === "edited").length;

  const download = async () => {
    setBusy(true);
    try {
      const blob = await api.exportDocx(payload);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "redlines.docx";
      a.click();
    } finally { setBusy(false); }
  };

  if (loading) return <div className="max-w-4xl mx-auto py-16 text-center text-slate-500">Drafting redlines from the clause library with Claude (about 20 seconds)...</div>;
  if (redlines.length === 0) return <div className="max-w-4xl mx-auto py-16 text-center text-slate-500">No redlines needed. This quote is within standard terms.</div>;

  return (
    <div className="max-w-4xl mx-auto py-6 px-4 space-y-4">
      <div className="flex items-center gap-3">
        <div className="text-slate-600 text-sm">{accepted} of {redlines.length} accepted</div>
        <button onClick={() => setRedlines(redlines.map((r) => ({ ...r, status: "accepted" })))} className="ml-auto text-sm underline">Accept all</button>
        <button disabled={busy || accepted === 0} onClick={download} className="rounded-lg bg-slate-900 text-white px-4 py-2 text-sm font-medium disabled:opacity-40">Export .docx redline</button>
        <button disabled={accepted === 0} onClick={async () => setEmail(await api.exportEmail(payload))} className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium disabled:opacity-40">Summary email to approver</button>
      </div>

      {redlines.map((r) => (
        <div key={r.id} className={`rounded-xl bg-white ring-1 p-5 ${r.status === "rejected" ? "opacity-60 ring-slate-200" : r.status === "pending" ? "ring-slate-200" : "ring-emerald-300"}`}>
          <div className="flex items-center gap-2">
            <div className="font-semibold">{r.term}</div>
            <Chip className={SEV_STYLE[r.severity]}>{r.severity}</Chip>
            <div className="text-xs text-slate-500">{r.clause_ref ? `Clause ${r.clause_ref}` : "New clause"} · {r.drafted_by}</div>
            <div className="ml-auto text-xs uppercase tracking-wide text-slate-400">{r.status}</div>
          </div>
          <div className="mt-3 text-sm leading-relaxed">
            {r.original && <del className="bg-red-50 text-red-700 decoration-red-500 px-1">{r.original}</del>}{" "}
            {editing === r.id ? (
              <textarea autoFocus rows={4} value={r.replacement} onChange={(e) => update(r.id, { replacement: e.target.value })}
                className="mt-2 block w-full rounded-lg border border-slate-300 p-2" />
            ) : (
              <ins className="bg-emerald-50 text-emerald-800 no-underline px-1 border-b-2 border-emerald-400">{r.replacement}</ins>
            )}
          </div>
          <div className="mt-3 text-sm text-slate-600 bg-slate-50 rounded-lg px-3 py-2"><b>Negotiation note:</b> {r.note}</div>
          <div className="mt-3 flex gap-2 text-sm">
            <button onClick={() => { update(r.id, { status: "accepted" }); setEditing(null); }} className="rounded-md bg-emerald-600 text-white px-3 py-1">Accept</button>
            {editing === r.id
              ? <button onClick={() => { update(r.id, { status: "edited" }); setEditing(null); }} className="rounded-md bg-slate-900 text-white px-3 py-1">Save edit</button>
              : <button onClick={() => setEditing(r.id)} className="rounded-md border border-slate-300 px-3 py-1">Edit</button>}
            <button onClick={() => { update(r.id, { status: "rejected" }); setEditing(null); }} className="rounded-md border border-slate-300 px-3 py-1">Reject</button>
          </div>
        </div>
      ))}

      {email && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center p-4" onClick={() => setEmail(null)}>
          <div className="bg-white rounded-xl p-6 max-w-2xl w-full max-h-[85vh] overflow-auto" onClick={(e) => e.stopPropagation()}>
            <div className="text-xs text-slate-400 uppercase">Draft email</div>
            <div className="font-semibold mt-1">{email.subject}</div>
            <pre className="mt-3 whitespace-pre-wrap text-sm font-sans text-slate-700">{email.body}</pre>
            <div className="mt-4 flex gap-2">
              <button className="rounded-md bg-slate-900 text-white px-3 py-1.5 text-sm" onClick={() => navigator.clipboard.writeText(`${email.subject}\n\n${email.body}`)}>Copy</button>
              <button className="rounded-md border border-slate-300 px-3 py-1.5 text-sm" onClick={() => setEmail(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
