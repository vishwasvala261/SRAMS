import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';

export default function SearchableSelect({
  id,
  value,
  options,
  placeholder,
  loadingText = 'Loading...',
  emptyText = 'No options available.',
  noResultsText = 'No matching locations found.',
  isLoading = false,
  disabled = false,
  hasError = false,
  enableSearchThreshold = 7,
  searchPlaceholder = 'Search...',
  selectedLabel = '',
  placement = 'bottom',
  usePortal = false,
  popoverClassName = '',
  triggerRef = null,
  triggerTestId = undefined,
  renderOption = null,
  onSelect
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [highlightedIndex, setHighlightedIndex] = useState(0);
  const [portalStyle, setPortalStyle] = useState(null);
  const containerRef = useRef(null);
  const internalTriggerRef = useRef(null);
  const popoverRef = useRef(null);
  const searchInputRef = useRef(null);
  const optionRefs = useRef([]);

  const shouldPortal = Boolean((usePortal || placement === 'top') && typeof document !== 'undefined');

  const setTriggerRefs = useCallback(
    (node) => {
      internalTriggerRef.current = node;
      if (typeof triggerRef === 'function') {
        triggerRef(node);
      } else if (triggerRef && typeof triggerRef === 'object') {
        triggerRef.current = node;
      }
    },
    [triggerRef]
  );

  const selectedOption = useMemo(
    () => options.find((opt) => opt.code === value) || null,
    [options, value]
  );

  const showSearch = options.length >= enableSearchThreshold;

  const filteredOptions = useMemo(() => {
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return options;
    return options.filter((opt) => {
      const haystack = (opt.searchText || opt.name || '').toLowerCase();
      return haystack.includes(trimmed);
    });
  }, [options, query]);

  const updatePortalPosition = useCallback(() => {
    if (!shouldPortal) return;
    const triggerEl = internalTriggerRef.current;
    if (!triggerEl || typeof window === 'undefined') return;
    const rect = triggerEl.getBoundingClientRect();
    const viewportW = window.innerWidth || document.documentElement?.clientWidth || 1024;
    const viewportH = window.innerHeight || document.documentElement?.clientHeight || 768;
    const margin = 8;
    const width = Math.min(rect.width, Math.max(200, viewportW - margin * 2));
    const left = Math.max(margin, Math.min(rect.left, viewportW - width - margin));

    if (placement === 'top') {
      const availableAbove = Math.max(120, rect.top - margin - 4);
      setPortalStyle({
        position: 'fixed',
        top: 'auto',
        right: 'auto',
        left: `${Math.round(left)}px`,
        width: `${Math.round(width)}px`,
        bottom: `${Math.round(viewportH - rect.top + 4)}px`,
        maxHeight: `${Math.round(Math.min(340, availableAbove))}px`,
        zIndex: 1200
      });
    } else {
      const availableBelow = Math.max(120, viewportH - rect.bottom - margin - 4);
      setPortalStyle({
        position: 'fixed',
        bottom: 'auto',
        right: 'auto',
        left: `${Math.round(left)}px`,
        width: `${Math.round(width)}px`,
        top: `${Math.round(rect.bottom + 4)}px`,
        maxHeight: `${Math.round(Math.min(340, availableBelow))}px`,
        zIndex: 1200
      });
    }
  }, [placement, shouldPortal]);

  useLayoutEffect(() => {
    if (!isOpen || !shouldPortal) {
      setPortalStyle(null);
      return undefined;
    }
    updatePortalPosition();
    window.addEventListener('resize', updatePortalPosition);
    window.addEventListener('scroll', updatePortalPosition, true);
    return () => {
      window.removeEventListener('resize', updatePortalPosition);
      window.removeEventListener('scroll', updatePortalPosition, true);
    };
  }, [isOpen, shouldPortal, updatePortalPosition]);

  useEffect(() => {
    if (!isOpen) {
      setQuery('');
      return;
    }
    if (showSearch && searchInputRef.current) {
      searchInputRef.current.focus();
    }
  }, [isOpen, showSearch]);

  useEffect(() => {
    setHighlightedIndex(0);
  }, [query, isOpen]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const el = optionRefs.current[highlightedIndex];
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ block: 'nearest' });
    }
  }, [highlightedIndex, isOpen]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleOutsideClick = (event) => {
      const inContainer = containerRef.current && containerRef.current.contains(event.target);
      const inPopover = popoverRef.current && popoverRef.current.contains(event.target);
      if (!inContainer && !inPopover) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isOpen]);

  useEffect(() => {
    if (disabled || isLoading) {
      setIsOpen(false);
    }
  }, [disabled, isLoading]);

  const isControlDisabled = disabled || isLoading;

  const handleToggle = () => {
    if (isControlDisabled) return;
    setIsOpen((prev) => !prev);
  };

  const handleChoose = (option) => {
    onSelect(option);
    setIsOpen(false);
  };

  const handleKeyDown = (event) => {
    if (isControlDisabled) return;

    if (!isOpen) {
      if (event.key === 'ArrowDown' || event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        setIsOpen(true);
      }
      return;
    }

    if (event.key === 'Escape') {
      event.preventDefault();
      setIsOpen(false);
    } else if (event.key === 'ArrowDown') {
      event.preventDefault();
      setHighlightedIndex((prev) =>
        filteredOptions.length > 0 ? (prev + 1) % filteredOptions.length : 0
      );
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      setHighlightedIndex((prev) =>
        filteredOptions.length > 0
          ? (prev - 1 + filteredOptions.length) % filteredOptions.length
          : 0
      );
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (filteredOptions[highlightedIndex]) {
        handleChoose(filteredOptions[highlightedIndex]);
      }
    }
  };

  let triggerLabel = placeholder;
  const hasDisplayValue = Boolean(selectedOption || selectedLabel || value);
  if (isLoading) {
    triggerLabel = loadingText;
  } else if (selectedLabel) {
    triggerLabel = selectedLabel;
  } else if (selectedOption) {
    triggerLabel = selectedOption.name;
  } else if (value) {
    triggerLabel = String(value);
  } else if (!disabled && options.length === 0) {
    triggerLabel = emptyText;
  }

  const popoverContent = isOpen ? (
    <div
      ref={popoverRef}
      style={
        shouldPortal
          ? portalStyle || { position: 'fixed', visibility: 'hidden', top: 0, left: 0 }
          : undefined
      }
      className={`directory-select-popover ${placement === 'top' ? 'is-placement-top' : ''} ${
        shouldPortal ? 'is-portaled' : ''
      } ${popoverClassName}`.trim()}
    >
      {showSearch && (
        <div className="directory-search-wrap">
          <input
            ref={searchInputRef}
            type="text"
            className="directory-search-input"
            placeholder={searchPlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={searchPlaceholder}
          />
        </div>
      )}

      {filteredOptions.length === 0 ? (
        <div className="directory-select-empty" role="status">
          {options.length === 0 ? emptyText : noResultsText}
        </div>
      ) : (
        <ul className="directory-select-list" role="listbox" aria-labelledby={id}>
          {filteredOptions.map((option, idx) => {
            const isSelected = option.code === value;
            const isHighlighted = idx === highlightedIndex;
            return (
              <li
                key={option.code}
                ref={(el) => {
                  optionRefs.current[idx] = el;
                }}
                role="option"
                aria-selected={isSelected}
                className={`directory-select-option ${isSelected ? 'is-selected' : ''} ${
                  isHighlighted ? 'is-highlighted' : ''
                }`}
                onMouseEnter={() => setHighlightedIndex(idx)}
                onClick={() => handleChoose(option)}
              >
                {renderOption ? renderOption(option, { isSelected, isHighlighted }) : (
                  <span className="option-name">{option.name}</span>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  ) : null;

  return (
    <div
      ref={containerRef}
      className={`directory-select ${isOpen ? 'is-open' : ''} ${
        placement === 'top' ? 'is-placement-top' : ''
      }`}
      onKeyDown={handleKeyDown}
    >
      <button
        ref={setTriggerRefs}
        id={id}
        type="button"
        className={`form-control directory-select-trigger ${
          !hasDisplayValue || isLoading ? 'is-placeholder' : ''
        } ${hasError ? 'has-error' : ''}`}
        disabled={isControlDisabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-invalid={hasError}
        data-testid={triggerTestId}
        onClick={handleToggle}
      >
        <span className="directory-select-text">
          {isLoading && <span className="inline-spinner" aria-hidden="true" />}
          <span>{triggerLabel}</span>
        </span>
        <span className="directory-select-chevron" aria-hidden="true">
          &#9662;
        </span>
      </button>

      {shouldPortal && popoverContent ? createPortal(popoverContent, document.body) : popoverContent}
    </div>
  );
}
