"""Frozen data contracts and strict separation between observed data and ground truth.

Matches Section 8.1 of the project plan (Partner, Edge, EvidenceItem) and keeps
hidden ground-truth labels (`TrueSupplierState`) completely separate from the
observable dataset (`ObservedDataset`) passed into Person A's assessment engine.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

READINESS_STATES = ("vulnerable", "transitioning", "ready")

FLOW_TYPES = (
    "signed_bill_of_lading",
    "certificate_of_origin",
    "quality_record",
    "device_identity",
    "partner_api",
)

EVIDENCE_TYPES = (
    "tls_scan",
    "attestation",
    "questionnaire",
    "contract",
)

SECTORS = (
    "Pharmaceuticals",
    "Aerospace",
    "Manufacturing",
    "Logistics",
    "Healthcare",
    "Technology",
    "Electronics",
)


@dataclass(frozen=True)
class MismatchConfig:
    """Configuration for the non-circular evidence & mismatch generator."""

    name: str
    public_scan_decoupling: float  # d: prob public TLS scan is independent of signing state
    attestation_overclaim: float   # o: prob non-ready supplier claims PQC-ready in attestation
    questionnaire_noise: float = 0.15
    contract_lag_prob: float = 0.25

    def __post_init__(self) -> None:
        if not 0.0 <= self.public_scan_decoupling <= 1.0:
            raise ValueError("public_scan_decoupling must be in [0, 1]")
        if not 0.0 <= self.attestation_overclaim <= 1.0:
            raise ValueError("attestation_overclaim must be in [0, 1]")


MISMATCH_PRESETS: dict[str, MismatchConfig] = {
    "matched": MismatchConfig(
        name="matched",
        public_scan_decoupling=0.15,
        attestation_overclaim=0.10,
        questionnaire_noise=0.10,
        contract_lag_prob=0.15,
    ),
    "moderate": MismatchConfig(
        name="moderate",
        public_scan_decoupling=0.35,
        attestation_overclaim=0.25,
        questionnaire_noise=0.20,
        contract_lag_prob=0.30,
    ),
    "severe": MismatchConfig(
        name="severe",
        public_scan_decoupling=0.55,
        attestation_overclaim=0.40,
        questionnaire_noise=0.30,
        contract_lag_prob=0.45,
    ),
}


@dataclass(frozen=True)
class PartnerRecord:
    """Observable metadata for a synthetic supplier (no hidden ground-truth fields)."""

    id: str
    name: str
    tier: int
    sector: str
    record_types: list[str]
    record_lifetime_years: float
    criticality: float
    migration_time_years: float
    public_domain: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EdgeRecord:
    """Directed supply-chain dependency edge from `source_id` to `target_id`."""

    id: str
    source_id: str
    target_id: str
    flow_type: str
    volume_weight: float
    data_criticality: float
    record_lifetime_years: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvidenceItem:
    """Observable evidence item matching Section 8.1 frozen JSON contract."""

    id: str
    partner_id: str
    type: str
    source: str
    reliability: float
    observed_at: str
    observed_value: dict[str, Any]
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TrueSupplierState:
    """Hidden ground-truth state for a supplier.

    NEVER pass these objects to the normal scoring engine; they exist solely for
    benchmark evaluation and calibration.
    """

    partner_id: str
    kem_state: int  # 0 = vulnerable, 1 = transitioning, 2 = ready
    sig_state: int  # 0 = vulnerable, 1 = transitioning, 2 = ready
    latent_modernisation: float
    tier: int
    sector: str

    @property
    def kem_label(self) -> str:
        return READINESS_STATES[self.kem_state]

    @property
    def sig_label(self) -> str:
        return READINESS_STATES[self.sig_state]

    def to_dict(self) -> dict[str, Any]:
        return {
            "partner_id": self.partner_id,
            "kem_state": self.kem_state,
            "kem_label": self.kem_label,
            "sig_state": self.sig_state,
            "sig_label": self.sig_label,
            "latent_modernisation": round(self.latent_modernisation, 4),
            "tier": self.tier,
            "sector": self.sector,
        }


@dataclass
class ObservedDataset:
    """Strictly observable inputs exposed to the assessment engine."""

    partners: list[PartnerRecord]
    edges: list[EdgeRecord]
    evidence: list[EvidenceItem]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": dict(self.metadata),
            "partners": [p.to_dict() for p in self.partners],
            "edges": [e.to_dict() for e in self.edges],
            "evidence": [ev.to_dict() for ev in self.evidence],
        }


@dataclass
class WorldBundle:
    """A complete synthetic world separating observable data from hidden ground truth."""

    observed: ObservedDataset
    ground_truth: dict[str, TrueSupplierState]

    def ground_truth_to_dict(self) -> dict[str, Any]:
        return {
            "note": "HIDDEN GROUND TRUTH — benchmark evaluation only; never expose to scoring engine.",
            "metadata": dict(self.observed.metadata),
            "suppliers": {pid: st.to_dict() for pid, st in self.ground_truth.items()},
        }
