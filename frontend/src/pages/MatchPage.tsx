import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Code2,
  GitBranch,
  Lightbulb,
  PlusCircle,
  RefreshCw,
} from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { MatchGraph } from '../components/MatchGraph';
import { TransferList } from '../components/TransferList';
import { useAuth } from '../context/AuthContext';
import type { ListingView, MatchResponse } from '../types/api';

export const MatchPage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const listingIdParam = searchParams.get('listing') || '';
  const sizeParam: 2 | 3 = searchParams.get('size') === '2' ? 2 : 3;

  const [marketItems, setMarketItems] = useState<ListingView[]>([]);
  const [matchData, setMatchData] = useState<MatchResponse | null>(null);
  const [selectedCycleIdx, setSelectedCycleIdx] = useState(0);
  const [activeStep, setActiveStep] = useState<number | null>(null);
  const [showCypher, setShowCypher] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 加载在架列表供快捷切换起点
  useEffect(() => {
    let active = true;
    apiClient
      .getListings({ page: 1, size: 50, sort: 'new' })
      .then((res) => {
        if (!active) return;
        setMarketItems(res.items);
        if (!listingIdParam && res.items.length > 0) {
          const defaultItem = res.items.find((x) => x.id === 'L001') || res.items[0];
          setSearchParams({ listing: defaultItem.id, size: String(sizeParam) }, { replace: true });
        }
      })
      .catch(() => {
        /* 交由下方主请求展示错误 */
      });
    return () => {
      active = false;
    };
  }, [listingIdParam, sizeParam, setSearchParams]);

  const fetchMatch = (targetId: string, targetSize: 2 | 3) => {
    if (!targetId) return;
    setLoading(true);
    setError(null);
    setActiveStep(null);
    setSelectedCycleIdx(0);
    apiClient
      .getMatches(targetId, targetSize)
      .then((res) => setMatchData(res))
      .catch((err) => {
        setMatchData(null);
        setError(err instanceof ApiError ? err.message : '查询交换方案失败，请稍后重试');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (listingIdParam) {
      fetchMatch(listingIdParam, sizeParam);
    }
  }, [listingIdParam, sizeParam]);

  const activeCycle = matchData?.cycles[selectedCycleIdx] ?? null;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">交换闭环方案查询</h1>
          <p className="page-subtitle">
            以指定发布单为锚点，由 Neo4j 沿 <code>CAN_GIVE</code> 有向边实时检索闭环，左侧关系图与右侧交接清单同源渲染。
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => fetchMatch(listingIdParam, sizeParam)}
          disabled={loading || !listingIdParam}
        >
          <RefreshCw size={14} />
          <span>刷新匹配</span>
        </button>
      </div>

      {/* 查询控制栏 */}
      <section className="card card-padded" style={{ marginBottom: 18 }}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: 14,
            alignItems: 'end',
          }}
        >
          <div className="field-group">
            <label htmlFor="match-start-select" className="field-label">
              选择起点发布单
            </label>
            <select
              id="match-start-select"
              className="select"
              value={listingIdParam}
              onChange={(e) => setSearchParams({ listing: e.target.value, size: String(sizeParam) })}
            >
              {marketItems.map((item) => (
                <option key={item.id} value={item.id}>
                  [{item.id}] {item.ownerName.split('（')[0]} · {item.title}（{item.offerCategoryName}→
                  {item.wantCategoryName}）
                </option>
              ))}
              {listingIdParam && !marketItems.some((m) => m.id === listingIdParam) && (
                <option value={listingIdParam}>当前发布单：{listingIdParam}（可能已下架）</option>
              )}
            </select>
          </div>

          <div className="field-group">
            <span className="field-label">交换人数（闭环长度）</span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                className={`btn ${sizeParam === 2 ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setSearchParams({ listing: listingIdParam, size: '2' })}
                style={{ flex: 1 }}
              >
                <GitBranch size={14} />
                <span>双人互换（2 人）</span>
              </button>
              <button
                type="button"
                className={`btn ${sizeParam === 3 ? 'btn-primary' : 'btn-secondary'}`}
                onClick={() => setSearchParams({ listing: listingIdParam, size: '3' })}
                style={{ flex: 1 }}
              >
                <GitBranch size={14} />
                <span>三人闭环（3 人）</span>
              </button>
            </div>
          </div>
        </div>

        {matchData && (
          <div
            style={{
              marginTop: 14,
              paddingTop: 14,
              borderTop: '1px solid #e2e8f0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 10,
              flexWrap: 'wrap',
              fontSize: 14,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <strong>起点：{matchData.startListing.title}</strong>
              <span className="badge badge-on">提供：{matchData.startListing.offerCategoryName}</span>
              <ArrowRight size={14} style={{ color: '#64748b' }} />
              <span className="badge badge-primary">
                期望：{matchData.startListing.wantCategoryName}
              </span>
              <span
                className={`badge ${
                  matchData.startListing.status === 'ON_SHELF' ? 'badge-on' : 'badge-off'
                }`}
              >
                {matchData.startListing.status === 'ON_SHELF' ? '在架' : '已下架'}
              </span>
            </div>
            <span style={{ fontSize: 13, color: '#64748b' }}>
              Neo4j 查询耗时：<strong>{matchData.queryMeta.elapsedMs} ms</strong>
            </span>
          </div>
        )}
      </section>

      {error && (
        <div className="alert alert-danger" role="alert">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="card empty-state">
          <p>正在图数据库中检索长度 {sizeParam} 的交换闭环…</p>
        </div>
      ) : matchData?.status === 'OFF_SHELF' ? (
        <div className="card empty-state">
          <span className="badge badge-warn">发布状态提示</span>
          <h3>{matchData.message}</h3>
          <p>
            已下架的发布单其所有 <code>CAN_GIVE</code> 关系均已从图中清除。请先在「我的发布」中重新上架，或选择其他在架物品重新匹配。
          </p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
            <Link to="/" className="btn btn-primary">
              返回集市浏览
            </Link>
            <Link to="/mine" className="btn btn-secondary">
              管理我的发布
            </Link>
          </div>
        </div>
      ) : matchData?.status === 'FOUND' && activeCycle ? (
        <>
          {matchData.cycles.length > 1 && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                marginBottom: 14,
                flexWrap: 'wrap',
              }}
            >
              <span style={{ fontSize: 13, color: '#475569', fontWeight: 600 }}>
                已去重方案（共 {matchData.cycles.length} 个）：
              </span>
              {matchData.cycles.map((c, idx) => (
                <button
                  key={c.cycleKey}
                  type="button"
                  className={`btn btn-sm ${idx === selectedCycleIdx ? 'btn-primary' : 'btn-secondary'}`}
                  onClick={() => {
                    setSelectedCycleIdx(idx);
                    setActiveStep(null);
                  }}
                >
                  方案 {idx + 1}
                </button>
              ))}
            </div>
          )}

          <div className="match-layout">
            <section className="card card-padded">
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  marginBottom: 10,
                  gap: 8,
                  flexWrap: 'wrap',
                }}
              >
                <h2 style={{ margin: 0, fontSize: 16 }}>
                  交换关系闭环图（方案 {selectedCycleIdx + 1} / 共 {matchData.cycles.length} 个）
                </h2>
                <span className="badge badge-on">{activeCycle.size} 人闭环成立</span>
              </div>
              <MatchGraph
                cycle={activeCycle}
                activeStep={activeStep}
                onSelectStep={setActiveStep}
              />
            </section>

            <section className="card card-padded">
              <h2 style={{ margin: '0 0 6px', fontSize: 16 }}>逐步交接清单</h2>
              <p style={{ margin: '0 0 14px', fontSize: 13, color: '#64748b' }}>
                严格按有向环顺序生成，每个人交出一件闲置并收获期望品类的物品；悬停任意步骤可在左侧图中高亮对应流向。
              </p>
              <TransferList
                transfers={activeCycle.transfers}
                activeStep={activeStep}
                onSelectStep={setActiveStep}
              />
              <div className="alert alert-info" style={{ marginTop: 14, marginBottom: 0 }}>
                <span>
                  说明：方案为基于当前图状态的实时可行建议，系统不锁定库存或预留物品，请参与同学在线下协商确认后按序交接。
                </span>
              </div>
            </section>
          </div>
        </>
      ) : matchData ? (
        <section className="card card-padded">
          <div className="empty-state" style={{ paddingBottom: 18 }}>
            <span className="badge badge-warn">暂无闭环</span>
            <h3>{matchData.message}</h3>
            <p>
              当前图中从【{matchData.startListing.title}】出发尚未形成长度为 {sizeParam}{' '}
              的有向闭环。你可以尝试切换为{sizeParam === 3 ? '双人互换' : '三人闭环'}
              ，或查看下方由图邻接分析生成的「闭环缺口提示」。
            </p>
            <div style={{ display: 'flex', justifyContent: 'center', gap: 10, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  setSearchParams({
                    listing: listingIdParam,
                    size: sizeParam === 3 ? '2' : '3',
                  })
                }
              >
                切换查{sizeParam === 3 ? '双人互换' : '三人闭环'}
              </button>
              <Link to="/" className="btn btn-secondary">
                返回集市
              </Link>
            </div>
          </div>

          {matchData.gapHints.length > 0 && (
            <div style={{ borderTop: '1px solid #e2e8f0', paddingTop: 18 }}>
              <h3
                style={{
                  margin: '0 0 12px',
                  fontSize: 15,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  color: '#92400e',
                }}
              >
                <Lightbulb size={17} />
                <span>闭环缺口提示（基于图 1 跳邻接链分析）</span>
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {matchData.gapHints.map((hint, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: 14,
                      borderRadius: 10,
                      background: '#fffbeb',
                      border: '1px solid #fde68a',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: 12,
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ flex: 1, minWidth: 220 }}>
                      <div style={{ marginBottom: 4 }}>
                        <span className="badge badge-warn">
                          补齐 {hint.targetSize} 人闭环所需：提供 {hint.missingOfferCategoryName} → 期望{' '}
                          {hint.missingWantCategoryName}
                        </span>
                      </div>
                      <div style={{ fontSize: 14, color: '#78350f' }}>{hint.description}</div>
                    </div>
                    <Link
                      to={
                        user
                          ? `/mine?create=1&offer=${hint.missingOfferCategory}&want=${hint.missingWantCategory}`
                          : `/auth?next=${encodeURIComponent(
                              `/mine?create=1&offer=${hint.missingOfferCategory}&want=${hint.missingWantCategory}`,
                            )}`
                      }
                      className="btn btn-warning btn-sm"
                    >
                      <PlusCircle size={14} />
                      <span>发布此互补闲置</span>
                    </Link>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      ) : null}

      {/* 可折叠的 Cypher 透明查询面板 */}
      {matchData && (
        <section className="card card-padded" style={{ marginTop: 18 }}>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ width: '100%', justifyContent: 'space-between', padding: '2px 0' }}
            onClick={() => setShowCypher((v) => !v)}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
              <Code2 size={16} />
              <span>Cypher 参数化查询透视（真实 Neo4j 执行详情）</span>
            </span>
            {showCypher ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>

          {showCypher && (
            <div style={{ marginTop: 10 }}>
              <div
                style={{
                  display: 'flex',
                  gap: 12,
                  flexWrap: 'wrap',
                  fontSize: 13,
                  color: '#475569',
                }}
              >
                <span>
                  参数：<code>{JSON.stringify(matchData.queryMeta.params)}</code>
                </span>
                <span>原始候选路径：{matchData.queryMeta.rawPaths} 条</span>
                <span>规范去重后方案：{matchData.queryMeta.uniqueCycles} 个</span>
                <span>数据库执行耗时：{matchData.queryMeta.elapsedMs} ms</span>
              </div>
              <pre className="code-block">{matchData.queryMeta.cypher}</pre>
            </div>
          )}
        </section>
      )}
    </div>
  );
};
