import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  Network,
  PlusCircle,
  RotateCcw,
  Search,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { ListingCard } from '../components/ListingCard';
import { useAuth } from '../context/AuthContext';
import type { GraphOverviewResponse, ListingSort, PaginatedListingsResponse } from '../types/api';

export const MarketPage: React.FC = () => {
  const { categories, user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const category = searchParams.get('category') || '';
  const wantCategory = searchParams.get('wantCategory') || '';
  const q = searchParams.get('q') || '';
  const sort = (searchParams.get('sort') === 'title' ? 'title' : 'new') as ListingSort;
  const page = Math.max(1, Number(searchParams.get('page') || '1') || 1);
  const size = 9;

  const [searchInput, setSearchInput] = useState(q);
  const [data, setData] = useState<PaginatedListingsResponse | null>(null);
  const [stats, setStats] = useState<GraphOverviewResponse['stats'] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      apiClient.getListings({
        category: category || undefined,
        wantCategory: wantCategory || undefined,
        q: q || undefined,
        sort,
        page,
        size,
      }),
      apiClient.getGraphOverview().catch(() => null),
    ])
      .then(([res, overview]) => {
        if (!active) return;
        setData(res);
        if (overview) setStats(overview.stats);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiError ? err.message : '加载集市列表失败，请稍后重试');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, wantCategory, q, sort, page]);

  const updateParams = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (!v) next.delete(k);
      else next.set(k, v);
    });
    if (!('page' in patch)) {
      next.delete('page');
    }
    setSearchParams(next);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    updateParams({ q: searchInput.trim() || null });
  };

  const clearFilters = () => {
    setSearchInput('');
    setSearchParams({});
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.size)) : 1;
  const hasFilters = Boolean(category || wantCategory || q || sort !== 'new');

  return (
    <div>
      <section className="hero-banner">
        <div style={{ maxWidth: 560 }}>
          <h1 className="page-title" style={{ marginBottom: 6 }}>
            校园闲置集市 · 以物换物图匹配
          </h1>
          <p className="page-subtitle">
            发布你手上的闲置并声明期望品类，Neo4j 图数据库实时沿 <code>CAN_GIVE</code>{' '}
            有向边发现双人直接互换与三人闭环交换方案。
          </p>
          <div style={{ display: 'flex', gap: 10, marginTop: 14, flexWrap: 'wrap' }}>
            <Link to={user ? '/mine?create=1' : '/auth?next=/mine?create=1'} className="btn btn-primary">
              <PlusCircle size={15} />
              <span>发布闲置</span>
            </Link>
            <Link to="/graph" className="btn btn-secondary">
              <Network size={15} />
              <span>查看交换图谱全景</span>
            </Link>
          </div>
        </div>

        {stats && (
          <div className="hero-metrics" aria-label="图数据库实时指标">
            <div className="metric-chip">
              <div className="metric-value">{stats.onShelfCount}</div>
              <div className="metric-label">在架发布单</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value" style={{ color: '#2563eb' }}>
                {stats.canGiveEdgeCount}
              </div>
              <div className="metric-label">可给关系边</div>
            </div>
            <div className="metric-chip">
              <div className="metric-value" style={{ color: '#059669' }}>
                {stats.cycle2Count + stats.cycle3Count}
              </div>
              <div className="metric-label">
                闭环 ({stats.cycle2Count}双/{stats.cycle3Count}三)
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="card filter-bar" aria-label="集市筛选栏">
        <div className="field-group">
          <label htmlFor="filter-offer" className="field-label">
            提供品类
          </label>
          <select
            id="filter-offer"
            className="select"
            value={category}
            onChange={(e) => updateParams({ category: e.target.value || null })}
          >
            <option value="">全部提供品类</option>
            {categories.map((cat) => (
              <option key={cat.code} value={cat.code}>
                {cat.name}
              </option>
            ))}
          </select>
        </div>

        <div className="field-group">
          <label htmlFor="filter-want" className="field-label">
            期望品类
          </label>
          <select
            id="filter-want"
            className="select"
            value={wantCategory}
            onChange={(e) => updateParams({ wantCategory: e.target.value || null })}
          >
            <option value="">全部期望品类</option>
            {categories.map((cat) => (
              <option key={cat.code} value={cat.code}>
                {cat.name}
              </option>
            ))}
          </select>
        </div>

        <form onSubmit={handleSearchSubmit} className="field-group">
          <label htmlFor="filter-q" className="field-label">
            关键词搜索
          </label>
          <div style={{ display: 'flex', gap: 6 }}>
            <input
              id="filter-q"
              className="input"
              type="search"
              placeholder="搜计算器、路由器、教材…"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            <button type="submit" className="btn btn-primary btn-sm" aria-label="搜索">
              <Search size={15} />
            </button>
          </div>
        </form>

        <div className="field-group">
          <label htmlFor="filter-sort" className="field-label">
            排序方式
          </label>
          <select
            id="filter-sort"
            className="select"
            value={sort}
            onChange={(e) => updateParams({ sort: e.target.value })}
          >
            <option value="new">按最新发布</option>
            <option value="title">按物品名称</option>
          </select>
        </div>
      </section>

      {error && (
        <div className="alert alert-danger" role="alert">
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="card empty-state">
          <p>正在从 Neo4j 图数据库加载在架发布单…</p>
        </div>
      ) : data && data.items.length > 0 ? (
        <>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 12,
              fontSize: 13,
              color: '#475569',
              flexWrap: 'wrap',
              gap: 8,
            }}
          >
            <span>共找到 {data.total} 条在架发布单</span>
            {hasFilters && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
                <RotateCcw size={13} />
                <span>清除筛选</span>
              </button>
            )}
          </div>

          <div className="listings-grid">
            {data.items.map((item) => (
              <ListingCard key={item.id} listing={item} />
            ))}
          </div>

          <nav className="pagination" aria-label="分页导航">
            <span style={{ fontSize: 13, color: '#64748b' }}>
              第 {data.page} / {totalPages} 页（共 {data.total} 条）
            </span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={data.page <= 1}
                onClick={() => updateParams({ page: String(data.page - 1) })}
              >
                <ChevronLeft size={14} />
                <span>上一页</span>
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={data.page >= totalPages}
                onClick={() => updateParams({ page: String(data.page + 1) })}
              >
                <span>下一页</span>
                <ChevronRight size={14} />
              </button>
            </div>
          </nav>
        </>
      ) : (
        <div className="card empty-state">
          <h3>没有找到符合条件的在架物品</h3>
          <p>当前筛选条件下暂无在架发布单。你可以清除筛选条件查看全部物品，或自己发布一条闲置。</p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
            {hasFilters && (
              <button type="button" className="btn btn-primary" onClick={clearFilters}>
                <RotateCcw size={14} />
                <span>清除筛选条件</span>
              </button>
            )}
            <Link to={user ? '/mine?create=1' : '/auth?next=/mine'} className="btn btn-secondary">
              发布闲置
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
