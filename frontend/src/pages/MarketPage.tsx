import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ChevronLeft,
  ChevronRight,
  ArrowUpRight,
  GitBranch,
  PlusCircle,
  RotateCcw,
  Search,
} from 'lucide-react';
import cover from '../assets/campus-swap.webp';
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
  const page = Math.max(1, Number.parseInt(searchParams.get('page') || '1', 10) || 1);
  const size = 9;

  const [searchInput, setSearchInput] = useState(q);
  const [data, setData] = useState<PaginatedListingsResponse | null>(null);
  const [overview, setOverview] = useState<GraphOverviewResponse | null>(null);
  const [requestVersion, setRequestVersion] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSearchInput(q);
  }, [q]);

  useEffect(() => {
    let active = true;
    apiClient.getGraphOverview()
      .then(result => { if (active) setOverview(result); })
      .catch(() => { if (active) setOverview(null); });
    return () => { active = false; };
  }, [requestVersion]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiClient.getListings({
      category: category || undefined,
      wantCategory: wantCategory || undefined,
      q: q || undefined,
      sort,
      page,
      size,
    })
      .then((res) => {
        if (!active) return;
        setData(res);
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
  }, [category, wantCategory, q, sort, page, requestVersion]);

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

  const threeWayListing = overview?.cycles3[0]?.[0];
  const twoWayListing = overview?.cycles2[0]?.[0];
  const featuredListing = threeWayListing ?? twoWayListing;
  const featuredSize = threeWayListing ? 3 : 2;
  const publishPath = '/mine?create=1';
  const publishLink = user ? publishPath : `/auth?next=${encodeURIComponent(publishPath)}`;

  return (
    <div className="market-page">
      <section className="market-hero">
        <img src={cover} alt="" className="market-hero-photo" />
        <div className="market-hero-content">
          <h1>校园闲置集市</h1>
          <p>发布手上的闲置，发现双人互换和三人交换方案。</p>
          <div className="market-hero-actions">
            <Link to={publishLink} className="btn market-publish">
              <PlusCircle size={17} />
              <span>发布闲置</span>
            </Link>
            <Link
              to={featuredListing ? `/match?listing=${encodeURIComponent(featuredListing)}&size=${featuredSize}` : '/match'}
              className="btn market-match-link"
            >
              <GitBranch size={17} />
              <span>{featuredListing ? `查看${featuredSize === 3 ? '三人交换' : '双人互换'}` : '找交换'}</span>
            </Link>
          </div>
        </div>
      </section>

      {overview && (
        <div className="market-overview" aria-label="集市与图谱概况">
          <div><strong>{overview.stats.onShelfCount}</strong><span>在架物品</span></div>
          <div><strong>{overview.stats.canGiveEdgeCount}</strong><span>可给关系</span></div>
          <div><strong>{overview.stats.cycle2Count}</strong><span>双人互换</span></div>
          <div><strong>{overview.stats.cycle3Count}</strong><span>三人闭环</span></div>
          <Link to="/graph">查看交换图谱全景 <ArrowUpRight size={16} /></Link>
        </div>
      )}

      <div className="market-section-heading">
        <div>
          <h2>浏览闲置</h2>
          {data && !loading && !error && <span role="status">共找到 {data.total} 条在架发布单</span>}
        </div>
        {hasFilters && !error && data && data.items.length > 0 && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={clearFilters}>
            <RotateCcw size={14} /> 清除筛选
          </button>
        )}
      </div>
      <section className="card filter-bar market-filters" aria-label="集市筛选栏">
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

        <form onSubmit={handleSearchSubmit} className="field-group market-search">
          <label htmlFor="filter-q" className="field-label">
            关键词搜索
          </label>
          <div className="search-field">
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
            onChange={(e) => updateParams({ sort: e.target.value === 'title' ? 'title' : null })}
          >
            <option value="new">按最新发布</option>
            <option value="title">按物品名称</option>
          </select>
        </div>
      </section>

      {error ? (
        <div className="card empty-state" role="alert">
          <h3>集市加载失败</h3>
          <p>{error}</p>
          <button type="button" className="btn btn-secondary" onClick={() => setRequestVersion(previous => previous + 1)}>
            <RotateCcw size={15} /> 重新加载
          </button>
        </div>
      ) : loading ? (
        <div className="card empty-state" role="status"><p>正在加载闲置物品…</p></div>
      ) : data && data.items.length > 0 ? (
        <>
          <div className="listings-grid">
            {data.items.map((item) => (
              <ListingCard key={item.id} listing={item} />
            ))}
          </div>

          {totalPages > 1 && <nav className="pagination" aria-label="分页导航">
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
          </nav>}
        </>
      ) : (
        <div className="card empty-state">
          <h3>没有找到符合条件的在架物品</h3>
          <p>{hasFilters ? '换个关键词或清除筛选。' : '发布一件闲置，开始换物。'}</p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
            {hasFilters && (
              <button type="button" className="btn btn-primary" onClick={clearFilters}>
                <RotateCcw size={14} />
                <span>清除筛选条件</span>
              </button>
            )}
            <Link to={publishLink} className="btn btn-secondary">
              发布闲置
            </Link>
          </div>
        </div>
      )}
    </div>
  );
};
