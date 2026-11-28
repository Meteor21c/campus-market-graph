import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { ApiError } from '../api/client';
import type { CategoryView, ListingView } from '../types/api';

interface PublishFormProps {
  categories: CategoryView[];
  initialListing?: ListingView | null;
  presetOffer?: string;
  presetWant?: string;
  onSubmit: (payload: {
    title: string;
    description: string;
    offerCategory: string;
    wantCategory: string;
  }) => Promise<void>;
  onClose: () => void;
}

export const PublishForm: React.FC<PublishFormProps> = ({
  categories,
  initialListing,
  presetOffer,
  presetWant,
  onSubmit,
  onClose,
}) => {
  const [title, setTitle] = useState(initialListing?.title ?? '');
  const [description, setDescription] = useState(initialListing?.description ?? '');
  const [offerCategory, setOfferCategory] = useState(
    initialListing?.offerCategory ?? presetOffer ?? categories[0]?.code ?? 'STUDY',
  );
  const [wantCategory, setWantCategory] = useState(
    initialListing?.wantCategory ?? presetWant ?? categories[1]?.code ?? 'ELEC',
  );
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const validateLocal = (): boolean => {
    const errs: Record<string, string> = {};
    if (title.trim().length < 2) {
      errs.title = '请输入物品名称（至少 2 个字符）';
    }
    if (!offerCategory) {
      errs.offerCategory = '请选择提供品类';
    }
    if (!wantCategory) {
      errs.wantCategory = '请选择期望品类';
    }
    if (offerCategory && wantCategory && offerCategory === wantCategory) {
      errs.wantCategory = '提供品类与期望品类不能相同';
    }
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!validateLocal()) return;

    setSubmitting(true);
    try {
      await onSubmit({
        title: title.trim(),
        description: description.trim(),
        offerCategory,
        wantCategory,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 422 && Array.isArray(err.detail)) {
          const nextErrors: Record<string, string> = {};
          for (const item of err.detail as Array<{ field?: string; message?: string }>) {
            if (item.field && item.message) {
              nextErrors[item.field] = item.message;
            }
          }
          setFieldErrors(nextErrors);
        } else if (
          err.status === 422 &&
          err.detail &&
          typeof err.detail === 'object' &&
          'field' in err.detail
        ) {
          const fld = String((err.detail as { field: string }).field);
          setFieldErrors({ [fld]: err.message });
        }
        setFormError(err.message);
      } else {
        setFormError('提交失败，请稍后重试');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="发布或编辑闲置物品">
      <div className="modal-card">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 16,
          }}
        >
          <h2 style={{ margin: 0, fontSize: 18 }}>
            {initialListing ? '编辑发布单' : '发布校园闲置'}
          </h2>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onClose}
            aria-label="关闭弹窗"
          >
            <X size={18} />
          </button>
        </div>

        {formError && (
          <div className="alert alert-danger" role="alert">
            <span>{formError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="field-group">
            <label htmlFor="pub-title" className="field-label">
              物品名称 *
            </label>
            <input
              id="pub-title"
              className="input"
              type="text"
              placeholder="例如：卡西欧科学计算器 fx-991"
              value={title}
              onChange={(e) => {
                setTitle(e.target.value);
                setFieldErrors((prev) => ({ ...prev, title: '' }));
              }}
              maxLength={60}
              required
            />
            {fieldErrors.title && <span className="field-error">{fieldErrors.title}</span>}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <div className="field-group">
              <label htmlFor="pub-offer" className="field-label">
                我愿意提供（提供品类） *
              </label>
              <select
                id="pub-offer"
                className="select"
                value={offerCategory}
                onChange={(e) => {
                  setOfferCategory(e.target.value);
                  setFieldErrors((prev) => ({ ...prev, offerCategory: '', wantCategory: '' }));
                }}
              >
                {categories.map((cat) => (
                  <option key={cat.code} value={cat.code}>
                    {cat.name}
                  </option>
                ))}
              </select>
              {fieldErrors.offerCategory && (
                <span className="field-error">{fieldErrors.offerCategory}</span>
              )}
            </div>

            <div className="field-group">
              <label htmlFor="pub-want" className="field-label">
                我希望换回（期望品类） *
              </label>
              <select
                id="pub-want"
                className="select"
                value={wantCategory}
                onChange={(e) => {
                  setWantCategory(e.target.value);
                  setFieldErrors((prev) => ({ ...prev, wantCategory: '' }));
                }}
              >
                {categories.map((cat) => (
                  <option key={cat.code} value={cat.code}>
                    {cat.name}
                  </option>
                ))}
              </select>
              {fieldErrors.wantCategory && (
                <span className="field-error">{fieldErrors.wantCategory}</span>
              )}
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="pub-desc" className="field-label">
              成色与补充说明
            </label>
            <textarea
              id="pub-desc"
              className="textarea"
              placeholder="简述物品新旧程度、配件情况与校内交接便利地点"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              maxLength={500}
            />
          </div>

          <div className="alert alert-info" style={{ marginBottom: 4 }}>
            <span>
              提交后后端将在同一个 Neo4j 写事务内保存发布单并自动重建相关的可给关系（CAN_GIVE），即可参与两人或三人交换匹配。
            </span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose} disabled={submitting}>
              取消
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? '正在保存并重建关系…' : initialListing ? '保存修改' : '发布并上架'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
