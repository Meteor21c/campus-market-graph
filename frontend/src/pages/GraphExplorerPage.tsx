import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import G6, { type Graph, type GraphData, type NodeConfig, type EdgeConfig } from '@antv/g6';
import { ArrowDownLeft, ArrowRight, ArrowUpRight, GitBranch, Maximize, Minus, Plus, RefreshCw } from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import type { GraphOverviewResponse } from '../types/api';
import '../graph-showcase.css';

type GraphScope = 'all' | 'cycle3' | 'cycle2';
type Point = { x: number; y: number };

const graphFont = 'system-ui, "PingFang SC", "Microsoft YaHei", sans-serif';

const palette = {
  cycle3: { fill: '#e4f3ed', stroke: '#19766b' },
  cycle2: { fill: '#e9edfb', stroke: '#4c5ca7' },
  open: { fill: '#fff1e7', stroke: '#bb5632' },
  offline: { fill: '#eef0eb', stroke: '#71817c' },
  student: { fill: '#f0eddf', stroke: '#786c45' },
};
const scopeOptions: { value: GraphScope; label: string }[] = [
  { value: 'all', label: '全部关系' },
  { value: 'cycle3', label: '三人闭环' },
  { value: 'cycle2', label: '双人互换' },
];

function edgeKeys(cycles: string[][]): Set<string> {
  return new Set(cycles.flatMap((cycle) =>
    cycle.map((id, index) => `${id}->${cycle[(index + 1) % cycle.length]}`),
  ));
}

function connectedGroups(
  ids: string[],
  edges: ReadonlyArray<{ source: string; target: string }>,
): string[][] {
  const neighbors = new Map(ids.map((id) => [id, new Set<string>()]));
  for (const { source, target } of edges) {
    neighbors.get(source)?.add(target);
    neighbors.get(target)?.add(source);
  }
  const groups: string[][] = [];
  const remaining = new Set(ids);
  for (const id of ids) {
    if (!remaining.delete(id)) continue;
    const group = [id];
    for (const member of group) {
      for (const neighbor of neighbors.get(member) ?? []) {
        if (remaining.delete(neighbor)) group.push(neighbor);
      }
    }
    groups.push(group);
  }
  return groups.sort((left, right) => right.length - left.length);
}

function compactPositions(groups: string[][]): Map<string, Point> {
  const [featured, ...others] = groups;
  const positions = new Map<string, Point>();
  if (!featured || featured.length < 3 || featured.length > 5 || others.some((group) => group.length > 2)) {
    return positions;
  }

  // Keep the largest connected group together, then place separate exchanges in their own rows.
  const centerX = others.length ? 247 : 450;
  featured.forEach((id, index) => {
    const angle = -Math.PI / 2 + (index * 2 * Math.PI) / featured.length;
    positions.set(id, { x: centerX + 173 * Math.cos(angle), y: 220 + 153 * Math.sin(angle) });
  });

  let row = 0;
  let column = 0;
  for (const group of others) {
    if (group.length === 2 && column > 0) {
      row += 1;
      column = 0;
    }
    for (const id of group) {
      positions.set(id, { x: 568 + column * 249, y: 84 + row * 130 });
      column += 1;
    }
    if (column === 2) {
      row += 1;
      column = 0;
    }
  }
  return positions;
}

function componentSlots(count: number, columns: number, rows: number): Point[] {
  if (count <= 2) return Array.from({ length: count }, (_, x) => ({ x, y: 0 }));
  if (count === 3) return [{ x: 1, y: 0 }, { x: 2, y: 1 }, { x: 0, y: 1 }];

  const perimeter: Point[] = [];
  for (let x = 0; x < columns; x++) perimeter.push({ x, y: 0 });
  for (let y = 1; y < rows - 1; y++) perimeter.push({ x: columns - 1, y });
  for (let x = columns - 1; x >= 0; x--) perimeter.push({ x, y: rows - 1 });
  for (let y = rows - 2; y > 0; y--) perimeter.push({ x: 0, y });
  return Array.from({ length: count }, (_, index) => perimeter[Math.floor(index * perimeter.length / count)]);
}

function tripleCycleSlots(group: string[], edges: GraphOverviewResponse['canGiveEdges']): Point[] | null {
  if (edges.length === 0) return null;
  if (group.length === 3) return componentSlots(3, 3, 2);
  if (group.length !== 4) return null;

  // Two triples that share an arrow can open on opposite sides of that arrow.
  const groupEdges = edges.filter(({ source, target }) => group.includes(source) && group.includes(target));
  const sharedEdge = groupEdges.find(({ source, target }) =>
    group.filter((id) => id !== source && id !== target).every((id) =>
      groupEdges.some((edge) => edge.source === target && edge.target === id) &&
      groupEdges.some((edge) => edge.source === id && edge.target === source),
    ),
  );
  if (!sharedEdge) return null;

  const { source, target } = sharedEdge;
  const upper = group.find((id) => id !== source && id !== target);
  return group.map((id) => {
    if (id === source) return { x: 0, y: .5 };
    if (id === target) return { x: 2, y: .5 };
    return { x: 1, y: id === upper ? 0 : 1 };
  });
}

function panoramaPositions(
  groups: string[][],
  ownerByListing: Map<string, string>,
  studentIds: string[],
  canvasWidth: number,
  tripleEdges: GraphOverviewResponse['canGiveEdges'],
): Map<string, Point> {
  const positions = new Map<string, Point>();
  const placedStudents = new Set<string>();
  const withStudents = studentIds.length > 0;
  const columnSpacing = 152;
  const rowSpacing = withStudents ? 112 : 82;
  const maxRowWidth = canvasWidth < 620 ? 660 : 1180;
  const groupGap = 30;
  let left = 0;
  let top = 0;
  let rowHeight = 0;

  function nextGroup(width: number, height: number) {
    if (left > 0 && left + width > maxRowWidth) {
      left = 0;
      top += rowHeight + groupGap;
      rowHeight = 0;
    }
    const origin = { x: left, y: top };
    left += width + groupGap;
    rowHeight = Math.max(rowHeight, height);
    return origin;
  }

  for (const group of groups) {
    const count = group.length;
    const cycleSlots = tripleCycleSlots(group, tripleEdges);
    const useRing = !withStudents && count >= 4 && count <= 6;
    const columns = count <= 2 ? count : Math.max(3, Math.ceil(Math.sqrt(count)));
    const rows = cycleSlots ? 2 : withStudents ? Math.ceil(count / columns) : useRing ? 3 :
      count <= 2 ? 1 : Math.max(2, Math.ceil(count / 2) + 2 - columns);
    const spacing = cycleSlots?.length === 4 && withStudents ? 144 : rowSpacing;
    const origin = nextGroup(columns * columnSpacing, rows * spacing);
    const slots = cycleSlots ?? (withStudents
      ? group.map((_, index) => ({ x: index % columns, y: Math.floor(index / columns) }))
      : useRing
        ? group.map((_, index) => {
          const angle = -Math.PI / 2 + index * 2 * Math.PI / count;
          return { x: 1 + 1.02 * Math.cos(angle), y: 1 + 1.02 * Math.sin(angle) };
        })
        : componentSlots(count, columns, rows));

    slots.forEach(({ x, y }, index) => {
      const point = { x: origin.x + (x + .5) * columnSpacing, y: origin.y + y * spacing + 34 };
      const listingId = group[index];
      positions.set(listingId, point);

      const owner = ownerByListing.get(listingId);
      if (owner && !placedStudents.has(owner)) {
        positions.set(owner, { x: point.x, y: point.y + 47 });
        placedStudents.add(owner);
      }
    });
  }

  for (const studentId of studentIds) {
    if (!placedStudents.has(studentId)) {
      const origin = nextGroup(columnSpacing, 52);
      positions.set(studentId, { x: origin.x + columnSpacing / 2, y: origin.y + 27 });
    }
  }
  return positions;
}

function shortLabel(text: string, maxLen: number): string {
  return text.length > maxLen ? `${text.slice(0, maxLen - 1)}…` : text;
}

function showClearEdgeLabels(graph: Graph) {
  const nodeBounds = graph.getNodes().map((node) => node.getBBox());
  for (const edge of graph.getEdges()) {
    const group = edge.getContainer();
    const background = group.find((shape) => shape.get('name') === 'text-bg-shape');
    const label = group.find((shape) => shape.get('name') === 'text-shape');
    if (!background || !label) continue;

    const box = background.getBBox();
    const overlapsNode = nodeBounds.some((node) =>
      box.minX < node.maxX + 2 && box.maxX > node.minX - 2 &&
      box.minY < node.maxY + 2 && box.maxY > node.minY - 2,
    );
    if (overlapsNode) {
      background.hide();
      label.hide();
    } else {
      background.show();
      label.show();
    }
  }
}

export const GraphExplorerPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const requestedListingId = searchParams.get('listing');
  const [overview, setOverview] = useState<GraphOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showStudents, setShowStudents] = useState(false);
  const [showOffShelf, setShowOffShelf] = useState(true);
  const [scope, setGraphScope] = useState<GraphScope>('all');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const linkedListing = requestedListingId
    ? overview?.listings.find((listing) => listing.id === requestedListingId)
    : undefined;
  const linkedListingId = linkedListing?.id;
  const linkedListingIsOffShelf = linkedListing?.status === 'OFF_SHELF';

  useEffect(() => {
    setSelectedId(linkedListingId ?? null);
    if (linkedListingIsOffShelf) setShowOffShelf(true);
  }, [requestedListingId, linkedListingId, linkedListingIsOffShelf]);

  const { visibleListings, visibleEdges, visibleStudents, visiblePosts } = useMemo(() => {
    const selectedCycles = scope === 'cycle2' ? overview?.cycles2 : overview?.cycles3;
    const cycleIds = scope === 'all' ? null : new Set(selectedCycles?.flat());
    const cycleEdges = scope === 'all' ? null : edgeKeys(selectedCycles ?? []);
    const listings = overview?.listings.filter((item) =>
      cycleIds ? cycleIds.has(item.id) : showOffShelf || item.status === 'ON_SHELF',
    ) ?? [];
    const ids = new Set(listings.map((item) => item.id));
    const edges = overview?.canGiveEdges.filter(({ source, target }) =>
      ids.has(source) && ids.has(target) && (!cycleEdges || cycleEdges.has(`${source}->${target}`)),
    ) ?? [];
    const posts = showStudents ? overview?.postsEdges.filter(({ target }) => ids.has(target)) ?? [] : [];
    const owners = new Set(posts.map(({ source }) => source));
    const students = showStudents ? overview?.students.filter(({ id }) => !cycleIds || owners.has(id)) ?? [] : [];
    return { visibleListings: listings, visibleEdges: edges, visibleStudents: students, visiblePosts: posts };
  }, [overview, showOffShelf, showStudents, scope]);

  const selectedStudent = visibleStudents.find((student) => student.id === selectedId)
    ?? (visibleListings.length === 0 ? visibleStudents[0] : undefined);
  const selectedListing = selectedStudent
    ? undefined
    : visibleListings.find((listing) => listing.id === selectedId) ?? visibleListings[0];
  const activeId = selectedStudent?.id ?? selectedListing?.id;
  const incoming = selectedListing
    ? overview?.canGiveEdges.filter((edge) => edge.target === selectedListing.id).length ?? 0 : 0;
  const outgoing = selectedListing
    ? overview?.canGiveEdges.filter((edge) => edge.source === selectedListing.id).length ?? 0 : 0;
  const hasNodes = visibleListings.length > 0 || visibleStudents.length > 0;

  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<Graph | null>(null);

  const loadOverview = () => {
    setLoading(true);
    setError(null);
    apiClient
      .getGraphOverview()
      .then(setOverview)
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
    const width = container.clientWidth;
    const height = container.clientHeight;
    const cycle3EdgeKeys = edgeKeys(overview.cycles3);
    const cycle2EdgeKeys = edgeKeys(overview.cycles2);

    const nodes: NodeConfig[] = [];
    const edges: EdgeConfig[] = [];
    const dense = visibleListings.length > 12 || showStudents;
    const groups = connectedGroups(visibleListings.map((listing) => listing.id), visibleEdges);
    const simplePositions = !dense && scope === 'all' ? compactPositions(groups) : new Map<string, Point>();
    const ownerByListing = new Map(visiblePosts.map(({ source, target }) => [target, source]));
    const positions = simplePositions.size > 0 ? simplePositions :
      panoramaPositions(
        groups, ownerByListing, visibleStudents.map((student) => student.id), width,
        scope === 'cycle3' ? visibleEdges : [],
      );
    const packed = simplePositions.size === 0;

    visibleListings.forEach((item) => {
      const isOff = item.status === 'OFF_SHELF';
      const color = isOff ? palette.offline :
        scope === 'cycle2' && item.inCycle2 ? palette.cycle2 :
        item.inCycle3 ? palette.cycle3 : item.inCycle2 ? palette.cycle2 : palette.open;

      nodes.push({
        id: item.id,
        ...positions.get(item.id),
        type: 'rect',
        size: packed ? [128, 48] : [158, 65],
        label: packed
          ? `${item.id}\n${shortLabel(item.title, 8)}`
          : `${item.id} · ${shortLabel(item.ownerName, 7)}\n${shortLabel(item.title, 11)}\n${item.offerCategoryName} → ${item.wantCategoryName}`,
        style: {
          ...color,
          lineWidth: 2,
          lineDash: isOff ? [5, 4] : undefined,
          radius: 10,
        },
        labelCfg: {
          style: {
            fill: '#173c38',
            fontFamily: graphFont,
            fontSize: packed ? 14 : 13,
            fontWeight: 600,
          },
        },
      });
    });

    visibleStudents.forEach((student) => {
      nodes.push({
        id: student.id,
        ...positions.get(student.id),
        size: [105, 28],
        type: 'rect',
        label: shortLabel(student.name, 8),
        style: { ...palette.student, radius: 14, lineWidth: 1.5 },
        labelCfg: { style: { fill: '#524a32', fontFamily: graphFont, fontSize: 13, fontWeight: 600 } },
      });
    });

    visiblePosts.forEach(({ source, target }, index) => {
      edges.push({
        id: `posts-${index}`,
        source,
        target,
        type: 'line',
        style: {
          stroke: '#8a8065',
          lineWidth: 1.2,
          lineDash: [4, 3],
          endArrow: { path: G6.Arrow.triangle(6, 8, 1), fill: '#8a8065' },
        },
      });
    });

    visibleEdges.forEach((edge, idx) => {
      const edgeKey = `${edge.source}->${edge.target}`;
      const isC3 = cycle3EdgeKeys.has(edgeKey);
      const isC2 = cycle2EdgeKeys.has(edgeKey);

      const stroke = scope === 'cycle2' && isC2 ? palette.cycle2.stroke :
        isC3 ? palette.cycle3.stroke : isC2 ? palette.cycle2.stroke : palette.open.stroke;
      edges.push({
        id: `give-${idx}`,
        source: edge.source,
        target: edge.target,
        type: 'quadratic',
        curveOffset: packed ? (isC2 ? 25 : 14) : isC2 ? 36 : 22,
        label: !dense || scope !== 'all' ? edge.categoryName : undefined,
        style: {
          stroke,
          lineWidth: 2.5,
          opacity: 0.95,
          endArrow: {
            path: G6.Arrow.triangle(8, 10, 2),
            fill: stroke,
            d: 2,
          },
        },
        labelCfg: {
          style: {
            fill: '#223e38',
            fontFamily: graphFont,
            fontSize: 12,
            fontWeight: 600,
            background: {
              fill: '#ffffff',
              stroke: '#d6e4dd',
              padding: [2, 5, 2, 5],
              radius: 4,
            },
          },
        },
      });
    });

    const padding = width < 600 ? 16 : 24;
    const graph = new G6.Graph({
      container,
      width,
      height,
      fitView: true,
      fitViewPadding: padding,
      minZoom: 0.12,
      maxZoom: 3,
      nodeStateStyles: {
        inspected: { stroke: '#103d39', lineWidth: 3.5, opacity: 1, shadowColor: '#163e3933', shadowBlur: 12 },
      },
      modes: {
        default: ['drag-canvas', { type: 'zoom-canvas', enableOptimize: false, key: 'ctrl' }, 'drag-node'],
      },
    });

    const data: GraphData = { nodes, edges };
    graph.data(data);
    graph.render();
    showClearEdgeLabels(graph);
    graphRef.current = graph;

    graph.on('node:click', (event) => {
      const model = event.item?.getModel();
      if (model?.id) setSelectedId(model.id);
    });
    graph.on('node:dragend', () => showClearEdgeLabels(graph));

    const observer = new ResizeObserver(() => {
      if (graph.destroyed) return;
      graph.changeSize(container.clientWidth, container.clientHeight);
      graph.fitView(container.clientWidth < 600 ? 16 : 24);
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      graph.destroy();
      graphRef.current = null;
    };
  }, [overview, visibleListings, visibleEdges, visibleStudents, visiblePosts, showStudents, scope]);

  useEffect(() => {
    const graph = graphRef.current;
    if (!graph) return;
    graph.findAllByState('node', 'inspected').forEach((node) => graph.clearItemStates(node, 'inspected'));
    const active = activeId ? graph.findById(activeId) : undefined;
    if (active) graph.setItemState(active, 'inspected', true);
  }, [activeId, overview, visibleListings, visibleStudents, scope]);

  const stats = overview?.stats;
  const fitGraph = () => {
    const width = containerRef.current?.clientWidth ?? 600;
    graphRef.current?.fitView(width < 600 ? 16 : 24);
  };
  const zoomGraph = (ratio: number) => {
    const graph = graphRef.current;
    const container = containerRef.current;
    if (graph && container) {
      graph.zoom(ratio, { x: container.clientWidth / 2, y: container.clientHeight / 2 });
    }
  };

  return (
    <div className="graph-showcase">
      <div className="page-header">
        <div>
          <h1 className="page-title">校园交换图谱</h1>
          <p className="page-subtitle">Neo4j · 物品交付方向与交换闭环</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadOverview} disabled={loading}>
          <RefreshCw size={16} aria-hidden="true" /> {loading ? '正在读取…' : '刷新图谱'}
        </button>
      </div>

      {error && <div className="alert alert-danger" role="alert">{error}</div>}

      {stats && (
        <dl className="graph-stat-grid">
          <div><dt>学生节点</dt><dd>{stats.studentCount}</dd></div>
          <div><dt>在架发布单</dt><dd>{stats.onShelfCount}<small> / {stats.listingCount} 条</small></dd></div>
          <div><dt>可给关系</dt><dd>{stats.canGiveEdgeCount}</dd></div>
          <div><dt>双人互换</dt><dd>{stats.cycle2Count}</dd></div>
          <div><dt>三人闭环</dt><dd>{stats.cycle3Count}</dd></div>
        </dl>
      )}

      <div className="graph-workspace">
        <section className="card explorer-board" aria-label="交换关系图">
          <div className="explorer-toolbar">
            <div className="explorer-filter" role="group" aria-label="图谱范围">
              {scopeOptions.map(({ value, label }) => (
                <button key={value} type="button" aria-pressed={scope === value}
                  onClick={() => setGraphScope(value)}>
                  {label}
                </button>
              ))}
            </div>
            <div className="explorer-visibility">
              <label><input type="checkbox" checked={showStudents}
                onChange={(event) => setShowStudents(event.target.checked)} /> 学生与 POSTS</label>
              <label><input type="checkbox" checked={scope === 'all' && showOffShelf} disabled={scope !== 'all'}
                onChange={(event) => setShowOffShelf(event.target.checked)} /> 已下架发布</label>
            </div>
          </div>

          <div className="explorer-view">
            <div ref={containerRef} className="explorer-canvas-wrap" data-testid="explorer-graph-canvas"
              aria-label="全图交互关系画布" />
            {!hasNodes && (
              <div className="explorer-empty" role="status">
                {loading ? '正在读取交换关系…' : !overview ? '图谱暂未加载' :
                  scope === 'cycle2' ? '暂无双人互换' : scope === 'cycle3' ? '暂无三人闭环' : '暂无可显示的发布单'}
              </div>
            )}
          </div>

          <div className="explorer-footer">
            <ul className="explorer-legend" aria-label="图例">
              {scope !== 'cycle2' && <li><i className="legend-mark cycle3" /> 三人闭环</li>}
              {scope !== 'cycle3' && <li><i className="legend-mark cycle2" /> 双人互换</li>}
              {scope === 'all' && <li><i className="legend-mark open" /> 未成环</li>}
              {scope === 'all' && showOffShelf && <li><i className="legend-mark offline" /> 已下架</li>}
              {visibleStudents.length > 0 && <li><i className="legend-mark student" /> 学生与发布关系</li>}
            </ul>
            <div className="explorer-footer-tools">
              {overview && <span className="explorer-edge-total">
                {visibleListings.length} 条发布 · {visibleEdges.length} 条可给关系
                {visibleStudents.length > 0 && ` · ${visibleStudents.length} 名学生`}
              </span>}
              {hasNodes && (
                <div className="explorer-zoom" role="group" aria-label="画布缩放">
                  <button type="button" aria-label="放大画布" title="放大画布" onClick={() => zoomGraph(1.2)}><Plus size={17} /></button>
                  <button type="button" aria-label="缩小画布" title="缩小画布" onClick={() => zoomGraph(1 / 1.2)}><Minus size={17} /></button>
                  <button type="button" aria-label="适配画布" title="适配画布" onClick={fitGraph}><Maximize size={15} /></button>
                </div>
              )}
            </div>
          </div>
        </section>

        <aside className="card explorer-inspector">
          <div className="inspector-heading">
            <h2>节点检查器</h2>
            <code aria-live="polite">{activeId ?? '—'}</code>
          </div>
          <label className="inspector-picker">
            <span>查看节点</span>
            <select value={activeId ?? ''} disabled={!overview || !activeId} onChange={(event) => setSelectedId(event.target.value)}>
              {!activeId && <option value="">暂无节点</option>}
              <optgroup label="发布单">
                {visibleListings.map((listing) => (
                  <option key={listing.id} value={listing.id}>{listing.id} · {listing.title}</option>
                ))}
              </optgroup>
              {visibleStudents.length > 0 && (
                <optgroup label="学生">
                  {visibleStudents.map((student) => <option key={student.id} value={student.id}>{student.name}</option>)}
                </optgroup>
              )}
            </select>
          </label>

          {selectedListing && (
            <div className="inspector-detail" aria-live="polite">
              <div className="inspector-tags">
                <span className={`badge ${selectedListing.status === 'ON_SHELF' ? 'badge-on' : 'badge-off'}`}>
                  {selectedListing.status === 'ON_SHELF' ? '在架' : '已下架'}
                </span>
                {selectedListing.inCycle3 && <span className="badge inspector-cycle3">三人闭环</span>}
                {selectedListing.inCycle2 && <span className="badge inspector-cycle2">双人互换</span>}
              </div>
              <h3>{selectedListing.title}</h3>
              <p className="inspector-owner">{selectedListing.ownerName} <span>{selectedListing.ownerStudentNo}</span></p>
              {selectedListing.description && <p className="inspector-description">{selectedListing.description}</p>}

              <dl className="inspector-exchange">
                <div><dt>提供</dt><dd>{selectedListing.offerCategoryName}</dd></div>
                <ArrowRight size={17} aria-hidden="true" />
                <div><dt>想换</dt><dd>{selectedListing.wantCategoryName}</dd></div>
              </dl>
              <dl className="inspector-degree">
                <div><dt><ArrowUpRight size={15} aria-hidden="true" /> 可给出</dt><dd>{outgoing} 条</dd></div>
                <div><dt><ArrowDownLeft size={15} aria-hidden="true" /> 可收到</dt><dd>{incoming} 条</dd></div>
              </dl>
              <div className="inspector-actions">
                {selectedListing.status === 'ON_SHELF' && (
                  <Link to={`/match?listing=${encodeURIComponent(selectedListing.id)}&size=${scope === 'cycle2' || (selectedListing.inCycle2 && !selectedListing.inCycle3) ? 2 : 3}`} className="btn btn-primary">
                    <GitBranch size={16} aria-hidden="true" /> 以此为起点找交换
                  </Link>
                )}
                <Link to={`/listings/${encodeURIComponent(selectedListing.id)}`} className="btn btn-secondary">查看详情</Link>
              </div>
            </div>
          )}

          {selectedStudent && (
            <div className="inspector-detail" aria-live="polite">
              <span className="badge badge-primary">学生节点</span>
              <h3>{selectedStudent.name}</h3>
              <p className="inspector-owner">{selectedStudent.studentNo}</p>
              <h4>发布单</h4>
              {visibleListings.some((listing) => listing.ownerId === selectedStudent.id) ? (
                <ul className="inspector-posts">
                  {visibleListings.filter((listing) => listing.ownerId === selectedStudent.id).map((listing) => (
                    <li key={listing.id}>
                      <button type="button" onClick={() => setSelectedId(listing.id)}>
                        <code>{listing.id}</code> {listing.title} <ArrowRight size={15} aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              ) : <p className="inspector-description">当前视图没有该学生的发布单</p>}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
};
