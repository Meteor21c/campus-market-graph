import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, GitBranch, Info, Share2 } from 'lucide-react';
import type { ListingView } from '../types/api';

interface ListingCardProps {
  listing: ListingView;
  footerExtra?: React.ReactNode;
}

export const ListingCard: React.FC<ListingCardProps> = ({ listing, footerExtra }) => {
  const isOnShelf = listing.status === 'ON_SHELF';

  return (
    <article className="card listing-card">
      <div>
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            gap: 8,
            marginBottom: 6,
          }}
        >
          <Link to={`/listings/${listing.id}`} className="listing-title">
            {listing.title}
          </Link>
          <span className={`badge ${isOnShelf ? 'badge-on' : 'badge-off'}`}>
            {isOnShelf ? '在架' : '已下架'}
          </span>
        </div>

        <p className="listing-desc">{listing.description || '发布者未填写详细描述'}</p>

        <div className="exchange-strip" aria-label="品类交换关系">
          <span className="exchange-cat offer">提供：{listing.offerCategoryName}</span>
          <ArrowRight size={14} style={{ color: '#64748b', flexShrink: 0 }} />
          <span className="exchange-cat want">期望：{listing.wantCategoryName}</span>
        </div>

        <div className="listing-meta">
          <span>发布者：{listing.ownerName}</span>
          <span title="在 Neo4j 图中当前出边与入边的 CAN_GIVE 关系数量">
            <Share2 size={13} style={{ verticalAlign: '-2px', marginRight: 3 }} />
            可给 {listing.outDegree} · 期望 {listing.inDegree}
          </span>
        </div>
      </div>

      <div className="listing-actions">
        <Link
          to={`/match?listing=${encodeURIComponent(listing.id)}&size=3`}
          className="btn btn-primary btn-sm"
        >
          <GitBranch size={14} />
          <span>找交换</span>
        </Link>
        <Link to={`/listings/${listing.id}`} className="btn btn-secondary btn-sm">
          <Info size={14} />
          <span>详情</span>
        </Link>
        {footerExtra}
      </div>
    </article>
  );
};
