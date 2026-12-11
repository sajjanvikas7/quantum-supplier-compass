import { ClientOnly, createFileRoute } from "@tanstack/react-router";
import { lazy, useCallback, useMemo, useState, type ReactNode } from "react";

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

const focusRing =
  "outline-hidden focus-visible:ring-3 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-card";

function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section
      className={`rounded-xl border border-border bg-card p-5 text-card-foreground shadow-card sm:p-6 ${className}`}
    >
      {children}
    </section>
  );
}

function RiskPill({ supplier }: { supplier: ScoredSupplier }) {
  const color = `var(--risk-${supplier.band})`;
  return (
    <span
      className={`inline-flex h-7 w-14 shrink-0 items-center justify-center rounded-full border-2 font-mono text-xs font-semibold ${
        supplier.unsure ? "border-dashed" : "border-solid"
      }`}
      style={{
        borderColor: color,
        background: supplier.unsure ? `color-mix(in oklab, ${color} 35%, transparent)` : color,
        color: supplier.unsure ? "var(--foreground)" : `var(--risk-${supplier.band}-foreground)`,
      }}
    >
      {percent(supplier.adjusted)}
    </span>
  );
}

function ActionBadge({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center rounded-full bg-accent px-2.5 py-0.5 text-xs font-medium text-accent-foreground">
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
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-medium">{label}</span>
        <span className="text-muted-foreground">
          <span className="font-mono font-semibold text-foreground">{percent(value)}</span>
          {" · "}
          {note}
        </span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div
          className="h-full rounded-full transition-[width] duration-300"
          style={{ width: percent(value), background: color }}
        />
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
  if (items.length === 0) return <p className="mt-2 text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className="mt-2 flex flex-wrap gap-2">
      {items.map((s) => (
        <li key={s.id}>
          <button
            type="button"
            onClick={() => onSelect(s.id)}
            className={`inline-flex items-center gap-2 rounded-full border border-border bg-background px-3 py-1 text-left text-sm transition-colors hover:bg-accent ${focusRing}`}
          >
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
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
      className={`inline-block h-4 w-4 shrink-0 rounded-full border-2 ${unsure ? "border-dashed" : "border-solid"}`}
      style={{
        borderColor: color,
        background: unsure ? `color-mix(in oklab, ${color} 35%, transparent)` : color,
      }}
    />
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
  const action = ACTIONS[selected.recommended_action];
  const mapHeight = 5 * 108 + 40;

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex max-w-7xl items-start justify-between gap-4 px-4 py-6 sm:px-6 lg:px-8">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{TITLE}</h1>
              <span className="inline-flex items-center rounded-full border border-warning-border bg-warning px-2.5 py-0.5 text-xs font-medium text-warning-foreground">
                Synthetic demo data
              </span>
            </div>
            <p className="mt-2 max-w-3xl text-base text-muted-foreground">{DESCRIPTION}</p>
          </div>
          <ThemeToggle />
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] lg:px-8 lg:py-8">
        <div className="flex min-w-0 flex-col gap-6">
          <Card>
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <label htmlFor="years" className="text-base font-medium sm:text-lg">
                A quantum computer that can break today's encryption arrives in{" "}
                <span className="font-mono font-semibold text-primary">{years}</span> years
              </label>
              <span
                data-testid="outlook"
                className="inline-flex items-center rounded-full bg-secondary px-3 py-1 text-sm font-medium text-secondary-foreground"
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
              className="mt-5 h-2 w-full cursor-pointer accent-primary"
            />
            <div className="mt-2 flex justify-between text-xs text-muted-foreground">
              <span>{YEARS_MIN} years · sooner</span>
              <span>{YEARS_MAX} years · later</span>
            </div>
            <p className="mt-3 text-sm text-muted-foreground">
              The sooner it arrives, the higher every supplier's risk. Move the slider to see how the
              picture changes.
            </p>
          </Card>

          <Card>
            <h2 className="text-lg font-semibold">Supplier network</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Arrows point from a supplier to the suppliers that rely on it. Select a supplier to
              see its details.
            </p>
            <div className="mt-4">
              <ClientOnly
                fallback={
                  <div
                    style={{ height: mapHeight }}
                    className="flex items-center justify-center rounded-lg bg-muted text-sm text-muted-foreground"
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
              className="mt-4 flex flex-wrap gap-x-5 gap-y-2 border-t border-border pt-4 text-sm text-muted-foreground"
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
                <LegendDot band="mid" /> Solid = we are fairly sure
              </li>
              <li className="flex items-center gap-2">
                <LegendDot band="mid" unsure /> Faded and dashed = we are not sure
              </li>
            </ul>
          </Card>
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          <Card>
            <h2 className="text-lg font-semibold">Top 5 things to do</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Highest risk first, with more weight where we are more sure.
            </p>
            <ol className="mt-4 flex flex-col gap-2">
              {top.map((s) => {
                const isSelected = s.id === selected.id;
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => select(s.id)}
                      aria-pressed={isSelected}
                      className={`grid w-full grid-cols-[auto_minmax(0,1fr)] gap-x-3 rounded-lg border p-3 text-left transition-colors ${focusRing} ${
                        isSelected
                          ? "border-primary bg-accent"
                          : "border-border bg-background hover:bg-accent/60"
                      }`}
                    >
                      <RiskPill supplier={s} />
                      <span className="min-w-0">
                        <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                          <span className="font-medium">{s.name}</span>
                          <ActionBadge label={ACTIONS[s.recommended_action].label} />
                        </span>
                        <span className="mt-1 block text-sm text-muted-foreground">{s.reason}</span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          </Card>

          <Card>
            <div aria-live="polite">
              <p className="text-sm font-medium text-muted-foreground">Supplier detail</p>
              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1">
                <h2 className="text-xl font-semibold" data-testid="detail-name">
                  {selected.name}
                </h2>
                <span className="inline-flex items-center rounded-full border border-border px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
                  Tier {selected.tier}
                </span>
              </div>
            </div>

            <div className="mt-5 flex flex-col gap-4">
              <Bar
                label="Risk"
                value={selected.adjusted}
                color={`var(--risk-${selected.band})`}
                note={BAND_WORD[selected.band]}
              />
              <Bar
                label="How sure we are"
                value={selected.confidence}
                color="var(--primary)"
                note={confidenceWord(selected.confidence)}
              />
            </div>

            <p className="mt-5 text-sm leading-relaxed">{selected.reason}</p>

            <h3 className="mt-5 text-sm font-semibold">What we still do not know</h3>
            {selected.missing_evidence.length > 0 ? (
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                {selected.missing_evidence.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-muted-foreground">Nothing outstanding.</p>
            )}

            <div className="mt-5 rounded-lg bg-muted p-4">
              <h3 className="text-sm font-semibold">Recommended action</h3>
              <p className="mt-2">
                <ActionBadge label={action.label} />
              </p>
              <p className="mt-2 text-sm text-muted-foreground">{action.explanation}</p>
            </div>

            <h3 className="mt-5 text-sm font-semibold">
              If this supplier lags, these are affected
            </h3>
            <Chips
              ids={affectedBy(selected.id, connections)}
              byId={byId}
              onSelect={select}
              empty="No other supplier on the map relies on this one."
            />

            <h3 className="mt-5 text-sm font-semibold">This supplier relies on</h3>
            <Chips
              ids={reliesOn(selected.id, connections)}
              byId={byId}
              onSelect={select}
              empty="No other supplier on the map."
            />
          </Card>
        </div>
      </main>
    </div>
  );
}
