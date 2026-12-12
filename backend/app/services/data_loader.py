import csv
import json
from pathlib import Path

from app.models.contracts import Assessment, Edge, EvidenceItem, Partner, ScenarioConfig


class NetworkStore:
    """In-memory store for partners, edges, evidence items, assessments, and active scenario."""

    def __init__(self) -> None:
        self.partners: dict[str, Partner] = {}
        self.edges: list[Edge] = []
        self.edge_lifetimes: dict[tuple[str, str, str], float] = {}
        self.evidence: list[EvidenceItem] = []
        self.assessments: dict[str, Assessment] = {}
        self.ranking: list[str] = []
        self.scenario: ScenarioConfig = ScenarioConfig()

    def load_from_json(self, path: str | Path) -> None:
        """Load network data from either frozen-contract JSON or Person A's sample_network.json."""
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"Network JSON file not found: {file_path}")

        raw = json.loads(file_path.read_text(encoding="utf-8"))

        if "edges" in raw:
            partners = [Partner.model_validate(item) for item in raw.get("partners", [])]
            edges = []
            edge_lifetimes: dict[tuple[str, str, str], float] = {}
            for item in raw.get("edges", []):
                edge = Edge.model_validate(item)
                edges.append(edge)
                if "record_lifetime_years" in item:
                    edge_lifetimes[(edge.source_id, edge.target_id, edge.flow_type)] = float(
                        item["record_lifetime_years"]
                    )
            evidence = [EvidenceItem.model_validate(item) for item in raw.get("evidence", [])]
        else:
            partners, edges, evidence, edge_lifetimes = self._from_person_a_json(raw)

        self.partners = {p.id: p for p in partners}
        self.edges = edges
        self.edge_lifetimes = edge_lifetimes
        self.evidence = evidence
        self.assessments = {}
        self.ranking = []

    def _from_person_a_json(
        self, raw: dict
    ) -> tuple[list[Partner], list[Edge], list[EvidenceItem], dict[tuple[str, str, str], float]]:
        """Translate Person A's sample_network.json schema into our 5 frozen contracts."""
        partners: list[Partner] = []
        edges: list[Edge] = []
        edge_lifetimes: dict[tuple[str, str, str], float] = {}

        for p in raw.get("partners", []):
            flows = p.get("flows", [])
            record_types = sorted({f["type"] for f in flows}) if flows else ["partner_api"]
            max_lifetime = max((float(f["lifetime_years"]) for f in flows), default=10.0)
            max_crit = max((float(f.get("criticality", 0.5)) for f in flows), default=0.5)

            partners.append(
                Partner(
                    id=p["id"],
                    name=p.get("name", p["id"]),
                    tier=int(p["tier"]),
                    sector=p.get("sector", "general"),
                    record_types=record_types,
                    record_lifetime_years=max_lifetime,
                    criticality=min(1.0, max(0.0, max_crit)),
                    migration_time_years=float(p["migration_time_years"]),
                )
            )
            for f in flows:
                edge = Edge(
                    source_id=p["id"],
                    target_id=f["to"],
                    flow_type=f["type"],
                    volume_weight=float(f.get("weight", 1.0)),
                    data_criticality=float(f.get("criticality", 0.5)),
                )
                edges.append(edge)
                edge_lifetimes[(edge.source_id, edge.target_id, edge.flow_type)] = float(
                    f["lifetime_years"]
                )

        evidence: list[EvidenceItem] = []
        for idx, ev in enumerate(raw.get("evidence", []), start=1):
            ev_type = ev["type"]
            if ev_type not in ("tls_scan", "attestation", "questionnaire", "contract"):
                continue
            evidence.append(
                EvidenceItem(
                    id=ev.get("id", f"EV-{idx:04d}"),
                    partner_id=ev["partner_id"],
                    type=ev_type,
                    source=ev.get("source", f"synthetic_{ev_type}"),
                    reliability=float(ev.get("reliability", 0.8)),
                    observed_at=ev.get("observed_at", "2026-12-12T00:00:00Z"),
                    observed_value={
                        "target": ev["target"],
                        "value": ev["value"],
                        "age_years": float(ev.get("age_years", 0.0)),
                    },
                    notes=ev.get("notes"),
                )
            )

        return partners, edges, evidence, edge_lifetimes

    def load_partners_from_csv(self, path: str | Path) -> None:
        """Load partners from an organiser-supplied CSV file and validate with Pydantic."""
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"Partners CSV file not found: {file_path}")

        loaded: dict[str, Partner] = {}
        with file_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                record_types_raw = row.get("record_types", "")
                record_types = [
                    item.strip()
                    for item in record_types_raw.split(";")
                    if item.strip()
                ]
                partner = Partner(
                    id=row["id"].strip(),
                    name=row["name"].strip(),
                    tier=int(row["tier"]),
                    sector=row["sector"].strip(),
                    record_types=record_types,
                    record_lifetime_years=float(row["record_lifetime_years"]),
                    criticality=float(row["criticality"]),
                    migration_time_years=float(row["migration_time_years"]),
                )
                loaded[partner.id] = partner

        self.partners = loaded
        self.assessments = {}
        self.ranking = []

    def get_evidence_for_partner(self, partner_id: str) -> list[EvidenceItem]:
        """Return all EvidenceItems belonging to a specific partner."""
        return [item for item in self.evidence if item.partner_id == partner_id]

    def add_evidence(self, item: EvidenceItem) -> None:
        """Store a new EvidenceItem (rejecting duplicate IDs)."""
        if any(existing.id == item.id for existing in self.evidence):
            raise ValueError(f"Duplicate EvidenceItem id: {item.id}")
        self.evidence.append(item)
