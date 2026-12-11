import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  fetchAuthenticatedCitizen,
  loginCitizen,
  logoutCitizen,
  registerCitizen
} from '../services/citizenService.js';

const CitizenAuthContext = createContext({
  status: 'checking',
  citizen: null,
  session: null,
  isAuthenticated: false,
  verifySession: async () => null,
  register: async () => null,
  login: async () => null,
  logout: async () => {},
  updateCitizenState: () => {},
  clearLocalSession: () => {}
});

export function CitizenAuthProvider({ children }) {
  const [status, setStatus] = useState('checking');
  const [citizen, setCitizen] = useState(null);
  const [session, setSession] = useState(null);

  const verifySession = useCallback(async ({ silent = false } = {}) => {
    if (!silent) setStatus('checking');
    const verified = await fetchAuthenticatedCitizen();
    if (verified?.citizen) {
      setCitizen(verified.citizen);
      setSession(verified.session);
      setStatus('authenticated');
      return verified.citizen;
    }
    setCitizen(null);
    setSession(null);
    setStatus('unauthenticated');
    return null;
  }, []);

  useEffect(() => {
    verifySession();
  }, [verifySession]);

  const register = useCallback(async (payload) => {
    const result = await registerCitizen(payload);
    setCitizen(result.citizen);
    setSession(result.session);
    setStatus('authenticated');
    return result.citizen;
  }, []);

  const login = useCallback(async (credentials) => {
    const result = await loginCitizen(credentials);
    setCitizen(result.citizen);
    setSession(result.session);
    setStatus('authenticated');
    return result.citizen;
  }, []);

  const logout = useCallback(async () => {
    await logoutCitizen();
    setCitizen(null);
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  const updateCitizenState = useCallback((nextCitizen) => {
    setCitizen(nextCitizen);
  }, []);

  const clearLocalSession = useCallback(() => {
    setCitizen(null);
    setSession(null);
    setStatus('unauthenticated');
  }, []);

  return (
    <CitizenAuthContext.Provider
      value={{
        status,
        citizen,
        session,
        isAuthenticated: status === 'authenticated' && Boolean(citizen),
        verifySession,
        register,
        login,
        logout,
        updateCitizenState,
        clearLocalSession
      }}
    >
      {children}
    </CitizenAuthContext.Provider>
  );
}

export function useCitizenAuth() {
  return useContext(CitizenAuthContext);
}
