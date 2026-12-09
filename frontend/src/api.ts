import type { Analysis, DocState, PItem, PRow, PTotals, Redline, Sample, Sheet } from "./types";

async function j<T>(r: Response): Promise<T> {
  if (r.status === 401) throw new Error("401");
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail ?? msg; } catch { /* ignore */ }
    throw new Error(msg);
  }
  return r.json();
}

const post = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  session: () => fetch("/api/session").then((r) => r.ok),
  auth: (passcode: string) => post("/api/auth", { passcode }).then((r) => r.ok),
  samples: () => fetch("/api/samples").then((r) => j<Sample[]>(r)),
  sheet: (bu: string) => fetch(`/api/terms-sheets/${bu}`).then((r) => j<Sheet>(r)),
  analyze: (f: { file?: File; text?: string; sample_id?: string; bu: string; live: boolean }) => {
    const fd = new FormData();
    if (f.file) fd.append("file", f.file);
    if (f.text) fd.append("text", f.text);
    if (f.sample_id) fd.append("sample_id", f.sample_id);
    fd.append("bu", f.bu);
    fd.append("live", String(f.live));
    return fetch("/api/analyze", { method: "POST", body: fd }).then((r) => j<DocState>(r));
  },
  rescore: (terms: unknown, sheet: Sheet, list_price_usd: number | null) =>
    post("/api/rescore", { terms, sheet, list_price_usd }).then((r) => j<Analysis>(r)),
  redlines: (deviations: unknown, sheet: Sheet) =>
    post("/api/redlines", { deviations, sheet }).then((r) => j<Redline[]>(r)),
  exportDocx: async (body: unknown) => {
    const r = await post("/api/export?kind=docx", body);
    if (!r.ok) throw new Error("export failed");
    return r.blob();
  },
  portfolioSample: (bu: string) => { const fd = new FormData(); fd.append("bu", bu);
    return fetch("/api/portfolio/sample", { method: "POST", body: fd }).then((r) => j<{ items: PItem[]; rows: PRow[]; totals: PTotals }>(r)); },
  portfolioUpload: (files: File[], bu: string) => { const fd = new FormData(); files.forEach((f) => fd.append("files", f)); fd.append("bu", bu);
    return fetch("/api/portfolio/upload", { method: "POST", body: fd }).then((r) => j<{ items: PItem[]; rows: PRow[]; totals: PTotals }>(r)); },
  portfolioScore: (items: PItem[], bu: string) =>
    post("/api/portfolio/score", { bu, items: items.map((i) => ({ id: i.id, label: i.label, filename: i.filename, customer: i.customer, terms: i.extraction.terms })) })
      .then((r) => j<{ rows: PRow[]; totals: PTotals }>(r)),
  portfolioExport: async (rows: PRow[], bu: string) => {
    const r = await post("/api/portfolio/export", { rows, bu });
    if (!r.ok) throw new Error("export failed");
    return r.blob();
  },
  exportEmail: (body: unknown) => post("/api/export?kind=email", body).then((r) => j<{ subject: string; body: string }>(r)),
};
