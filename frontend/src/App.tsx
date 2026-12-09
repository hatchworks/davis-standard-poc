import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import DocumentView from "./DocumentView";
import Intake from "./Intake";
import Passcode from "./Passcode";
import Portfolio from "./Portfolio";
import ProductionPath from "./ProductionPath";
import Redlines from "./Redlines";
import Review from "./Review";
import TermsTab from "./TermsTab";
import type { Analysis, Deviation, DocState, PItem, Redline, Sheet } from "./types";

type Tab = "intake" | "review" | "document" | "redlines" | "portfolio" | "terms" | "production";
const TABS: { id: Tab; label: string }[] = [
  { id: "intake", label: "Intake" },
  { id: "review", label: "Review" },
  { id: "document", label: "Document" },
  { id: "redlines", label: "Redlines" },
  { id: "portfolio", label: "Portfolio" },
  { id: "terms", label: "Standard terms" },
  { id: "production", label: "How it runs for you" },
];
const STEPS = ["Reading the document...", "Extracting commercial terms...", "Comparing with the standard terms sheet...", "Scoring the risk..."];

export default function App() {
  const [authed, setAuthed] = useState<boolean | null>(null);
  const [tab, setTab] = useState<Tab>("intake");
  const [bu, setBuState] = useState("DSBU");
  const [sheet, setSheet] = useState<Sheet | null>(null);
  const [baseSheet, setBaseSheet] = useState<Sheet | null>(null);
  const [doc, setDoc] = useState<DocState | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [baseScore, setBaseScore] = useState<number | null>(null);
  const [redlines, setRedlines] = useState<Redline[]>([]);
  const [redlinesLoading, setRedlinesLoading] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const redlineSig = useRef("");

  const guard = useCallback((e: unknown) => {
    if ((e as Error).message === "401") setAuthed(false);
    else setError((e as Error).message);
  }, []);

  useEffect(() => { api.session().then(setAuthed); }, []);
  useEffect(() => { if (authed) api.sheet(bu).then((s) => { setSheet(s); setBaseSheet(s); }).catch(guard); }, [authed]); // eslint-disable-line

  useEffect(() => {
    if (!busy) return;
    setStep(0);
    const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1800);
    return () => clearInterval(t);
  }, [busy]);

  // Live re-score when the terms sheet is edited.
  useEffect(() => {
    if (!doc || !sheet) return;
    const t = setTimeout(() => {
      api.rescore(doc.extraction.terms, sheet, doc.analysis.list_price_usd).then(setAnalysis).catch(guard);
    }, 120);
    return () => clearTimeout(t);
  }, [sheet, doc, guard]);

  const analyze = async (req: { file?: File; text?: string; sample_id?: string; live: boolean }) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.analyze({ ...req, bu });
      const s = await api.sheet(bu);
      setSheet(s); setBaseSheet(s);
      setDoc(res); setAnalysis(res.analysis); setBaseScore(res.analysis.score);
      setRedlines([]); redlineSig.current = ""; setSelected(null);
      setTab("review");
    } catch (e) { guard(e); } finally { setBusy(false); }
  };

  const changeBu = async (b: string) => {
    setBuState(b);
    try {
      const s = await api.sheet(b);
      setSheet(s); setBaseSheet(s);
      if (doc) {
        const a = await api.rescore(doc.extraction.terms, s, doc.analysis.list_price_usd);
        setAnalysis(a); setBaseScore(a.score);
      }
    } catch (e) { guard(e); }
  };

  // Draft redlines when the Redlines tab is opened (or the deviations changed).
  useEffect(() => {
    if (tab !== "redlines" || !analysis || !sheet) return;
    const sig = JSON.stringify([analysis.deviations.map((d) => [d.id, d.quoted, d.standard]), sheet.standards]);
    if (sig === redlineSig.current) return;
    redlineSig.current = sig;
    setRedlinesLoading(true);
    api.redlines(analysis.deviations, sheet)
      .then((fresh) => setRedlines((old) => fresh.map((r) => old.find((o) => o.id === r.id && o.replacement === r.replacement) ?? r)))
      .catch(guard)
      .finally(() => setRedlinesLoading(false));
  }, [tab, analysis, sheet, guard]);

  const openItem = async (it: PItem) => {
    if (!sheet) return;
    try {
      const a = await api.rescore(it.extraction.terms, sheet, (it.extraction.meta?.list_price_usd as number) ?? null);
      setDoc({ filename: it.filename, source: it.source, clauses: it.clauses, extraction: it.extraction,
        other_concerns: it.extraction.other_concerns ?? [], customer: it.customer, supplier: it.supplier, analysis: a });
      setAnalysis(a); setBaseScore(a.score); setRedlines([]); redlineSig.current = ""; setSelected(null); setTab("review");
    } catch (e) { guard(e); }
  };

  const goToCard = (id: string) => {
    setSelected(id); setTab("review");
    setTimeout(() => document.getElementById(`card-${id}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 60);
  };
  const viewInDoc = (d: Deviation) => { setSelected(d.id); setTab("document"); };

  if (authed === null) return null;
  if (!authed) return <Passcode onDone={() => setAuthed(true)} />;

  const hasDoc = !!doc && !!analysis;
  return (
    <div className="min-h-screen">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 h-14 flex items-center gap-6">
          <div className="font-semibold">Quote terms checker</div>
          <nav className="flex gap-1">
            {TABS.map((t) => {
              const disabled = t.id !== "intake" && t.id !== "terms" && t.id !== "portfolio" && t.id !== "production" && !hasDoc;
              return (
                <button key={t.id} disabled={disabled} onClick={() => setTab(t.id)}
                  className={`px-3 py-1.5 rounded-md text-sm ${tab === t.id ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100"} disabled:opacity-35 disabled:hover:bg-transparent`}>
                  {t.label}
                </button>
              );
            })}
          </nav>
          <div className="ml-auto text-xs text-slate-400 text-right leading-tight">
            Demo with invented data<br />Prepared by HatchWorks
          </div>
        </div>
      </header>

      {tab === "intake" && <Intake bu={bu} setBu={changeBu} onAnalyze={analyze} busy={busy} error={error} />}
      {tab === "review" && hasDoc && (
        <Review analysis={analysis} bu={bu} setBu={changeBu} source={doc.source} filename={doc.filename} concerns={doc.other_concerns}
          selected={selected} onSelect={setSelected} onViewInDoc={viewInDoc} />
      )}
      {tab === "document" && hasDoc && (
        <DocumentView clauses={doc.clauses} deviations={analysis.deviations} concerns={doc.other_concerns} selected={selected}
          onSelect={setSelected} onGoToCard={goToCard} />
      )}
      {tab === "redlines" && hasDoc && (
        <Redlines redlines={redlines} loading={redlinesLoading} setRedlines={setRedlines} analysis={analysis} customer={doc.customer} filename={doc.filename} />
      )}
      <div hidden={tab !== "portfolio"}><Portfolio bu={bu} setBu={changeBu} onOpen={openItem} guard={guard} /></div>
      {tab === "production" && <ProductionPath />}
      {tab === "terms" && sheet && baseSheet && (
        <TermsTab sheet={sheet} baseSheet={baseSheet} setSheet={setSheet} analysis={analysis} prevScore={baseScore} />
      )}

      {error && tab !== "intake" && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 bg-red-600 text-white rounded-lg px-4 py-2 text-sm shadow" onClick={() => setError(null)}>{error}</div>
      )}

      {busy && (
        <div className="fixed inset-0 bg-white/80 flex items-center justify-center z-20">
          <div className="bg-white rounded-xl shadow-lg ring-1 ring-slate-200 p-8 w-96">
            <div className="h-1.5 rounded bg-slate-100 overflow-hidden"><div className="h-full bg-slate-900 transition-all duration-700" style={{ width: `${((step + 1) / STEPS.length) * 100}%` }} /></div>
            <div className="mt-4 font-medium">{STEPS[step]}</div>
          </div>
        </div>
      )}
    </div>
  );
}
