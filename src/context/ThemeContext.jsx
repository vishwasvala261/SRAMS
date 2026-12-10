import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';

export const THEME_STORAGE_KEY = 'srams-theme';
export const LIGHT_THEME = 'light';
export const DARK_THEME = 'dark';

const ThemeContext = createContext({
  theme: LIGHT_THEME,
  isDark: false,
  setTheme: () => {},
  toggleTheme: () => {}
});

function readSavedTheme() {
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === DARK_THEME || saved === LIGHT_THEME) {
      return saved;
    }
  } catch {
    // Ignore storage access errors; fall back to default light theme.
  }
  return LIGHT_THEME;
}

function applyThemeToDocument(nextTheme) {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.setAttribute('data-theme', nextTheme);
  root.style.colorScheme = nextTheme;
}

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(() => {
    const initial = readSavedTheme();
    applyThemeToDocument(initial);
    return initial;
  });

  useEffect(() => {
    applyThemeToDocument(theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage persistence errors.
    }
  }, [theme]);

  useEffect(() => {
    const handleStorage = (event) => {
      if (event.key !== THEME_STORAGE_KEY) return;
      const synced = event.newValue === DARK_THEME ? DARK_THEME : LIGHT_THEME;
      setThemeState(synced);
    };
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, []);

  const setTheme = useCallback((next) => {
    setThemeState(next === DARK_THEME ? DARK_THEME : LIGHT_THEME);
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((current) => (current === DARK_THEME ? LIGHT_THEME : DARK_THEME));
  }, []);

  return (
    <ThemeContext.Provider
      value={{
        theme,
        isDark: theme === DARK_THEME,
        setTheme,
        toggleTheme
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
