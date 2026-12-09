import { useState } from "react";
import { api } from "./api";

export default function Passcode({ onDone }: { onDone: () => void }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState(false);
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const ok = await api.auth(code);
    setBusy(false);
    if (ok) onDone(); else setErr(true);
  };
  return (
    <div className="min-h-screen flex items-center justify-center">
      <form onSubmit={submit} className="bg-white rounded-xl shadow-sm ring-1 ring-slate-200 p-8 w-96">
        <h1 className="text-xl font-semibold">Quote terms checker</h1>
        <p className="text-sm text-slate-500 mt-1">Enter the demo passcode to continue.</p>
        <input autoFocus type="password" value={code} onChange={(e) => { setCode(e.target.value); setErr(false); }}
          className="mt-5 w-full rounded-lg border border-slate-300 px-3 py-2 focus:outline-none focus:ring-2 focus:ring-slate-400" placeholder="Passcode" />
        {err && <p className="text-sm text-red-600 mt-2">That passcode did not work.</p>}
        <button disabled={busy || !code} className="mt-4 w-full rounded-lg bg-slate-900 text-white py-2 font-medium disabled:opacity-40">Continue</button>
        <p className="text-xs text-slate-400 mt-6">Prepared by HatchWorks. All data in this demo is invented.</p>
      </form>
    </div>
  );
}
