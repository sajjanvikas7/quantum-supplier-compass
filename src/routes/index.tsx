import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import {
  lazy,
  useCallback,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { AnimatedPercent } from "@/components/AnimatedPercent";

import { ThemeToggle } from "@/components/ThemeToggle";
import {
  ACTIONS,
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
  scoreSuppliers,
  suppliers,
  topPriorities,
  type RiskBand,
  type ScoredSupplier,
} from "@/lib/risk";

const SupplierMap = lazy(() => import("@/components/SupplierMap"));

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
      className={`rounded-md border border-border bg-card p-5 text-card-foreground sm:p-6 ${className}`}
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
  byId,
  onSelect,
  ghost = false,
}: {
  supplier: ScoredSupplier;
  byId: Map<string, ScoredSupplier>;
  onSelect: (id: string) => void;
  ghost?: boolean;
}) {
  const action = ACTIONS[supplier.recommended_action];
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

      <div className="mt-6 border-t border-border pt-5">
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

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">Recommended action</h3>
        <p className="mt-3">
          <ActionBadge label={action.label} />
        </p>
        <p className="mt-2 text-muted-foreground">{action.explanation}</p>
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">If this supplier lags, these are affected</h3>
        <Chips
          ids={affectedBy(supplier.id, connections)}
          byId={byId}
          onSelect={onSelect}
          empty="No other supplier on the map relies on this one."
        />
      </div>

      <div className="mt-5 border-t border-border pt-5">
        <h3 className="font-semibold">This supplier relies on</h3>
        <Chips
          ids={reliesOn(supplier.id, connections)}
          byId={byId}
          onSelect={onSelect}
          empty="No other supplier on the map."
        />
      </div>
    </>
  );
}

/** Shows the selected supplier; the previous one fades out on top while the new one fades in. */
function DetailPanel({
  supplier,
  byId,
  onSelect,
}: {
  supplier: ScoredSupplier;
  byId: Map<string, ScoredSupplier>;
  onSelect: (id: string) => void;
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
          <DetailContent supplier={supplier} byId={byId} onSelect={onSelect} />
        </div>
        {leaving && (
          <div
            key={`leaving-${leaving.id}`}
            aria-hidden
            inert
            className="detail-leave pointer-events-none absolute inset-0 overflow-hidden bg-card"
          >
            <DetailContent supplier={leaving} byId={byId} onSelect={onSelect} ghost />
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

  const scored = useMemo(() => scoreSuppliers(suppliers, years), [years]);
  const byId = useMemo(() => new Map(scored.map((s) => [s.id, s])), [scored]);
  const top = useMemo(() => topPriorities(scored), [scored]);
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
            </div>
            <p className="mt-3 max-w-2xl text-muted-foreground">{DESCRIPTION}</p>
          </div>
          <div className="pt-2">
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-8 px-4 py-8 sm:px-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:px-8">
        <div className="flex min-w-0 flex-col gap-8">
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
              The sooner it arrives, the higher every supplier's risk. Move the slider to see how the
              picture changes.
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
                  connections={connections}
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
        </div>

        <div className="flex min-w-0 flex-col gap-8">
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
                      className={`grid w-full cursor-pointer grid-cols-[2rem_minmax(0,1fr)] gap-x-3 px-2 py-4 text-left transition-colors ${
                        isSelected ? "bg-accent" : "hover:bg-accent/50"
                      }`}
                    >
                      <span
                        aria-hidden
                        className={`font-serif text-[40px] leading-[0.9] ${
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

          <DetailPanel supplier={selected} byId={byId} onSelect={select} />
        </div>
      </main>
    </div>
  );
}
