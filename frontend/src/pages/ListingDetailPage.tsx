import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, GitBranch, Network, Package, Share2, User } from 'lucide-react';
import { CategoryArtwork } from '../components/CategoryArtwork';
import { apiClient, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { ListingView } from '../types/api';

export const ListingDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [listing, setListing] = useState<ListingView | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setLoading(true);
    setError(null);
    apiClient
      .getListing(id)
      .then((res) => {
        if (active) setListing(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiError ? err.message : '加载发布单详情失败');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="card empty-state">
        <p>正在加载发布单详情…</p>
      </div>
    );
  }

  if (error || !listing) {
    return (
      <div className="card empty-state">
        <h3>无法查看该发布单</h3>
        <p>{error || '该发布单不存在或已被移除。'}</p>
        <Link to="/" className="btn btn-primary">
          返回集市
        </Link>
      </div>
    );
  }

  const isOnShelf = listing.status === 'ON_SHELF';
  const isOwner = user?.id === listing.ownerId;

  const date = new Date(listing.updatedAt);
  const updated = Number.isNaN(date.getTime())
    ? listing.updatedAt
    : new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(date);

  return (
    <div className="listing-detail-page">
      <Link to="/" className="btn btn-ghost btn-sm detail-back">
        <ArrowLeft size={15} /> 返回集市
      </Link>
      <article className="card detail-panel">
        <div className="detail-artwork">
          <CategoryArtwork code={listing.offerCategory} />
          <span className="listing-art-label">{listing.offerCategoryName}</span>
        </div>
        <div className="detail-content">
          <div className="detail-eyebrow">
            <span className={`badge ${isOnShelf ? 'badge-on' : 'badge-off'}`}>
              {isOnShelf ? '在架' : '已下架'}
            </span>
            <span>发布编号 {listing.id}</span>
          </div>
          <h1 className="page-title">{listing.title}</h1>
          <div className="exchange-strip" aria-label="品类交换关系">
            <div className="exchange-cat offer"><small>提供</small>{listing.offerCategoryName}</div>
            <ArrowRight size={18} aria-hidden="true" />
            <div className="exchange-cat want"><small>想换</small>{listing.wantCategoryName}</div>
          </div>
          {listing.description && (
            <section className="detail-description">
              <h2>物品描述</h2>
              <p>{listing.description}</p>
            </section>
          )}
          <dl className="detail-facts">
            <div><dt><User size={15} /> 发布者</dt><dd>{listing.ownerName}</dd></div>
            <div><dt><Share2 size={15} /> 匹配关系</dt><dd>可给 {listing.outDegree} · 可收 {listing.inDegree}</dd></div>
            <div><dt>最近更新</dt><dd>{updated}</dd></div>
          </dl>
          <div className="detail-actions">
            {isOnShelf && (
              <>
                <Link to={`/match?listing=${encodeURIComponent(listing.id)}&size=3`} className="btn btn-primary">
                  <GitBranch size={16} /> 查找三人闭环方案
                </Link>
                <Link to={`/match?listing=${encodeURIComponent(listing.id)}&size=2`} className="btn btn-secondary">
                  查找双人直接互换
                </Link>
              </>
            )}
            <Link to={`/graph?listing=${encodeURIComponent(listing.id)}`} className="btn btn-ghost"><Network size={16} /> 在图谱中查看</Link>
            {isOwner && <Link to="/mine" className="btn btn-ghost"><Package size={16} /> 管理发布</Link>}
          </div>
        </div>
      </article>
    </div>
  );
};
