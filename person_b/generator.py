"""Synthetic supplier network, hidden ground truth, and non-circular evidence generator.

Implements Person B Modules A, B, C, and D:
- Module A: ~50 realistic suppliers across 7 sectors, 3 tiers, and 5 flow types.
- Module B: Hidden ground-truth readiness states (separate KEM and Signature).
- Module C: Four evidence categories (tls_scan, attestation, questionnaire, contract).
- Module D: Non-circular generative process using a latent modernisation trait,
  partner-specific noise, public scan decoupling (d), attestation overclaiming (o),
  and three mismatch presets (matched, moderate, severe).
"""

from __future__ import annotations

from datetime import date, timedelta
import json
from pathlib import Path
from typing import Iterable

import numpy as np

from .contracts import (
    FLOW_TYPES,
    MISMATCH_PRESETS,
    SECTORS,
    EdgeRecord,
    EvidenceItem,
    MismatchConfig,
    ObservedDataset,
    PartnerRecord,
    TrueSupplierState,
    WorldBundle,
)

# Realistic sector profiles (record lifetimes, base criticality, typical flows, modernisation shift)
_SECTOR_PROFILES: dict[str, dict] = {
    "Pharmaceuticals": {
        "flows": ("quality_record", "signed_bill_of_lading", "certificate_of_origin", "partner_api"),
        "lifetime_range": (15.0, 30.0),
        "criticality_range": (0.65, 0.98),
        "migration_range": (3.0, 8.5),
        "mod_shift": -0.02,
    },
    "Aerospace": {
        "flows": ("quality_record", "device_identity", "certificate_of_origin", "partner_api"),
        "lifetime_range": (18.0, 30.0),
        "criticality_range": (0.70, 0.99),
        "migration_range": (3.5, 9.0),
        "mod_shift": 0.04,
    },
    "Manufacturing": {
        "flows": ("signed_bill_of_lading", "certificate_of_origin", "quality_record", "device_identity"),
        "lifetime_range": (8.0, 22.0),
        "criticality_range": (0.40, 0.85),
        "migration_range": (2.5, 7.5),
        "mod_shift": -0.05,
    },
    "Logistics": {
        "flows": ("signed_bill_of_lading", "certificate_of_origin", "partner_api"),
        "lifetime_range": (10.0, 24.0),
        "criticality_range": (0.45, 0.88),
        "migration_range": (2.0, 6.5),
        "mod_shift": -0.01,
    },
    "Healthcare": {
        "flows": ("quality_record", "device_identity", "partner_api"),
        "lifetime_range": (12.0, 28.0),
        "criticality_range": (0.60, 0.95),
        "migration_range": (3.0, 8.0),
        "mod_shift": -0.05,
    },
    "Technology": {
        "flows": ("partner_api", "device_identity", "quality_record"),
        "lifetime_range": (10.0, 22.0),
        "criticality_range": (0.45, 0.92),
        "migration_range": (1.5, 5.0),
        "mod_shift": 0.10,
    },
    "Electronics": {
        "flows": ("device_identity", "certificate_of_origin", "signed_bill_of_lading", "partner_api"),
        "lifetime_range": (8.0, 24.0),
        "criticality_range": (0.50, 0.90),
        "migration_range": (2.5, 7.0),
        "mod_shift": 0.02,
    },
}

_NAME_PREFIXES = (
    "Aurelia", "Boreal", "Cobalt", "Dalton", "Evergreen", "Falcon", "Granite", "Harbor",
    "Ironleaf", "Juniper", "Kestrel", "Larkfield", "Meridian", "Nimbus", "Orchid", "Pinegate",
    "Quillon", "Redwood", "Solstice", "Tessera", "Umbra", "Veloran", "Westbridge", "Xylan",
    "Yarrow", "Zenith", "Alder", "Bluecrest", "Cinder", "Driftside", "Echelon", "Fernwood",
    "Glacier", "Helios", "Indigo", "Krypton", "Lattice", "Monarch", "Northstar", "Onyx",
    "Polaris", "Quartz", "Riverstone", "Silverline", "Titan", "Valence", "Windward", "Zircon",
    "Cascade", "Beacon", "Vertex", "Horizon",
)

_SECTOR_SUFFIXES: dict[str, tuple[str, ...]] = {
    "Pharmaceuticals": ("BioLabs", "Sterile Fill", "Pharma Intermediates", "Therapeutics"),
    "Aerospace": ("AeroSystems", "Avionics", "Propulsion Works", "Flight Dynamics"),
    "Manufacturing": ("Precision Works", "Industrial Corp", "Tooling Group", "Assemblies"),
    "Logistics": ("Cold Chain Logistics", "Freight Network", "Cargo Services", "Global Transit"),
    "Healthcare": ("Clinical Data", "MedDevices", "Diagnostics", "Care Systems"),
    "Technology": ("Cloud Hosting", "Identity Services", "API Platforms", "LIMS Software"),
    "Electronics": ("Semiconductors", "Sensor Components", "Microsystems", "Circuitry"),
}

_REFERENCE_DATE = date(2026, 12, 1)


def _discretize_readiness(score: float) -> int:
    """Convert continuous latent readiness into 0 (vulnerable), 1 (transitioning), 2 (ready)."""
    if score < 0.38:
        return 0
    if score < 0.66:
        return 1
    return 2


def resolve_mismatch(mismatch: str | MismatchConfig) -> MismatchConfig:
    """Resolve a preset name ('matched', 'moderate', 'severe') or custom MismatchConfig."""
    if isinstance(mismatch, MismatchConfig):
        return mismatch
    key = mismatch.strip().lower()
    if key not in MISMATCH_PRESETS:
        raise ValueError(f"Unknown mismatch level '{mismatch}'. Choose from {sorted(MISMATCH_PRESETS)}.")
    return MISMATCH_PRESETS[key]


def _make_supplier_name(index: int, sector: str, rng: np.random.Generator) -> str:
    prefix = _NAME_PREFIXES[index % len(_NAME_PREFIXES)]
    suffixes = _SECTOR_SUFFIXES[sector]
    suffix = suffixes[int(rng.integers(0, len(suffixes)))]
    if index >= len(_NAME_PREFIXES):
        return f"{prefix} {suffix} {index // len(_NAME_PREFIXES) + 1}"
    return f"{prefix} {suffix}"


def _make_domain(name: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return f"api.{slug}.example.net"


def _noisy_report(latent_score: float, noise_std: float, rng: np.random.Generator) -> str:
    noisy = float(latent_score + rng.normal(0.0, noise_std))
    state = _discretize_readiness(noisy)
    return ("classical", "migrating", "pqc")[state]


def _iso_date_from_age(age_years: float) -> str:
    days = int(round(max(0.0, age_years) * 365.0))
    return (_REFERENCE_DATE - timedelta(days=days)).isoformat()


def generate_synthetic_world(
    seed: int = 42,
    n_suppliers: int = 50,
    evidence_coverage: float = 0.40,
    mismatch: str | MismatchConfig = "moderate",
    id_prefix: str = "P",
) -> WorldBundle:
    """Generate a reproducible synthetic supplier network, hidden truth, and non-circular evidence.

    Args:
        seed: Random seed controlling all stochastic draws.
        n_suppliers: Number of synthetic suppliers (~50 by default).
        evidence_coverage: Fraction in [0.0, 1.0] controlling how many partners have
            collected evidence. At 0.0 no evidence is emitted; at 1.0 all partners have
            multi-category evidence.
        mismatch: 'matched', 'moderate', 'severe', or a custom `MismatchConfig`.
        id_prefix: Prefix for partner IDs (e.g. 'P' -> P-001..P-050).
    """
    if n_suppliers < 2:
        raise ValueError("n_suppliers must be at least 2")
    if not 0.0 <= evidence_coverage <= 1.0:
        raise ValueError("evidence_coverage must be in [0.0, 1.0]")

    mm = resolve_mismatch(mismatch)
    rng = np.random.default_rng(seed)

    partners: list[PartnerRecord] = []
    edges: list[EdgeRecord] = []
    evidence: list[EvidenceItem] = []
    ground_truth: dict[str, TrueSupplierState] = {}

    tier_probs = np.array([0.22, 0.42, 0.36])
    tiers = rng.choice([1, 2, 3], size=n_suppliers, p=tier_probs)
    sectors = rng.choice(list(SECTORS), size=n_suppliers)

    # First pass: create suppliers and hidden ground truth (never attached to PartnerRecord)
    partner_ids: list[str] = []
    partner_sectors: dict[str, str] = {}
    for i in range(n_suppliers):
        pid = f"{id_prefix}-{i + 1:03d}"
        partner_ids.append(pid)
        tier = int(tiers[i])
        sector = str(sectors[i])
        partner_sectors[pid] = sector
        prof = _SECTOR_PROFILES[sector]

        # Latent organisational modernisation trait (independent of scorer's likelihood tables)
        tier_shift = {1: 0.12, 2: 0.0, 3: -0.10}[tier]
        latent_mod = float(np.clip(rng.beta(2.5, 2.5) + tier_shift + prof["mod_shift"], 0.02, 0.98))

        # Separate readiness for key exchange (kem) and digital signatures (sig)
        # Signing typically lags key exchange because internal PKI/document workflows are harder to upgrade.
        kem_latent = float(np.clip(latent_mod + rng.normal(0.03, 0.13), 0.0, 1.0))
        sig_latent = float(np.clip(latent_mod - 0.08 + rng.normal(0.0, 0.13), 0.0, 1.0))
        kem_state = _discretize_readiness(kem_latent)
        sig_state = _discretize_readiness(sig_latent)

        ground_truth[pid] = TrueSupplierState(
            partner_id=pid,
            kem_state=kem_state,
            sig_state=sig_state,
            latent_modernisation=latent_mod,
            tier=tier,
            sector=sector,
        )

        # Pick 2-4 flow/record types relevant to this supplier's sector (while ensuring all 5 appear network-wide)
        n_rec = int(rng.integers(2, min(4, len(prof["flows"])) + 1))
        rec_types = [str(x) for x in rng.choice(list(prof["flows"]), size=n_rec, replace=False)]
        lo_life, hi_life = prof["lifetime_range"]
        record_lifetime = round(float(rng.uniform(lo_life, hi_life)), 1)
        lo_crit, hi_crit = prof["criticality_range"]
        criticality = round(float(np.clip(rng.uniform(lo_crit, hi_crit) + (0.06 if tier == 1 else 0.0), 0.1, 0.99)), 3)
        lo_mig, hi_mig = prof["migration_range"]
        mig_mult = {1: 0.90, 2: 1.00, 3: 1.18}[tier]
        migration_time = round(float(rng.uniform(lo_mig, hi_mig) * mig_mult), 1)

        name = _make_supplier_name(i, sector, rng)
        partners.append(
            PartnerRecord(
                id=pid,
                name=name,
                tier=tier,
                sector=sector,
                record_types=rec_types,
                record_lifetime_years=record_lifetime,
                criticality=criticality,
                migration_time_years=migration_time,
                public_domain=_make_domain(name),
            )
        )

    # Ensure all 5 flow types are represented across the network
    by_id = {p.id: p for p in partners}
    edge_counter = 1
    for idx, p in enumerate(partners):
        # Connect to 3-4 counterparties with realistic flow volumes and criticality
        n_edges = int(rng.integers(3, 5))
        candidates = [oid for oid in partner_ids if oid != p.id]
        targets = [str(x) for x in rng.choice(candidates, size=min(n_edges, len(candidates)), replace=False)]

        for e_i, tgt in enumerate(targets):
            if idx < len(FLOW_TYPES) and e_i == 0:
                ftype = FLOW_TYPES[idx]
            else:
                ftype = str(rng.choice(p.record_types))
            prof = _SECTOR_PROFILES[p.sector]
            if ftype == "quality_record":
                life = round(float(rng.uniform(max(15.0, prof["lifetime_range"][0]), 30.0)), 1)
            elif ftype == "partner_api":
                life = round(float(rng.uniform(8.0, min(20.0, prof["lifetime_range"][1]))), 1)
            else:
                life = round(float(rng.uniform(*prof["lifetime_range"])), 1)

            vol_w = round(float(rng.uniform(0.8, 1.3)), 3)
            data_crit = round(float(np.clip(0.45 + 0.45 * p.criticality * rng.uniform(0.8, 1.15), 0.35, 0.98)), 3)

            edges.append(
                EdgeRecord(
                    id=f"E-{edge_counter:04d}",
                    source_id=p.id,
                    target_id=tgt,
                    flow_type=ftype,
                    volume_weight=vol_w,
                    data_criticality=data_crit,
                    record_lifetime_years=life,
                )
            )
            edge_counter += 1

    # Pass 2: Non-circular evidence generation (Module C + Module D)
    ev_counter = 1
    for p in partners:
        if evidence_coverage <= 0.0:
            continue
        truth = ground_truth[p.id]

        # Decide whether this partner has evidence at the requested coverage level
        # At coverage=1.0 every partner gets full coverage; at lower coverage some partners are dark/partial.
        has_any = rng.random() < evidence_coverage
        if not has_any:
            continue

        # Sub-coverage per evidence type so partners often have incomplete or contradictory records
        # (At evidence_coverage == 1.0, guarantee all four evidence categories are generated.)
        full = evidence_coverage >= 0.999
        has_scan = full or (rng.random() < min(0.95, 0.55 + 0.45 * evidence_coverage))
        has_att = full or (rng.random() < min(0.95, 0.35 + 0.60 * evidence_coverage))
        has_quest = full or (rng.random() < min(0.95, 0.40 + 0.55 * evidence_coverage))
        has_contract = full or (rng.random() < min(0.95, 0.30 + 0.65 * evidence_coverage))

        # Ensure a covered partner always receives at least one evidence item
        if not (has_scan or has_att or has_quest or has_contract):
            has_scan = True

        # 1. Public TLS scan (weak external maturity signal; decoupled from signing with probability d)
        if has_scan:
            age_scan = round(float(rng.uniform(0.02, 0.6)), 2)
            decoupled_kem = rng.random() < mm.public_scan_decoupling
            decoupled_sig = rng.random() < mm.public_scan_decoupling

            # KEM signal observed on public TLS
            if decoupled_kem:
                # Independent CDN/web gateway modernisation regardless of true readiness
                kem_val = "hybrid" if rng.random() < 0.35 else "classical"
                kem_kex_name = "X25519MLKEM768" if kem_val == "hybrid" else "X25519"
            else:
                # Driven by latent trait + noise (not sampled from engine's LIK)
                p_hyb = 1.0 / (1.0 + np.exp(-5.0 * (truth.latent_modernisation - 0.52)))
                kem_val = "hybrid" if rng.random() < p_hyb else "classical"
                kem_kex_name = "X25519MLKEM768" if kem_val == "hybrid" else "ECDHE-RSA"

            evidence.append(
                EvidenceItem(
                    id=f"EV-{ev_counter:04d}",
                    partner_id=p.id,
                    type="tls_scan",
                    source=f"public_tls_scanner:{p.public_domain}",
                    reliability=0.45,
                    observed_at=_iso_date_from_age(age_scan),
                    observed_value={
                        "target": "kem",
                        "signal": kem_val,
                        "tls_version": "TLSv1.3" if kem_val == "hybrid" or truth.latent_modernisation > 0.35 else "TLSv1.2",
                        "key_exchange": kem_kex_name,
                        "hybrid_kex_negotiated": kem_val == "hybrid",
                        "age_years": age_scan,
                    },
                    notes="Maturity signal, not proof of signing or PKI posture.",
                )
            )
            ev_counter += 1

            # Signature signal observed on public TLS certificate (very weak proxy for internal signing!)
            if decoupled_sig:
                # Modern web cert or legacy web cert independent of internal document signing
                sig_val = "pqc" if rng.random() < 0.18 else "classical"
            else:
                # Even PQC-ready orgs rarely deploy ML-DSA public leaf certs yet unless very modern
                sig_score = truth.latent_modernisation - 0.18 + rng.normal(0.0, 0.15)
                sig_val = "pqc" if (truth.sig_state == 2 and sig_score > 0.55) else "classical"

            cert_alg = "ML-DSA-65" if sig_val == "pqc" else ("ECDSA-SHA256" if truth.latent_modernisation > 0.5 else "RSA-2048-SHA256")
            evidence.append(
                EvidenceItem(
                    id=f"EV-{ev_counter:04d}",
                    partner_id=p.id,
                    type="tls_scan",
                    source=f"public_tls_scanner:{p.public_domain}",
                    reliability=0.30,
                    observed_at=_iso_date_from_age(age_scan),
                    observed_value={
                        "target": "sig",
                        "signal": sig_val,
                        "cert_signature_algorithm": cert_alg,
                        "cert_key_type": "ML-DSA" if sig_val == "pqc" else ("EC" if "ECDSA" in cert_alg else "RSA"),
                        "age_years": age_scan,
                    },
                    notes="Maturity signal, not proof of signing or PKI posture.",
                )
            )
            ev_counter += 1

        # 2. Partner attestation (self-reported; overclaims PQC-ready with probability o)
        if has_att:
            age_att = round(float(rng.uniform(0.05, 1.5)), 2)
            for target, true_s in (("kem", truth.kem_state), ("sig", truth.sig_state)):
                # Latent noisy impression of true state
                base_score = 0.22 if true_s == 0 else (0.52 if true_s == 1 else 0.82)
                sig_report = _noisy_report(base_score + 0.04 * (truth.latent_modernisation - 0.5), 0.12, rng)
                overclaimed = False
                if true_s < 2 and rng.random() < mm.attestation_overclaim:
                    sig_report = "pqc"
                    overclaimed = True

                std_map = {
                    ("kem", "classical"): "RSA-2048 / ECDHE",
                    ("kem", "migrating"): "Hybrid X25519+ML-KEM-768 pilot",
                    ("kem", "pqc"): "FIPS 203 ML-KEM-768",
                    ("sig", "classical"): "RSA-2048 / ECDSA P-256",
                    ("sig", "migrating"): "Dual-sign RSA + FIPS 204 ML-DSA",
                    ("sig", "pqc"): "FIPS 204 ML-DSA / FIPS 205 SLH-DSA",
                }
                evidence.append(
                    EvidenceItem(
                        id=f"EV-{ev_counter:04d}",
                        partner_id=p.id,
                        type="attestation",
                        source="partner_portal_self_attestation",
                        reliability=0.75,  # Reliability cannot see hidden overclaim!
                        observed_at=_iso_date_from_age(age_att),
                        observed_value={
                            "target": target,
                            "signal": sig_report,
                            "claimed_standard": std_map[(target, sig_report)],
                            "signed_by_officer": True,
                            "age_years": age_att,
                        },
                        notes="Self-reported partner attestation submitted via portal.",
                    )
                )
                ev_counter += 1

        # 3. Questionnaire (detailed operational answers, may contradict attestation)
        if has_quest:
            age_q = round(float(rng.uniform(0.1, 2.2)), 2)
            for target, true_s in (("kem", truth.kem_state), ("sig", truth.sig_state)):
                base_score = 0.24 if true_s == 0 else (0.50 if true_s == 1 else 0.78)
                # Questionnaires sometimes lag or contain partner-specific confusion
                q_signal = _noisy_report(base_score - 0.04, mm.questionnaire_noise, rng)
                evidence.append(
                    EvidenceItem(
                        id=f"EV-{ev_counter:04d}",
                        partner_id=p.id,
                        type="questionnaire",
                        source="annual_vendor_security_questionnaire",
                        reliability=0.65,
                        observed_at=_iso_date_from_age(age_q),
                        observed_value={
                            "target": target,
                            "signal": q_signal,
                            "crypto_inventory_complete": bool(truth.latent_modernisation > 0.45),
                            "hsm_firmware_pqc_capable": bool(q_signal in ("migrating", "pqc")),
                            "age_years": age_q,
                        },
                        notes="Vendor security questionnaire response; may lag recent changes or contradict attestation.",
                    )
                )
                ev_counter += 1

        # 4. Contract metadata (procurement & legal clauses; often lags behind technical migration)
        if has_contract:
            age_c = round(float(rng.uniform(0.2, 3.0)), 2)
            # Contracts primarily govern long-lived signed records
            true_s = truth.sig_state
            if rng.random() < mm.contract_lag_prob:
                c_signal = "classical"
                has_clause = False
            else:
                base_score = 0.20 if true_s == 0 else (0.50 if true_s == 1 else 0.76)
                c_signal = _noisy_report(base_score, 0.14, rng)
                has_clause = c_signal in ("migrating", "pqc")

            evidence.append(
                EvidenceItem(
                    id=f"EV-{ev_counter:04d}",
                    partner_id=p.id,
                    type="contract",
                    source="procurement_contract_metadata",
                    reliability=0.55,
                    observed_at=_iso_date_from_age(age_c),
                    observed_value={
                        "target": "sig",
                        "signal": c_signal,
                        "pqc_clause_present": has_clause,
                        "retention_years": p.record_lifetime_years,
                        "referenced_standards": ["FIPS 204", "FIPS 205"] if has_clause else ["RSA-2048", "SHA-256"],
                        "age_years": age_c,
                    },
                    notes="Contractual cryptography and record-retention metadata.",
                )
            )
            ev_counter += 1

    observed = ObservedDataset(
        partners=partners,
        edges=edges,
        evidence=evidence,
        metadata={
            "synthetic": True,
            "seed": seed,
            "n_suppliers": n_suppliers,
            "evidence_coverage": evidence_coverage,
            "mismatch_level": mm.name,
            "public_scan_decoupling_d": mm.public_scan_decoupling,
            "attestation_overclaim_o": mm.attestation_overclaim,
        },
    )
    return WorldBundle(observed=observed, ground_truth=ground_truth)


def save_world_bundle(bundle: WorldBundle, output_dir: str | Path) -> dict[str, Path]:
    """Save observed dataset and hidden ground truth into separate JSON files."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    obs_path = out / "observed_network.json"
    gt_path = out / "ground_truth_hidden.json"

    obs_path.write_text(json.dumps(bundle.observed.to_dict(), indent=2), encoding="utf-8")
    gt_path.write_text(json.dumps(bundle.ground_truth_to_dict(), indent=2), encoding="utf-8")
    return {"observed": obs_path, "ground_truth": gt_path}


def filter_observed_by_coverage(
    bundle: WorldBundle,
    target_coverage: float,
    seed: int,
) -> ObservedDataset:
    """Create a sub-sampled observed dataset at a specific evidence coverage in [0, 1].

    Useful when holding the partner network and ground truth fixed while sweeping
    evidence availability from 0% to 100%.
    """
    if not 0.0 <= target_coverage <= 1.0:
        raise ValueError("target_coverage must be in [0.0, 1.0]")
    if target_coverage <= 0.0:
        return ObservedDataset(
            partners=list(bundle.observed.partners),
            edges=list(bundle.observed.edges),
            evidence=[],
            metadata={**bundle.observed.metadata, "evidence_coverage": 0.0},
        )
    if target_coverage >= 0.999:
        return bundle.observed

    rng = np.random.default_rng(seed)
    chosen_pids = {
        p.id for p in bundle.observed.partners if rng.random() < target_coverage
    }
    filtered_ev = [e for e in bundle.observed.evidence if e.partner_id in chosen_pids]
    return ObservedDataset(
        partners=list(bundle.observed.partners),
        edges=list(bundle.observed.edges),
        evidence=filtered_ev,
        metadata={**bundle.observed.metadata, "evidence_coverage": target_coverage},
    )
