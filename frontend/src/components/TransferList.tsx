import React from 'react';
import { ArrowRight } from 'lucide-react';
import type { TransferStep } from '../types/api';

interface TransferListProps {
  transfers: TransferStep[];
  activeStep: number | null;
  onSelectStep: (step: number | null) => void;
}

export const TransferList: React.FC<TransferListProps> = ({
  transfers,
  activeStep,
  onSelectStep,
}) => {
  return (
    <ol className="transfer-list" aria-label="逐步交接清单">
      {transfers.map((step) => {
        const isActive = activeStep === step.step;
        return (
          <li
            key={step.step}
            className={`transfer-item${isActive ? ' active' : ''}`}
            onMouseEnter={() => onSelectStep(step.step)}
            onMouseLeave={() => onSelectStep(null)}
            onClick={() => onSelectStep(isActive ? null : step.step)}
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onSelectStep(isActive ? null : step.step);
              }
            }}
          >
            <span className="step-circle">{step.step}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600, color: '#0f172a', marginBottom: 4 }}>
                <span>{step.fromName}</span>
                <ArrowRight
                  size={14}
                  style={{ verticalAlign: '-2px', margin: '0 6px', color: '#2563eb' }}
                />
                <span>{step.toName}</span>
              </div>
              <div style={{ fontSize: 14, color: '#334155' }}>
                交付物品：<strong>{step.itemTitle}</strong>
              </div>
              <div style={{ marginTop: 4, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <span className="badge badge-primary">品类：{step.offerCategoryName}</span>
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
};
