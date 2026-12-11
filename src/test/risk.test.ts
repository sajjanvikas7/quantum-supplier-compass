import { describe, expect, it } from "vitest";

import {
  adjustedRisk,
  affectedBy,
  confidenceWord,
  connections,
  isUnsure,
  outlookLabel,
  priorityScore,
  reliesOn,
  riskBand,
  scoreSuppliers,
  suppliers,
  topPriorities,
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
