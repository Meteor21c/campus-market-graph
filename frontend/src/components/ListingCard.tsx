import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, GitBranch } from 'lucide-react';
import type { ListingView } from '../types/api';
import { CategoryArtwork } from './CategoryArtwork';

interface ListingCardProps {
  listing: ListingView;
  footerExtra?: React.ReactNode;
}

export const ListingCard: React.FC<ListingCardProps> = ({ listing, footerExtra }) => {
  const isOnShelf = listing.status === 'ON_SHELF';

  return (
    <article className="card listing-card">
      <div className="listing-artwork">
        <CategoryArtwork code={listing.offerCategory} />
        <span className="listing-art-label">{listing.offerCategoryName}</span>
        <span className={`badge ${isOnShelf ? 'badge-on' : 'badge-off'}`}>
          {isOnShelf ? '在架' : '已下架'}
        </span>
      </div>
      <div className="listing-body">
        <Link to={`/listings/${listing.id}`} className="listing-title">
          {listing.title}
        </Link>
        {listing.description && <p className="listing-desc">{listing.description}</p>}
        <div className="exchange-strip" aria-label="品类交换关系">
          <div className="exchange-cat offer"><small>提供</small>{listing.offerCategoryName}</div>
          <ArrowRight size={16} aria-hidden="true" />
          <div className="exchange-cat want"><small>想换</small>{listing.wantCategoryName}</div>
        </div>
        <div className="listing-meta">
          <span className="listing-owner">{listing.ownerName}</span>
          <span title="可给物品的发布数与可接收物品的发布数">
            可给 {listing.outDegree} · 可收 {listing.inDegree}
          </span>
        </div>
        <div className="listing-actions">
          {isOnShelf && (
            <Link
              to={`/match?listing=${encodeURIComponent(listing.id)}&size=3`}
              className="btn btn-primary btn-sm"
            >
              <GitBranch size={15} />
              <span>找交换</span>
            </Link>
          )}
          <Link to={`/listings/${listing.id}`} className="btn btn-secondary btn-sm">详情</Link>
          {footerExtra}
        </div>
      </div>
    </article>
  );
};
