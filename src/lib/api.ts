import {
  DEFAULT_ASSUMPTIONS,
  applyAttestation,
  askNextItems,
  connections,
  runSensitivity,
  scoreSuppliers,
  suppliers,
  topPriorities,
  upgradeImpact,
  type AskNextItem,
  type Assumptions,
  type AttestationStatus,
  type Connection,
  type ScoredSupplier,
  type SensitivityResult,
  type Supplier,
  type UpgradeImpactItem,
} from "@/lib/risk";

/**
 * Frozen JSON contract shapes (PDF Section 8.1) plus the single fetch wrapper
 * to switch between bundled synthetic data (default) and teammate C's FastAPI backend.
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

export interface ScenarioConfig {
  years: number;
  assumptions: Assumptions;
}

export interface NetworkSnapshot {
  source: "local_synthetic" | "live_api";
  suppliers: ScoredSupplier[];
  connections: Connection[];
  topPriorities: ScoredSupplier[];
  askNext: AskNextItem[];
  sensitivity: SensitivityResult;
}

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || "";
export const IS_LIVE_API_ENABLED = API_BASE_URL.length > 0;

/**
 * Computes a complete UI snapshot locally from the bundled synthetic data.
 * Used by default so the demo works 100% offline with zero external fetches.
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
): UpgradeImpactItem[] {
  return upgradeImpact(supplierId, scored, connections);
}

/**
 * Single fetch wrapper for teammate C's FastAPI endpoints (/network, /scenario,
 * /ask-next, /evidence, /benchmark, /sensitivity, /assess).
 * Only performs network calls when VITE_API_BASE_URL is configured.
 */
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
