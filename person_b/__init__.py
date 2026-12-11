"""Person B package: Data Generation, Public TLS Scanner, and Non-Circular Benchmarking.

All modules in this package belong exclusively to Person B's deliverables for
'Seeing the Unseen Quantum Risk in Your Partner Network' and integrate with
Person A's scoring engine in `backend/engine/` without modifying it.
"""

from .contracts import (
    EVIDENCE_TYPES,
    FLOW_TYPES,
    MISMATCH_PRESETS,
    READINESS_STATES,
    SECTORS,
    EdgeRecord,
    EvidenceItem,
    MismatchConfig,
    ObservedDataset,
    PartnerRecord,
    TrueSupplierState,
    WorldBundle,
)

__all__ = [
    "EVIDENCE_TYPES",
    "FLOW_TYPES",
    "MISMATCH_PRESETS",
    "READINESS_STATES",
    "SECTORS",
    "EdgeRecord",
    "EvidenceItem",
    "MismatchConfig",
    "ObservedDataset",
    "PartnerRecord",
    "TrueSupplierState",
    "WorldBundle",
]
