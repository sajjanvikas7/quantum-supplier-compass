from typing import Any, Literal

from pydantic import BaseModel, Field


class Partner(BaseModel):
    """Represents a supplier or partner in the network."""

    id: str
    name: str
    tier: int = Field(ge=1, le=3)
    sector: str
    record_types: list[str]
    record_lifetime_years: float = Field(ge=0)
    criticality: float = Field(ge=0.0, le=1.0)
    migration_time_years: float = Field(ge=0)


class Edge(BaseModel):
    """Directed dependency edge from source_id (u) to target_id (v)."""

    source_id: str
    target_id: str
    flow_type: Literal[
        "signed_bill_of_lading",
        "certificate_of_origin",
        "quality_record",
        "device_identity",
        "partner_api",
    ]
    volume_weight: float = Field(ge=0.0)
    data_criticality: float = Field(ge=0.0, le=1.0)


class EvidenceItem(BaseModel):
    """A single piece of evidence about a partner's PQC readiness."""

    id: str
    partner_id: str
    type: Literal["tls_scan", "attestation", "questionnaire", "contract"]
    source: str
    reliability: float = Field(ge=0.0, le=1.0)
    observed_at: str
    observed_value: dict[str, Any]
    notes: str | None = None


class ReadinessProbs(BaseModel):
    """Probability distribution over the three readiness states."""

    vulnerable: float = Field(ge=0.0, le=1.0)
    transitioning: float = Field(ge=0.0, le=1.0)
    ready: float = Field(ge=0.0, le=1.0)


class DownstreamInfo(BaseModel):
    """Downstream dependency and upgrade-impact details for a partner."""

    dependents: list[str] = Field(default_factory=list)
    propagated_risk: float = Field(ge=0.0, le=1.0, default=0.0)
    upgrade_impact: list[dict[str, Any]] = Field(default_factory=list)


class Assessment(BaseModel):
    """Readiness, confidence, risk, and recommended action for a partner."""

    partner_id: str
    probs: dict[str, ReadinessProbs] | ReadinessProbs
    confidence: float = Field(ge=0.0, le=1.0)
    downstream: DownstreamInfo | None = None
    risk: dict[str, float]
    missing_evidence: list[str]
    explanation: list[str]
    recommended_action: str


class MandateConfig(BaseModel):
    """Optional policy mandate for what-if simulation."""

    tier: int = Field(ge=1, le=3)
    year: int = Field(ge=2025)
    hybrid_required: bool = True


class ScenarioConfig(BaseModel):
    """User-adjustable scenario and assumption parameters."""

    quantum_years_distribution: (
        Literal["optimistic", "central", "pessimistic"] | dict[str, Any]
    ) = "central"
    mandate: MandateConfig | None = None
    priors: dict[str, Any] = Field(default_factory=dict)
    reliability_weights: dict[str, float] = Field(default_factory=dict)
    tau: float = Field(default=2.0, gt=0.0)
    top_k: int = Field(default=5, ge=1)
