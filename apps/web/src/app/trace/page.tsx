"use client";

import React, { useCallback, useEffect, useState } from "react";
import { GitBranch, History, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import type { AuditEventRecord, KarmaTask } from "@/lib/types";

const NODE_COLORS: Record<string, string> = {
  task: "#32D6BE",
  protocol: "#5B8CFF",
  step: "#9AA9BA",
  observation: "#22C55E",
  validation_rule: "#5B8CFF",
  contradiction: "#EF4444",
  escalation: "#F59E0B",
  review: "#22C55E",
};

interface GraphNode {
  id: string;
  type: string;
  label: string;
  [key: string]: unknown;
}

interface PositionedNode extends GraphNode {
  x: number;
  y: number;
}

export default function KarmaTracePage() {
  const [tasks, setTasks] = useState<KarmaTask[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string>("");
  const [graph, setGraph] = useState<{ nodes: GraphNode[]; edges: Record<string, string>[] }>({ nodes: [], edges: [] });
  const [audits, setAudits] = useState<AuditEventRecord[]>([]);
  const [nodeFilter, setNodeFilter] = useState<string>("all");
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);

  const loadGraph = useCallback(async (taskId: string) => {
    const res = await apiFetch<{ graph: { nodes: GraphNode[]; edges: Record<string, string>[] }; audit_events: AuditEventRecord[] }>(
      `/tasks/${taskId}/graph`
    );
    setGraph(res.graph);
    setAudits(res.audit_events);
  }, []);

  useEffect(() => {
    (async () => {
      if (!getSavedSession()) {
        try {
          await loginDemoRole("reviewer@karma-demo.local");
        } catch {
          return;
        }
      }
      try {
        const res = await apiFetch<{ tasks: KarmaTask[] }>("/tasks");
        setTasks(res.tasks);
        if (res.tasks.length > 0) {
          setSelectedTaskId(res.tasks[0].id);
          await loadGraph(res.tasks[0].id);
        }
      } catch {
        // handled cleanly in UI
      }
    })();
  }, [loadGraph]);

  const filteredNodes = graph.nodes.filter((n) => nodeFilter === "all" || n.type.includes(nodeFilter));
  const visibleIds = new Set(filteredNodes.map((n) => n.id));
  const visibleEdges = graph.edges.filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target));

  // Deterministic layered layout coordinates inside 820x420 SVG viewport
  const positioned: PositionedNode[] = filteredNodes.map((n, idx) => {
    const col = idx % 4;
    const row = Math.floor(idx / 4);
    return { ...n, x: 105 + col * 200, y: 65 + row * 95 };
  });
  const posById: Record<string, PositionedNode> = Object.fromEntries(positioned.map((n) => [n.id, n]));

  return (
    <AppShell
      title="KARMA Trace — Evidence Knowledge Graph & Audit Replay"
      subtitle="Field-to-source provenance, correction lineage, and SHA-256 hash-chained audit trail"
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Select task for trace"
              value={selectedTaskId}
              onChange={(e) => {
                setSelectedTaskId(e.target.value);
                loadGraph(e.target.value);
              }}
              className="min-h-[42px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-sm"
            >
              {tasks.map((t) => (
                <option key={t.id} value={t.id}>{t.task_code} — {t.title}</option>
              ))}
            </select>

            <select
              aria-label="Filter graph node types"
              value={nodeFilter}
              onChange={(e) => setNodeFilter(e.target.value)}
              className="min-h-[42px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-sm"
            >
              <option value="all">All Nodes ({graph.nodes.length})</option>
              <option value="evidence">Evidence Items</option>
              <option value="observation">Extracted Observations</option>
              <option value="validation">Validation Rules</option>
              <option value="contradiction">Contradictions</option>
            </select>
          </div>
          <span className="font-mono-tech text-xs text-[var(--text-secondary)]">
            {filteredNodes.length} nodes · {visibleEdges.length} edges
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Interactive Evidence Graph */}
          <div className="lg:col-span-8 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
                <GitBranch className="h-4 w-4 text-[var(--accent-primary)]" />
                Persisted Evidence Knowledge Graph
              </h2>
              <span className="text-xs text-[var(--text-secondary)]">Click any node to inspect provenance</span>
            </div>

            <div className="overflow-x-auto rounded-lg border border-[var(--border-default)] bg-[#080D14]">
              <svg viewBox="0 0 840 440" className="w-full min-w-[640px] h-[420px]">
                {visibleEdges.map((edge, i) => {
                  const s = posById[edge.source];
                  const t = posById[edge.target];
                  if (!s || !t) return null;
                  const isConflict = edge.type === "CONTRADICTS";
                  return (
                    <g key={i}>
                      <line
                        x1={s.x}
                        y1={s.y}
                        x2={t.x}
                        y2={t.y}
                        stroke={isConflict ? "#EF4444" : "#263444"}
                        strokeWidth={isConflict ? 2.2 : 1.3}
                        strokeDasharray={edge.type === "SUPERSEDES" ? "4 3" : undefined}
                      />
                    </g>
                  );
                })}
                {positioned.map((node) => {
                  const color = NODE_COLORS[node.type] || "#32D6BE";
                  const selected = selectedNode?.id === node.id;
                  return (
                    <g
                      key={node.id}
                      onClick={() => setSelectedNode(node)}
                      className="cursor-pointer"
                    >
                      <rect
                        x={node.x - 82}
                        y={node.y - 24}
                        width={164}
                        height={48}
                        rx={8}
                        fill="#131E2B"
                        stroke={selected ? "#32D6BE" : color}
                        strokeWidth={selected ? 2.5 : 1.4}
                      />
                      <text x={node.x} y={node.y - 5} textAnchor="middle" fill={color} fontSize="10" fontFamily="monospace">
                        {node.type.toUpperCase()}
                      </text>
                      <text x={node.x} y={node.y + 12} textAnchor="middle" fill="#F1F5F9" fontSize="10.5">
                        {String(node.label).slice(0, 22)}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          </div>

          {/* Node Inspector & Audit Replay */}
          <div className="lg:col-span-4 space-y-4">
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-2">
              <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-[var(--accent-primary)]" />
                Node Provenance Inspector
              </h2>
              {selectedNode ? (
                <pre className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-3 font-mono-tech text-[11px] overflow-x-auto">
                  {JSON.stringify(selectedNode, null, 2)}
                </pre>
              ) : (
                <p className="text-xs text-[var(--text-secondary)]">Select a node in the graph to inspect persisted metadata and hashes.</p>
              )}
            </div>

            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
              <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
                <History className="h-4 w-4 text-[var(--accent-secondary)]" />
                Hash-Chained Audit Replay ({audits.length})
              </h2>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {audits.map((ev) => (
                  <div key={ev.id} className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-2.5 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono-tech font-semibold text-[var(--accent-primary)]">{ev.action}</span>
                      <StatusBadge label={ev.actor_type} variant="neutral" />
                    </div>
                    <p className="font-mono-tech text-[10px] text-[var(--text-secondary)] truncate">
                      Hash: {ev.event_hash}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
