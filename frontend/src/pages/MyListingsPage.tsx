import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowDownCircle, ArrowUpCircle, CheckCircle2, Edit3, PlusCircle } from 'lucide-react';
import { apiClient, ApiError } from '../api/client';
import { ListingCard } from '../components/ListingCard';
import { PublishForm } from '../components/PublishForm';
import { useAuth } from '../context/AuthContext';
import type { ListingView } from '../types/api';

export const MyListingsPage: React.FC = () => {
  const { user, categories, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const returnPath = searchParams.size ? `/mine?${searchParams}` : '/mine';

  const [items, setItems] = useState<ListingView[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<ListingView | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const presetOffer = searchParams.get('offer') || undefined;
  const presetWant = searchParams.get('want') || undefined;

  useEffect(() => {
    if (!authLoading && !user) {
      navigate(`/auth?next=${encodeURIComponent(returnPath)}`, { replace: true });
    }
  }, [authLoading, user, navigate, returnPath]);

  useEffect(() => {
    if (user && searchParams.get('create') === '1') {
      setEditing(null);
      setShowModal(true);
    }
  }, [user, searchParams]);

  const loadMine = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getMyListings(1, 50);
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        navigate(`/auth?next=${encodeURIComponent(returnPath)}`, { replace: true });
        return;
      }
      setError(err instanceof ApiError ? err.message : '加载我的发布失败');
    } finally {
      setLoading(false);
    }
  }, [user, navigate, returnPath]);

  useEffect(() => {
    if (user) {
      loadMine();
    }
  }, [user, loadMine]);

  const closeModal = () => {
    setShowModal(false);
    setEditing(null);
    if (searchParams.has('create') || searchParams.has('offer') || searchParams.has('want')) {
      setSearchParams({}, { replace: true });
    }
  };

  const handleSave = async (payload: {
    title: string;
    description: string;
    offerCategory: string;
    wantCategory: string;
  }) => {
    if (editing) {
      const updated = await apiClient.updateListing(editing.id, payload);
      setToast(`已更新【${updated.title}】。`);
      closeModal();
      await loadMine();
    } else {
      const created = await apiClient.createListing(payload);
      setToast(`已发布【${created.title}】。`);
      closeModal();
      await loadMine();
    }
  };

  const handleToggleStatus = async (item: ListingView) => {
    const nextStatus = item.status === 'ON_SHELF' ? 'OFF_SHELF' : 'ON_SHELF';
    setBusyId(item.id);
    setError(null);
    try {
      const updated = await apiClient.changeListingStatus(item.id, nextStatus);
      setItems((prev) => prev.map((row) => (row.id === updated.id ? updated : row)));
      setToast(
        nextStatus === 'OFF_SHELF'
          ? `【${updated.title}】已下架。`
          : `【${updated.title}】已重新上架。`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : '更新状态失败');
    } finally {
      setBusyId(null);
    }
  };

  if (authLoading || !user) {
    return (
      <div className="card empty-state">
        <p>正在校验登录状态…</p>
      </div>
    );
  }

  const onShelf = items.filter(item => item.status === 'ON_SHELF').length;
  const countLabel = total > items.length ? `共 ${total} 件发布` : `${onShelf} 件在架 · ${items.length - onShelf} 件已下架`;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">我的发布</h1>
          <p className="page-subtitle">
            {user.name}{!loading && !error && ` · ${countLabel}`}
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => {
            setEditing(null);
            setShowModal(true);
          }}
        >
          <PlusCircle size={15} />
          <span>发布闲置</span>
        </button>
      </div>

      {toast && (
        <div className="alert alert-success" role="status">
          <CheckCircle2 size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>{toast}</span>
        </div>
      )}

      {error && (
        <div className="alert alert-danger" role="alert">
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="card empty-state">
          <p>正在加载你的发布记录…</p>
        </div>
      ) : items.length === 0 ? (
        <div className="card empty-state">
          <h3>你还没有发布任何闲置物品</h3>
          <p>发布一件闲置，填写你想换回的品类。</p>
          <button type="button" className="btn btn-primary" onClick={() => setShowModal(true)}>
            立即发布第一条闲置
          </button>
        </div>
      ) : (
        <div className="listings-grid">
          {items.map((item) => {
            const isOnShelf = item.status === 'ON_SHELF';
            return (
              <ListingCard
                key={item.id}
                listing={item}
                footerExtra={
                  <>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => {
                        setEditing(item);
                        setShowModal(true);
                      }}
                    >
                      <Edit3 size={14} />
                      <span>编辑</span>
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${isOnShelf ? 'btn-warning' : 'btn-success'}`}
                      disabled={busyId === item.id}
                      onClick={() => handleToggleStatus(item)}
                    >
                      {isOnShelf ? <ArrowDownCircle size={14} /> : <ArrowUpCircle size={14} />}
                      <span>{busyId === item.id ? '处理中…' : isOnShelf ? '下架' : '重新上架'}</span>
                    </button>
                  </>
                }
              />
            );
          })}
        </div>
      )}

      <div style={{ marginTop: 20 }}>
        <Link to="/match" className="btn btn-ghost btn-sm">
          查看交换方案 →
        </Link>
      </div>

      {showModal && (
        <PublishForm
          categories={categories}
          initialListing={editing}
          presetOffer={presetOffer}
          presetWant={presetWant}
          onSubmit={handleSave}
          onClose={closeModal}
        />
      )}
    </div>
  );
};
