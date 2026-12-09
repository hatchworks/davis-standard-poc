import { useEffect } from "react";
import type { Clause, Concern, Deviation } from "./types";
import { Chip, SEV_STYLE } from "./ui";

interface Props {
  clauses: Clause[];
  deviations: Deviation[];
  concerns: Concern[];
  selected: string | null;
  onSelect: (id: string) => void;
  onGoToCard: (id: string) => void;
}

const HL: Record<string, string> = {
  critical: "bg-red-100 ring-red-300",
  major: "bg-amber-100 ring-amber-300",
  minor: "bg-slate-100 ring-slate-300",
};

export default function DocumentView({ clauses, deviations, concerns, selected, onSelect, onGoToCard }: Props) {
  const byRef = new Map<string, Deviation[]>();
  deviations.forEach((d) => { if (d.clause_ref) byRef.set(d.clause_ref, [...(byRef.get(d.clause_ref) ?? []), d]); });
  const concernRefs = new Set(concerns.map((c) => c.clause_ref).filter(Boolean) as string[]);

  useEffect(() => {
    const d = deviations.find((x) => x.id === selected);
    if (d?.clause_ref) document.getElementById(`clause-${d.clause_ref}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [selected, deviations]);

  let lastPage = 0;
  return (
    <div className="max-w-5xl mx-auto py-6 px-4 grid md:grid-cols-[1fr_18rem] gap-6">
      <div className="bg-white rounded-xl ring-1 ring-slate-200 p-6 space-y-3">
        {clauses.map((c) => {
          const devs = byRef.get(c.ref) ?? [];
          const worst = devs.reduce<Deviation | null>((w, d) => (!w || d.points > w.points ? d : w), null);
          const isSel = devs.some((d) => d.id === selected);
          const pageBreak = c.page !== lastPage;
          lastPage = c.page;
          return (
            <div key={c.ref}>
              {pageBreak && <div className="text-xs uppercase tracking-wide text-slate-400 border-b border-slate-200 pb-1 mb-2">Page {c.page}</div>}
              <div id={`clause-${c.ref}`}
                onClick={() => devs[0] && onSelect(devs[0].id)}
                className={`rounded-md px-3 py-2 text-sm ring-1 ring-transparent ${worst ? `${HL[worst.severity]} cursor-pointer` : concernRefs.has(c.ref) ? "bg-violet-100 ring-violet-300" : ""} ${isSel ? "ring-2 !ring-slate-900" : ""}`}>
                <span className="font-mono text-xs text-slate-500 mr-2">{c.ref}</span>{c.text}
                {devs.length > 0 && (
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {devs.map((d) => (
                      <button key={d.id} onClick={(e) => { e.stopPropagation(); onGoToCard(d.id); }}>
                        <Chip className={SEV_STYLE[d.severity]}>{d.term} - see card</Chip>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
      <aside className="space-y-2 md:sticky md:top-20 self-start">
        <div className="text-sm font-medium text-slate-700">Flagged clauses</div>
        {deviations.length === 0 && <div className="text-sm text-slate-500">Nothing flagged.</div>}
        {deviations.map((d) => (
          <button key={d.id} onClick={() => onSelect(d.id)}
            className={`w-full text-left rounded-lg bg-white ring-1 p-3 text-sm ${selected === d.id ? "ring-2 ring-slate-900" : "ring-slate-200"}`}>
            <div className="font-medium">{d.term}</div>
            <div className="text-xs text-slate-500">{d.clause_ref ? `Clause ${d.clause_ref}` : "Missing from document"} · {d.severity}</div>
          </button>
        ))}
      </aside>
    </div>
  );
}
