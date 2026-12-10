import React from 'react';
import { AdminUiIcon } from '../Icons.jsx';

export default function RegistrationProgress({ steps, currentStep, onStepSelect }) {
  return (
    <nav className="reg-progress" aria-label="Department Registration Steps">
      <ol className="reg-progress-list">
        {steps.map((step, index) => {
          const isCompleted = currentStep > step.number;
          const isActive = currentStep === step.number;
          const stateClass = isCompleted
            ? 'is-completed'
            : isActive
            ? 'is-active'
            : 'is-upcoming';

          const canJumpBack = isCompleted && typeof onStepSelect === 'function';

          return (
            <li
              key={step.number}
              className={`reg-progress-item ${stateClass}`}
              aria-current={isActive ? 'step' : undefined}
            >
              <button
                type="button"
                className="reg-progress-trigger"
                disabled={!canJumpBack}
                onClick={() => canJumpBack && onStepSelect(step.number)}
                title={canJumpBack ? `Return to Step ${step.number}: ${step.title}` : step.title}
              >
                <span className="reg-step-indicator">
                  {isCompleted ? (
                    <AdminUiIcon name="check" size={16} />
                  ) : (
                    <span>0{step.number}</span>
                  )}
                </span>
                <span className="reg-step-meta">
                  <span className="reg-step-kicker">Step {step.number} of {steps.length}</span>
                  <span className="reg-step-title">{step.title}</span>
                  <span className="reg-step-subtitle">{step.subtitle}</span>
                </span>
              </button>
              {index < steps.length - 1 && (
                <span className="reg-step-connector" aria-hidden="true" />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
