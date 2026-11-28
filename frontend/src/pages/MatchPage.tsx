import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  Code2,
  GitBranch,
  Lightbulb,
  Package,
  PlusCircle,
  RefreshCw,
  Repeat2,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { MatchGraph } from '../components/MatchGraph';
import { TransferList } from '../components/TransferList';
import { useAuth } from '../context/AuthContext';
import type { ListingView, MatchResponse } from '../types/api';
import '../match-showcase.css';

const exchangeLabels = { 2: '双人互换', 3: '三人闭环' } as const;

export const MatchPage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const listingId = searchParams.get('listing') || '';
  const size: 2 | 3 = searchParams.get('size') === '2' ? 2 : 3;
  const alternateSize = size === 3 ? 2 : 3;

  const [marketItems, setMarketItems] = useState<ListingView[]>([]);
  const [marketStatus, setMarketStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [query, setQuery] = useState<{
    listingId: string;
    size: 2 | 3;
    data: MatchResponse | null;
    error: string | null;
  } | null>(null);
  const [selectedCycleIdx, setSelectedCycleIdx] = useState(0);
  const [selectedStep, setSelectedStep] = useState<number | null>(null);
  const [hoveredStep, setHoveredStep] = useState<number | null>(null);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    setMarketStatus('loading');
    apiClient.getListings({ page: 1, size: 50, sort: 'new' }).then(
      (res) => {
        if (!active) return;
        setMarketItems(res.items);
        setMarketStatus('ready');
      },
      () => {
        if (active) setMarketStatus('error');
      },
    );
    return () => {
      active = false;
    };
  }, [revision]);

  useEffect(() => {
    if (!listingId && marketItems.length > 0) {
      const start = marketItems.find((item) => item.id === 'L001') ?? marketItems[0];
      setSearchParams({ listing: start.id, size: String(size) }, { replace: true });
    }
  }, [listingId, marketItems, setSearchParams, size]);

  useEffect(() => {
    if (!listingId) return;

    let active = true;
    setQuery(null);
    setSelectedCycleIdx(0);
    setSelectedStep(null);
    setHoveredStep(null);
    apiClient.getMatches(listingId, size).then(
      (data) => {
        if (active) setQuery({ listingId, size, data, error: null });
      },
      (err: unknown) => {
        if (!active) return;
        setQuery({
          listingId,
          size,
          data: null,
          error: err instanceof ApiError ? err.message : '查询交换方案失败，请重试',
        });
      },
    );
    return () => {
      active = false;
    };
  }, [listingId, revision, size]);

  const currentQuery = query?.listingId === listingId && query.size === size ? query : null;
  const matchData = currentQuery?.data;
  const loading = listingId ? !currentQuery : marketStatus === 'loading' || marketItems.length > 0;
  const error = currentQuery?.error ?? (!listingId && marketStatus === 'error' ? '无法加载在架物品，请重试' : null);
  const startListing = matchData?.startListing ?? marketItems.find((item) => item.id === listingId);
  const activeCycle = matchData?.cycles[selectedCycleIdx];
  const activeStep = hoveredStep ?? selectedStep;

  function selectStep(step: number) {
    setSelectedStep((prev) => (prev === step ? null : step));
  }

  function changeSize(next: 2 | 3) {
    if (next !== size) setSearchParams({ listing: listingId, size: String(next) });
  }

  return (
    <div className="match-showcase">
      <div className="page-header match-heading">
        <div>
          <h1 className="page-title">交换闭环方案查询</h1>
          <p className="page-subtitle">选择一条发布单，查看可以完成的交换和每件物品的交接去向。</p>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => setRevision((value) => value + 1)}
          disabled={loading}
        >
          <RefreshCw size={15} aria-hidden="true" />
          刷新匹配
        </button>
      </div>

      <section className="card match-controls" aria-label="匹配条件">
        <div className="match-fields">
          <div className="field-group">
            <label htmlFor="match-start-select" className="field-label">起点发布单</label>
            <select
              id="match-start-select"
              className="select"
              value={listingId}
              disabled={!marketItems.length}
              onChange={(event) => setSearchParams({ listing: event.target.value, size: String(size) })}
            >
              {!listingId && <option value="">选择在架发布单</option>}
              {marketItems.map((item) => (
                <option key={item.id} value={item.id}>[{item.id}] {item.title}</option>
              ))}
              {listingId && !marketItems.some((item) => item.id === listingId) && (
                <option value={listingId}>{startListing?.title ?? listingId}</option>
              )}
            </select>
          </div>

          <div className="field-group">
            <span id="cycle-size-label" className="field-label">交换方式</span>
            <div className="match-toggle" role="group" aria-labelledby="cycle-size-label">
              <button type="button" aria-pressed={size === 2} onClick={() => changeSize(2)}>
                <Repeat2 size={16} aria-hidden="true" /> 双人互换
              </button>
              <button type="button" aria-pressed={size === 3} onClick={() => changeSize(3)}>
                <GitBranch size={16} aria-hidden="true" /> 三人闭环
              </button>
            </div>
          </div>
        </div>

        {startListing && (
          <div className="match-selection">
            <div className="match-selection-item">
              <span className="match-selection-icon"><Package size={19} aria-hidden="true" /></span>
              <div>
                <Link to={`/listings/${encodeURIComponent(startListing.id)}`}>{startListing.title}</Link>
                <small>{startListing.ownerName} · {startListing.id}</small>
              </div>
            </div>
            <div className="match-selection-tags">
              <span className="match-category">提供 <strong>{startListing.offerCategoryName}</strong></span>
              <ArrowRight size={15} aria-hidden="true" />
              <span className="match-category match-want">期望 <strong>{startListing.wantCategoryName}</strong></span>
              <span className={`badge ${startListing.status === 'ON_SHELF' ? 'badge-on' : 'badge-off'}`}>
                {startListing.status === 'ON_SHELF' ? '在架' : '已下架'}
              </span>
            </div>
          </div>
        )}
      </section>

      {error && (
        <div className="alert alert-danger" role="alert">
          <AlertTriangle size={18} aria-hidden="true" /> <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="card empty-state" role="status"><p>正在查找{exchangeLabels[size]}方案…</p></div>
      ) : matchData?.status === 'OFF_SHELF' ? (
        <section className="card empty-state match-empty">
          <h3>{matchData.message}</h3>
          <div className="match-empty-actions">
            {user?.id === matchData.startListing.ownerId && (
              <Link to="/mine" className="btn btn-primary">管理我的发布</Link>
            )}
            <Link to="/" className="btn btn-secondary">返回集市</Link>
          </div>
        </section>
      ) : matchData?.status === 'FOUND' && activeCycle ? (
        <>
          <div className="match-results-bar">
            <strong role="status">{matchData.message}</strong>
            {matchData.cycles.length > 1 && (
              <div className="match-scheme-picker" role="group" aria-label="选择交换方案">
                {matchData.cycles.map((cycle, index) => (
                  <button
                    key={cycle.cycleKey}
                    type="button"
                    className={`btn btn-sm ${index === selectedCycleIdx ? 'btn-primary' : 'btn-secondary'}`}
                    aria-pressed={index === selectedCycleIdx}
                    onClick={() => {
                      setSelectedCycleIdx(index);
                      setSelectedStep(null);
                      setHoveredStep(null);
                    }}
                  >
                    方案 {index + 1}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="match-layout">
            <section className="card match-graph-panel" aria-labelledby="match-graph-title">
              <h2 id="match-graph-title">交换关系图</h2>
              <MatchGraph
                cycle={activeCycle}
                activeStep={activeStep}
                onSelectStep={selectStep}
                onHoverStep={setHoveredStep}
              />
            </section>
            <section className="card match-transfer-panel" aria-labelledby="match-transfers-title">
              <div className="match-panel-heading">
                <h2 id="match-transfers-title">逐步交接清单</h2>
                <span>{activeCycle.transfers.length} 次交接</span>
              </div>
              <TransferList
                transfers={activeCycle.transfers}
                activeStep={activeStep}
                selectedStep={selectedStep}
                onSelectStep={selectStep}
                onHoverStep={setHoveredStep}
              />
            </section>
          </div>
        </>
      ) : matchData?.status === 'EMPTY' ? (
        <section className="card match-empty">
          <div className="empty-state">
            <h3>{matchData.message}</h3>
            <div className="match-empty-actions">
              <button type="button" className="btn btn-secondary" onClick={() => changeSize(alternateSize)}>
                查找{exchangeLabels[alternateSize]}
              </button>
              <Link to="/" className="btn btn-ghost">返回集市</Link>
            </div>
          </div>

          {matchData.gapHints.length > 0 && (
            <div className="match-gap">
              <h2><Lightbulb size={19} aria-hidden="true" /> 闭环缺口提示</h2>
              <div className="match-gap-grid">
                {matchData.gapHints.map((hint) => {
                  const prefill = `/mine?create=1&offer=${encodeURIComponent(hint.missingOfferCategory)}&want=${encodeURIComponent(hint.missingWantCategory)}`;
                  return (
                    <article
                      key={`${hint.targetSize}:${hint.missingOfferCategory}:${hint.missingWantCategory}:${hint.existingPartnerListingId ?? ''}`}
                      className="match-gap-card"
                    >
                      <h3>{hint.targetSize === 3 ? '三人闭环还缺一条发布' : '双人互换所需的发布'}</h3>
                      {hint.existingPartnerListingId && (
                        <Link
                          className="match-gap-partner"
                          to={`/listings/${encodeURIComponent(hint.existingPartnerListingId)}`}
                        >
                          可衔接 {hint.existingPartnerName} · {hint.existingPartnerItem}
                        </Link>
                      )}
                      <div className="match-gap-categories">
                        <div><span>提供</span><strong>{hint.missingOfferCategoryName}</strong></div>
                        <ArrowRight size={17} aria-hidden="true" />
                        <div><span>期望</span><strong>{hint.missingWantCategoryName}</strong></div>
                      </div>
                      <Link
                        to={user ? prefill : `/auth?next=${encodeURIComponent(prefill)}`}
                        className="btn btn-secondary btn-sm"
                      >
                        <PlusCircle size={15} aria-hidden="true" /> 发布此互补闲置
                      </Link>
                    </article>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      ) : !error ? (
        <section className="card empty-state match-empty">
          <h3>暂无在架发布</h3>
          <Link to={user ? '/mine?create=1' : '/auth?next=%2Fmine%3Fcreate%3D1'} className="btn btn-primary">
            发布闲置
          </Link>
        </section>
      ) : null}

      {matchData && matchData.status !== 'OFF_SHELF' && (
        <details className="card match-query-panel">
          <summary>
            <span><Code2 size={18} aria-hidden="true" /> Cypher 查询详情</span>
            <ChevronDown size={17} aria-hidden="true" />
          </summary>
          <div className="match-query-content">
            <dl className="match-query-stats">
              <div><dt>候选路径</dt><dd>{matchData.queryMeta.rawPaths}</dd></div>
              <div><dt>去重后方案</dt><dd>{matchData.queryMeta.uniqueCycles}</dd></div>
              <div><dt>匹配耗时</dt><dd>{matchData.queryMeta.elapsedMs} <small>ms</small></dd></div>
            </dl>
            <div className="match-query-code">
              <div>
                <h3>查询语句</h3>
                <pre tabIndex={0} aria-label="Cypher 查询语句"><code>{matchData.queryMeta.cypher}</code></pre>
              </div>
              <div>
                <h3>参数</h3>
                <pre tabIndex={0} aria-label="Cypher 查询参数"><code>{JSON.stringify(matchData.queryMeta.params, null, 2)}</code></pre>
              </div>
            </div>
          </div>
        </details>
      )}
    </div>
  );
};
