import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';
import { WIZARD_STEPS } from './inspectionOptions.js';

export default function InspectionWizardStepper({
  currentStepIndex,
  maxReachedIndex,
  completedFlags = [],
  onSelectStep
}) {
  const currentStep = WIZARD_STEPS[currentStepIndex] || WIZARD_STEPS[0];
  const progressPercent = Math.round(((currentStepIndex + 1) / WIZARD_STEPS.length) * 100);

  return (
    <nav
      className="portal-card srams-wiz-stepper-wrap"
      aria-label="Inspection Progress"
      data-testid="inspection-wizard-stepper"
    >
      {/* Desktop horizontal 8-step stepper */}
      <ol className="srams-wiz-stepper-desktop">
        {WIZARD_STEPS.map((step, index) => {
          const isCurrent = index === currentStepIndex;
          const isCompleted = Boolean(completedFlags[index]) && index !== currentStepIndex;
          const isVisited = index <= maxReachedIndex;
          const isUpcoming = !isCurrent && !isCompleted && !isVisited;

          const canClick =
            typeof onSelectStep === 'function' && (index < currentStepIndex || isVisited);

          return (
            <li
              key={step.id}
              className={`srams-wiz-step-item ${isCurrent ? 'is-current' : ''} ${
                isCompleted ? 'is-completed' : ''
              } ${isUpcoming ? 'is-upcoming' : ''}`}
              data-testid={`wizard-step-${step.id.toLowerCase()}`}
            >
              {index > 0 && (
                <span
                  className={`srams-wiz-step-line ${
                    index <= currentStepIndex || completedFlags[index - 1] ? 'is-filled' : ''
                  }`}
                  aria-hidden="true"
                />
              )}

              <button
                type="button"
                className="srams-wiz-step-btn"
                disabled={!canClick}
                aria-current={isCurrent ? 'step' : undefined}
                onClick={() => canClick && onSelectStep(index)}
                title={`${step.id}. ${step.title}`}
              >
                <span className="srams-wiz-step-circle" aria-hidden="true">
                  {isCompleted ? (
                    <AdminUiIcon name="check" size={14} />
                  ) : (
                    <span>{step.id}</span>
                  )}
                </span>
                <span className="srams-wiz-step-label">
                  {step.id}. {step.shortLabel}
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      {/* Mobile / narrow compact stepper */}
      <div className="srams-wiz-stepper-mobile" data-testid="wizard-stepper-mobile">
        <div className="srams-wiz-mobile-top">
          <div className="srams-wiz-mobile-title">
            <span className="srams-wiz-mobile-badge">
              Step {currentStep.number} of {WIZARD_STEPS.length}
            </span>
            <strong>{currentStep.title}</strong>
          </div>
          <span className="srams-wiz-mobile-pct">{progressPercent}%</span>
        </div>
        <div
          className="srams-wiz-mobile-track"
          role="progressbar"
          aria-valuenow={currentStep.number}
          aria-valuemin={1}
          aria-valuemax={WIZARD_STEPS.length}
        >
          <div className="srams-wiz-mobile-fill" style={{ width: `${progressPercent}%` }} />
        </div>
      </div>
    </nav>
  );
}
