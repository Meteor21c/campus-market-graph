import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, GitBranch, Network, Package, Share2, User } from 'lucide-react';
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

  return (
    <div style={{ maxWidth: 860, margin: '0 auto' }}>
      <div style={{ marginBottom: 14 }}>
        <Link to="/" className="btn btn-ghost btn-sm">
          <ArrowLeft size={14} />
          <span>返回集市</span>
        </Link>
      </div>

      <article className="card card-padded">
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
            marginBottom: 14,
          }}
        >
          <div>
            <span className="badge badge-primary" style={{ marginBottom: 8 }}>
              发布编号：{listing.id}
            </span>
            <h1 className="page-title" style={{ marginBottom: 0 }}>
              {listing.title}
            </h1>
          </div>
          <span className={`badge ${isOnShelf ? 'badge-on' : 'badge-off'}`}>
            {isOnShelf ? '在架 · 参与匹配' : '已下架 · 暂不参与匹配'}
          </span>
        </div>

        <div className="exchange-strip" style={{ padding: '14px 16px', marginBottom: 18 }}>
          <span className="exchange-cat offer" style={{ fontSize: 15 }}>
            提供品类：{listing.offerCategoryName}
          </span>
          <ArrowRight size={18} style={{ color: '#64748b' }} />
          <span className="exchange-cat want" style={{ fontSize: 15 }}>
            期望品类：{listing.wantCategoryName}
          </span>
        </div>

        <div style={{ marginBottom: 20 }}>
          <h2 style={{ fontSize: 15, margin: '0 0 8px', color: '#334155' }}>物品描述与成色说明</h2>
          <p style={{ margin: 0, color: '#1e293b', fontSize: 15 }}>
            {listing.description || '发布者暂未补充说明。'}
          </p>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: 12,
            padding: 14,
            background: '#f8fafc',
            borderRadius: 10,
            border: '1px solid #e2e8f0',
            marginBottom: 20,
          }}
        >
          <div>
            <div style={{ fontSize: 13, color: '#64748b' }}>
              <User size={13} style={{ verticalAlign: '-2px', marginRight: 4 }} />
              发布同学
            </div>
            <div style={{ fontWeight: 600 }}>{listing.ownerName}</div>
          </div>
          <div>
            <div style={{ fontSize: 13, color: '#64748b' }}>
              <Share2 size={13} style={{ verticalAlign: '-2px', marginRight: 4 }} />
              图节点连通度
            </div>
            <div style={{ fontWeight: 600 }}>
              可给（出边）{listing.outDegree} 条 · 被需（入边）{listing.inDegree} 条
            </div>
          </div>
          <div>
            <div style={{ fontSize: 13, color: '#64748b' }}>最近更新</div>
            <div style={{ fontWeight: 600 }}>{listing.updatedAt.replace('T', ' ').replace('Z', '')}</div>
          </div>
        </div>

        {!isOnShelf && (
          <div className="alert alert-warn">
            <span>该发布单当前处于下架状态，其 CAN_GIVE 匹配边已从图中清空，重新上架后将自动重建。</span>
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <Link
            to={`/match?listing=${encodeURIComponent(listing.id)}&size=2`}
            className="btn btn-primary"
          >
            <GitBranch size={15} />
            <span>查找双人直接互换</span>
          </Link>
          <Link
            to={`/match?listing=${encodeURIComponent(listing.id)}&size=3`}
            className="btn btn-success"
          >
            <GitBranch size={15} />
            <span>查找三人闭环方案</span>
          </Link>
          <Link to="/graph" className="btn btn-secondary">
            <Network size={15} />
            <span>在图谱全景中查看</span>
          </Link>
          {isOwner && (
            <Link to="/mine" className="btn btn-secondary">
              <Package size={15} />
              <span>去我的发布管理</span>
            </Link>
          )}
        </div>
      </article>
    </div>
  );
};
