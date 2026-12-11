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

export interface Assumptions {
  confidenceWeight: number;
  timelineSlope: number;
  tau: number;
  perturbationPct: number;
}

export const DEFAULT_ASSUMPTIONS: Assumptions = {
  confidenceWeight: 0.4,
  timelineSlope: 0.015,
  tau: 2.0,
  perturbationPct: 30,
};

export function adjustedRisk(
  risk: number,
  years: number,
  assumptions: Pick<Assumptions, "timelineSlope" | "tau"> = DEFAULT_ASSUMPTIONS,
): number {
  return clamp(
    risk + (YEARS_DEFAULT - years) * assumptions.timelineSlope * ((assumptions.tau / 2.0) * 0.4 + risk),
    0,
    1,
  );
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

export function priorityScore(
  adjusted: number,
  confidence: number,
  confidenceWeight = DEFAULT_ASSUMPTIONS.confidenceWeight,
): number {
  return adjusted * (1 - confidenceWeight + confidenceWeight * confidence);
}

export interface ScoredSupplier extends Supplier {
  adjusted: number;
  band: RiskBand;
  unsure: boolean;
  priority: number;
}

export function scoreSuppliers(
  list: Supplier[],
  years: number,
  assumptions: Assumptions = DEFAULT_ASSUMPTIONS,
): ScoredSupplier[] {
  return list.map((s) => {
    const adjusted = adjustedRisk(s.risk, years, assumptions);
    return {
      ...s,
      adjusted,
      band: riskBand(adjusted),
      unsure: isUnsure(s.confidence),
      priority: priorityScore(adjusted, s.confidence, assumptions.confidenceWeight),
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

export type AttestationStatus = "hybrid_in_progress" | "pqc_ready" | "still_classical";

/**
 * Applies a live partner attestation to a supplier, raising confidence and
 * adjusting risk, missing evidence, and recommended action.
 */
export function applyAttestation(
  supplier: Supplier,
  status: AttestationStatus,
  note?: string,
): Supplier {
  const trimmedNote = note?.trim();
  const remainingEvidence = supplier.missing_evidence.slice(1);

  if (status === "pqc_ready") {
    return {
      ...supplier,
      confidence: clamp(supplier.confidence + 0.42, 0.78, 0.94),
      risk: clamp(supplier.risk - 0.35, 0.08, 0.95),
      missing_evidence: [],
      recommended_action: "monitor",
      reason: trimmedNote
        ? `${supplier.reason} Live attestation: ${trimmedNote}.`
        : `${supplier.reason} Live attestation: confirmed post-quantum ready.`,
    };
  }

  if (status === "hybrid_in_progress") {
    return {
      ...supplier,
      confidence: clamp(supplier.confidence + 0.35, 0.72, 0.9),
      risk: clamp(supplier.risk - 0.14, 0.12, 0.95),
      missing_evidence: remainingEvidence,
      recommended_action: "contract_clause",
      reason: trimmedNote
        ? `${supplier.reason} Live attestation: ${trimmedNote}.`
        : `${supplier.reason} Live attestation: hybrid PQC rollout underway.`,
    };
  }

  return {
    ...supplier,
    confidence: clamp(supplier.confidence + 0.38, 0.75, 0.92),
    risk: clamp(supplier.risk + 0.08, 0.15, 0.96),
    missing_evidence: remainingEvidence,
    recommended_action: "require_hybrid",
    reason: trimmedNote
      ? `${supplier.reason} Live attestation: ${trimmedNote}.`
      : `${supplier.reason} Live attestation: confirmed still on classical cryptography.`,
  };
}

export type EvidenceEffort = "Low" | "Medium" | "High";

export interface AskNextItem {
  supplierId: string;
  supplierName: string;
  evidence: string;
  effort: EvidenceEffort;
  expectedReduction: number;
  valueScore: number;
  band: RiskBand;
}

const EFFORT_BY_EVIDENCE: Record<string, { effort: EvidenceEffort; cost: number }> = {
  "Security questionnaire": { effort: "Low", cost: 1 },
  "Public endpoint scan": { effort: "Low", cost: 1 },
  "Supplier PQC statement": { effort: "Low", cost: 1 },
  "Annual security statement": { effort: "Low", cost: 1 },
  "Named security contact": { effort: "Low", cost: 1 },
  "Device certificate details": { effort: "Medium", cost: 2 },
  "Firmware update policy": { effort: "Medium", cost: 2 },
  "File transfer configuration": { effort: "Medium", cost: 2 },
  "Firmware signing details": { effort: "Medium", cost: 2 },
  "Signed migration plan": { effort: "Medium", cost: 2 },
  "Product end-of-life schedule": { effort: "Medium", cost: 2 },
  "PQC migration roadmap": { effort: "High", cost: 3 },
  "Data-at-rest key management plan": { effort: "High", cost: 3 },
  "Internal cryptography inventory": { effort: "High", cost: 3 },
  "Cryptography inventory": { effort: "High", cost: 3 },
  "Signing certificate inventory": { effort: "High", cost: 3 },
  "Software bill of materials": { effort: "High", cost: 3 },
  "Library upgrade timeline": { effort: "High", cost: 3 },
  "Certificate authority migration roadmap": { effort: "High", cost: 3 },
};

export function evidenceEffort(evidence: string): { effort: EvidenceEffort; cost: number } {
  return EFFORT_BY_EVIDENCE[evidence] ?? { effort: "Medium", cost: 2 };
}

/**
 * Ranks which missing evidence to request first by expected uncertainty reduction
 * divided by effort, picking the highest-value request per supplier.
 */
export function askNextItems(
  scored: ScoredSupplier[],
  links: Connection[],
  count = 5,
): AskNextItem[] {
  const candidates: AskNextItem[] = [];

  for (const s of scored) {
    if (s.missing_evidence.length === 0) continue;

    const dependentsCount = affectedBy(s.id, links).length;
    const uncertainty = 1 - s.confidence;
    let best: AskNextItem | undefined;

    for (const evidence of s.missing_evidence) {
      const { effort, cost } = evidenceEffort(evidence);
      const expectedReduction = clamp(
        uncertainty * (0.35 + 0.45 * s.adjusted) * (1 + 0.1 * dependentsCount) / (1 + 0.15 * (cost - 1)),
        0.04,
        0.55,
      );
      const valueScore = expectedReduction / cost;

      if (!best || valueScore > best.valueScore) {
        best = {
          supplierId: s.id,
          supplierName: s.name,
          evidence,
          effort,
          expectedReduction,
          valueScore,
          band: s.band,
        };
      }
    }

    if (best) candidates.push(best);
  }

  return candidates.sort((a, b) => b.valueScore - a.valueScore).slice(0, count);
}

export type CompatibilityStatus = "compatible" | "needs_change" | "unknown";

export interface UpgradeImpactItem {
  supplierId: string;
  supplierName: string;
  direction: "Relies on this" | "Provides to this";
  status: CompatibilityStatus;
  note: string;
}

const STATUS_ORDER: Record<CompatibilityStatus, number> = {
  needs_change: 0,
  unknown: 1,
  compatible: 2,
};

/**
 * Assumption-based compatibility check: if the selected supplier moves to
 * post-quantum or hybrid cryptography, which connected counterparties are
 * compatible, need changes, or are unknown due to missing evidence.
 */
export function upgradeImpact(
  supplierId: string,
  scored: ScoredSupplier[],
  links: Connection[],
): UpgradeImpactItem[] {
  const byId = new Map(scored.map((s) => [s.id, s]));
  const seen = new Set<string>();
  const items: UpgradeImpactItem[] = [];

  const addCounterparty = (id: string, direction: "Relies on this" | "Provides to this") => {
    if (seen.has(id)) return;
    const partner = byId.get(id);
    if (!partner) return;
    seen.add(id);

    let status: CompatibilityStatus;
    let note: string;

    if (partner.unsure) {
      status = "unknown";
      note = "Too little evidence to tell if their systems can accept post-quantum updates.";
    } else if (partner.band === "low") {
      status = "compatible";
      note = "Likely ready to handle hybrid or post-quantum traffic without breaking.";
    } else {
      status = "needs_change";
      note = "Uses older cryptography; may break unless both sides run hybrid mode first.";
    }

    items.push({
      supplierId: partner.id,
      supplierName: partner.name,
      direction,
      status,
      note,
    });
  };

  for (const id of affectedBy(supplierId, links)) addCounterparty(id, "Relies on this");
  for (const id of reliesOn(supplierId, links)) addCounterparty(id, "Provides to this");

  return items.sort((a, b) => STATUS_ORDER[a.status] - STATUS_ORDER[b.status]);
}

export interface SensitivityItem {
  supplier: ScoredSupplier;
  stayRate: number;
  status: "Stable" | "Fragile";
}

export interface SensitivityResult {
  stableCount: number;
  totalCount: number;
  stableShare: number;
  items: SensitivityItem[];
}

/**
 * Stress-tests the Top-5 ranking by perturbing model assumptions and
 * supplier risk/confidence within ±perturbationPct%.
 */
export function runSensitivity(
  list: Supplier[],
  years: number,
  assumptions: Assumptions = DEFAULT_ASSUMPTIONS,
): SensitivityResult {
  const baseline = topPriorities(scoreSuppliers(list, years, assumptions));
  const delta = assumptions.perturbationPct / 100;
  const factors = [1 - delta, 1 - delta * 0.5, 1 + delta * 0.5, 1 + delta];
  const stayCounts = new Map<string, number>(baseline.map((s) => [s.id, 0]));
  let totalRuns = 0;

  for (const cwFactor of factors) {
    for (const slopeFactor of [1 - delta, 1, 1 + delta]) {
      for (const noiseSign of [-1, 1]) {
        totalRuns += 1;
        const perturbedAssumptions: Assumptions = {
          ...assumptions,
          confidenceWeight: clamp(assumptions.confidenceWeight * cwFactor, 0, 0.85),
          timelineSlope: clamp(assumptions.timelineSlope * slopeFactor, 0.002, 0.05),
        };
        const perturbedList = list.map((s, idx) => {
          // Deterministic per-supplier perturbation scaled by uncertainty (1 - confidence)
          const spread = ((idx % 3) - 1) * 0.5 + noiseSign * 0.5;
          const riskShift = spread * delta * 0.35 * (1.1 - s.confidence * 0.5);
          return {
            ...s,
            risk: clamp(s.risk + riskShift, 0.05, 0.98),
          };
        });
        const runTop = new Set(
          topPriorities(scoreSuppliers(perturbedList, years, perturbedAssumptions)).map((s) => s.id),
        );
        for (const s of baseline) {
          if (runTop.has(s.id)) {
            stayCounts.set(s.id, (stayCounts.get(s.id) ?? 0) + 1);
          }
        }
      }
    }
  }

  const items: SensitivityItem[] = baseline.map((supplier) => {
    const stayRate = (stayCounts.get(supplier.id) ?? 0) / Math.max(1, totalRuns);
    return {
      supplier,
      stayRate,
      status: stayRate >= 0.75 ? "Stable" : "Fragile",
    };
  });

  const stableCount = items.filter((item) => item.status === "Stable").length;
  const totalCount = items.length;
  return {
    stableCount,
    totalCount,
    stableShare: totalCount > 0 ? stableCount / totalCount : 0,
    items,
  };
}

export type MandateScope = "none" | "tier1" | "tier1_2" | "all";

export interface MandateSummary {
  scope: MandateScope;
  targetYear: number;
  newlyProtected: number;
  bridgeNeeded: number;
  baselineAvgRisk: number;
  residualAvgRisk: number;
  mandatedIds: string[];
}

/**
 * Simulates a "What-if" hybrid PQC policy mandate across selected supplier tiers
 * and reports who becomes safe, how many counterparties need a dual-stack bridge,
 * and the residual network risk.
 */
export function simulateMandate(
  scored: ScoredSupplier[],
  links: Connection[],
  scope: MandateScope,
  targetYear = 2030,
): { suppliers: ScoredSupplier[]; summary: MandateSummary } {
  const baselineAvgRisk =
    scored.reduce((sum, s) => sum + s.adjusted, 0) / Math.max(1, scored.length);

  if (scope === "none") {
    return {
      suppliers: scored,
      summary: {
        scope,
        targetYear,
        newlyProtected: 0,
        bridgeNeeded: 0,
        baselineAvgRisk,
        residualAvgRisk: baselineAvgRisk,
        mandatedIds: [],
      },
    };
  }

  const maxTier = scope === "tier1" ? 1 : scope === "tier1_2" ? 2 : 3;
  const reductionFactor = targetYear <= 2028 ? 0.55 : targetYear <= 2030 ? 0.42 : 0.3;
  const mandatedIds: string[] = [];
  const bridgeCounterparties = new Set<string>();
  let newlyProtected = 0;

  const updated = scored.map((s) => {
    if (s.tier > maxTier) return s;
    mandatedIds.push(s.id);

    const nextAdjusted = clamp(s.adjusted * (1 - reductionFactor), 0.05, 1);
    const nextBand = riskBand(nextAdjusted);
    if (s.band !== "low" && nextBand === "low") {
      newlyProtected += 1;
    }

    for (const impact of upgradeImpact(s.id, scored, links)) {
      if (impact.status === "needs_change") {
        bridgeCounterparties.add(impact.supplierId);
      }
    }

    return {
      ...s,
      adjusted: nextAdjusted,
      band: nextBand,
      priority: priorityScore(nextAdjusted, s.confidence),
    };
  });

  const residualAvgRisk =
    updated.reduce((sum, s) => sum + s.adjusted, 0) / Math.max(1, updated.length);

  return {
    suppliers: updated,
    summary: {
      scope,
      targetYear,
      newlyProtected,
      bridgeNeeded: bridgeCounterparties.size,
      baselineAvgRisk,
      residualAvgRisk,
      mandatedIds,
    },
  };
}
