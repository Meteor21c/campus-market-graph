import React from 'react';
import { ArrowRight } from 'lucide-react';
import type { TransferStep } from '../types/api';

interface TransferListProps {
  transfers: TransferStep[];
  activeStep: number | null;
  selectedStep: number | null;
  onSelectStep: (step: number) => void;
  onHoverStep: (step: number | null) => void;
}

export const TransferList: React.FC<TransferListProps> = ({
  transfers,
  activeStep,
  selectedStep,
  onSelectStep,
  onHoverStep,
}) => (
  <ol className="transfer-list" aria-label="逐步交接清单">
    {transfers.map((step) => (
      <li key={step.step}>
        <button
          type="button"
          className={`transfer-item${activeStep === step.step ? ' active' : ''}`}
          aria-pressed={selectedStep === step.step}
          onPointerEnter={(event) => {
            if (event.pointerType === 'mouse') onHoverStep(step.step);
          }}
          onPointerLeave={() => onHoverStep(null)}
          onClick={() => onSelectStep(step.step)}
        >
          <span className="step-circle" aria-hidden="true">{step.step}</span>
          <span className="transfer-details">
            <span className="transfer-people">
              <span>{step.fromName}</span>
              <ArrowRight size={14} aria-label="交给" role="img" />
              <span>{step.toName}</span>
            </span>
            <strong className="transfer-title">{step.itemTitle}</strong>
            <span className="transfer-category">{step.offerCategoryName}</span>
          </span>
        </button>
      </li>
    ))}
  </ol>
);
