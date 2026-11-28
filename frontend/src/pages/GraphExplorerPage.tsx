import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import G6, { type Graph, type GraphData, type NodeConfig, type EdgeConfig } from '@antv/g6';
import { GitBranch, RefreshCw } from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import type { GraphOverviewListing, GraphOverviewResponse } from '../types/api';

function shortLabel(text: string, maxLen: number): string {
  return text.length > maxLen ? `${text.slice(0, maxLen - 1)}…` : text;
}

export const GraphExplorerPage: React.FC = () => {
  const [overview, setOverview] = useState<GraphOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showStudents, setShowStudents] = useState(false);
  const [showOffShelf, setShowOffShelf] = useState(true);
  const [highlightMode, setHighlightMode] = useState<'all' | 'cycle3' | 'cycle2'>('all');
  const [selectedListing, setSelectedListing] = useState<GraphOverviewListing | null>(null);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<Graph | null>(null);

  const loadOverview = () => {
    setLoading(true);
    setError(null);
    apiClient
      .getGraphOverview()
      .then((res) => {
        setOverview(res);
        setSelectedListing((prev) =>
          prev ? res.listings.find((l) => l.id === prev.id) ?? res.listings[0] ?? null : res.listings[0] ?? null,
        );
      })
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : '加载图谱全景失败');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    if (!overview || !containerRef.current) return;
    const container = containerRef.current;
    const width = Math.max(container.clientWidth || 720, 300);
    const height = Math.max(container.clientHeight || 520, 340);

    const visibleListings = overview.listings.filter(
      (item) => showOffShelf || item.status === 'ON_SHELF',
    );
    const visibleIds = new Set(visibleListings.map((l) => l.id));

    const cycle3EdgeKeys = new Set<string>();
    overview.cycles3.forEach((cyc) => {
      for (let i = 0; i < cyc.length; i++) {
        cycle3EdgeKeys.add(`${cyc[i]}->${cyc[(i + 1) % cyc.length]}`);
      }
    });
    const cycle2EdgeKeys = new Set<string>();
    overview.cycles2.forEach((cyc) => {
      for (let i = 0; i < cyc.length; i++) {
        cycle2EdgeKeys.add(`${cyc[i]}->${cyc[(i + 1) % cyc.length]}`);
      }
    });

    const nodes: Array<Record<string, unknown>> = [];
    const edges: Array<Record<string, unknown>> = [];

    // 宽舒确定性椭圆排布（配合 fitView 自动缩放），保证 9 个矩形节点间距充裕无重叠
    const cx = 520;
    const cy = 360;
    const rxListing = Math.max(330, visibleListings.length * 42);
    const ryListing = Math.max(255, visibleListings.length * 32);

    visibleListings.forEach((item, idx) => {
      const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / Math.max(1, visibleListings.length);
      const x = cx + rxListing * Math.cos(angle);
      const y = cy + ryListing * Math.sin(angle);
      const isOff = item.status === 'OFF_SHELF';
      const inHighlight =
        highlightMode === 'all' ||
        (highlightMode === 'cycle3' && item.inCycle3) ||
        (highlightMode === 'cycle2' && item.inCycle2);

      let fill = '#ffffff';
      let stroke = '#64748b';
      if (isOff) {
        fill = '#f1f5f9';
        stroke = '#94a3b8';
      } else if (item.inCycle3) {
        fill = '#eff6ff';
        stroke = '#2563eb';
      } else if (item.inCycle2) {
        fill = '#ecfdf5';
        stroke = '#059669';
      } else {
        fill = '#fffbeb';
        stroke = '#d97706';
      }

      nodes.push({
        id: item.id,
        nodeKind: 'listing',
        x,
        y,
        type: 'rect',
        size: [148, 62],
        label: `${item.id} · ${item.ownerName.split('（')[0]}\n${shortLabel(item.title, 9)}\n${item.offerCategoryName}→${item.wantCategoryName}`,
        style: {
          fill,
          stroke,
          lineWidth: inHighlight ? 2.2 : 1.2,
          lineDash: isOff ? [5, 4] : undefined,
          radius: 10,
          opacity: inHighlight ? 1 : 0.32,
        },
        labelCfg: {
          style: {
            fill: '#0f172a',
            fontSize: 11.5,
            lineHeight: 16,
            opacity: inHighlight ? 1 : 0.4,
          },
        },
      });
    });

    if (showStudents) {
      const rxStudent = rxListing + 165;
      const ryStudent = ryListing + 125;
      overview.students.forEach((stu, idx) => {
        const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / Math.max(1, overview.students.length);
        nodes.push({
          id: stu.id,
          nodeKind: 'student',
          x: cx + rxStudent * Math.cos(angle),
          y: cy + ryStudent * Math.sin(angle),
          type: 'circle',
          size: 46,
          label: stu.name.split('（')[0],
          style: {
            fill: '#eef2ff',
            stroke: '#4f46e5',
            lineWidth: 1.8,
          },
          labelCfg: {
            style: {
              fill: '#312e81',
              fontSize: 12,
              fontWeight: 600,
            },
          },
        });
      });

      overview.postsEdges.forEach((pe, idx) => {
        if (!visibleIds.has(pe.target)) return;
        edges.push({
          id: `posts-${idx}`,
          source: pe.source,
          target: pe.target,
          type: 'line',
          label: 'POSTS',
          style: {
            stroke: '#a5b4fc',
            lineWidth: 1.3,
            lineDash: [4, 3],
            endArrow: {
              path: G6.Arrow.triangle(6, 8, 1),
              fill: '#a5b4fc',
            },
          },
          labelCfg: {
            style: {
              fill: '#6366f1',
              fontSize: 10,
            },
          },
        });
      });
    }

    overview.canGiveEdges.forEach((edge, idx) => {
      if (!visibleIds.has(edge.source) || !visibleIds.has(edge.target)) return;
      const edgeKey = `${edge.source}->${edge.target}`;
      const isC3 = cycle3EdgeKeys.has(edgeKey);
      const isC2 = cycle2EdgeKeys.has(edgeKey);
      const isHighlighted =
        highlightMode === 'all' ||
        (highlightMode === 'cycle3' && isC3) ||
        (highlightMode === 'cycle2' && isC2);

      const stroke = isC3 ? '#2563eb' : isC2 ? '#059669' : '#d97706';
      edges.push({
        id: `give-${idx}`,
        source: edge.source,
        target: edge.target,
        type: 'quadratic',
        curveOffset: isC2 ? 36 : 22,
        label: edge.categoryName,
        style: {
          stroke,
          lineWidth: isHighlighted ? 2.5 : 1.2,
          opacity: isHighlighted ? 0.95 : 0.2,
          endArrow: {
            path: G6.Arrow.triangle(8, 10, 2),
            fill: stroke,
            d: 2,
          },
        },
        labelCfg: {
          style: {
            fill: '#1e293b',
            fontSize: 11,
            opacity: isHighlighted ? 1 : 0.25,
            background: {
              fill: '#ffffff',
              stroke: '#e2e8f0',
              padding: [2, 5, 2, 5],
              radius: 4,
            },
          },
        },
      });
    });

    const graph = new G6.Graph({
      container,
      width,
      height,
      fitView: true,
      fitViewPadding: [30, 30, 30, 30],
      modes: {
        default: ['drag-canvas', 'zoom-canvas', 'drag-node'],
      },
    });

    const data: GraphData = {
      nodes: nodes as unknown as NodeConfig[],
      edges: edges as unknown as EdgeConfig[],
    };
    graph.data(data);
    graph.render();
    graph.fitView(28);
    graphRef.current = graph;

    graph.on('node:click', (evt) => {
      const model = evt.item?.getModel();
      if (model && model.nodeKind === 'listing') {
        const hit = overview.listings.find((l) => l.id === model.id);
        if (hit) setSelectedListing(hit);
      }
    });

    const ro = new ResizeObserver(() => {
      if (!containerRef.current || !graphRef.current) return;
      graphRef.current.changeSize(
        Math.max(containerRef.current.clientWidth, 280),
        Math.max(containerRef.current.clientHeight, 320),
      );
      graphRef.current.fitView(28);
    });
    ro.observe(container);

    return () => {
      ro.disconnect();
      graph.destroy();
      graphRef.current = null;
    };
  }, [overview, showStudents, showOffShelf, highlightMode]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Neo4j 校园交换图谱全景</h1>
          <p className="page-subtitle">
            实时可视化当前图数据库中的学生、发布单与 <code>CAN_GIVE</code> 有向网络，支持拖拽节点、缩放画布与闭环高亮过滤。
          </p>
        </div>
        <button type="button" className="btn btn-secondary btn-sm" onClick={loadOverview}>
          <RefreshCw size={14} />
          <span>刷新图谱</span>
        </button>
      </div>

      {error && (
        <div className="alert alert-danger" role="alert">
          <span>{error}</span>
        </div>
      )}

      {overview && (
        <div className="hero-metrics" style={{ marginBottom: 16 }}>
          <div className="metric-chip">
            <div className="metric-value">{overview.stats.studentCount}</div>
            <div className="metric-label">学生节点</div>
          </div>
          <div className="metric-chip">
            <div className="metric-value">{overview.stats.onShelfCount}</div>
            <div className="metric-label">在架发布单</div>
          </div>
          <div className="metric-chip">
            <div className="metric-value">{overview.stats.offShelfCount}</div>
            <div className="metric-label">已下架发布单</div>
          </div>
          <div className="metric-chip">
            <div className="metric-value" style={{ color: '#2563eb' }}>
              {overview.stats.canGiveEdgeCount}
            </div>
            <div className="metric-label">CAN_GIVE 边</div>
          </div>
          <div className="metric-chip">
            <div className="metric-value" style={{ color: '#059669' }}>
              {overview.stats.cycle2Count} / {overview.stats.cycle3Count}
            </div>
            <div className="metric-label">双人环 / 三人环</div>
          </div>
        </div>
      )}

      <div className="match-layout">
        <section className="card card-padded">
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 10,
              flexWrap: 'wrap',
              marginBottom: 12,
            }}
          >
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <button
                type="button"
                className={`btn btn-sm ${highlightMode === 'all' ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setHighlightMode('all')}
              >
                全部关系
              </button>
              <button
                type="button"
                className={`btn btn-sm ${highlightMode === 'cycle3' ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setHighlightMode('cycle3')}
              >
                高亮三人闭环
              </button>
              <button
                type="button"
                className={`btn btn-sm ${highlightMode === 'cycle2' ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setHighlightMode('cycle2')}
              >
                高亮双人互换
              </button>
            </div>

            <div style={{ display: 'flex', gap: 12, alignItems: 'center', fontSize: 13, flexWrap: 'wrap' }}>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={showStudents}
                  onChange={(e) => setShowStudents(e.target.checked)}
                />
                <span>显示学生与 POSTS 边</span>
              </label>
              <label style={{ display: 'inline-flex', alignItems: 'center', gap: 5, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={showOffShelf}
                  onChange={(e) => setShowOffShelf(e.target.checked)}
                />
                <span>显示已下架节点</span>
              </label>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => graphRef.current?.fitView(28)}
              >
                适配画布
              </button>
            </div>
          </div>

          {loading ? (
            <div className="empty-state">正在读取 Neo4j 全图拓扑…</div>
          ) : (
            <div
              ref={containerRef}
              className="explorer-canvas-wrap"
              data-testid="explorer-graph-canvas"
              aria-label="全图交互关系画布"
            />
          )}

          <div
            style={{
              display: 'flex',
              gap: 14,
              flexWrap: 'wrap',
              marginTop: 10,
              fontSize: 13,
              color: '#475569',
            }}
          >
            <span>🔵 蓝框/蓝边：参与三人闭环</span>
            <span>🟢 绿框/绿边：参与双人互换</span>
            <span>🟠 橙框/橙边：开放链/暂无闭环</span>
            <span>⚪ 灰虚框：已下架（无 CAN_GIVE 边）</span>
          </div>
        </section>

        <aside className="card card-padded">
          <h2 style={{ margin: '0 0 10px', fontSize: 16 }}>节点检查器</h2>
          {selectedListing ? (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, flexWrap: 'wrap' }}>
                <span className="badge badge-primary">{selectedListing.id}</span>
                <span
                  className={`badge ${
                    selectedListing.status === 'ON_SHELF' ? 'badge-on' : 'badge-off'
                  }`}
                >
                  {selectedListing.status === 'ON_SHELF' ? '在架' : '已下架'}
                </span>
                {selectedListing.inCycle3 && <span className="badge badge-primary">三人环成员</span>}
                {selectedListing.inCycle2 && <span className="badge badge-on">双人环成员</span>}
              </div>

              <h3 style={{ margin: '0 0 6px', fontSize: 16 }}>{selectedListing.title}</h3>
              <p style={{ margin: '0 0 12px', fontSize: 14, color: '#475569' }}>
                {selectedListing.description}
              </p>

              <div className="exchange-strip">
                <span className="exchange-cat offer">提供：{selectedListing.offerCategoryName}</span>
                <span>→</span>
                <span className="exchange-cat want">期望：{selectedListing.wantCategoryName}</span>
              </div>

              <div style={{ fontSize: 13, color: '#475569', marginBottom: 14 }}>
                发布同学：<strong>{selectedListing.ownerName}</strong>（学号{' '}
                {selectedListing.ownerStudentNo}）
              </div>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <Link
                  to={`/match?listing=${encodeURIComponent(selectedListing.id)}&size=${
                    selectedListing.inCycle2 && !selectedListing.inCycle3 ? 2 : 3
                  }`}
                  className="btn btn-primary btn-sm"
                >
                  <GitBranch size={14} />
                  <span>以此为起点找交换</span>
                </Link>
                <Link to={`/listings/${selectedListing.id}`} className="btn btn-secondary btn-sm">
                  查看详情
                </Link>
              </div>
            </div>
          ) : (
            <p style={{ color: '#64748b' }}>点击左侧画布中的任意发布单节点即可查看属性与快捷匹配入口。</p>
          )}
        </aside>
      </div>
    </div>
  );
};
