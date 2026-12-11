import { describe, expect, it } from "vitest";

import {
  adjustedRisk,
  affectedBy,
  applyAttestation,
  askNextItems,
  confidenceWord,
  connections,
  isUnsure,
  outlookLabel,
  priorityScore,
  reliesOn,
  riskBand,
  runSensitivity,
  scoreSuppliers,
  simulateMandate,
  suppliers,
  topPriorities,
  upgradeImpact,
} from "@/lib/risk";

describe("adjusted risk", () => {
  it("leaves risk unchanged at 15 years", () => {
    expect(adjustedRisk(0.58, 15)).toBeCloseTo(0.58);
  });
  it("follows risk + (15 - years) * 0.015 * (0.4 + risk)", () => {
    expect(adjustedRisk(0.5, 5)).toBeCloseTo(0.5 + 10 * 0.015 * 0.9);
    expect(adjustedRisk(0.5, 30)).toBeCloseTo(0.5 - 15 * 0.015 * 0.9);
  });
  it("stays between 0 and 1", () => {
    expect(adjustedRisk(0.95, 5)).toBe(1);
    expect(adjustedRisk(0.05, 30)).toBe(0);
  });
});

describe("colour bands", () => {
  it("is green below 0.4, amber from 0.4, red from 0.65", () => {
    expect(riskBand(0.39)).toBe("low");
    expect(riskBand(0.4)).toBe("mid");
    expect(riskBand(0.64)).toBe("mid");
    expect(riskBand(0.65)).toBe("high");
  });
});

describe("confidence", () => {
  it("is faded below 0.5", () => {
    expect(isUnsure(0.49)).toBe(true);
    expect(isUnsure(0.5)).toBe(false);
  });
  it("reads High from 0.7, Medium from 0.45, otherwise Low", () => {
    expect(confidenceWord(0.7)).toBe("High");
    expect(confidenceWord(0.45)).toBe("Medium");
    expect(confidenceWord(0.44)).toBe("Low");
  });
});

describe("outlook label", () => {
  it("is pessimistic to 10, central to 20, optimistic after", () => {
    expect(outlookLabel(10)).toBe("Pessimistic");
    expect(outlookLabel(11)).toBe("Central guess");
    expect(outlookLabel(20)).toBe("Central guess");
    expect(outlookLabel(21)).toBe("Optimistic");
  });
});

describe("top 5 things to do", () => {
  it("scores adjusted risk x (0.6 + 0.4 x confidence)", () => {
    expect(priorityScore(0.8, 0.5)).toBeCloseTo(0.64);
  });
  it("returns the five highest scores in order", () => {
    const top = topPriorities(scoreSuppliers(suppliers, 15));
    expect(top.map((s) => s.id)).toEqual(["S13", "S08", "S01", "S04", "S06"]);
  });
});

describe("connections", () => {
  it("treats the target as relying on the source", () => {
    expect(affectedBy("S13", connections).sort()).toEqual(["S03", "S08", "S10"]);
    expect(reliesOn("S04", connections).sort()).toEqual(["S08", "S10", "S11"]);
  });
});

describe("ask next", () => {
  it("ranks low-confidence suppliers with missing evidence first and skips complete ones", () => {
    const items = askNextItems(scoreSuppliers(suppliers, 15), connections);
    expect(items).toHaveLength(5);
    expect(items.every((item) => item.expectedReduction > 0)).toBe(true);
    expect(items.some((item) => item.supplierId === "S05" || item.supplierId === "S11")).toBe(false);
    expect(items[0]?.effort).toBe("Low");
  });
});

describe("upgrade impact", () => {
  it("marks counterparties as needs_change, unknown, or compatible", () => {
    const impact = upgradeImpact("S08", scoreSuppliers(suppliers, 15), connections);
    const byId = new Map(impact.map((item) => [item.supplierId, item]));
    expect(byId.get("S11")?.status).toBe("compatible");
    expect(byId.get("S01")?.status).toBe("needs_change");

    const s05Impact = upgradeImpact("S05", scoreSuppliers(suppliers, 15), connections);
    expect(s05Impact.find((item) => item.supplierId === "S09")?.status).toBe("unknown");
  });
});

describe("sensitivity analysis", () => {
  it("evaluates Top-5 stability and reports stay rates between 0 and 1", () => {
    const result = runSensitivity(suppliers, 15);
    expect(result.totalCount).toBe(5);
    expect(result.stableCount).toBeGreaterThanOrEqual(0);
    expect(result.stableCount).toBeLessThanOrEqual(5);
    expect(result.items.every((i) => i.stayRate >= 0 && i.stayRate <= 1)).toBe(true);
    expect(result.items[0]?.status).toBe("Stable");
  });
});

describe("live attestation", () => {
  it("raises confidence above 0.5 and adjusts risk and missing evidence", () => {
    const s03 = suppliers.find((s) => s.id === "S03")!;
    expect(isUnsure(s03.confidence)).toBe(true);

    const updated = applyAttestation(s03, "pqc_ready", "Signed audit received");
    expect(isUnsure(updated.confidence)).toBe(false);
    expect(updated.confidence).toBeGreaterThan(s03.confidence);
    expect(updated.risk).toBeLessThan(s03.risk);
    expect(updated.missing_evidence).toEqual([]);
    expect(updated.recommended_action).toBe("monitor");
  });
});

describe("what-if mandate simulation", () => {
  it("reduces residual risk for mandated tiers and counts counterparties needing a bridge", () => {
    const scored = scoreSuppliers(suppliers, 15);
    const sim = simulateMandate(scored, connections, "tier1", 2028);
    expect(sim.summary.mandatedIds.length).toBeGreaterThan(0);
    expect(sim.summary.residualAvgRisk).toBeLessThan(sim.summary.baselineAvgRisk);
    expect(sim.summary.bridgeNeeded).toBeGreaterThan(0);
  });
});
