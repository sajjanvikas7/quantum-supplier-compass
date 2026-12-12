import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import {
  lazy,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { AnimatedPercent } from "@/components/AnimatedPercent";

import { ThemeToggle } from "@/components/ThemeToggle";
import {
  IS_LIVE_API_ENABLED,
  buildLocalSnapshot,
  fetchLiveSnapshot,
  submitAttestationToApi,
  type NetworkSnapshot,
} from "@/lib/api";
import {
  ACTIONS,
  DEFAULT_ASSUMPTIONS,
  YEARS_DEFAULT,
  YEARS_MAX,
  YEARS_MIN,
  affectedBy,
  clampYears,
  confidenceWord,
  connections,
  highestRisk,
  outlookLabel,
  percent,
  reliesOn,
  simulateMandate,
  topPriorities,
  upgradeImpact,
  type Assumptions,
  type AttestationStatus,
  type CompatibilityStatus,
  type MandateScope,
  type RiskBand,
  type ScoredSupplier,
} from "@/lib/risk";

const SupplierMap = lazy(() => import("@/components/SupplierMap"));
const BenchmarkChart = lazy(() => import("@/components/BenchmarkChart"));

const TITLE = "Partner Quantum Risk Map";
const DESCRIPTION =
  "Which suppliers could expose our long-lived records once quantum computers arrive, and how sure are we?";

export const Route = createFileRoute("/")({
  validateSearch: (search: Record<string, unknown>): { years?: number; supplier?: string } => {
    const out: { years?: number; supplier?: string } = {};
    const years = Number(search["years"]);
    if (search["years"] !== undefined && Number.isFinite(years)) out.years = years;
    const supplier = search["supplier"];
    if (typeof supplier === "string" && supplier) out.supplier = supplier;
    return out;
  },
  head: () => ({
    meta: [
      { title: TITLE },
      { name: "description", content: DESCRIPTION },
      { property: "og:title", content: TITLE },
      { property: "og:description", content: DESCRIPTION },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Index,
});

function Panel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section
      className={`panel-3d rounded-md border border-border bg-card p-5 text-card-foreground sm:p-6 ${className}`}
    >
      {children}
    </section>
  );
}

const sectionHeading = "font-serif text-[22px] leading-tight";

/** Risk reading for lists: crisp when we are sure, dashed with a soft halo when we are not. */
function RiskPill({ supplier }: { supplier: ScoredSupplier }) {
  const color = `var(--risk-${supplier.band})`;
  return (
    <span
      className={`risk-node inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[13px] font-medium tabular-nums ${
        supplier.unsure ? "border-dashed" : "border-solid"
      }`}
      style={{
        borderColor: color,
        boxShadow: supplier.unsure
          ? `0 0 8px 1px color-mix(in oklab, ${color} 35%, transparent)`
          : "0 0 0 0 transparent",
      }}
    >
      <span
        aria-hidden
        className="risk-node h-2 w-2 rounded-full"
        style={{
          background: supplier.unsure ? `color-mix(in oklab, ${color} 35%, var(--card))` : color,
        }}
      />
      <AnimatedPercent value={supplier.adjusted} />
    </span>
  );
}

function ActionBadge({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center rounded-full border border-primary px-2.5 py-0.5 text-[13px] font-medium text-primary">
      {label}
    </span>
  );
}

function Bar({
  label,
  value,
  color,
  note,
}: {
  label: string;
  value: number;
  color: string;
  note: string;
}) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="font-medium">{label}</span>
        <span className="flex items-baseline gap-2 text-[13px] text-muted-foreground">
          {note}
          <span className="font-serif text-[28px] leading-none text-foreground">
            <AnimatedPercent value={value} />
          </span>
        </span>
      </div>
      <div className="mt-2 h-1 bg-border" aria-hidden>
        <div className="risk-fill h-full" style={{ width: percent(value), background: color }} />
      </div>
    </div>
  );
}

const BAND_WORD: Record<RiskBand, string> = { low: "Lower", mid: "Moderate", high: "High" };

const COMPATIBILITY_STYLE: Record<
  CompatibilityStatus,
  { label: string; className: string }
> = {
  compatible: {
    label: "Compatible",
    className: "border-risk-low text-risk-low",
  },
  needs_change: {
    label: "Needs change",
    className: "border-risk-mid text-warning-foreground",
  },
  unknown: {
    label: "Unknown",
    className: "border-dashed border-border text-muted-foreground",
  },
};

function Chips({
  ids,
  byId,
  onSelect,
  empty,
}: {
  ids: string[];
  byId: Map<string, ScoredSupplier>;
  onSelect: (id: string) => void;
  empty: string;
}) {
  const items = ids.map((id) => byId.get(id)).filter((s): s is ScoredSupplier => Boolean(s));
  if (items.length === 0) return <p className="mt-2 text-muted-foreground">{empty}</p>;
  return (
    <ul className="mt-3 flex flex-wrap gap-2">
      {items.map((s) => (
        <li key={s.id}>
          <button
            type="button"
            onClick={() => onSelect(s.id)}
            className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-border px-3 py-1 text-left text-[13px] font-medium transition-colors hover:border-primary hover:text-primary"
          >
            <span
              className="h-2 w-2 shrink-0 rounded-full"
              style={{ background: `var(--risk-${s.band})` }}
              aria-hidden
            />
            {s.name}
          </button>
        </li>
      ))}
    </ul>
  );
}

function LegendDot({ band, unsure = false }: { band: RiskBand; unsure?: boolean }) {
  const color = `var(--risk-${band})`;
  return (
    <span
      aria-hidden
      className={`inline-block h-4 w-4 shrink-0 rounded-full border ${unsure ? "border-dashed" : "border-solid"}`}
      style={{
        borderColor: color,
        background: unsure ? `color-mix(in oklab, ${color} 35%, var(--card))` : color,
        boxShadow: unsure ? `0 0 7px 2px color-mix(in oklab, ${color} 35%, transparent)` : "none",
      }}
    />
  );
}

function DetailContent({
  supplier,
  scored,
  activeConnections,
  byId,
  onSelect,
  hasAttestation,
  onAttest,
  onResetAttestation,
  ghost = false,
}: {
  supplier: ScoredSupplier;
  scored: ScoredSupplier[];
  activeConnections: typeof connections;
  byId: Map<string, ScoredSupplier>;
  onSelect: (id: string) => void;
  hasAttestation: boolean;
  onAttest: (supplierId: string, status: AttestationStatus, note: string) => void;
  onResetAttestation: (supplierId: string) => void;
  ghost?: boolean;
}) {
  const action = ACTIONS[supplier.recommended_action];
  const impact = upgradeImpact(supplier.id, scored, activeConnections);
  const [attestStatus, setAttestStatus] = useState<AttestationStatus>("hybrid_in_progress");
  const [attestNote, setAttestNote] = useState("");
  return (
    <>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2
          className="font-serif text-[28px] leading-tight"
          {...(ghost ? {} : { "data-testid": "detail-name" })}
        >
          {supplier.name}
        </h2>
        <span className="inline-flex items-center rounded-full border border-border px-2.5 py-0.5 text-[13px] text-muted-foreground">
          Tier {supplier.tier}
        </span>
      </div>

      <div className="mt-5 flex flex-col gap-5">
        <Bar
          label="Risk"
          value={supplier.adjusted}
          color={`var(--risk-${supplier.band})`}
          note={BAND_WORD[supplier.band]}
        />
        <Bar
          label="How sure we are"
          value={supplier.confidence}
          color="var(--primary)"
          note={confidenceWord(supplier.confidence)}
        />
      </div>

      <p className="mt-6">{supplier.reason}</p>

      <div className="mt-5 border-t border-border pt-4">
        <h3 className="font-semibold">What we still do not know</h3>
        {supplier.missing_evidence.length > 0 ? (
          <ul className="mt-2 list-disc space-y-1 pl-5 text-muted-foreground">
            {supplier.missing_evidence.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-muted-foreground">Nothing outstanding.</p>
        )}
      </div>

      {!ghost && (
        <div className="mt-4 rounded-md border border-border bg-background/60 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">Submit partner attestation (live demo)</h3>
            {hasAttestation && (
              <button
                type="button"
                onClick={() => onResetAttestation(supplier.id)}
                className="cursor-pointer text-[12px] font-medium text-primary underline underline-offset-4"
              >
                Reset
              </button>
            )}
          </div>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Simulate receiving a signed response from this partner and watch confidence and
            rankings shift live.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {(
              [
                { value: "hybrid_in_progress", label: "Hybrid PQC in progress" },
                { value: "pqc_ready", label: "PQC-ready" },
                { value: "still_classical", label: "Confirmed classical" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setAttestStatus(opt.value)}
                className={`cursor-pointer rounded-full border px-3 py-1 text-[12px] font-medium transition-colors ${
                  attestStatus === opt.value
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-foreground hover:border-primary"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <input
              type="text"
              value={attestNote}
              onChange={(e) => setAttestNote(e.target.value)}
              placeholder="Optional note (e.g. Signed vendor questionnaire)"
              aria-label="Attestation note"
              className="min-w-0 flex-1 rounded-md border border-input bg-card px-3 py-1.5 text-[13px] text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
            />
            <button
              type="button"
              onClick={() => {
                onAttest(supplier.id, attestStatus, attestNote);
                setAttestNote("");
              }}
              className="cursor-pointer rounded-md bg-primary px-3.5 py-1.5 text-[13px] font-medium text-primary-foreground transition-opacity hover:opacity-90"
            >
              Apply attestation
            </button>
          </div>
        </div>
      )}

      <div className="mt-4 border-t border-border pt-4">
        <h3 className="font-semibold">Recommended action</h3>
        <p className="mt-3">
          <ActionBadge label={action.label} />
        </p>
        <p className="mt-2 text-muted-foreground">{action.explanation}</p>
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">If this supplier lags, these are affected</h3>
        <Chips
          ids={affectedBy(supplier.id, activeConnections)}
          byId={byId}
          onSelect={onSelect}
          empty="No other supplier on the map relies on this one."
        />
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">This supplier relies on</h3>
        <Chips
          ids={reliesOn(supplier.id, activeConnections)}
          byId={byId}
          onSelect={onSelect}
          empty="No other supplier on the map."
        />
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">If this supplier upgrades, who is affected</h3>
        <p className="mt-1 text-[13px] text-muted-foreground">
          Estimated from partner readiness and confidence (assumption table). Use hybrid /
          dual-stack mode during transition so older partners do not break.
        </p>
        {impact.length > 0 ? (
          <ul className="mt-3 space-y-2">
            {impact.map((item) => {
              const badge = COMPATIBILITY_STYLE[item.status];
              return (
                <li key={item.supplierId}>
                  <button
                    type="button"
                    onClick={() => onSelect(item.supplierId)}
                    className="w-full cursor-pointer rounded-md border border-border px-3 py-2.5 text-left transition-colors hover:border-primary"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-medium text-foreground">{item.supplierName}</span>
                      <span className="flex items-center gap-2 text-[12px]">
                        <span className="text-muted-foreground">{item.direction}</span>
                        <span
                          className={`inline-flex items-center rounded-full border px-2 py-0.5 font-medium ${badge.className}`}
                        >
                          {badge.label}
                        </span>
                      </span>
                    </div>
                    <p className="mt-1 text-[13px] text-muted-foreground">{item.note}</p>
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="mt-2 text-muted-foreground">No connected partners on the map.</p>
        )}
      </div>
    </>
  );
}

/** Shows the selected supplier; the previous one fades out on top while the new one fades in. */
function DetailPanel({
  supplier,
  scored,
  activeConnections,
  byId,
  onSelect,
  hasAttestation,
  onAttest,
  onResetAttestation,
}: {
  supplier: ScoredSupplier;
  scored: ScoredSupplier[];
  activeConnections: typeof connections;
  byId: Map<string, ScoredSupplier>;
  onSelect: (id: string) => void;
  hasAttestation: boolean;
  onAttest: (supplierId: string, status: AttestationStatus, note: string) => void;
  onResetAttestation: (supplierId: string) => void;
}) {
  const shown = useRef(supplier);
  const [leaving, setLeaving] = useState<ScoredSupplier | null>(null);

  useLayoutEffect(() => {
    const previous = shown.current;
    shown.current = supplier;
    if (previous.id === supplier.id) return;
    setLeaving(previous);
    const timer = window.setTimeout(() => setLeaving(null), 200);
    return () => window.clearTimeout(timer);
  }, [supplier]);

  return (
    <Panel>
      <p className="text-[13px] text-muted-foreground">Supplier detail</p>
      <div className="relative mt-1">
        <div key={supplier.id} className="detail-enter" aria-live="polite">
          <DetailContent
            supplier={supplier}
            scored={scored}
            activeConnections={activeConnections}
            byId={byId}
            onSelect={onSelect}
            hasAttestation={hasAttestation}
            onAttest={onAttest}
            onResetAttestation={onResetAttestation}
          />
        </div>
        {leaving && (
          <div
            key={`leaving-${leaving.id}`}
            aria-hidden
            inert
            className="detail-leave pointer-events-none absolute inset-0 overflow-hidden bg-card"
          >
            <DetailContent
              supplier={leaving}
              scored={scored}
              activeConnections={activeConnections}
              byId={byId}
              onSelect={onSelect}
              hasAttestation={false}
              onAttest={onAttest}
              onResetAttestation={onResetAttestation}
              ghost
            />
          </div>
        )}
      </div>
    </Panel>
  );
}

function Index() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const [years, setYears] = useState(() => clampYears(search.years ?? YEARS_DEFAULT));
  const [assumptions, setAssumptions] = useState<Assumptions>(DEFAULT_ASSUMPTIONS);
  const [mandateScope, setMandateScope] = useState<MandateScope>("none");
  const [mandateYear, setMandateYear] = useState(2030);
  const [attestations, setAttestations] = useState<
    Record<string, { status: AttestationStatus; note: string }>
  >({});
  const [liveSnapshot, setLiveSnapshot] = useState<NetworkSnapshot | null>(null);
  const [liveVersion, setLiveVersion] = useState(0);

  useEffect(() => {
    if (!IS_LIVE_API_ENABLED) return;
    let active = true;
    void fetchLiveSnapshot(years, assumptions, mandateScope, mandateYear)
      .then((snap) => {
        if (active) setLiveSnapshot(snap);
      })
      .catch(() => {
        if (active) setLiveSnapshot(null);
      });
    return () => {
      active = false;
    };
  }, [years, assumptions, mandateScope, mandateYear, liveVersion]);

  const backendConnected = Boolean(liveSnapshot);
  const localSnapshot = useMemo(
    () => buildLocalSnapshot(years, assumptions, attestations),
    [years, assumptions, attestations],
  );
  const snapshot = liveSnapshot ?? localSnapshot;
  const activeConnections = snapshot.connections;

  const mandateSim = useMemo(
    () =>
      liveSnapshot
        ? {
            suppliers: liveSnapshot.suppliers,
            summary: {
              scope: mandateScope,
              targetYear: mandateYear,
              newlyProtected: liveSnapshot.suppliers.filter((s) => s.band === "low").length,
              bridgeNeeded: liveSnapshot.suppliers.filter((s) => s.band !== "low").length,
              baselineAvgRisk:
                liveSnapshot.suppliers.reduce((sum, s) => sum + s.adjusted, 0) /
                Math.max(1, liveSnapshot.suppliers.length),
              residualAvgRisk:
                liveSnapshot.suppliers.reduce((sum, s) => sum + s.adjusted, 0) /
                Math.max(1, liveSnapshot.suppliers.length),
              mandatedIds: [],
            },
          }
        : simulateMandate(localSnapshot.suppliers, activeConnections, mandateScope, mandateYear),
    [liveSnapshot, localSnapshot.suppliers, activeConnections, mandateScope, mandateYear],
  );
  const scored = mandateSim.suppliers;
  const byId = useMemo(() => new Map(scored.map((s) => [s.id, s])), [scored]);
  const top = useMemo(
    () =>
      liveSnapshot
        ? liveSnapshot.topPriorities
        : mandateScope === "none"
          ? localSnapshot.topPriorities
          : topPriorities(scored),
    [liveSnapshot, mandateScope, localSnapshot.topPriorities, scored],
  );
  const askNext = snapshot.askNext;
  const sensitivity = snapshot.sensitivity;
  const selected =
    (search.supplier ? byId.get(search.supplier) : undefined) ?? highestRisk(scored) ?? scored[0];

  const select = useCallback(
    (id: string) => {
      void navigate({
        to: ".",
        search: (prev) => ({ ...prev, supplier: id }),
        replace: true,
        resetScroll: false,
      });
    },
    [navigate],
  );

  const changeYears = (value: number) => {
    const next = clampYears(value);
    setYears(next);
    void navigate({
      to: ".",
      search: (prev) => {
        const { years: _drop, ...rest } = prev;
        return next === YEARS_DEFAULT ? rest : { ...rest, years: next };
      },
      replace: true,
      resetScroll: false,
    });
  };

  if (!selected) return null;
  const mapHeight = 5 * 116 + 48 + 12;

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-7xl items-start justify-between gap-4 px-4 py-8 sm:px-6 lg:px-8">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <h1 className="font-serif text-[32px] leading-[1.1] sm:text-[40px]">{TITLE}</h1>
              <span className="inline-flex items-center rounded-full border border-warning-border px-2.5 py-0.5 text-[13px] font-medium text-warning-foreground">
                Synthetic demo data
              </span>
              {IS_LIVE_API_ENABLED && (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${
                    backendConnected
                      ? "border-risk-low text-risk-low"
                      : "border-border text-muted-foreground"
                  }`}
                >
                  <span
                    aria-hidden
                    className={`h-1.5 w-1.5 rounded-full ${
                      backendConnected ? "bg-risk-low" : "bg-muted-foreground"
                    }`}
                  />
                  {backendConnected
                    ? `Live Python engine (${scored.length} partners)`
                    : `Offline fallback (${scored.length} partners)`}
                </span>
              )}
            </div>
            <p className="mt-3 max-w-2xl text-muted-foreground">{DESCRIPTION}</p>
          </div>
          <div className="pt-2">
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
          <div className="flex min-w-0 flex-col gap-6">
            <Panel>
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
                <label htmlFor="years" className={sectionHeading}>
                  A quantum computer that can break today's encryption arrives in{" "}
                  <span className="text-primary tabular-nums">{years}</span> years
                </label>
                <span
                  data-testid="outlook"
                  className="inline-flex items-center rounded-full border border-border px-3 py-0.5 text-[13px] font-medium"
                >
                  {outlookLabel(years)}
                </span>
              </div>
              <input
                id="years"
                type="range"
                min={YEARS_MIN}
                max={YEARS_MAX}
                step={1}
                value={years}
                onChange={(e) => changeYears(Number(e.target.value))}
                aria-valuetext={`${years} years, ${outlookLabel(years).toLowerCase()}`}
                className="year-slider mt-5"
              />
              <div className="mt-1 flex justify-between text-[13px] text-muted-foreground">
                <span>{YEARS_MIN} years · sooner</span>
                <span>{YEARS_MAX} years · later</span>
              </div>
              <p className="mt-4 text-muted-foreground">
                The sooner it arrives, the higher every supplier's risk. Move the slider to see how
                the picture changes.
              </p>
            </Panel>

            <Panel>
              <h2 className={sectionHeading}>Supplier network</h2>
              <p className="mt-1 text-muted-foreground">
                Arrows point from a supplier to the suppliers that rely on it. Select a supplier to
                see its details.
              </p>
              <div className="mt-5">
                <ClientOnly
                  fallback={
                    <div
                      style={{ height: mapHeight }}
                      className="flex items-center justify-center rounded-xs border border-border text-[13px] text-muted-foreground"
                    >
                      Loading the supplier map…
                    </div>
                  }
                >
                  <SupplierMap
                    suppliers={scored}
                    connections={activeConnections}
                    selectedId={selected.id}
                    onSelect={select}
                  />
                </ClientOnly>
              </div>
              <ul
                aria-label="Legend"
                className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-[13px] text-muted-foreground"
              >
                <li className="flex items-center gap-2">
                  <LegendDot band="low" /> Green = lower risk (below 40%)
                </li>
                <li className="flex items-center gap-2">
                  <LegendDot band="mid" /> Amber = moderate risk (40% to 64%)
                </li>
                <li className="flex items-center gap-2">
                  <LegendDot band="high" /> Red = high risk (65% or more)
                </li>
                <li className="flex items-center gap-2">
                  <LegendDot band="mid" /> Crisp = we are fairly sure
                </li>
                <li className="flex items-center gap-2">
                  <LegendDot band="mid" unsure /> Soft and dashed = we are not sure
                </li>
              </ul>
            </Panel>

            <Panel>
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <h2 className={sectionHeading}>What-if policy mandate</h2>
                  <p className="mt-1 text-[13px] text-muted-foreground">
                    Simulate requiring hybrid post-quantum encryption by a target year—watch the
                    map and residual risk shift.
                  </p>
                </div>
                {mandateScope !== "none" && (
                  <button
                    type="button"
                    onClick={() => setMandateScope("none")}
                    className="cursor-pointer text-[12px] font-medium text-primary underline underline-offset-4"
                  >
                    Turn off
                  </button>
                )}
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-2">
                  {(
                    [
                      { value: "none", label: "No mandate" },
                      { value: "tier1", label: "Tier 1" },
                      { value: "tier1_2", label: "Tier 1 & 2" },
                      { value: "all", label: "All tiers" },
                    ] as const
                  ).map((opt) => (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => setMandateScope(opt.value)}
                      className={`cursor-pointer rounded-full border px-3 py-1 text-[12px] font-medium transition-colors ${
                        mandateScope === opt.value
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-background text-foreground hover:border-primary"
                      }`}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-1.5 text-[12px]">
                  <span className="text-muted-foreground">By:</span>
                  {[2028, 2030, 2032].map((yr) => (
                    <button
                      key={yr}
                      type="button"
                      onClick={() => setMandateYear(yr)}
                      className={`cursor-pointer rounded-md border px-2.5 py-1 font-medium tabular-nums transition-colors ${
                        mandateYear === yr
                          ? "border-primary bg-accent text-primary"
                          : "border-border text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {yr}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="rounded-md border border-border bg-background/60 p-3">
                  <p className="text-[12px] text-muted-foreground">Moved to low risk</p>
                  <p className="mt-1 font-serif text-[26px] leading-none text-risk-low tabular-nums">
                    {mandateSim.summary.newlyProtected}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-background/60 p-3">
                  <p className="text-[12px] text-muted-foreground">Need hybrid bridge</p>
                  <p className="mt-1 font-serif text-[26px] leading-none text-warning-foreground tabular-nums">
                    {mandateSim.summary.bridgeNeeded}
                  </p>
                </div>
                <div className="rounded-md border border-border bg-background/60 p-3">
                  <p className="text-[12px] text-muted-foreground">Avg. network risk</p>
                  <p className="mt-1 font-serif text-[26px] leading-none text-primary tabular-nums">
                    {percent(mandateSim.summary.residualAvgRisk)}
                  </p>
                </div>
              </div>
            </Panel>
          </div>

          <div className="min-w-0">
            <DetailPanel
              supplier={selected}
              scored={scored}
              activeConnections={activeConnections}
              byId={byId}
              onSelect={select}
              hasAttestation={Boolean(attestations[selected.id])}
              onAttest={(supplierId, status, note) => {
                setAttestations((prev) => ({ ...prev, [supplierId]: { status, note } }));
                if (backendConnected) {
                  void submitAttestationToApi(supplierId, status, note)
                    .then(() => setLiveVersion((v) => v + 1))
                    .catch(() => {});
                }
              }}
              onResetAttestation={(supplierId) =>
                setAttestations((prev) => {
                  const next = { ...prev };
                  delete next[supplierId];
                  return next;
                })
              }
            />
          </div>
        </div>

        <div className="grid items-stretch gap-6 lg:grid-cols-2">
          <Panel>
            <h2 className={sectionHeading}>Top 5 things to do</h2>
            <p className="mt-1 text-muted-foreground">
              Highest risk first, with more weight where we are more sure.
            </p>
            <ol className="mt-4 border-b border-border">
              {top.map((s, index) => {
                const isSelected = s.id === selected.id;
                return (
                  <li key={s.id} className="border-t border-border">
                    <button
                      type="button"
                      onClick={() => select(s.id)}
                      aria-pressed={isSelected}
                      className={`grid w-full cursor-pointer grid-cols-[2rem_minmax(0,1fr)] gap-x-3 px-2 py-3.5 text-left transition-colors ${
                        isSelected ? "bg-accent" : "hover:bg-accent/50"
                      }`}
                    >
                      <span
                        aria-hidden
                        className={`font-serif text-[36px] leading-[0.9] ${
                          isSelected ? "text-primary" : "text-muted-foreground"
                        }`}
                      >
                        {index + 1}
                      </span>
                      <span className="min-w-0">
                        <span className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
                          <span className="font-semibold">{s.name}</span>
                          <RiskPill supplier={s} />
                          <ActionBadge label={ACTIONS[s.recommended_action].label} />
                        </span>
                        <span className="mt-1.5 block text-muted-foreground">{s.reason}</span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </Panel>

          <Panel>
            <h2 className={sectionHeading}>Ask next: what evidence to request first</h2>
            <p className="mt-1 text-muted-foreground">
              Missing data turned into a to-do list, ranked by how much each answer reduces
              uncertainty for the effort involved.
            </p>
            <ol className="mt-4 border-b border-border">
              {askNext.map((item, index) => {
                const isSelected = item.supplierId === selected.id;
                return (
                  <li key={item.supplierId} className="border-t border-border">
                    <button
                      type="button"
                      onClick={() => select(item.supplierId)}
                      aria-pressed={isSelected}
                      className={`grid w-full cursor-pointer grid-cols-[2rem_minmax(0,1fr)] gap-x-3 px-2 py-3.5 text-left transition-colors ${
                        isSelected ? "bg-accent" : "hover:bg-accent/50"
                      }`}
                    >
                      <span
                        aria-hidden
                        className={`font-serif text-[36px] leading-[0.9] ${
                          isSelected ? "text-primary" : "text-muted-foreground"
                        }`}
                      >
                        {index + 1}
                      </span>
                      <span className="min-w-0">
                        <span className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold">{item.supplierName}</span>
                          <span className="flex flex-wrap items-center gap-2 text-[13px]">
                            <span className="inline-flex items-center rounded-full border border-border px-2.5 py-0.5 text-muted-foreground">
                              {item.effort} effort
                            </span>
                            <span className="inline-flex items-center rounded-full border border-primary px-2.5 py-0.5 font-medium text-primary tabular-nums">
                              −{percent(item.expectedReduction)} uncertainty
                            </span>
                          </span>
                        </span>
                        <span className="mt-1.5 block text-muted-foreground">
                          Ask for: <span className="text-foreground">{item.evidence}</span>
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </Panel>
        </div>
      </main>

      <section
        aria-labelledby="assumptions-heading"
        className="mx-auto max-w-7xl px-4 pb-8 sm:px-6 lg:px-8"
      >
        <div className="border-t border-border pt-6">
          <div className="flex flex-wrap items-baseline justify-between gap-4">
            <div>
              <p className="text-[13px] font-medium text-primary">
                Transparency &amp; stress test
              </p>
              <h2 id="assumptions-heading" className="font-serif text-[28px] leading-tight">
                Assumptions &amp; sensitivity lab
              </h2>
              <p className="mt-1 max-w-2xl text-muted-foreground">
                Our numbers are transparent assumptions, not a black box. Adjust the weights below
                to see how they move the map and which Top-5 suppliers stay{" "}
                <span className="font-medium text-foreground">Stable</span> vs.{" "}
                <span className="font-medium text-foreground">Fragile</span>.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setAssumptions(DEFAULT_ASSUMPTIONS)}
              className="cursor-pointer rounded-full border border-border bg-card px-3.5 py-1.5 text-[13px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
            >
              Reset defaults
            </button>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Panel className="bg-card/90">
              <h3 className={sectionHeading}>Editable model assumptions</h3>
              <p className="mt-1 text-[13px] text-muted-foreground">
                Changes update the map, Top-5 list, and Ask-next rankings immediately.
              </p>

              <div className="mt-5 space-y-5">
                <div>
                  <div className="flex items-baseline justify-between gap-3 text-[14px]">
                    <label htmlFor="cw-slider" className="font-medium">
                      Confidence weight
                    </label>
                    <span className="font-serif text-[22px] text-primary tabular-nums">
                      {Math.round(assumptions.confidenceWeight * 100)}%
                    </span>
                  </div>
                  <input
                    id="cw-slider"
                    type="range"
                    min={0}
                    max={80}
                    step={5}
                    value={Math.round(assumptions.confidenceWeight * 100)}
                    onChange={(e) =>
                      setAssumptions((prev) => ({
                        ...prev,
                        confidenceWeight: Number(e.target.value) / 100,
                      }))
                    }
                    className="year-slider mt-2"
                  />
                  <p className="mt-1 text-[12px] text-muted-foreground">
                    How strongly high-confidence suppliers outrank uncertain ones in the Top 5.
                  </p>
                </div>

                <div>
                  <div className="flex items-baseline justify-between gap-3 text-[14px]">
                    <label htmlFor="slope-slider" className="font-medium">
                      Timeline sensitivity
                    </label>
                    <span className="font-serif text-[22px] text-primary tabular-nums">
                      {(assumptions.timelineSlope * 100).toFixed(1)}% / yr
                    </span>
                  </div>
                  <input
                    id="slope-slider"
                    type="range"
                    min={5}
                    max={30}
                    step={1}
                    value={Math.round(assumptions.timelineSlope * 1000)}
                    onChange={(e) =>
                      setAssumptions((prev) => ({
                        ...prev,
                        timelineSlope: Number(e.target.value) / 1000,
                      }))
                    }
                    className="year-slider mt-2"
                  />
                  <p className="mt-1 text-[12px] text-muted-foreground">
                    How fast risk rises for each year earlier a quantum computer arrives.
                  </p>
                </div>

                <div>
                  <div className="flex items-baseline justify-between gap-3 text-[14px]">
                    <label htmlFor="tau-slider" className="font-medium">
                      Calibration exponent (τ)
                    </label>
                    <span className="font-serif text-[22px] text-primary tabular-nums">
                      {assumptions.tau.toFixed(1)}
                    </span>
                  </div>
                  <input
                    id="tau-slider"
                    type="range"
                    min={10}
                    max={25}
                    step={1}
                    value={Math.round(assumptions.tau * 10)}
                    onChange={(e) =>
                      setAssumptions((prev) => ({
                        ...prev,
                        tau: Number(e.target.value) / 10,
                      }))
                    }
                    className="year-slider mt-2"
                  />
                  <p className="mt-1 text-[12px] text-muted-foreground">
                    Sharpens high-risk scores (2.0 was calibrated on synthetic worlds).
                  </p>
                </div>

                <div>
                  <div className="flex items-baseline justify-between gap-3 text-[14px]">
                    <label htmlFor="perturb-slider" className="font-medium">
                      Stress-test band
                    </label>
                    <span className="font-serif text-[22px] text-primary tabular-nums">
                      ±{assumptions.perturbationPct}%
                    </span>
                  </div>
                  <input
                    id="perturb-slider"
                    type="range"
                    min={10}
                    max={50}
                    step={5}
                    value={assumptions.perturbationPct}
                    onChange={(e) =>
                      setAssumptions((prev) => ({
                        ...prev,
                        perturbationPct: Number(e.target.value),
                      }))
                    }
                    className="year-slider mt-2"
                  />
                  <p className="mt-1 text-[12px] text-muted-foreground">
                    How far we shake priors and weights when testing ranking stability.
                  </p>
                </div>
              </div>
            </Panel>

            <Panel>
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <div>
                  <h3 className={sectionHeading}>Top-5 stability check</h3>
                  <p className="mt-1 text-[13px] text-muted-foreground">
                    Share of Top-5 suppliers that stay in the Top 5 under ±
                    {assumptions.perturbationPct}% assumption shifts.
                  </p>
                </div>
                <div className="text-right">
                  <span className="font-serif text-[36px] leading-none text-primary tabular-nums">
                    {percent(sensitivity.stableShare)}
                  </span>
                  <p className="text-[12px] text-muted-foreground">
                    {sensitivity.stableCount} of {sensitivity.totalCount} stable
                  </p>
                </div>
              </div>

              <div
                aria-hidden
                className="mt-4 flex h-2 w-full overflow-hidden rounded-full bg-border"
              >
                <div
                  className="risk-fill h-full bg-risk-low"
                  style={{ width: percent(sensitivity.stableShare) }}
                />
              </div>

              <ol className="mt-5 divide-y divide-border border-y border-border">
                {sensitivity.items.map((item, idx) => {
                  const isStable = item.status === "Stable";
                  return (
                    <li key={item.supplier.id}>
                      <button
                        type="button"
                        onClick={() => select(item.supplier.id)}
                        className="flex w-full cursor-pointer items-center justify-between gap-3 px-2 py-3 text-left transition-colors hover:bg-accent/50"
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <span className="font-serif text-[22px] leading-none text-muted-foreground">
                            {idx + 1}
                          </span>
                          <div className="min-w-0">
                            <p className="truncate font-medium text-foreground">
                              {item.supplier.name}
                            </p>
                            <p className="text-[12px] text-muted-foreground tabular-nums">
                              Stays in Top 5 in {percent(item.stayRate)} of runs
                            </p>
                          </div>
                        </div>
                        <span
                          className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-[12px] font-medium ${
                            isStable
                              ? "border-risk-low text-risk-low"
                              : "border-dashed border-risk-mid text-warning-foreground"
                          }`}
                        >
                          {item.status}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ol>

              <p className="mt-4 text-[13px] text-muted-foreground">
                <span className="font-medium text-foreground">Why we show weak points:</span>{" "}
                Fragile suppliers sit near the Top-5 cutoff—getting one extra piece of evidence from
                them can flip their rank.
              </p>
            </Panel>
          </div>
        </div>
      </section>

      <section
        aria-labelledby="benchmark-heading"
        className="mx-auto max-w-7xl px-4 pb-10 sm:px-6 lg:px-8"
      >
        <div className="border-t border-border pt-6">
          <div className="flex flex-wrap items-baseline justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h2 id="benchmark-heading" className="font-serif text-[28px] leading-tight">
                  Does it actually rank better?
                </h2>
                <span className="inline-flex items-center rounded-full border border-warning-border px-2.5 py-0.5 text-[12px] font-medium text-warning-foreground">
                  {snapshot.benchmarkCurve
                    ? "Person B benchmark (synthetic worlds)"
                    : "Synthetic benchmark placeholder"}
                </span>
              </div>
              <p className="mt-1 max-w-3xl text-muted-foreground">
                Top-k recall against known ground truth as partner evidence grows from 0% to 100%.
                The 40% mark is anchored to our v2 reference run; the rest of the curve is a
                placeholder until Person B's benchmark JSON is wired in.
              </p>
            </div>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
            <Panel>
              <h3 className={sectionHeading}>Ranking accuracy vs. evidence coverage</h3>
              <p className="mt-1 text-[13px] text-muted-foreground">
                Even with sparse data (40% coverage), our method beats criticality-only and
                scan-flag baselines.
              </p>
              <div className="mt-4">
                <ClientOnly
                  fallback={
                    <div className="flex h-[300px] items-center justify-center rounded-xs border border-border text-[13px] text-muted-foreground">
                      Loading benchmark chart…
                    </div>
                  }
                >
                  <BenchmarkChart data={snapshot.benchmarkCurve} />
                </ClientOnly>
              </div>
            </Panel>

            <Panel>
              <h3 className={sectionHeading}>When the real world drifts from assumptions</h3>
              <p className="mt-1 text-[13px] text-muted-foreground">
                Non-circular test at 40% coverage (from v2 plan, synthetic worlds): public scans
                decouple and some partners over-claim.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full border-collapse text-left text-[13px]">
                  <thead>
                    <tr className="border-b border-border text-muted-foreground">
                      <th className="py-2 pr-3 font-medium">World mismatch</th>
                      <th className="py-2 px-3 font-medium">Our method</th>
                      <th className="py-2 pl-3 font-medium">Scan flag</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border tabular-nums">
                    <tr>
                      <td className="py-2.5 pr-3 font-medium">Matched</td>
                      <td className="py-2.5 px-3 font-semibold text-risk-low">65.1%</td>
                      <td className="py-2.5 pl-3 text-muted-foreground">34.4%</td>
                    </tr>
                    <tr>
                      <td className="py-2.5 pr-3 font-medium">Moderate</td>
                      <td className="py-2.5 px-3 font-semibold text-risk-low">63.9%</td>
                      <td className="py-2.5 pl-3 text-muted-foreground">29.4%</td>
                    </tr>
                    <tr>
                      <td className="py-2.5 pr-3 font-medium">Severe</td>
                      <td className="py-2.5 px-3 font-semibold text-risk-low">62.5%</td>
                      <td className="py-2.5 pl-3 text-muted-foreground">24.6%</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <p className="mt-4 text-[13px] text-muted-foreground">
                <span className="font-medium text-foreground">Honest takeaway:</span> Recall of
                62%–65% at 40% coverage still misses some high-risk partners—which is exactly why{" "}
                <span className="font-medium text-foreground">Ask next</span> tells you what to
                verify first.
              </p>
            </Panel>
          </div>
        </div>
      </section>
    </div>
  );
}
