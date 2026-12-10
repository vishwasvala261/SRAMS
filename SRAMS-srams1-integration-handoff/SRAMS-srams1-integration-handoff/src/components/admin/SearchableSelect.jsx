import React, { useEffect, useMemo, useRef, useState } from 'react';

export default function SearchableSelect({
  id,
  value,
  options,
  placeholder,
  loadingText = 'Loading...',
  emptyText = 'No options available.',
  isLoading = false,
  disabled = false,
  hasError = false,
  enableSearchThreshold = 7,
  searchPlaceholder = 'Search...',
  onSelect
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [highlightedIndex, setHighlightedIndex] = useState(0);
  const containerRef = useRef(null);
  const searchInputRef = useRef(null);

  const selectedOption = useMemo(
    () => options.find((opt) => opt.code === value) || null,
    [options, value]
  );

  const showSearch = options.length >= enableSearchThreshold;

  const filteredOptions = useMemo(() => {
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return options;
    return options.filter((opt) => opt.name.toLowerCase().includes(trimmed));
  }, [options, query]);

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
    const handleOutsideClick = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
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
  if (isLoading) {
    triggerLabel = loadingText;
  } else if (selectedOption) {
    triggerLabel = selectedOption.name;
  } else if (!disabled && options.length === 0) {
    triggerLabel = emptyText;
  }

  return (
    <div
      ref={containerRef}
      className={`directory-select ${isOpen ? 'is-open' : ''}`}
      onKeyDown={handleKeyDown}
    >
      <button
        id={id}
        type="button"
        className={`form-control directory-select-trigger ${
          !selectedOption || isLoading ? 'is-placeholder' : ''
        } ${hasError ? 'has-error' : ''}`}
        disabled={isControlDisabled}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-invalid={hasError}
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

      {isOpen && (
        <div className="directory-select-popover">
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
              {options.length === 0 ? emptyText : 'No matching locations found.'}
            </div>
          ) : (
            <ul className="directory-select-list" role="listbox" aria-labelledby={id}>
              {filteredOptions.map((option, idx) => {
                const isSelected = option.code === value;
                const isHighlighted = idx === highlightedIndex;
                return (
                  <li
                    key={option.code}
                    role="option"
                    aria-selected={isSelected}
                    className={`directory-select-option ${isSelected ? 'is-selected' : ''} ${
                      isHighlighted ? 'is-highlighted' : ''
                    }`}
                    onMouseEnter={() => setHighlightedIndex(idx)}
                    onClick={() => handleChoose(option)}
                  >
                    <span className="option-name">{option.name}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
