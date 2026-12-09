import React from 'react';
import { AdminUiIcon } from './Icons.jsx';
import { useTheme } from '../context/ThemeContext.jsx';

export default function ThemeToggle({ variant = 'navbar', className = '' }) {
  const { isDark, toggleTheme } = useTheme();
  const label = isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode';

  if (variant === 'dashboard') {
    return (
      <button
        type="button"
        className={`srams-header-icon-btn srams-theme-toggle-icon ${className}`.trim()}
        onClick={toggleTheme}
        aria-label={label}
        aria-pressed={isDark}
        title={label}
        data-testid="theme-toggle-btn"
      >
        <AdminUiIcon name={isDark ? 'sun' : 'moon'} size={18} />
      </button>
    );
  }

  return (
    <button
      type="button"
      className={`srams-theme-toggle-btn ${className}`.trim()}
      onClick={toggleTheme}
      aria-label={label}
      aria-pressed={isDark}
      title={label}
      data-testid="theme-toggle-btn"
    >
      <AdminUiIcon name={isDark ? 'sun' : 'moon'} size={16} />
      <span className="srams-theme-toggle-text">{isDark ? 'Light' : 'Dark'}</span>
    </button>
  );
}
