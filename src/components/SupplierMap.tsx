import { useEffect, useMemo, useRef, useState } from "react";
import ReactFlow, { Handle, Position, type Edge, type Node, type NodeProps } from "reactflow";
import "reactflow/dist/style.css";

import { percent, type Connection, type ScoredSupplier } from "@/lib/risk";

interface SupplierNodeData {
  supplier: ScoredSupplier;
  selected: boolean;
  width: number;
  onSelect: (id: string) => void;
}

const CIRCLE = 56;
const HEADER = 40;

const hiddenHandle = {
  opacity: 0,
  width: 1,
  height: 1,
  minWidth: 0,
  minHeight: 0,
  border: 0,
  top: CIRCLE / 2,
  pointerEvents: "none",
} as const;

function SupplierNode({ data }: NodeProps<SupplierNodeData>) {
  const { supplier, selected, width, onSelect } = data;
  const color = `var(--risk-${supplier.band})`;
  return (
    <div style={{ width }} className="relative">
      <Handle
        type="target"
        position={Position.Left}
        isConnectable={false}
        style={{ ...hiddenHandle, left: `calc(50% - ${CIRCLE / 2 + 3}px)` }}
      />
      <button
        type="button"
        onClick={() => onSelect(supplier.id)}
        aria-pressed={selected}
        aria-label={`${supplier.name}, tier ${supplier.tier}, risk ${percent(supplier.adjusted)}${
          supplier.unsure ? ", we are not sure" : ""
        }`}
        className="group pointer-events-auto flex w-full cursor-pointer flex-col items-center gap-1.5 rounded-lg pb-1 outline-hidden"
      >
        <span
          className={`flex items-center justify-center rounded-full border-2 font-mono text-sm font-semibold transition-shadow group-focus-visible:ring-3 group-focus-visible:ring-ring group-focus-visible:ring-offset-2 group-focus-visible:ring-offset-card ${
            supplier.unsure ? "border-dashed" : "border-solid"
          } ${selected ? "ring-3 ring-foreground ring-offset-2 ring-offset-card" : "group-hover:ring-3 group-hover:ring-border"}`}
          style={{
            width: CIRCLE,
            height: CIRCLE,
            borderColor: color,
            background: supplier.unsure
              ? `color-mix(in oklab, ${color} 35%, transparent)`
              : color,
            color: supplier.unsure ? "var(--foreground)" : `var(--risk-${supplier.band}-foreground)`,
          }}
        >
          {percent(supplier.adjusted)}
        </span>
        <span
          className={`text-center text-[11px] leading-tight sm:text-xs ${
            selected ? "font-semibold text-foreground" : "text-muted-foreground"
          }`}
        >
          {supplier.name}
        </span>
      </button>
      <Handle
        type="source"
        position={Position.Right}
        isConnectable={false}
        style={{ ...hiddenHandle, left: `calc(50% + ${CIRCLE / 2 + 3}px)` }}
      />
    </div>
  );
}

function ColumnLabel({ data }: NodeProps<{ label: string; width: number }>) {
  return (
    <div
      style={{ width: data.width }}
      className="text-center text-xs font-semibold tracking-wide text-muted-foreground"
    >
      {data.label}
    </div>
  );
}

const nodeTypes = { supplier: SupplierNode, columnLabel: ColumnLabel };

interface Props {
  suppliers: ScoredSupplier[];
  connections: Connection[];
  selectedId: string;
  onSelect: (id: string) => void;
}

export default function SupplierMap({ suppliers, connections, selectedId, onSelect }: Props) {
  const wrapper = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const el = wrapper.current;
    if (!el) return;
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) setWidth(Math.floor(entry.contentRect.width));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const narrow = width < 520;
  const rowGap = narrow ? 122 : 108;
  const nodeWidth = Math.max(88, Math.min(168, Math.floor((width - 8) / 3) - 6));
  const maxRows = Math.max(
    ...[1, 2, 3].map((tier) => suppliers.filter((s) => s.tier === tier).length),
  );
  const height = HEADER + maxRows * rowGap;

  const { nodes, edges } = useMemo(() => {
    const pad = nodeWidth / 2 + 4;
    // Tier 3 on the left, tier 2 in the middle, tier 1 on the right.
    const centre: Record<number, number> = { 3: pad, 2: width / 2, 1: width - pad };
    const nodes: Node[] = [];
    for (const tier of [3, 2, 1]) {
      const x = (centre[tier] ?? 0) - nodeWidth / 2;
      nodes.push({
        id: `label-${tier}`,
        type: "columnLabel",
        position: { x, y: 4 },
        data: { label: `Tier ${tier}`, width: nodeWidth },
        selectable: false,
        draggable: false,
      });
      const column = suppliers.filter((s) => s.tier === tier);
      const offset = ((maxRows - column.length) * rowGap) / 2;
      column.forEach((supplier, row) => {
        nodes.push({
          id: supplier.id,
          type: "supplier",
          position: { x, y: HEADER + offset + row * rowGap },
          data: {
            supplier,
            selected: supplier.id === selectedId,
            width: nodeWidth,
            onSelect,
          } satisfies SupplierNodeData,
        });
      });
    }
    const isActive = (c: Connection) => c.source_id === selectedId || c.target_id === selectedId;
    // Highlighted arrows are drawn last so they sit above the others, but still behind the circles.
    const ordered = [...connections].sort((x, y) => Number(isActive(x)) - Number(isActive(y)));
    const edges: Edge[] = ordered.map((c) => {
      const active = isActive(c);
      return {
        id: `${c.source_id}-${c.target_id}`,
        source: c.source_id,
        target: c.target_id,
        markerEnd: active ? "pq-arrow-active" : "pq-arrow-muted",
        style: {
          stroke: active ? "var(--map-edge-active)" : "var(--map-edge)",
          strokeWidth: active ? 2.25 : 1.25,
        },
      };
    });
    return { nodes, edges };
  }, [suppliers, connections, selectedId, onSelect, width, nodeWidth, rowGap, maxRows]);

  return (
    <div ref={wrapper} style={{ height }} className="relative w-full">
      <svg aria-hidden className="absolute h-0 w-0">
        <defs>
          {(["muted", "active"] as const).map((kind) => (
            <marker
              key={kind}
              id={`pq-arrow-${kind}`}
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth={kind === "active" ? 5 : 7}
              markerHeight={kind === "active" ? 5 : 7}
              orient="auto-start-reverse"
            >
              <path
                d="M0 0L10 5L0 10z"
                style={{ fill: kind === "active" ? "var(--map-edge-active)" : "var(--map-edge)" }}
              />
            </marker>
          ))}
        </defs>
      </svg>
      {width > 0 && (
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          defaultViewport={{ x: 0, y: 0, zoom: 1 }}
          nodesDraggable={false}
          nodesConnectable={false}
          nodesFocusable={false}
          edgesFocusable={false}
          elementsSelectable={false}
          panOnDrag={false}
          panOnScroll={false}
          zoomOnScroll={false}
          zoomOnPinch={false}
          zoomOnDoubleClick={false}
          preventScrolling={false}
          proOptions={{ hideAttribution: true }}
        />
      )}
    </div>
  );
}
