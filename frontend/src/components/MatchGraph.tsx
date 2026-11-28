import React, { useEffect, useRef } from 'react';
import G6, { type Graph, type GraphData, type NodeConfig, type EdgeConfig } from '@antv/g6';
import type { MatchCycleView } from '../types/api';

interface MatchGraphProps {
  cycle: MatchCycleView;
  activeStep: number | null;
  onSelectStep: (step: number | null) => void;
}

function shortText(text: string, maxLen: number): string {
  return text.length > maxLen ? `${text.slice(0, maxLen - 1)}…` : text;
}

export const MatchGraph: React.FC<MatchGraphProps> = ({ cycle, activeStep, onSelectStep }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<Graph | null>(null);
  const onSelectRef = useRef(onSelectStep);
  onSelectRef.current = onSelectStep;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const width = Math.max(container.clientWidth || 560, 280);
    const height = Math.max(container.clientHeight || 390, 280);
    const cx = 340;
    const cy = 220;
    const n = cycle.participants.length;
    const rx = n === 2 ? 200 : 225;
    const ry = n === 2 ? 110 : 148;

    const nodes = cycle.participants.map((p, idx) => {
      // 2人闭环左右对称；3人闭环呈宽舒等腰三角形（起点居中顶部），随后由 fitView 自动居中缩放
      const angle =
        n === 2
          ? idx === 0
            ? Math.PI
            : 0
          : -Math.PI / 2 + (idx * 2 * Math.PI) / n;
      const x = cx + rx * Math.cos(angle);
      const y = cy + ry * Math.sin(angle);
      const isStart = p.isStart;

      return {
        id: p.listingId,
        x,
        y,
        label: `${p.ownerName.split('（')[0]}\n${shortText(p.title, 10)}\n提供:${p.offerCategoryName}`,
        stepIndex: idx + 1,
        style: {
          fill: isStart ? '#eff6ff' : '#ecfdf5',
          stroke: isStart ? '#2563eb' : '#059669',
          lineWidth: isStart ? 2.5 : 2,
          radius: 12,
          shadowColor: isStart ? 'rgba(37, 99, 235, 0.18)' : 'rgba(5, 150, 105, 0.14)',
          shadowBlur: 10,
        },
        labelCfg: {
          style: {
            fill: '#0f172a',
            fontSize: 13,
            fontWeight: isStart ? 600 : 500,
            lineHeight: 18,
            textAlign: 'center',
            textBaseline: 'middle',
          },
        },
      };
    });

    const edges = cycle.transfers.map((t) => {
      // 顺时针三角形外凸（curveOffset = -56）使三条边标签舒展分布在环外侧，绝不重叠
      const curveOffset = n === 2 ? 64 : -56;
      return {
        id: `edge-${t.step}`,
        source: t.fromListingId,
        target: t.toListingId,
        stepNumber: t.step,
        label: `第${t.step}步 · ${t.offerCategoryName}`,
        type: 'quadratic',
        curveOffset,
        style: {
          stroke: '#64748b',
          lineWidth: 2.2,
          endArrow: {
            path: G6.Arrow.triangle(9, 11, 2),
            fill: '#64748b',
            d: 2,
          },
        },
        labelCfg: {
          autoRotate: false,
          refY: 0,
          style: {
            fill: '#1e293b',
            fontSize: 12,
            fontWeight: 600,
            background: {
              fill: '#ffffff',
              stroke: '#cbd5e1',
              padding: [3, 7, 3, 7],
              radius: 6,
            },
          },
        },
      };
    });

    const graph = new G6.Graph({
      container,
      width,
      height,
      fitView: true,
      fitViewPadding: [34, 34, 34, 34],
      modes: {
        default: ['drag-node', 'drag-canvas'],
      },
      defaultNode: {
        type: 'rect',
        size: [158, 72],
      },
      defaultEdge: {
        type: 'quadratic',
      },
    });

    const data: GraphData = {
      nodes: nodes as unknown as NodeConfig[],
      edges: edges as unknown as EdgeConfig[],
    };
    graph.data(data);
    graph.render();
    graph.fitView(34);
    graphRef.current = graph;

    graph.on('edge:mouseenter', (evt) => {
      const model = evt.item?.getModel();
      if (model && typeof model.stepNumber === 'number') {
        onSelectRef.current(model.stepNumber);
      }
    });
    graph.on('edge:mouseleave', () => {
      onSelectRef.current(null);
    });
    graph.on('edge:click', (evt) => {
      const model = evt.item?.getModel();
      if (model && typeof model.stepNumber === 'number') {
        onSelectRef.current(model.stepNumber);
      }
    });
    graph.on('node:click', (evt) => {
      const model = evt.item?.getModel();
      if (model && typeof model.stepIndex === 'number') {
        onSelectRef.current(model.stepIndex);
      }
    });

    const ro = new ResizeObserver(() => {
      if (!containerRef.current || !graphRef.current) return;
      const nextW = Math.max(containerRef.current.clientWidth, 260);
      const nextH = Math.max(containerRef.current.clientHeight, 260);
      graphRef.current.changeSize(nextW, nextH);
      graphRef.current.fitView(30);
    });
    ro.observe(container);

    return () => {
      ro.disconnect();
      graph.destroy();
      graphRef.current = null;
    };
  }, [cycle]);

  // 与右侧交接清单同步高亮对应的边与节点
  useEffect(() => {
    const graph = graphRef.current;
    if (!graph || graph.destroyed) return;

    const activeTransfer =
      activeStep != null ? cycle.transfers.find((t) => t.step === activeStep) : null;

    graph.getEdges().forEach((edge) => {
      const model = edge.getModel();
      const isHit = activeStep != null && model.stepNumber === activeStep;
      graph.updateItem(edge, {
        style: {
          stroke: isHit ? '#2563eb' : activeStep != null ? '#cbd5e1' : '#475569',
          lineWidth: isHit ? 3.5 : 2.2,
          endArrow: {
            path: G6.Arrow.triangle(isHit ? 10 : 9, isHit ? 12 : 11, 2),
            fill: isHit ? '#2563eb' : activeStep != null ? '#cbd5e1' : '#475569',
            d: 2,
          },
        },
        labelCfg: {
          style: {
            fill: isHit ? '#1d4ed8' : '#1e293b',
            fontWeight: 600,
            background: {
              fill: isHit ? '#eff6ff' : '#ffffff',
              stroke: isHit ? '#2563eb' : '#cbd5e1',
              padding: [3, 7, 3, 7],
              radius: 6,
            },
          },
        },
      });
    });

    graph.getNodes().forEach((node) => {
      const id = String(node.getID());
      const p = cycle.participants.find((item) => item.listingId === id);
      const isStart = Boolean(p?.isStart);
      const isInvolved =
        activeTransfer != null &&
        (activeTransfer.fromListingId === id || activeTransfer.toListingId === id);
      graph.updateItem(node, {
        style: {
          fill: isInvolved ? '#dbeafe' : isStart ? '#eff6ff' : '#ecfdf5',
          stroke: isInvolved ? '#1d4ed8' : isStart ? '#2563eb' : '#059669',
          lineWidth: isInvolved ? 3.2 : isStart ? 2.5 : 2,
        },
      });
    });
  }, [activeStep, cycle]);

  return (
    <div>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 8,
          marginBottom: 10,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', gap: 12, fontSize: 13, color: '#475569', flexWrap: 'wrap' }}>
          <span>
            <span
              style={{
                display: 'inline-block',
                width: 10,
                height: 10,
                borderRadius: 3,
                background: '#2563eb',
                marginRight: 5,
              }}
            />
            起点发布单
          </span>
          <span>
            <span
              style={{
                display: 'inline-block',
                width: 10,
                height: 10,
                borderRadius: 3,
                background: '#059669',
                marginRight: 5,
              }}
            />
            参与交换方
          </span>
          <span>悬停或点击箭头可与右侧清单联动</span>
        </div>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => graphRef.current?.fitView(34)}
        >
          重置视角
        </button>
      </div>
      <div
        ref={containerRef}
        className="graph-canvas-wrap"
        data-testid="match-graph-canvas"
        aria-label="AntV G6 交换关系闭环图"
      />
    </div>
  );
};
