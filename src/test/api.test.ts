import { describe, expect, it } from "vitest";

import { IS_LIVE_API_ENABLED, buildLocalSnapshot } from "@/lib/api";
import { DEFAULT_ASSUMPTIONS, YEARS_DEFAULT } from "@/lib/risk";

describe("api wrapper", () => {
  it("builds a complete local bundled synthetic snapshot regardless of VITE_API_BASE_URL", () => {
    expect(typeof IS_LIVE_API_ENABLED).toBe("boolean");
    const snap = buildLocalSnapshot(YEARS_DEFAULT, DEFAULT_ASSUMPTIONS);
    expect(snap.source).toBe("local_synthetic");
    expect(snap.suppliers).toHaveLength(15);
    expect(snap.connections).toHaveLength(17);
    expect(snap.topPriorities).toHaveLength(5);
    expect(snap.askNext).toHaveLength(5);
    expect(snap.sensitivity.totalCount).toBe(5);
  });

  it("applies live attestations inside the local snapshot", () => {
    const base = buildLocalSnapshot(YEARS_DEFAULT, DEFAULT_ASSUMPTIONS);
    const updated = buildLocalSnapshot(YEARS_DEFAULT, DEFAULT_ASSUMPTIONS, {
      S03: { status: "pqc_ready", note: "Signed form" },
    });

    const s03Base = base.suppliers.find((s) => s.id === "S03")!;
    const s03Updated = updated.suppliers.find((s) => s.id === "S03")!;
    expect(s03Updated.confidence).toBeGreaterThan(s03Base.confidence);
    expect(s03Updated.risk).toBeLessThan(s03Base.risk);
  });
});
