import data from "@/data/suppliers.json";

export type ActionKey = "request_attestation" | "contract_clause" | "require_hybrid" | "monitor";
export type RiskBand = "low" | "mid" | "high";

export interface Supplier {
  id: string;
  name: string;
  tier: 1 | 2 | 3;
  risk: number;
  confidence: number;
  reason: string;
  missing_evidence: string[];
  recommended_action: ActionKey;
}

export interface Connection {
  source_id: string;
  target_id: string;
}

export const suppliers = data.suppliers as Supplier[];
export const connections: Connection[] = data.connections;

export const YEARS_MIN = 5;
export const YEARS_MAX = 30;
export const YEARS_DEFAULT = 15;

export const ACTIONS: Record<ActionKey, { label: string; explanation: string }> = {
  request_attestation: {
    label: "Ask for evidence",
    explanation: "Ask them for a short signed statement on how they protect and sign records.",
  },
  contract_clause: {
    label: "Add a contract clause",
    explanation: "Require a written migration plan with dates in the next contract.",
  },
  require_hybrid: {
    label: "Require hybrid post-quantum",
    explanation:
      "Set a deadline to adopt hybrid post-quantum encryption, which runs old and new methods side by side.",
  },
  monitor: {
    label: "Monitor",
    explanation: "No heavy effort needed. Re-check once a year.",
  },
};

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function clampYears(years: number): number {
  return clamp(Math.round(years), YEARS_MIN, YEARS_MAX);
}

/** Placeholder formula from the brief: sooner arrival raises risk, later arrival lowers it. */
export function adjustedRisk(risk: number, years: number): number {
  return clamp(risk + (YEARS_DEFAULT - years) * 0.015 * (0.4 + risk), 0, 1);
}

export function riskBand(adjusted: number): RiskBand {
  if (adjusted >= 0.65) return "high";
  if (adjusted >= 0.4) return "mid";
  return "low";
}

export function isUnsure(confidence: number): boolean {
  return confidence < 0.5;
}

export function confidenceWord(confidence: number): "High" | "Medium" | "Low" {
  if (confidence >= 0.7) return "High";
  if (confidence >= 0.45) return "Medium";
  return "Low";
}

export function outlookLabel(years: number): "Pessimistic" | "Central guess" | "Optimistic" {
  if (years <= 10) return "Pessimistic";
  if (years <= 20) return "Central guess";
  return "Optimistic";
}

export function priorityScore(adjusted: number, confidence: number): number {
  return adjusted * (0.6 + 0.4 * confidence);
}

export interface ScoredSupplier extends Supplier {
  adjusted: number;
  band: RiskBand;
  unsure: boolean;
  priority: number;
}

export function scoreSuppliers(list: Supplier[], years: number): ScoredSupplier[] {
  return list.map((s) => {
    const adjusted = adjustedRisk(s.risk, years);
    return {
      ...s,
      adjusted,
      band: riskBand(adjusted),
      unsure: isUnsure(s.confidence),
      priority: priorityScore(adjusted, s.confidence),
    };
  });
}

export function topPriorities(scored: ScoredSupplier[], count = 5): ScoredSupplier[] {
  return [...scored].sort((a, b) => b.priority - a.priority).slice(0, count);
}

export function highestRisk(scored: ScoredSupplier[]): ScoredSupplier | undefined {
  return [...scored].sort((a, b) => b.adjusted - a.adjusted)[0];
}

/** Suppliers that rely on the given one (they are affected if it lags). */
export function affectedBy(id: string, links: Connection[]): string[] {
  return links.filter((c) => c.source_id === id).map((c) => c.target_id);
}

/** Suppliers the given one relies on. */
export function reliesOn(id: string, links: Connection[]): string[] {
  return links.filter((c) => c.target_id === id).map((c) => c.source_id);
}

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}
