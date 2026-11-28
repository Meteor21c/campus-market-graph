import React, { useEffect, useRef } from 'react';
import G6, { type Graph } from '@antv/g6';
import { RotateCcw } from 'lucide-react';
import type { MatchCycleView } from '../types/api';

interface MatchGraphProps {
  cycle: MatchCycleView;
  activeStep: number | null;
  onSelectStep: (step: number) => void;
  onHoverStep: (step: number | null) => void;
}

const colors = {
  ink: '#103d39',
  teal: '#18756a',
  mint: '#e7f3ed',
  warm: '#fff1e7',
  rust: '#b84928',
  surface: '#fffefa',
  stroke: '#8dafa5',
  muted: '#a3b8b1',
};

function highlight(graph: Graph, cycle: MatchCycleView, activeStep: number | null) {
  const activeTransfer = cycle.transfers.find((step) => step.step === activeStep);
  graph.getEdges().forEach((edge) => {
    const hit = edge.getModel().stepNumber === activeStep;
    const color = hit ? colors.rust : activeTransfer ? colors.muted : colors.teal;
    graph.updateItem(edge, {
      style: {
        stroke: color,
        lineWidth: hit ? 3.8 : 2.3,
        endArrow: { path: G6.Arrow.triangle(11, 13, 8), fill: color, d: 8 },
      },
      labelCfg: {
        style: {
          fill: hit ? colors.rust : colors.ink,
          background: {
            fill: hit ? colors.warm : colors.surface,
            stroke: hit ? colors.rust : colors.stroke,
            padding: [3, 6, 3, 6],
            radius: 5,
          },
        },
      },
    });
  });
  graph.getNodes().forEach((node) => {
    const id = String(node.getID());
    const isStart = node.getModel().isStart === true;
    const involved = activeTransfer?.fromListingId === id || activeTransfer?.toListingId === id;
    graph.updateItem(node, {
      style: {
        fill: isStart ? colors.warm : involved ? colors.mint : colors.surface,
        stroke: isStart ? colors.rust : involved ? colors.teal : colors.stroke,
        lineWidth: involved ? 2.8 : isStart ? 2 : 1.5,
      },
    });
  });
}

export const MatchGraph: React.FC<MatchGraphProps> = ({ cycle, activeStep, onSelectStep, onHoverStep }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<Graph | null>(null);
  const resetRef = useRef<(() => void) | null>(null);
  const interaction = useRef({ onSelectStep, onHoverStep, activeStep });
  interaction.current = { onSelectStep, onHoverStep, activeStep };

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const graph = new G6.Graph({
      container,
      width: Math.max(container.clientWidth, 1),
      height: Math.max(container.clientHeight, 1),
      modes: { default: ['drag-node'] },
      defaultNode: {
        type: 'rect',
        anchorPoints: [[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]],
        style: { cursor: 'pointer', radius: 13 },
      },
      defaultEdge: { type: 'quadratic' },
    });
    graphRef.current = graph;

    const layout = () => {
      const width = container.clientWidth;
      const height = container.clientHeight;
      if (!width || !height) return;

      const narrow = width < 440;
      const isPair = cycle.size === 2;
      const column = isPair && narrow;
      const nodeWidth = narrow ? Math.min(114, Math.floor(width * 0.36)) : 148;
      const midpoint = width / 2;
      const inset = Math.max(nodeWidth / 2 + 14, width * 0.20);
      const sideXs = [inset, width - inset];
      const positions = isPair
        ? column
          ? [[midpoint, height * 0.24], [midpoint, height * 0.76]]
          : [[sideXs[0], height / 2], [sideXs[1], height / 2]]
        : [[midpoint, height * 0.20], [sideXs[1], height * 0.77], [sideXs[0], height * 0.77]];

      let anchors = [[1, 0], [3, 1], [0, 3]];
      if (isPair) anchors = column ? [[2, 0], [0, 2]] : [[1, 3], [3, 1]];

      graph.changeSize(width, height);
      graph.changeData({
        nodes: cycle.participants.map((participant, index) => ({
          id: participant.listingId,
          x: positions[index][0],
          y: positions[index][1],
          size: [nodeWidth, narrow ? 58 : 68],
          label: `${participant.ownerName.split('（')[0].slice(0, narrow ? 7 : 10)}\n${participant.offerCategoryName}`,
          isStart: participant.isStart,
          outgoingStep: cycle.transfers.find((step) => step.fromListingId === participant.listingId)?.step,
          style: {
            fill: participant.isStart ? colors.warm : colors.surface,
            stroke: participant.isStart ? colors.rust : colors.stroke,
            lineWidth: participant.isStart ? 2 : 1.5,
          },
          labelCfg: {
            style: {
              fill: colors.ink,
              fontSize: narrow ? 12 : 14,
              lineHeight: narrow ? 17 : 20,
              fontWeight: 600,
            },
          },
        })),
        edges: cycle.transfers.map((step) => ({
          id: `edge-${step.step}`,
          source: step.fromListingId,
          target: step.toListingId,
          sourceAnchor: anchors[step.step - 1][0],
          targetAnchor: anchors[step.step - 1][1],
          stepNumber: step.step,
          label: narrow ? String(step.step) : `${step.step} · ${step.offerCategoryName}`,
          curveOffset: isPair ? (narrow ? 86 : 92) : narrow ? -27 : -40,
          style: {
            stroke: colors.teal,
            lineWidth: 2.3,
            lineAppendWidth: 12,
            cursor: 'pointer',
            endArrow: { path: G6.Arrow.triangle(11, 13, 8), fill: colors.teal, d: 8 },
          },
          labelCfg: {
            autoRotate: false,
            style: {
              fill: colors.ink,
              fontSize: narrow ? 12 : 13,
              fontWeight: 600,
              background: { fill: colors.surface, stroke: colors.stroke, padding: [3, 6, 3, 6], radius: 5 },
            },
          },
        })),
      });
      highlight(graph, cycle, interaction.current.activeStep);
    };

    layout();
    resetRef.current = layout;

    graph.on('edge:mouseenter', (evt) => {
      const step = evt.item?.getModel().stepNumber;
      if (typeof step === 'number') interaction.current.onHoverStep(step);
    });
    graph.on('edge:mouseleave', () => interaction.current.onHoverStep(null));
    graph.on('edge:click', (evt) => {
      const step = evt.item?.getModel().stepNumber;
      if (typeof step === 'number') interaction.current.onSelectStep(step);
    });
    graph.on('node:click', (evt) => {
      const step = evt.item?.getModel().outgoingStep;
      if (typeof step === 'number') interaction.current.onSelectStep(step);
    });

    const observer = new ResizeObserver(layout);
    observer.observe(container);
    return () => {
      observer.disconnect();
      graph.destroy();
      graphRef.current = null;
      resetRef.current = null;
    };
  }, [cycle]);

  useEffect(() => {
    const graph = graphRef.current;
    if (graph && !graph.destroyed) highlight(graph, cycle, activeStep);
  }, [activeStep, cycle]);

  return (
    <>
      <div
        ref={containerRef}
        className="graph-canvas-wrap match-canvas"
        data-testid="match-graph-canvas"
        role="img"
        aria-label={`${cycle.size} 人交换闭环。交接方向详见交接清单。`}
      />
      <div className="match-graph-legend">
        <span><i aria-hidden="true" /> 起点发布单</span>
        <span><i aria-hidden="true" /> 参与发布单</span>
        <span>箭头指向接收方</span>
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => resetRef.current?.()}>
          <RotateCcw size={14} aria-hidden="true" /> 重置视角
        </button>
      </div>
    </>
  );
};
