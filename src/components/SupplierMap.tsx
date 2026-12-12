import { useEffect, useMemo, useRef, useState } from "react";
import ReactFlow, {
  Background,
  BackgroundVariant,
  Handle,
  Position,
  type Edge,
  type Node,
  type NodeProps,
} from "reactflow";
import "reactflow/dist/style.css";

import { AnimatedPercent } from "@/components/AnimatedPercent";
import { percent, type Connection, type ScoredSupplier } from "@/lib/risk";

interface SupplierNodeData {
  supplier: ScoredSupplier;
  selected: boolean;
  width: number;
  onSelect: (id: string) => void;
}

const CIRCLE = 60;
const HEADER = 48;
const INSET = 12;
// Tier 3 appears first, then tier 2, then tier 1: about 800ms in total.
const INTRO_DELAY: Record<number, number> = { 3: 0, 2: 240, 1: 480 };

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
    <div
      style={{ width, animationDelay: `${INTRO_DELAY[supplier.tier] ?? 0}ms` }}
      className="node-intro relative"
    >
      <Handle
        type="target"
        position={Position.Left}
        isConnectable={false}
        style={{ ...hiddenHandle, left: `calc(50% - ${CIRCLE / 2 + 6}px)` }}
      />
      <button
        type="button"
        onClick={() => onSelect(supplier.id)}
        aria-pressed={selected}
        aria-label={`${supplier.name}, tier ${supplier.tier}, risk ${percent(supplier.adjusted)}${
          supplier.unsure ? ", we are not sure" : ""
        }`}
        className="risk-node-button pointer-events-auto flex w-full cursor-pointer flex-col items-center gap-2 pb-1"
      >
        <span
          className={`risk-node flex items-center justify-center rounded-full border font-serif text-2xl leading-none ${
            supplier.unsure ? "border-dashed" : "orb-3d border-solid"
          }`}
          style={{
            width: CIRCLE,
            height: CIRCLE,
            borderColor: color,
            // Uncertain readings look diffused: a faded fill, a dashed ring and a soft halo.
            background: supplier.unsure
              ? `color-mix(in oklab, ${color} 35%, var(--card))`
              : color,
            ...(supplier.unsure
              ? { boxShadow: `0 0 14px 3px color-mix(in oklab, ${color} 35%, transparent)` }
              : {}),
            color: supplier.unsure ? "var(--foreground)" : `var(--risk-${supplier.band}-foreground)`,
            ...(selected ? { outline: "2px solid var(--foreground)", outlineOffset: 4 } : {}),
          }}
        >
          <AnimatedPercent value={supplier.adjusted} />
        </span>
        <span
          className={`text-center text-xs leading-snug ${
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
        style={{ ...hiddenHandle, left: `calc(50% + ${CIRCLE / 2 + 6}px)` }}
      />
    </div>
  );
}

function ColumnLabel({ data }: NodeProps<{ label: string; width: number }>) {
  return (
    <div
      style={{ width: data.width }}
      className="text-center text-[13px] text-muted-foreground"
    >
      {data.label}
    </div>
  );
}

const nodeTypes = { supplier: SupplierNode, columnLabel: ColumnLabel };
const edgeTypes = {};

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
  const rowGap = suppliers.length > 20 ? 96 : narrow ? 128 : 116;
  const nodeWidth = Math.max(88, Math.min(168, Math.floor((width - 2 * INSET) / 3) - 6));
  const maxRows = Math.max(
    ...[1, 2, 3].map((tier) => suppliers.filter((s) => s.tier === tier).length),
  );
  const height = HEADER + maxRows * rowGap + INSET;

  const { nodes, edges } = useMemo(() => {
    const pad = nodeWidth / 2 + INSET;
    // Tier 3 on the left, tier 2 in the middle, tier 1 on the right.
    const centre: Record<number, number> = { 3: pad, 2: width / 2, 1: width - pad };
    const nodes: Node[] = [];
    for (const tier of [3, 2, 1]) {
      const x = (centre[tier] ?? 0) - nodeWidth / 2;
      nodes.push({
        id: `label-${tier}`,
        type: "columnLabel",
        position: { x, y: 14 },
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
    const edges: Edge[] = connections.map((c) => {
      const active = c.source_id === selectedId || c.target_id === selectedId;
      return {
        id: `${c.source_id}-${c.target_id}`,
        source: c.source_id,
        target: c.target_id,
        markerEnd: "pq-arrow",
        style: {
          stroke: active ? "var(--map-edge-active)" : "var(--map-edge)",
          strokeWidth: active ? 2 : 1.25,
          opacity: active ? 1 : 0.3,
        },
      };
    });
    return { nodes, edges };
  }, [suppliers, connections, selectedId, onSelect, width, nodeWidth, rowGap, maxRows]);

  return (
    <div
      ref={wrapper}
      style={{ height }}
      className="map-intro relative w-full overflow-hidden rounded-xs border border-border"
    >
      <svg aria-hidden className="absolute h-0 w-0">
        <defs>
          {/* The arrowhead takes the colour of its line, so it fades with it. */}
          <marker
            id="pq-arrow"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerUnits="userSpaceOnUse"
            markerWidth="7"
            markerHeight="7"
            orient="auto-start-reverse"
          >
            <path d="M0 1L10 5L0 9z" fill="context-stroke" />
          </marker>
        </defs>
      </svg>
      {width > 0 && (
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          edgeTypes={edgeTypes}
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
        >
          <Background variant={BackgroundVariant.Lines} gap={29} lineWidth={1} />
        </ReactFlow>
      )}
    </div>
  );
}
