import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  fetchAuthenticatedEngineer,
  loginEngineer,
  logoutEngineer
} from '../services/engineerAuthService.js';

const EngineerAuthContext = createContext({
  status: 'checking',
  engineer: null,
  session: null,
  isAuthenticated: false,
  verifySession: async () => null,
  login: async () => null,
  logout: async () => {},
  clearLocalSession: () => {}
});

export function EngineerAuthProvider({ children }) {
  const [status, setStatus] = useState('checking');
  const [engineer, setEngineer] = useState(null);
  const [session, setSession] = useState(null);

  const verifySession = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setStatus('checking');
    }
    const verified = await fetchAuthenticatedEngineer();
    if (verified?.engineer) {
      setEngineer(verified.engineer);
      setSession(verified.session);
      setStatus('authenticated');
      return verified.engineer;
    }
    setEngineer(null);
    setSession(null);
    setStatus('unauthenticated');
    return null;
  }, []);

  useEffect(() => {
    verifySession();
  }, [verifySession]);

  const login = useCallback(async (credentials) => {
    const result = await loginEngineer(credentials);
    setEngineer(result.engineer);
    setSession(result.session);
    setStatus('authenticated');
    return result.engineer;
  }, []);

  const logout = useCallback(async () => {
    await logoutEngineer();
    setEngineer(null);
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  const clearLocalSession = useCallback(() => {
    setEngineer(null);
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  return (
    <EngineerAuthContext.Provider
      value={{
        status,
        engineer,
        session,
        isAuthenticated: status === 'authenticated' && Boolean(engineer),
        verifySession,
        login,
        logout,
        clearLocalSession
      }}
    >
      {children}
    </EngineerAuthContext.Provider>
  );
}

export function useEngineerAuth() {
  return useContext(EngineerAuthContext);
}
