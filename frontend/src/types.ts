export type Severity = "minor" | "major" | "critical";
export type Band = "green" | "amber" | "red";

export interface Deviation {
  id: string;
  term: string;
  category: string;
  severity: Severity;
  standard: string;
  quoted: string;
  clause_ref: string | null;
  page: number | null;
  source_text: string | null;
  dollar_impact: number | null;
  impact_kind: string | null;
  function: string;
  points: number;
  fix: Record<string, string>;
}

export interface Analysis {
  business_unit: string;
  list_price_usd: number | null;
  deviations: Deviation[];
  score: number;
  band: Band;
  band_approver: string;
  required_signoffs: string[];
  score_breakdown: { category_points: Record<string, number>; category_capped: Record<string, number>; exposure_usd: number; exposure_bonus: number };
  totals: { margin_at_risk: number; advance_shortfall: number };
}

export interface Clause { ref: string; text: string; page: number; }
export interface Concern { text: string; clause_ref?: string; source_text?: string; }

export interface DocState {
  filename: string | null;
  source: string;
  clauses: Clause[];
  extraction: { terms: Record<string, unknown>; meta: Record<string, unknown> };
  other_concerns: Concern[];
  customer: string | null;
  supplier: string | null;
  analysis: Analysis;
}

export interface Redline {
  id: string;
  deviation_id: string;
  term: string;
  severity: Severity;
  clause_ref: string | null;
  page: number | null;
  original: string;
  replacement: string;
  note: string;
  status: "pending" | "accepted" | "edited" | "rejected";
  drafted_by: string;
}

export interface Sample { id: string; label: string; file: string; format: string; description: string; }
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Sheet = any;

export interface PItem { id: string; label: string; filename: string | null; source: string; clauses: Clause[];
  extraction: { terms: Record<string, unknown>; meta: Record<string, unknown>; other_concerns?: Concern[] };
  customer: string | null; supplier: string | null; }
export interface PRow { id: string; label: string; filename: string | null; customer: string | null; score: number; band: Band;
  approver: string; signoffs: string[]; deviation_count: number; margin_given_away: number; advance_shortfall: number; deviations: Deviation[]; }
export interface PTotals { checked: number; auto_approved: number; need_approval: number; red: number;
  margin_given_away: number; advance_shortfall: number; deviations: number; }
