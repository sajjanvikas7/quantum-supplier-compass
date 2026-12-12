import type { BenchmarkPoint } from "@/components/BenchmarkChart";
import {
  DEFAULT_ASSUMPTIONS,
  applyAttestation,
  askNextItems,
  connections,
  priorityScore,
  riskBand,
  isUnsure,
  runSensitivity,
  scoreSuppliers,
  suppliers,
  topPriorities,
  upgradeImpact,
  type ActionKey,
  type AskNextItem,
  type Assumptions,
  type AttestationStatus,
  type Connection,
  type EvidenceEffort,
  type MandateScope,
  type ScoredSupplier,
  type SensitivityResult,
  type Supplier,
  type UpgradeImpactItem,
} from "@/lib/risk";

/**
 * Frozen JSON contract shapes (PDF Section 8.1) plus the single fetch wrapper
 * to switch between Person C's live FastAPI backend (50 partners, Python engine)
 * and the bundled offline synthetic fallback (15 partners).
 */

export type FlowType =
  | "signed_bill_of_lading"
  | "certificate_of_origin"
  | "quality_record"
  | "device_identity"
  | "partner_api";

export type EvidenceType = "tls_scan" | "attestation" | "questionnaire" | "contract";

export interface EvidenceItem {
  id: string;
  partner_id: string;
  type: EvidenceType;
  source: string;
  reliability: number;
  observed_at: string;
  observed_value: Record<string, unknown>;
  notes?: string;
}

export interface NetworkSnapshot {
  source: "local_synthetic" | "live_api";
  suppliers: ScoredSupplier[];
  connections: Connection[];
  topPriorities: ScoredSupplier[];
  askNext: AskNextItem[];
  sensitivity: SensitivityResult;
  benchmarkCurve?: BenchmarkPoint[];
}

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || "";
export const IS_LIVE_API_ENABLED = API_BASE_URL.length > 0;

/**
 * Computes a complete UI snapshot locally from the bundled synthetic data.
 * Used as the offline fallback when the FastAPI backend is not running.
 */
export function buildLocalSnapshot(
  years: number,
  assumptions: Assumptions = DEFAULT_ASSUMPTIONS,
  attestations: Record<string, { status: AttestationStatus; note: string }> = {},
): NetworkSnapshot {
  const active: Supplier[] = suppliers.map((s) => {
    const att = attestations[s.id];
    return att ? applyAttestation(s, att.status, att.note) : s;
  });

  const scored = scoreSuppliers(active, years, assumptions);
  return {
    source: "local_synthetic",
    suppliers: scored,
    connections,
    topPriorities: topPriorities(scored),
    askNext: askNextItems(scored, connections),
    sensitivity: runSensitivity(active, years, assumptions),
  };
}

export function getDownstreamForSupplier(
  supplierId: string,
  scored: ScoredSupplier[],
  links: Connection[] = connections,
): UpgradeImpactItem[] {
  return upgradeImpact(supplierId, scored, links);
}

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  if (!IS_LIVE_API_ENABLED) {
    throw new Error("Live API is disabled (VITE_API_BASE_URL is not set).");
  }

  const base = API_BASE_URL.replace(/\/+$/, "");
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${base}${cleanPath}`, {
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    ...init,
  });

  if (!response.ok) {
    const detail = await response.text().catch(() => response.statusText);
    throw new Error(`API ${cleanPath} failed (${response.status}): ${detail}`);
  }

  return (await response.json()) as T;
}

export async function fetchBackendHealth(): Promise<{ status: string } | null> {
  if (!IS_LIVE_API_ENABLED) return null;
  try {
    return await apiRequest<{ status: string }>("/health");
  } catch {
    return null;
  }
}

export function toBackendPartnerId(partnerId: string): string {
  const match = /^S(\d{2})$/i.exec(partnerId.trim());
  if (match) {
    return `P-0${match[1]}`;
  }
  return partnerId;
}

function mapActionKey(raw: string): ActionKey {
  if (raw === "require_hybrid_pqc" || raw === "require_hybrid") return "require_hybrid";
  if (raw === "contract_clause_and_migration_plan" || raw === "contract_clause") {
    return "contract_clause";
  }
  if (raw === "monitor") return "monitor";
  return "request_attestation";
}

function mapEvidenceLabel(raw: string): string {
  const [evType, target] = raw.split(":");
  const targetWord = target === "kem" ? "key exchange" : target === "sig" ? "signing" : target;
  if (evType === "tls_scan") return targetWord ? `Public TLS scan (${targetWord})` : "Public TLS scan";
  if (evType === "attestation") {
    return targetWord ? `Signed attestation (${targetWord})` : "Signed attestation";
  }
  if (evType === "questionnaire") {
    return targetWord ? `Security questionnaire (${targetWord})` : "Security questionnaire";
  }
  return raw;
}

function mapEffort(effort: number): EvidenceEffort {
  if (effort <= 0.6) return "Low";
  if (effort <= 1.2) return "Medium";
  return "High";
}

interface BackendPartner {
  id: string;
  name: string;
  tier: 1 | 2 | 3;
}

interface BackendEdge {
  source_id: string;
  target_id: string;
}

interface BackendAssessment {
  partner_id: string;
  confidence: number;
  risk: Record<string, number>;
  missing_evidence: string[];
  explanation: string[];
  recommended_action: string;
}

interface BackendNetworkResponse {
  partners: BackendPartner[];
  edges: BackendEdge[];
  assessments: Record<string, BackendAssessment>;
  ranking: string[];
}

interface BackendAskNextResponse {
  requests: Array<{
    partner_id: string;
    target: string;
    evidence_type: string;
    uncertainty_reduction: number;
    effort: number;
    score: number;
    why: string;
  }>;
}

interface BackendSensitivityResponse {
  stability: Record<string, number>;
  top_k_overlap: number;
  baseline_top_k: string[];
}

interface BackendBenchmarkResponse {
  coverage_analysis?: {
    curve?: Array<{
      coverage: number;
      methods: Record<
        string,
        {
          top_k_recall?: { mean?: number };
        }
      >;
    }>;
  };
}

/**
 * Fetches the full live state from Person C's FastAPI backend (Python engine +
 * Person B's benchmark outputs).
 */
export async function fetchLiveSnapshot(
  years: number,
  assumptions: Assumptions,
  mandateScope: MandateScope,
  mandateYear: number,
): Promise<NetworkSnapshot> {
  const quantumDist = years <= 10 ? "pessimistic" : years <= 20 ? "central" : "optimistic";
  const mandate =
    mandateScope === "none"
      ? null
      : {
          tier: mandateScope === "tier1" ? 1 : mandateScope === "tier1_2" ? 2 : 3,
          year: mandateYear,
          hybrid_required: true,
        };

  const [network, scenarioRes, askNextRes, sensitivityRes, benchmarkRes] = await Promise.all([
    apiRequest<BackendNetworkResponse>("/network"),
    apiRequest<{ assessments?: Record<string, BackendAssessment>; ranking?: string[] }>("/scenario", {
      method: "POST",
      body: JSON.stringify({
        quantum_years_distribution: quantumDist,
        mandate,
        tau: assumptions.tau,
        top_k: 5,
      }),
    }),
    apiRequest<BackendAskNextResponse>("/ask-next?k=5"),
    apiRequest<BackendSensitivityResponse>("/sensitivity?n=15"),
    apiRequest<BackendBenchmarkResponse>("/benchmark").catch(() => null),
  ]);

  const assessments = scenarioRes.assessments ?? network.assessments;
  const ranking = scenarioRes.ranking ?? network.ranking;

  const scored: ScoredSupplier[] = network.partners.map((p) => {
    const a = assessments[p.id];
    const riskVal = a?.risk?.central ?? 0.5;
    const conf = a?.confidence ?? 0.2;
    return {
      id: p.id,
      name: p.name,
      tier: p.tier,
      risk: riskVal,
      confidence: conf,
      reason: a?.explanation?.join(" ") || "Assessed from available partner evidence.",
      missing_evidence: (a?.missing_evidence ?? []).map(mapEvidenceLabel),
      recommended_action: mapActionKey(a?.recommended_action ?? "request_attestation"),
      adjusted: riskVal,
      band: riskBand(riskVal),
      unsure: isUnsure(conf),
      priority: priorityScore(riskVal, conf, assumptions.confidenceWeight),
    };
  });

  const byId = new Map(scored.map((s) => [s.id, s]));
  const topList = ranking
    .slice(0, 5)
    .map((id) => byId.get(id))
    .filter((s): s is ScoredSupplier => Boolean(s));

  const askNext: AskNextItem[] = askNextRes.requests.map((r) => {
    const partner = byId.get(r.partner_id);
    return {
      supplierId: r.partner_id,
      supplierName: partner?.name ?? r.partner_id,
      evidence: `${r.evidence_type} (${r.target === "kem" ? "key exchange" : "signing"})`,
      effort: mapEffort(r.effort),
      expectedReduction: r.uncertainty_reduction,
      valueScore: r.score,
      band: partner?.band ?? "mid",
    };
  });

  const sensItems = (sensitivityRes.baseline_top_k ?? topList.map((s) => s.id))
    .map((id) => byId.get(id))
    .filter((s): s is ScoredSupplier => Boolean(s))
    .map((supplier) => {
      const stayRate = sensitivityRes.stability[supplier.id] ?? 0;
      return {
        supplier,
        stayRate,
        status: (stayRate >= 0.75 ? "Stable" : "Fragile") as "Stable" | "Fragile",
      };
    });

  const stableCount = sensItems.filter((i) => i.status === "Stable").length;
  const sensitivity: SensitivityResult = {
    stableCount,
    totalCount: sensItems.length,
    stableShare: sensItems.length > 0 ? stableCount / sensItems.length : 0,
    items: sensItems,
  };

  const benchmarkCurve: BenchmarkPoint[] | undefined = benchmarkRes?.coverage_analysis?.curve?.map(
    (pt) => ({
      coverage: Math.round(pt.coverage * 100),
      ours: pt.methods.our_method?.top_k_recall?.mean ?? 0,
      oursNoPrior: pt.methods.our_method_no_priors?.top_k_recall?.mean ?? 0,
      criticalityOnly: pt.methods.criticality_only?.top_k_recall?.mean ?? 0,
      scanFlag: pt.methods.naive_rsa_scan?.top_k_recall?.mean ?? 0,
    }),
  );

  return {
    source: "live_api",
    suppliers: scored,
    connections: network.edges.map((e) => ({ source_id: e.source_id, target_id: e.target_id })),
    topPriorities: topList.length > 0 ? topList : topPriorities(scored),
    askNext,
    sensitivity,
    benchmarkCurve,
  };
}

export async function submitAttestationToApi(
  partnerId: string,
  status: AttestationStatus,
  note: string,
): Promise<unknown | null> {
  if (!IS_LIVE_API_ENABLED) return null;
  const backendPartnerId = toBackendPartnerId(partnerId);
  const item: EvidenceItem = {
    id: `ev-${backendPartnerId}-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
    partner_id: backendPartnerId,
    type: "attestation",
    source: "partner_portal",
    reliability: 0.85,
    observed_at: new Date().toISOString(),
    observed_value: { status },
    notes: note || undefined,
  };
  return apiRequest("/evidence", {
    method: "POST",
    body: JSON.stringify(item),
  });
}
